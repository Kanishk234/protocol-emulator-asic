"""Test orchestration admission on synthetic rows, not ASIC proof semantics."""
import json
import sys
import pathlib
import pytest
import yaml

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from ci import current_native_sram as n
from test_current_proof_prerequisites import write, rec, make, IDENTITY
h=n.stage


@pytest.fixture
def native(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_SHA", IDENTITY["sha"])
    monkeypatch.setenv("GITHUB_RUN_ID", IDENTITY["run"])
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", IDENTITY["attempt"])
    stamp={"scripts/formal_i2c_warm_reply.py":write(tmp_path/"scripts/formal_i2c_warm_reply.py", b"synthetic child"),
           "src/fixture.v":write(tmp_path/"src/fixture.v", b"synthetic rtl")}
    warm={"source_sha256":stamp,"phase4_gate_complete":False}
    write(n.alias(tmp_path,"warm_reply"),warm)
    write(tmp_path/"build/formal-i2c-warm/result.json",warm)
    for group in n.AGGREGATES:
        write(n.alias(tmp_path,n.AGGREGATES[group]),b"historical parent")
        for index in range(4):
            key,engine,script,parent=n.PARTITIONS[group]
            path=n.alias(tmp_path,parent)
            rel=path.relative_to(tmp_path).as_posix()
            src={**stamp,"scripts/"+script:write(tmp_path/"scripts"/script,b"synthetic script"),rel:h.digest(path)}
            if group=="formal-i2c-native-cache-address":
                src["scripts/formal_i2c_l1_idle_retention.py"]=write(tmp_path/"scripts/formal_i2c_l1_idle_retention.py",b"synthetic idle")
            out=tmp_path/"build"/(group+"-"+str(index))
            cover=rec(out/"reachable","PASS","smtbmc z3",(2,2) if key=="grant" else (3,2))
            cover["cover_steps"]=[1,2] if key=="grant" else [1,2,3]
            write(out/"result.json",{"source_sha256":src,key:index,"phase4_gate_complete":False,
                                      "proofs":{"safety":rec(out/"safety","PASS",engine,mode="bmc"),"reachable":cover}})
    return tmp_path


@pytest.mark.parametrize("group",list(n.AGGREGATES))
def test_four_partitions_exact_receipts(native,group):
    package=n.aggregate(native,group,IDENTITY)
    assert len(package["partitions"])==4
    assert len(package["partition_receipt_sha256"])==4
    assert package["phase4_gate_complete"] is False
    assert package==n.current_parent(native,n.AGGREGATES[group])
    assert (native/"build/formal-i2c-native-sram/current-prerequisites"/n.alias(native,n.AGGREGATES[group]).name).read_bytes()==n.alias(native,n.AGGREGATES[group]).read_bytes()


@pytest.mark.parametrize("fault", ["missing","duplicate","stale","wrong_offset","wrong_status","missing_cover","missing_witness","inconsistent_sources","wrong_identity","wrong_warm_parent"])
def test_aggregate_refuses_partial_or_stale(native,fault):
    group="formal-i2c-native-cache-address"
    out=native/"build"/(group+"-0")
    path=out/"result.json"
    row=h.load(path)
    if fault=="missing":path.unlink()
    elif fault=="duplicate":(native/"build"/(group+"-extra")).mkdir()
    elif fault=="stale":write(native/"src/fixture.v",b"changed")
    elif fault=="wrong_identity":pass
    elif fault=="wrong_warm_parent":write(n.alias(native,"warm_reply"),{"source_sha256":{}})
    else:
        if fault=="wrong_offset":row["offset"]=1
        elif fault=="wrong_status":row["proofs"]["safety"]["status"]="FAIL"
        elif fault=="missing_cover":row["proofs"]["reachable"]["cover_steps"]=[1]
        elif fault=="missing_witness":row["proofs"]["reachable"]["witnesses_sha256"]={}
        else:row["source_sha256"]["src/new.v"]=write(native/"src/new.v",b"extra")
        write(path,row)
    ident={**IDENTITY,"sha":"b"*40} if fault=="wrong_identity" else IDENTITY
    with pytest.raises((ValueError,FileNotFoundError,KeyError)):
        n.aggregate(native,group,ident)


def test_aggregate_parent_receipt_tampering(native):
    group="formal-i2c-native-cache-address"
    n.aggregate(native,group,IDENTITY)
    dest=n.alias(native,n.AGGREGATES[group])
    row=h.load(dest); row["partitions"][0]["offset"]=3;write(dest,row)
    with pytest.raises(ValueError,match="differs"):
        n.current_parent(native,n.AGGREGATES[group])


def test_native_aggregate_scope_and_audit_workflow():
    p=h.ROOT/".github/workflows"
    l5b=yaml.safe_load((p/"formal_l5b_entry.yaml").read_text())["jobs"]["standalone"]
    assert len(l5b["strategy"]["matrix"]["include"])==5
    assert "formal_i2c_native_sram.py" in [r["script"] for r in l5b["strategy"]["matrix"]["include"]]
    steps="\n".join(s.get("run","") for s in l5b["steps"])
    assert " --current-source" in steps
    audit=yaml.safe_load((p/"repo-audit.yaml").read_text())["jobs"]["audit"]
    steps="\n".join(s.get("run","") for s in audit["steps"])
    assert steps.index("repo_audit.py")<steps.index("run event_projection")<steps.index("pytest -q scripts/ci")
    for name in ("event_projection","first_cached_reply","prefix_composition","lean_disabled_state"):
        assert "run "+name in steps
    assert any(s.get("with",{}).get("ref")=="fc1e7a15bc669505062754cd57a57c519b94d02e" for s in audit["steps"])
