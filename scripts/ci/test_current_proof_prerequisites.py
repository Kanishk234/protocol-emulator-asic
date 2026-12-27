"""Isolated staging tests; synthetic fixtures are not real proof receipts."""
import copy
import hashlib
import json
import pytest
from pathlib import Path
import yaml

import current_proof_prerequisites as h


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return h.digest(path)


def rec(base, status, engine, counts=None, mode=None, setting=None):
    mode=mode or ("cover" if "reachable" in base.name or base.name in ("read","write","nack","read_cover_observed") else "bmc" if status=="FAIL" else "prove")
    rc=0 if status=="PASS" else 2
    log=(f"Property proved. successful proof by k-induction. failed assertion\nDONE ({status}, rc={rc})\n").encode()
    log_hash=write(base.with_suffix(".log"),log)
    cfg=write(base/"config.sby",f"[options]\nmode {mode}\n[engines]\n{setting or engine}\n[script]\n".encode())
    stat=write(base/"status",f"{status} {rc} 0".encode())
    snapshot=write(base/"src/fixture.v",b"synthetic rtl")
    trace_count=counts[1] if counts else 1 if status=="FAIL" or mode=="cover" else 0
    traces={}
    for i in range(trace_count):
        name=f"trace{i}.vcd"
        traces[name]=write(base/name,b"$scope module fixture $end\n$var wire 1 ! a $end\n$enddefinitions $end\n")
    return {"status":status,"engine":engine,"log_sha256":log_hash,
            "witnesses_sha256":traces,"cover_steps":list(range(counts[0] if counts else 0)),
            "generated_inputs_sha256":{"fixture.v":snapshot},"task_config_sha256":cfg,"status_sha256":stat}


def cover_aggregate(base):
    subtasks={name:rec(base/name,"PASS","smtbmc z3",(1,1),mode="cover") for name in ("read","write","nack")}
    return {"status":"PASS","engine":"smtbmc z3","log_sha256":write(base.with_suffix(".log"),("Source-bound aggregate of three completed fixed-admissible-address cover tasks; not a solver transcript.\n"+json.dumps(subtasks)).encode()),
            "subtasks":subtasks,"cover_addresses":{"read":161,"write":160,"nack":162},
            "cover_steps":[x for row in subtasks.values() for x in row["cover_steps"]],
            "witnesses_sha256":{name+"/"+p:h for name,row in subtasks.items() for p,h in row["witnesses_sha256"].items()}}

def make(root, name):
    for package in ("tripc","tripsim"):
        write(root/"tools"/package/"fixture.py",b"synthetic package")
    inputs={}
    for src in h.expected_sources(root,name):
        if not (root/src).is_file():
            write(root/src,b"synthetic input")
        inputs[src]=h.digest(root/src)
    out = h.folder(root, name)
    row = {"phase4_gate_complete": False, "source_sha256": inputs,
           "safety_kind": "unbounded k-induction"}
    if name == "protocol_service":
        row["results"] = {}
        for case in ("spi_payload", "i2c_address", "i2c_write"):
            row["results"][case] = {
                "safety": rec(out / (case+"-safety"), "PASS", "abc pdr"),
                "reachable": rec(out / (case+"-reachable"), "PASS", "smtbmc z3",{"spi_payload":(3,2),"i2c_address":(2,2),"i2c_write":(1,1)}[case]),
                "wrong_response": rec(out / (case+"-control"), "FAIL", "smtbmc z3")}
    elif name == "prefix_composition":
        row["results"] = {}
        for case in ("memory", "guard"):
            row["results"][case] = {
                "safety": rec(out / (case+"-safety"), "PASS", "abc pdr", setting=h.GUARD_SETTING if case=="guard" else None),
                "reachable": rec(out / (case+"-reachable"), "PASS", "smtbmc z3",(2,2) if case=="memory" else (3,3))}
        for case in ("no_dequeue", "memory_emits", "missing_guard"):
            row["results"][case] = rec(out / case.replace("_","-"), "FAIL", "smtbmc z3")
    else:
        row["proofs"] = {
            "safety": rec(out / "safety", "PASS", "abc pdr" if name in ("event_projection","first_cached_reply") else "smtbmc z3"),
            "reachable": cover_aggregate(out/"reachable") if name=="first_read_byte" else rec(out / "reachable", "PASS", "smtbmc z3",h.COVER_COUNTS[name])}
        row["mutation_controls"] = {case: rec(out / case, "FAIL", "smtbmc z3") for case in h.CONTROLS[name]}
    if name in h.PARENTS:
        for ancestor in h.PARENTS[name]:
            rel = h.alias(root, ancestor).relative_to(root).as_posix()
            row["source_sha256"][rel] = h.digest(root/rel)
    write(out/"result.json", row)
    write(h.alias(root,name), b"historical receipt")
    return row


