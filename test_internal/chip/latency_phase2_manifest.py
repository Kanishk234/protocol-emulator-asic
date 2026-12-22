"""Reconcile Phase 2 receipts; no simulator execution or test-policy changes."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree
from latency_phase2_score import measure, check_control

ROOT = Path("runs/phase2")
VGROUPS = ("Vmain", "Vextra", "Vsweep", "JARVIS-aligned-v1", "JARVIS-final-v1")
IGROUPS = ("Icheck", "JARVIS-Ialigned-v1", "JARVIS-final-i1")

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def all_rows(groups):
    selected = {}
    for group in groups:
        for p in sorted((ROOT/group).rglob("ledger.json")):
            r = json.loads(p.read_text())
            selected[r["name"]] = p
    return selected

def xml_status(p):
    xml = ElementTree.parse(p)
    assert xml.find(".//property[@name='random_seed']").get("value") == "4194304"
    assert len(xml.findall(".//testcase")) == 1
    assert not xml.findall(".//skipped") and not xml.findall(".//error")
    return "FAIL" if xml.findall(".//failure") else "PASS"

def receipt(path):
    xml = path.with_name("results.xml")
    meta = next(p/"meta.json" for p in (path.parent,path.parent.parent)
                if (p/"meta.json").exists())
    row = json.loads(path.read_text())
    result = measure(row, enforce_controls=False)
    actual = xml_status(xml)
    try:
        check_control(row["name"], [result["first_reject"]] if result["rejects"] else [])
        if row["name"].startswith("stress23-"):
            assert result["rejects"] == 31 and result["returned"] == 48
        expected_status = "PASS"
    except AssertionError:
        expected_status = "FAIL"
    assert actual == expected_status, (row["name"], actual, expected_status)
    if row["options"]["compound"]:
        assert row.get("startup_alignment")==273 and row.get("open_ticks")==785, path
    elif "startup_alignment" in row:
        assert row["startup_alignment"]==0 and row["open_ticks"]==1058, path
    m = json.loads(meta.read_text())
    assert m["run"] == row["name"] and m["seed"] == 4194304
    if "source_sha256_after" in m:
        assert m["source_unchanged_during_run"]
        assert m["source_sha256"] == m["source_sha256_after"]
    drift = [f for f,h in m["source_sha256"].items() if sha(Path(f)) != h]
    return dict(result, ledger=path.as_posix(), ledger_sha256=sha(path),
                xml_sha256=sha(xml), xml_status=actual, meta=meta.as_posix(),
                meta_sha256=sha(meta), source_drift=drift,
                startup_alignment=row.get("startup_alignment"),
                open_ticks=row.get("open_ticks"))

def norm(row):
    return {k:v for k,v in row.items() if k not in ("open_ticks","startup_alignment")}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",default="docs/reports",type=Path)
    args=ap.parse_args()
    vp, ip=all_rows(VGROUPS), all_rows(IGROUPS)
    expected={f"{w}-{a}{b}{c}" for w in ("p1","sparse","short","trickle")
              for a in (0,1) for b in (0,1) for c in (0,1)}
    expected|={f"{w}-{mode}" for w in ("long","early","late",*(f"{k}{i}" for k in ("active","passive","uart") for i in range(4))) for mode in ("000","111")}
    expected|={f"{w}-f{n}" for w in ("p1","sparse","short","trickle") for n in (120,480,960)}
    expected|={f"stress{n}-{mode}" for n in (22,23,25,35,70) for mode in ("000","010","111")}
    expected|={"p1-stock","passive0-lost111"}
    assert vp.keys()==expected,(expected-vp.keys(),vp.keys()-expected)
    rows=[]; pairs=[]
    for name,p in sorted(vp.items()):
        v=json.loads(p.read_text()); m=receipt(p); rows.append(m)
        ctrl=vp.get(name.split("-")[0]+"-000")
        if ctrl:
            c=json.loads(ctrl.read_text())
            for k in ("epoch","starts","service","windows","pads","spi"):
                assert v[k]==c[k],(name,k)
            if not name.startswith("stress"):
                assert v["events"]==c["events"],name
        if name in ip:
            q=ip[name]; i=json.loads(q.read_text()); ir=receipt(q)
            assert norm(i)==norm(v),(name,"simulator difference")
            pairs.append(dict(name=name,exact_bytes=q.read_bytes()==p.read_bytes(),
                              normalized_exact=True,icarus=ir,verilator=p.as_posix()))
    paths=sorted(Path("src").glob("*.v"))+sorted(Path("src").glob("*.vh"))
    paths+=sorted(Path("tools/host").glob("*.py"))
    paths+=sorted(Path("macro/RM_IHPSG13_1P_512x16_c2_bm_bist").glob("*.v"))
    paths += [Path(x) for x in ("spec/tripwire.yaml","tools/tripwire_spec.py",
        "programs/uart_rolling_capture.trw","test_internal/chip/Makefile",
        "test_internal/chip/tb_chip.v","test_internal/chip/chiplib.py",
        "test_internal/chip/test_uart_ring_service.py","test_internal/chip/latency_active.py",
        "test_internal/chip/test_latency_phase2.py","test_internal/chip/latency_phase2_score.py",
        "test_internal/chip/windows/native.py","test_internal/chip/phase2_batch.py",
        "test_internal/chip/test_phase2_actual_overflow.py","test_internal/chip/latency_phase2_manifest.py")]
    extras={}
    for rel, count in (("compat-icarus/sim_chip/results.xml",12),
                       ("compat-verilator/results.xml",12),
                       ("JARVIS-final-overflow-icarus/sim_chip/results.xml",1),
                       ("JARVIS-final-overflow-verilator/results.xml",1),
                       ("JARVIS-final-host.xml",183)):
        p=ROOT/rel
        xml=ElementTree.parse(p)
        assert len(xml.findall(".//testcase"))==count
        assert not any(xml.findall(".//"+t) for t in ("failure","error","skipped"))
        extras[p.as_posix()]={"pass":count,"sha256":sha(p)}
    proof_root=ROOT/"b-verification/formal-final"
    proof=json.loads((proof_root/"summary.json").read_text())
    assert all(sha(Path(f))==h for f,h in proof["inputs"].items())
    assert all(sha(proof_root/(r["name"]+".log"))==r["sha256"] for r in proof["runs"])
    extras[(proof_root/"summary.json").as_posix()]={"sha256":sha(proof_root/"summary.json"),"scope":proof["scope"]}
    unchanged=[]
    for name,group in (("short-111","Vmain"),("sparse-111","JARVIS-aligned-v1")):
        old=ROOT/group/name/"ledger.json"
        assert old.read_bytes()==vp[name].read_bytes(),name
        unchanged.append({"name":name,"earlier":old.as_posix(),"sha256":sha(old),"final":vp[name].as_posix()})
    manifest=dict(published_base="2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b",
                  local_reference="c5926b241a12a2b9f9166fe78be4027dec169d9f",
                  preregistered_plan="f4a57024507871125d1ab83a5ae60f23cb058032",
                  clock_hz=50000000,seed=4194304,
                  current_inputs={p.as_posix():sha(p) for p in paths},
                  rows=rows,cross_simulator=pairs,verification_receipts=extras,
                  proof=proof,final_replay_unchanged=unchanged,
                  lower_priority_factorial_cells_not_run=90,
                  qualification="Experimental only: production gate and decoder/source-binding/physical gaps remain.")
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"LATENCY_PHASE2_EVIDENCE.json").write_bytes((json.dumps(manifest,indent=2)+"\n").encode())
    fields=["run","xml_status","offered","accepted","committed","returned","released","rejects",
            "p50","p95","p99","worst","bps","peak","free","transactions","metadata_tx",
            "metadata_clocks","payload_clocks","empty_polls","productive_polls","idle_clocks",
            "observation_gap_max","first_observation_max","recovery","drain","fault","ledger","startup_alignment"]
    with (args.out/"LATENCY_PHASE2_MEASUREMENTS.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore",lineterminator="\n")
        w.writeheader();w.writerows(rows)
    print("selected",len(rows),"passed",sum(r["xml_status"]=="PASS" for r in rows),
          "veto",sum(r["xml_status"]=="FAIL" for r in rows),
          "simulator pairs",len(pairs),"exact bytes",sum(r["exact_bytes"] for r in pairs))

if __name__=="__main__":
    main()
