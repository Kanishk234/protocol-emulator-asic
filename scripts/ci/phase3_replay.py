"""Exact-source Phase 3 showcase replay on a successful official netlist."""
import argparse
import ast
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import xml.etree.ElementTree as ET

from protocol_replay import digest, prepare

GROUPS = {
    'memory': {
        'test_phase3': ['test_i2c_memory_eeprom', 'test_i2c_memory_recovery', 'test_i2c_memory_guard'],
        'test_ack_path': ['test_ack_edge_budget'],
    },
    'personalities': {
        'test_spi_flash': ['test_spi_memory_reads', 'test_spi_memory_abort_recovery'],
        'test_uart_bridge': ['test_uart_multicast_echo_capture_and_framing'],
        'test_onewire_overdrive': ['test_onewire_speed_entry_read_and_exit', 'test_onewire_entry_required_and_presence_corners'],
        'test_ps2_framing': ['test_ps2_framing_and_unmodified_capture'],
    },
    'captures': {'test_capture_replay': ['test_real_uart_capture', 'test_real_i2c_capture', 'test_real_spi_capture']},
    'metamorphic': {
        'test_metamorphic_loop': ['test_uart_two_lane_loop_and_idle', 'test_spi_two_lane_loop_and_idle', 'test_i2c_two_lane_loop_and_idle'],
        'test_metamorphic_perm': ['test_uart_lane_and_unit_permutation', 'test_spi_lane_and_unit_permutation', 'test_i2c_target_lane_and_unit_permutation'],
        'test_metamorphic_tap': ['test_uart_tap_is_cycle_exact', 'test_spi_tap_is_cycle_exact', 'test_i2c_tap_is_cycle_exact'],
        'test_metamorphic_timing': ['test_uart_programmed_scale', 'test_spi_programmed_scale', 'test_i2c_programmed_scale', 'test_native_routine_permutation_with_matched_phase'],
    },
    'peer': {'test_i2c_peer': ['test_eeprom_against_independent_controller', 'test_guard_against_independent_controller']},
}
# This monitor requires internal RTL signals. Its port-only counterpart above
# is selected; the excluded check is not relabeled a routed proof or pass.
RTL_ONLY = {('test_ack_path', 'test_ack_entry_path')}


def cases(group):
    return {(module, name) for module, names in GROUPS[group].items() for name in names}


def shell_filter(group):
    pattern = r'^(?:'+'|'.join(re.escape(m+'.'+n) for m,n in sorted(cases(group)))+r')$'
    return shlex.quote(pattern).replace('$', '$$')


def check_xml(path, group):
    expected, seen, excluded = cases(group), set(), []
    for case in ET.parse(path).getroot().iter('testcase'):
        pair = (case.get('classname'), case.get('name'))
        if pair in seen: raise ValueError('Duplicate Phase 3 case')
        seen.add(pair)
        if any(case.find(tag) is not None for tag in ('failure','error')):
            raise ValueError('Failed Phase 3 case: '+str(pair))
        if pair in expected:
            if any(case.find(tag) is not None for tag in ('failure', 'error', 'skipped')):
                raise ValueError('Failed/skipped selected Phase 3 case: '+str(pair))
            duration = float(case.get('sim_time_ns', '0'))
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError('Selected Phase 3 case did not simulate')
        elif pair in RTL_ONLY and case.find('skipped') is not None:
            excluded.append(pair)
        else:
            raise ValueError('Unexpected Phase 3 case: '+str(pair))
    if expected-seen: raise ValueError('Missing selected Phase 3 case')
    return dict(group=group, passed=[list(p) for p in sorted(expected)], count=len(expected), failed=0,
                selected_skips=0, excluded_rtl_only=[list(p) for p in excluded], xml_sha256=digest(path))


def bind(candidate, submission, metadata, pdk, output, branch):
    candidate, output = Path(candidate).resolve(), Path(output).resolve()
    run = json.loads(Path(metadata).read_text())
    identity = prepare(candidate, submission, run, pdk, output, branch)
    folders = ['tools','programs','spec','test_internal/chip','test_internal/i2c_peer',
               'test_internal/vendor','test_internal/captures']
    subprocess.run(['git','diff','--exit-code','HEAD','--',*folders],cwd=candidate,check=True)
    if subprocess.check_output(['git','ls-files','--others','--exclude-standard','--',*folders],cwd=candidate,text=True).strip():
        raise ValueError('Untracked replay source could shadow the exact checkout')
    files = subprocess.check_output(['git','ls-files','--',*folders],cwd=candidate,text=True).splitlines()
    software = {name:digest(candidate/name) for name in files}
    source_hashes = {}
    for group, modules in GROUPS.items():
        for module, names in modules.items():
            folder = 'i2c_peer' if group == 'peer' else 'chip'
            path = candidate/'test_internal'/folder/(module+'.py')
            actual = {n.name for n in ast.parse(path.read_text()).body
                      if isinstance(n, ast.AsyncFunctionDef) and any(
                          isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                          and d.func.attr == 'test' for d in n.decorator_list)}
            if actual != set(names)|{n for m,n in RTL_ONLY if m == module}:
                raise ValueError('Changed Phase 3 coverage inventory: '+module)
            source_hashes[str(path.relative_to(candidate))] = digest(path)
    for name in ('test_internal/i2c_peer/tb_i2c_peer.v',
                 'test_internal/vendor/verilog_i2c/i2c_master.v',
                 'test_internal/vendor/verilog_i2c/PROVENANCE.json',
                 'test_internal/chip/chiplib.py', 'test_internal/chip/tb_chip_gl.v'):
        source_hashes[name] = digest(candidate/name)
    identity.update(phase3_sources_sha256=source_hashes,
                    software_inputs_sha256=software,
                    selected_cases=sum(len(cases(g)) for g in GROUPS),
                    rtl_only_exclusions=sorted(RTL_ONLY))
    (output/'identity.json').write_text(json.dumps(identity,indent=2)+'\n')
    return identity