IDENTITY={"sha":"a"*40,"run":"123","attempt":"1"}


@pytest.fixture
def roots(tmp_path):
    for name in h.ROOTS:
        make(tmp_path,name)
        h.stage(tmp_path,name)
    h.seal(tmp_path,IDENTITY)
    return tmp_path


def historical(root):
    for name in h.ROOTS:
        write(h.alias(root,name), b"historical receipt")


def test_same_run_restoration_exact_bytes(roots):
    historical(roots)
    h.restore(roots,IDENTITY)
    for name in h.ROOTS:
        assert h.alias(roots,name).read_bytes() == (h.folder(roots,name)/"result.json").read_bytes()


@pytest.mark.parametrize("field,val", [("sha","b"*40),("run","124"),("attempt","2")])
def test_wrong_identity(roots,field,val):
    historical(roots)
    with pytest.raises(ValueError,match="Wrong CI identity"):
        h.restore(roots,{**IDENTITY,field:val})


@pytest.mark.parametrize("fault", ["missing","duplicate","stale","wrong_control","missing_trace","wrong_log","wrong_receipt","traversal","missing_source","missing_non_script","whole_gate_claim"])
def test_invalid_package_rejected(roots,fault):
    historical(roots)
    name="event_projection"
    path=h.folder(roots,name)/"result.json"
    row=h.load(path)
    manifest=h.load(roots/h.MANIFEST)
    if fault=="missing":
        del manifest["receipts"][name]
        write(roots/h.MANIFEST,manifest)
    elif fault=="duplicate":
        raw=(roots/h.MANIFEST).read_text().replace('"event_projection":','"event_projection":"fake","event_projection":')
        write(roots/h.MANIFEST,raw.encode())
    elif fault=="stale":
        write(roots/"src/trw_lane.v",b"changed")
    elif fault=="missing_trace":
        (h.folder(roots,name)/"lose_polarity"/"trace0.vcd").unlink()
    elif fault=="wrong_log":
        write(h.folder(roots,name)/"lose_polarity.log",b"wrong")
    else:
        if fault=="wrong_control":row["mutation_controls"]["lose_polarity"]["status"]="PASS"
        elif fault=="wrong_receipt":row["scope"]="injected content"
        elif fault=="traversal":row["source_sha256"]["../bad"]="a"*64
        elif fault=="missing_source":del row["source_sha256"][h.script(name)]
        elif fault=="missing_non_script":del row["source_sha256"]["src/trw_lane.v"]
        else:row["phase4_gate_complete"]=True
        write(path,row)
        # Negative statuses remain rejected even with new envelope hash.
        if fault!="wrong_receipt":
            manifest["receipts"][name]=h.digest(path)
            write(roots/h.MANIFEST,manifest)
    with pytest.raises((ValueError,FileNotFoundError,KeyError)):
        h.restore(roots,IDENTITY)


