import json
from pathlib import Path
import tempfile
import unittest

from pdforge.core.physical_analysis import (
    parse_def, parse_spef, rc_path, parse_congestion, parse_lef, macro_context,
    analyze_paths, map_yosys_origins, compare_native_inventory,
)
from pdforge.core.evidence import sha


DEF = """VERSION 5.8 ;
DESIGN toy ;
UNITS DISTANCE MICRONS 1000 ;
DIEAREA ( 0 0 ) ( 100000 100000 ) ;
COMPONENTS 3 ;
- a BUF + PLACED ( 10000 20000 ) N ;
- b SRAM + FIXED ( 30000 40000 ) FS ;
- c BUF + UNPLACED ;
END COMPONENTS
PINS 0 ;
END PINS
NETS 1 ;
- wire ( a X ) ( b A ) + USE SIGNAL
 + ROUTED M2 ( 10000 20000 ) ( 20000 * )
 NEW M2 ( 15000 20000 ) ( 25000 * )
 NEW M3 ( 25000 20000 ) ( * 40000 ) VIA23 ;
END NETS
SPECIALNETS 1 ;
- VDD ( PIN VDD ) ( * VDD ) + USE POWER
 + ROUTED M4 400 + SHAPE STRIPE ( 0 1000 ) ( 100000 * ) ;
END SPECIALNETS
END DESIGN
"""

SPEF = """*SPEF "ieee 1481-1999"
*DESIGN "toy"
*VERSION "pinned-tool"
*DIVIDER /
*DELIMITER :
*T_UNIT 1 NS
*C_UNIT 1 PF
*R_UNIT 1 OHM
*NAME_MAP
*1 wire
*2 driver
*3 sink
*4 other
*D_NET *1 0.10
*CONN
*I *2:X O
*I *3:A I
*I *4:A I
*CAP
1 *1:1 0.01
2 *3:A 0.02
3 *4:A 0.03
4 *1:1 neighbor:1 0.04
*RES
1 *2:X *1:1 100
2 *1:1 *3:A 200
3 *1:1 *4:A 300
*END
"""


class PhysicalAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def file(self, name, data):
        path = self.root / name
        path.write_text(data)
        return path

    def test_def_inventory_coordinates_and_union_route_length(self):
        result = parse_def(self.file('design.def', DEF), 'extracted', include_special=True)
        self.assertEqual(result['components']['a']['location_um'], [10, 20])
        self.assertEqual(result['placement_status_counts']['UNPLACED'], 1)
        wire = result['nets']['wire']
        self.assertEqual(wire['centerline_length_um_by_layer'], {'M2': 15, 'M3': 20})
        self.assertEqual(wire['planar_centerline_length_um'], 35)
        self.assertEqual(wire['via_count'], 1)
        self.assertEqual(result['special_nets']['VDD']['special_width_range_um'], [.4, .4])
        self.assertEqual(wire['evidence']['line'], 13)
        self.assertEqual(len(wire['evidence']['sha256']), 64)

    def test_def_selection_does_not_weaken_record_validation(self):
        result = parse_def(self.file('d.def', DEF), 'route', selected_instances=['a', 'missing'], selected_nets=['absent'])
        self.assertEqual(result['section_counts']['COMPONENTS'], 3)
        self.assertEqual(set(result['components']), {'a'})
        self.assertEqual(result['missing_selected_nets'], ['absent'])
        with self.assertRaises(ValueError):
            parse_def(self.file('bad.def', DEF.replace('COMPONENTS 3', 'COMPONENTS 4')), 'route', selected_instances=[])

    def test_def_missing_units_and_route_wildcard_rejected(self):
        with self.assertRaises(ValueError):
            parse_def(self.file('d.def', DEF.replace('UNITS DISTANCE MICRONS 1000 ;', '')), 'route')
        with self.assertRaises(ValueError):
            parse_def(self.file('d.def', DEF.replace('NEW M3 ( 25000 20000 )', 'NEW M3 ( * 20000 )')), 'route')

    def test_unsupported_geometry_is_not_an_exact_length(self):
        changed = DEF.replace('NEW M3 ( 25000 20000 ) ( * 40000 )', 'NEW M3 ( 25000 20000 ) ( 30000 40000 )')
        route = parse_def(self.file('d.def', changed), 'route')['nets']['wire']
        self.assertIsNone(route['planar_centerline_length_um'])
        self.assertIn('diagonal route segment', route['unsupported_features'])

    def test_lef_macro_orientation_and_clearance(self):
        lef = parse_lef(self.file('m.lef', 'MACRO SRAM\n CLASS BLOCK ;\n SIZE 20 BY 30 ;\nEND SRAM\n'))
        geometry = parse_def(self.file('d.def', DEF), 'placed')
        result = macro_context(geometry, [lef])[0]
        self.assertEqual(result['bbox_um'], [30, 40, 50, 70])
        self.assertEqual(result['raw_die_edge_clearance_um']['top'], 30)
        geometry['components']['b']['orientation'] = 'W'
        self.assertEqual(macro_context(geometry, [lef])[0]['bbox_um'], [30, 40, 60, 60])

    def test_spef_units_rc_tree_and_coupling_are_separate(self):
        result = parse_spef(self.file('r.spef', SPEF), 'extracted', 'slow', retain_networks=True)
        net = result['nets']['wire']
        self.assertAlmostEqual(net['ground_cap_pf'], .06)
        self.assertAlmostEqual(net['coupling_cap_pf'], .04)
        path = rc_path(net, 'sink/A')
        self.assertEqual(path['minimum_series_path_ohm'], 300)
        self.assertAlmostEqual(path['tree_wire_first_moment_ns'], .010)
        self.assertAlmostEqual(rc_path(net, 'sink/A', coupling_factor=1)['tree_wire_first_moment_ns'], .014)
        self.assertEqual(path['status'], 'tree_wire_rc_only')
        self.assertIn('not STA delay', path['scope'])

    def test_spef_scaled_units(self):
        text = SPEF.replace('*C_UNIT 1 PF', '*C_UNIT 1000 FF').replace('*R_UNIT 1 OHM', '*R_UNIT 0.001 KOHM')
        r = parse_spef(self.file('r.spef', text), 'extracted', 'slow', retain_networks=True)
        self.assertAlmostEqual(rc_path(r['nets']['wire'], 'sink/A')['tree_wire_first_moment_ns'], .010)

    def test_spef_mesh_is_not_claimed_as_tree_delay(self):
        text = SPEF.replace('*END', '4 *2:X *3:A 200\n*END')
        r = parse_spef(self.file('r.spef', text), 'extracted', 'slow', retain_networks=True)
        path = rc_path(r['nets']['wire'], 'sink/A')
        self.assertEqual(path['minimum_series_path_ohm'], 200)
        self.assertIsNone(path['tree_wire_first_moment_ns'])
        self.assertEqual(path['status'], 'mesh_or_disconnected_branches_no_tree_delay')

    def test_spef_bad_units_nonfinite_and_incomplete_fail(self):
        for text in (SPEF.replace('*C_UNIT 1 PF', '*C_UNIT 1 JOULE'),
                     SPEF.replace('sink', 'sink').replace('0.02', 'NaN'), SPEF.replace('*END', ''),
                     SPEF.replace('*3 sink', '*3 sink\n*3 duplicate')):
            with self.assertRaises(ValueError):
                parse_spef(self.file('r.spef', text), 'extracted', 'slow', retain_networks=True)

    def test_congestion_chronology_keeps_final_separate(self):
        text = '''Layer Resource Demand Usage (%) Max H / Max V / Total Overflow
M3 100 110 110.00% 0 / 10 / 10
Total 100 110 110.00% 0 / 10 / 10
[INFO] reroute
Layer Resource Demand Usage (%) Max H / Max V / Total Overflow
M3 100 90 90.00% 0 / 0 / 0
Total 100 90 90.00% 0 / 0 / 0
[INFO] Total wirelength: 200 um
'''
        result = parse_congestion(self.file('route.log', text), 'global_route')
        self.assertEqual(len(result['tables']), 2)
        self.assertEqual(result['tables'][0]['layers'][0]['total_overflow'], 10)
        self.assertEqual(result['final_table']['layers'][0]['total_overflow'], 0)
        self.assertEqual(result['wirelength_measurements'][0]['value_um'], 200)

    def test_timing_geometry_join_reports_unknowns(self):
        geometry = parse_def(self.file('d.def', DEF), 'extracted')
        spef = parse_spef(self.file('r.spef', SPEF), 'extracted', 'slow', retain_networks=True)
        timing = {'evidence_id': 'e', 'paths': [dict(start='a', end='b', corner='slow', stage='extracted', slack_ns=-1,
            evidence={'path': 'timing', 'sha256': 'f'*64, 'line': 20},
            transitions=[dict(pin='a/X', phase='data', arc_kind='cell', line=10, delay_ns=.1),
                         dict(pin='b/A', phase='data', arc_kind='net_or_port', line=12, delay_ns=.2),
                         dict(pin='absent/D', phase='data', arc_kind='cell', line=14, delay_ns=.1)],
            nets=[dict(name='wire', phase='data', line=11)])]}
        result = analyze_paths(timing, geometry, spef)
        self.assertEqual(result['missing_instances'], ['absent'])
        self.assertEqual(result['paths'][0]['instance_location_bbox_um'], [10, 20, 30, 40])
        self.assertEqual(result['paths'][0]['physical_nets'][0]['route_length_um'], 35)
        self.assertFalse(result['physical_qualified'])
        self.assertEqual(result['paths'][0]['physical_nets'][0]['wire_rc_analysis']['status'], 'ambiguous_or_missing_connection')

    def test_source_attribution_is_exact_and_positioned(self):
        data = dict(creator='fixture', modules={'top':dict(cells={}, ports={'a':{}}, netnames={
            'a':dict(bits=[2], attributes=dict(src='file.v:10.2-11.8', hdlname='hier a'))})})
        text = json.dumps(data, indent=2)
        path = self.file('netlist.json', text)
        result = map_yosys_origins(path, ['a', 'repair_created'], module='top')
        row = result['nets']['a']
        self.assertEqual(row['references'][0]['start_line'], 10)
        self.assertEqual(row['evidence']['json_pointer'], '/modules/top/netnames/a')
        self.assertEqual(text.splitlines()[row['evidence']['line']-1].strip(), '"a": {')
        self.assertEqual(result['nets']['repair_created']['status'], 'no_exact_synthesis_net')

    def test_native_inventory_escaped_names_and_unplaced_status(self):
        geometry = parse_def(self.file('design.def', DEF.replace('- wire ', '- wire\\[0\\] ')), 'extracted')
        instances = self.file('instances.tsv', 'instance\tmaster\tx_dbu\ty_dbu\torientation\tstatus\n'
            'a\tBUF\t10000\t20000\tR0\tPLACED\n'
            'b\tSRAM\t30000\t40000\tMX\tFIRM\n'
            'c\tBUF\t0\t0\tR0\tNONE\n')
        # The normal signal net is checked; wildcard-expanded power degree is
        # intentionally not mistaken for a literal DEF connection count.
        nets = self.file('nets.tsv', 'net\tinstance_pins\tboundary_pins\tsignal_type\n'
            'wire\\[0\\]\t2\t0\tSIGNAL\nVDD\t100\t1\tPOWER\n')
        receipt = self.file('receipt.json', json.dumps(dict(execution_status='completed', source={'source_stage':'extracted'},
            geometry={'dbu':1000}, files={'clean.def':geometry['evidence']['sha256'], 'instances.tsv':sha(instances),'nets.tsv':sha(nets)},
            actual_openroad_version='fixture', run_id='fixture')))
        result = compare_native_inventory(geometry, instances, nets, receipt)
        self.assertTrue(result['agreement'])
        self.assertEqual(result['selected_instances_matched'], 3)
        self.assertEqual(result['selected_nets_matched'], 1)
        instances.write_text(instances.read_text().replace('10000', '11000'))
        with self.assertRaises(ValueError):
            compare_native_inventory(geometry, instances, nets, receipt)


if __name__ == '__main__':
    unittest.main()
