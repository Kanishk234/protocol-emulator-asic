import hashlib
import pytest
from phase4_gate_inputs import validate


def fixture(tmp_path):
    root=tmp_path/'repo';root.mkdir()
    (root/'src').mkdir();(root/'src/core.v').write_text('qualified hardware')
    netlist=root/'net.v';netlist.write_text('qualified netlist')
    pdk=tmp_path/'pdk';cells=pdk/'ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog'
    cells.mkdir(parents=True)
    macro=root/'macro/RM_IHPSG13_1P_512x16_c2_bm_bist';macro.mkdir(parents=True)
    files=[cells/'sg13cmos5l_stdcell.v',cells/'sg13cmos5l_udp.v',
        macro/'RM_IHPSG13_1P_core_behavioral_bm_bist.v',macro/'RM_IHPSG13_1P_512x16_c2_bm_bist.v']
    for p in files:p.write_text('qualified model '+p.name)
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    q=dict(official_run=10,jobs={k:'success' for k in ['gds','precheck','gl_test','viewer']},
        artifact_hashes={'final/nl/tt_um_tripwire.nl.v':digest(netlist)},
        physical_inputs={'src/core.v':digest(root/'src/core.v')})
    models=dict(netlist_sha256=digest(netlist),model_hashes={p.name:digest(p) for p in files})
    return root,netlist,pdk,q,models


def test_exact_models_accept(tmp_path):
    assert validate(*fixture(tmp_path))['gate_inputs_match']


def test_old_cell_model_rejected_before_simulation(tmp_path):
    args=fixture(tmp_path)
    p=args[2]/'ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog/sg13cmos5l_stdcell.v'
    p.write_text('old cache')
    with pytest.raises(ValueError,match='cell/macro model differs'):validate(*args)


def test_netlist_mismatch_rejected(tmp_path):
    args=fixture(tmp_path);args[1].write_text('different candidate')
    with pytest.raises(ValueError,match='Netlist differs'):validate(*args)


def test_physical_change_rejected(tmp_path):
    args=fixture(tmp_path);(args[0]/'src/core.v').write_text('changed hardware')
    with pytest.raises(ValueError,match='physical input differs'):validate(*args)


def test_incomplete_official_run_rejected(tmp_path):
    args=fixture(tmp_path);args[3]['jobs']['precheck']='failure'
    with pytest.raises(ValueError,match='qualification is incomplete'):validate(*args)