@pytest.mark.parametrize("name",h.COLD)
def test_cold_stages_and_faults(tmp_path,name):
    for stage in (*h.ROOTS,*h.COLD):
        if stage == name:
            break
        make(tmp_path,stage)
        h.stage(tmp_path,stage)
    row=make(tmp_path,name)
    h.stage(tmp_path,name)
    assert h.alias(tmp_path,name).read_bytes()==(h.folder(tmp_path,name)/"result.json").read_bytes()
    row["mutation_controls"].pop(next(iter(row["mutation_controls"])))
    write(h.folder(tmp_path,name)/"result.json",row)
    with pytest.raises(ValueError,match="Incomplete proof"):
        h.stage(tmp_path,name)


@pytest.mark.parametrize("case,setting", [("guard", None), ("guard", "abc dc2; pdr"), ("guard", "abc bmc3"),
                                          ("memory", h.GUARD_SETTING)])
def test_only_the_guard_proof_has_its_own_setting(tmp_path, case, setting):
    row = make(tmp_path, "prefix_composition")
    h.validate(tmp_path, "prefix_composition")
    out = h.folder(tmp_path, "prefix_composition")
    row["results"][case]["safety"] = rec(out / (case + "-safety"), "PASS", "abc pdr", setting=setting)
    write(out / "result.json", row)
    with pytest.raises(ValueError, match="Wrong solver engine/mode"):
        h.validate(tmp_path, "prefix_composition")


def test_the_guard_proof_must_be_complete(tmp_path):
    row = make(tmp_path, "prefix_composition")
    out = h.folder(tmp_path, "prefix_composition")
    log = out / "guard-safety.log"
    row["results"]["guard"]["safety"]["log_sha256"] = write(log, log.read_bytes().replace(b"Property proved.", b""))
    write(out / "result.json", row)
    with pytest.raises(ValueError, match="Missing PDR proof completion"):
        h.validate(tmp_path, "prefix_composition")


def test_script_and_checker_agree_on_the_setting():
    assert f"STEADY = 'proof: {h.GUARD_SETTING}\\n'" in (h.ROOT / "scripts/formal_i2c_prefix_composition.py").read_text()


def test_workflow_loads_and_preserves_proofs():
    wf = yaml.safe_load((h.ROOT/".github/workflows/formal.yaml").read_text())
    jobs=wf["jobs"]
    assert set(jobs)=={"channels","phase4","phase4-cold-i2c"}
    cold=jobs["phase4-cold-i2c"]
    assert cold["needs"]=="phase4"
    cmds="\n".join(step.get("run","") for step in cold["steps"])
    for name in ("first_command","first_read_command","first_ack_release","first_read_byte","read_pad_owners","native_read_witness"):
        assert name in cmds
    before="\n".join(step.get("run","") for step in jobs["phase4"]["steps"])
    assert before.index("run prefix_composition")<before.index("run first_address")<before.index(" seal")
    assert cmds.index(" restore")<cmds.index("first_command")<cmds.index("run first_ack_release")<cmds.index("run first_read_byte")<cmds.index("run read_pad_owners")<cmds.index("native_read_witness")
    assert "phase4_uart_acceptance.py" in before and "phase4_compiler_premises.py" in before




