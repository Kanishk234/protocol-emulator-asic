from pathlib import Path
import shutil

import gdstk
import pytest

from sram_pdn_abstract import MACRO, ROOT, assert_clear, derive


def package(tmp_path):
    for name in ('src/config.json', f'macro/{MACRO}/{MACRO}.lef', f'macro/{MACRO}/{MACRO}.gds'):
        target = tmp_path/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/name, target)
    return tmp_path


def test_apertures_are_empty_and_vendor_geometry_is_preserved(tmp_path):
    root = package(tmp_path)
    vendor = root/f'macro/{MACRO}/{MACRO}.lef'
    before = vendor.read_bytes()
    out = root/'src/sram_pdn.lef'
    result = derive(root, out)
    assert result['removed_area_um2'] == pytest.approx(51.408)
    assert len(result['removed_rectangles_um']) == 4
    assert not result['physical_qualification'] and not result['gds_changed']
    assert vendor.read_bytes() == before
    assert out.read_text().split('  OBS\n')[0] == before.decode().split('  OBS\n')[0]
    # Only four rectangles become two; all other lines remain identical.
    old, new = before.decode().splitlines(), out.read_text().splitlines()
    assert len(new) == len(old) + 4
    assert sum(line not in new for line in old) == 4
    assert sum(line not in old for line in new) == 8


def test_real_metal_in_clearance_is_rejected():
    with pytest.raises(ValueError, match='Real SRAM Metal4'):
        assert_clear([gdstk.rectangle((1.9, 1.9), (2.2, 2.2))], [(0, 0, 2, 2)])


def test_changed_vendor_abstract_is_rejected(tmp_path):
    root = package(tmp_path)
    path = root/f'macro/{MACRO}/{MACRO}.lef'
    path.write_bytes(path.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='Changed vendor'):
        derive(root, root/'src/sram_pdn.lef')


def test_vendor_file_cannot_be_overwritten(tmp_path):
    root = package(tmp_path)
    with pytest.raises(ValueError, match='separate project'):
        derive(root, root/f'macro/{MACRO}/{MACRO}.lef')