def execute(candidate, submission, output, pdk, group):
    candidate, submission, output = map(lambda p: Path(p).resolve(), (candidate,submission,output))
    if not shutil.which('sigrok-cli') or os.environ.get('TRIPWIRE_SKIP_SIGROK') == '1':
        raise ValueError('Independent decoding is required')
    version = ['iverilog']
    if os.environ.get('IVERILOG_VPI_MODULE_PATH'):
        version += ['-B', os.environ['IVERILOG_VPI_MODULE_PATH']]
    if not subprocess.check_output(version+['-V'],stderr=subprocess.STDOUT,text=True).startswith('Icarus Verilog version 13'):
        raise ValueError('Tiny Tapeout Icarus 13 is required')
    identity = json.loads((output/'identity.json').read_text())
    compile = json.loads((output/'compile.json').read_text())['verilog_sources']
    if digest(submission/'tt_submission/tt_um_tripwire.v') != identity['netlist_sha256']:
        raise ValueError('Official netlist changed')
    for name, expected in identity['software_inputs_sha256'].items():
        if digest(candidate/name) != expected: raise ValueError('Changed Phase 3 source: '+name)
    if group == 'peer':
        compile += [str(candidate/'test_internal/vendor/verilog_i2c/i2c_master.v'),
                    str(candidate/'test_internal/i2c_peer/tb_i2c_peer.v')]
    env = dict(os.environ)
    for name in ('TESTCASE','COCOTB_TESTCASE','COCOTB_RESOLVE_X'):
        env.pop(name,None)
    env['COCOTB_TEST_FILTER'] = shell_filter(group)
    env['PYTHONPATH'] = os.pathsep.join([str(candidate/'test_internal/i2c_peer'),
                                      str(candidate/'test_internal/chip'),env.get('PYTHONPATH','')])
    xml = output/('results_'+group+'.xml')
    subprocess.run(['make','-C',str(candidate/'test_internal/chip'),'SIM=icarus','GATES=yes',
                    'NETLIST='+str(submission/'tt_submission/tt_um_tripwire.v'),'PDK_ROOT='+str(pdk),
                    'VERILOG_SOURCES='+' '.join(compile),
                    'TOPLEVEL='+('tb_i2c_peer' if group == 'peer' else 'tb_chip'),
                    'COCOTB_TEST_MODULES='+','.join(GROUPS[group]),
                    'SIM_BUILD='+str(output/('sim_'+group)),
                    'COCOTB_RESULTS_FILE='+str(xml)],env=env,check=True)
    result = check_xml(xml,group)
    if digest(submission/'tt_submission/tt_um_tripwire.v') != identity['netlist_sha256']:
        raise ValueError('Official netlist changed during replay')
    for name, expected in identity['software_inputs_sha256'].items():
        if digest(candidate/name) != expected: raise ValueError('Source changed during replay: '+name)
    (output/('receipt_'+group+'.json')).write_text(json.dumps(dict(identity=identity,results=result),indent=2)+'\n')


def aggregate(results, output):
    results, output = Path(results), Path(output)
    identities, rows = [], []
    for group in GROUPS:
        xmls=list(results.rglob('results_'+group+'.xml'))
        receipts=list(results.rglob('receipt_'+group+'.json'))
        if len(xmls)!=1 or len(receipts)!=1: raise ValueError('Missing/duplicate Phase 3 group')
        row=check_xml(xmls[0],group); receipt=json.loads(receipts[0].read_text())
        if row!=receipt['results']: raise ValueError('Phase 3 receipt differs from XML')
        identity=receipt['identity']
        if (identity.get('sigrok_required') is not True or
                identity.get('simulator')!='Tiny Tapeout Icarus 13' or
                len(identity.get('model_hashes',{}))!=4 or
                identity.get('selected_cases')!=sum(len(cases(g)) for g in GROUPS) or
                not identity.get('software_inputs_sha256')):
            raise ValueError('Missing Phase 3 environment/source provenance')
        identities.append(identity);rows.append(row)
    if any(i!=identities[0] for i in identities): raise ValueError('Phase 3 input identities differ')
    output.mkdir(parents=True,exist_ok=True)
    row=dict(passed=sum(r['count'] for r in rows),failed=0,selected_skips=0,
             groups=rows,identity=identities[0],functional_gate_level_only=True)
    (output/'summary.json').write_text(json.dumps(row,indent=2)+'\n')
    return row


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['prepare','run','aggregate'])
    p.add_argument('--group',choices=GROUPS)
    p.add_argument('--candidate',default='candidate');p.add_argument('--submission',default='submission')
    p.add_argument('--metadata',default='build/phase3-replay/source-run.json')
    p.add_argument('--pdk-root',default='/home/runner/pdk')
    p.add_argument('--expected-branch',default='tripwire/d195-merged-pad-official')
    p.add_argument('--output',default='build/phase3-replay')
    p.add_argument('--results',default='build/phase3-shards')
    a=p.parse_args()
    if a.stage=='prepare': bind(a.candidate,a.submission,a.metadata,a.pdk_root,a.output,a.expected_branch)
    elif a.stage=='run':
        if not a.group:p.error('--group is required')
        execute(a.candidate,a.submission,a.output,a.pdk_root,a.group)
    else: print(json.dumps(aggregate(a.results,a.output),indent=2))