def test_cold_ledger_contains_all_six_and_rejects_missing(tmp_path):
    for name in (*h.ROOTS, *h.COLD):
        make(tmp_path,name)
        h.stage(tmp_path,name)
        if name in ("first_read_byte","read_pad_owners"):
            proof=h.load(h.folder(tmp_path,name)/"result.json")
            decoders={f"scripts/ci/phase4_i2c_{suffix}.py":write(tmp_path/f"scripts/ci/phase4_i2c_{suffix}.py",b"synthetic decoder") for suffix in ("owner_witness","read_byte_witness","ack_witness")}
            extras={"decoder_sha256":decoders["scripts/ci/phase4_i2c_read_byte_witness.py"],
                    "native_parser_sha256":decoders["scripts/ci/phase4_i2c_ack_witness.py"]} if name=="first_read_byte" else {"decoder_source_sha256":decoders}
            write(h.folder(tmp_path,name)/"wire_review.json",
                  {"proof_receipt_sha256":h.digest(h.folder(tmp_path,name)/"result.json"),
                   "covers":{n:{"vcd_sha256":v} for n,v in proof["proofs"]["reachable"]["witnesses_sha256"].items()},**extras})
    base=tmp_path/"build/formal_i2c_native_read"
    cover=rec(base/"read_cover_observed","PASS","smtbmc z3",(1,1))
    write(base/"read_cover_observed_diagnostic.json",{"reachable":cover,"accepted":False})
    sources=h.load(h.alias(tmp_path,"read_pad_owners"))["source_sha256"].copy()
    for name in ("docs/reports/phase4_i2c_read_pad_owners.json","scripts/formal_i2c_native_read.py",
        "scripts/ci/phase4_i2c_native_read_witness.py","scripts/ci/phase4_i2c_owner_witness.py",
        "scripts/ci/phase4_i2c_read_byte_witness.py","scripts/ci/phase4_i2c_ack_witness.py"):
        if not (tmp_path/name).is_file():write(tmp_path/name,b"synthetic finite input")
        sources[name]=h.digest(tmp_path/name)
    write(base/"native_wire_review.json",{"source_sha256":sources,
        "phase4_gate_complete":False,"covers":{n:{"vcd_sha256":v} for n,v in cover["witnesses_sha256"].items()},"cover_record":cover,
        "cover_receipt_sha256":h.digest(base/"read_cover_observed_diagnostic.json")})
    h.seal_cold(tmp_path,IDENTITY)
    manifest=h.load(tmp_path/"build/current-cold-results.json")
    assert set(manifest["stages"])==set(h.COLD)|{"native_read_witness"}
    assert manifest["phase4_gate_complete"] is False
    assert manifest["stages"]["native_read_witness"]["scope"]=="finite cover only"
    (h.folder(tmp_path,"first_read_command")/"result.json").unlink()
    with pytest.raises(FileNotFoundError):
        h.seal_cold(tmp_path,IDENTITY)




@pytest.mark.parametrize("fault",["wrong_outer_cover","missing_subtask","wrong_child_mode","wrong_child_status","missing_checkpoint","bad_flattened_witness","stale_log","empty_vcd"])
def test_aggregate_real_schema_negative_controls(tmp_path,fault):
    base=tmp_path/"reachable"
    row=cover_aggregate(base)
    if fault=="wrong_outer_cover":row["cover_steps"].pop()
    elif fault=="missing_subtask":del row["subtasks"]["read"]
    elif fault=="wrong_child_mode":
        row["subtasks"]["read"]["task_config_sha256"]=write(base/"read/config.sby",b"[options]\nmode prove\n[engines]\nsmtbmc z3\n[script]\n")
    elif fault=="wrong_child_status":
        row["subtasks"]["read"]["status_sha256"]=write(base/"read/status",b"FAIL 2 0")
    elif fault=="missing_checkpoint":del row["subtasks"]["read"]["generated_inputs_sha256"]
    elif fault=="bad_flattened_witness":row["witnesses_sha256"]["read/trace0.vcd"]="a"*64
    elif fault=="stale_log":write(base/"read.log",b"wrong")
    else:
        row["subtasks"]["read"]["witnesses_sha256"]["trace0.vcd"]=write(base/"read/trace0.vcd",b"")
        row["witnesses_sha256"]["read/trace0.vcd"]=h.digest(base/"read/trace0.vcd")
    row["log_sha256"]=write(base.with_suffix(".log"),("Source-bound aggregate of three completed fixed-admissible-address cover tasks; not a solver transcript.\n"+json.dumps(row["subtasks"])).encode())
    with pytest.raises((ValueError,KeyError,FileNotFoundError)):
        h.record(base,row,"PASS","smtbmc z3",witness=True,counts=(3,3),checkpoint=True)
