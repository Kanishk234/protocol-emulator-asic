"""Derive four empty Metal4 PDN apertures without changing the SRAM GDS.

The vendor abstract conservatively blocks the gap between VDD! and
VDDARRAY!. Our reviewed full-height same-net stripes cross those gaps.
Newer OpenROAD checks that overlap as a short. Remove only the exact
stripe intersections, after checking 0.21 um clearance against real GDS.
All pins, other obstructions, and the original vendor files stay intact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

import gdstk

ROOT = Path(__file__).resolve().parents[2]
MACRO = 'RM_IHPSG13_1P_512x16_c2_bm_bist'
LEF_SHA = '845c080938b5e9d1200774190430dad67eea7f1e209fb3094488614e70bb1c2c'
GDS_SHA = '478b0e29801c2c3d285c42b668a2e51f3326efc31c67793b77a5ee7c4ea11bf6'
CENTERS = (17.24, 84.68, 152.12, 219.56)
GAP = (39.085, 45.205)
RECT = re.compile(r'^(\s*)RECT ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ;$')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def assert_clear(polygons, holes):
    # Metal4 drawing is IHP GDS layer/datatype 50/0. Include the macro's
    # full hierarchy and a clearance larger than zero-area intersection.
    for x0, y0, x1, y1 in holes:
        clearance = gdstk.rectangle((x0 - .21, y0 - .21), (x1 + .21, y1 + .21))
        if gdstk.boolean(polygons, [clearance], 'and', precision=.001):
            raise ValueError('Real SRAM Metal4 is inside aperture clearance')


def derive(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    folder = root/'macro'/MACRO
    lef, gds = folder/(MACRO+'.lef'), folder/(MACRO+'.gds')
    if sha(lef) != LEF_SHA or sha(gds) != GDS_SHA:
        raise ValueError('Changed vendor SRAM LEF/GDS')
    if output in (lef, gds) or not output.is_relative_to(root):
        raise ValueError('Derived abstract must be a separate project file')
    config = json.loads((root/'src/config.json').read_text())
    instance = config['MACROS'][MACRO]['instances']['u_chip.u_sram.sram']
    if instance != {'location': [12, 40], 'orientation': 'FS'}:
        raise ValueError('Unreviewed SRAM placement/orientation')
    expected = {'FP_PDN_VWIDTH': 2.1, 'FP_PDN_VPITCH': 67.44,
                'FP_PDN_VOFFSET': 26.36, 'FP_PDN_VSPACING': 3.52}
    if any(config.get(k) != v for k, v in expected.items()):
        raise ValueError('Unreviewed PDN stripe geometry')
    # Core xMin 2.88 is fixed by the 8x4 TT DEF. Assert every aperture
    # matches the reviewed stripe location in macro-local coordinates.
    centers = [round(2.88 + expected['FP_PDN_VOFFSET'] + k * expected['FP_PDN_VPITCH'] - 12, 3)
               for k in range(4)]
    if centers != list(CENTERS):
        raise ValueError('PDN aperture alignment mismatch')
    holes = [(round(x-1.05, 3), GAP[0], round(x+1.05, 3), GAP[1]) for x in CENTERS]
    lib = gdstk.read_gds(str(gds))
    tops = lib.top_level()
    if len(tops) != 1 or tops[0].name != MACRO:
        raise ValueError('Unexpected SRAM GDS hierarchy')
    metal = tops[0].get_polygons(layer=50, datatype=0)
    if not metal:
        raise ValueError('Missing real SRAM Metal4 geometry')
    assert_clear(metal, holes)
    text = lef.read_text()
    before, obs = text.split('  OBS\n')
    lines, layer, removed = [], None, []
    for line in obs.splitlines(keepends=True):
        if line.strip().startswith('LAYER '):
            layer = line.split()[1]
        match = RECT.fullmatch(line.rstrip('\n'))
        if match and layer == 'Metal4':
            indent, *coords = match.groups()
            x0, y0, x1, y1 = map(float, coords)
            hits = [h for h in holes if x0 < h[0] < h[2] < x1 and (y0, y1) == GAP]
            if hits:
                if len(hits) != 1:
                    raise ValueError('Ambiguous SRAM obstruction')
                h = hits[0]
                lines.extend(f'{indent}RECT {a:g} {y0:g} {b:g} {y1:g} ;\n'
                             for a, b in ((x0, h[0]), (h[2], x1)))
                removed.append(h)
                continue
        lines.append(line)
    if sorted(removed) != sorted(holes):
        raise ValueError('Expected exactly four reviewed PDN apertures')
    result = before + '  OBS\n' + ''.join(lines)
    # All pin declarations and the rest of the file are copied verbatim.
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result)
    return dict(vendor_lef_sha256=sha(lef), vendor_gds_sha256=sha(gds),
                derived_lef_sha256=sha(output), removed_rectangles_um=holes,
                removed_area_um2=sum((h[2]-h[0])*(h[3]-h[1]) for h in holes),
                metal4_layer=50, metal4_datatype=0, verified_clearance_um=.21,
                gds_changed=False, physical_qualification=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(derive(args.root, args.output), indent=2))
