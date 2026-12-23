"""Fresh same-job native SRAM prerequisite admission. No historical receipt rewrite."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from . import current_proof_prerequisites as stage

PARTITIONS = {
    "formal-i2c-native-cache-address": ("offset", "smtbmc z3", "formal_i2c_native_cache_address.py", "warm_reply"),
    "formal-i2c-native-cache-cycle": ("offset", "smtbmc z3", "formal_i2c_native_cache_cycle.py", "native_cache_address"),
    "formal-i2c-native-pending-store": ("grant", "abc bmc3", "formal_i2c_native_pending_store.py", "warm_reply"),
}
AGGREGATES = {
    "formal-i2c-native-cache-address": "native_cache_address",
    "formal-i2c-native-pending-store": "native_pending_store",
}


def alias(root, name):
    return stage.child(root,"docs/reports/phase4_i2c_" + name + ".json")


def verify_inputs(root, row, required):
    sources = row["source_sha256"]
    if not sources or set(required)!=set(sources) or row["phase4_gate_complete"] is not False:
        raise ValueError("Missing native input identity or overbroad qualification")
    for path, digest in sources.items():
        if stage.digest(stage.child(root, path)) != digest:
            raise ValueError("Stale native dependency: " + path)
    return sources


def prepare(root):
    stage.require_ephemeral(root)
    stage.run_stage(root, "first_cached_reply")
    warm = root / "build/formal-i2c-warm"
    if warm.exists():
        raise ValueError("Prior warm proof exists")
    subprocess.run([sys.executable,"scripts/formal_i2c_warm_reply.py"],cwd=root,check=True)
    row = stage.load(warm/"result.json")
    cached = stage.load(stage.alias(root,"first_cached_reply"))
    verify_inputs(root,row,set(cached["source_sha256"]) | {"scripts/formal_i2c_warm_reply.py"})
    if set(row["proofs"]) != {"safety","reachable"} or set(row["mutation_controls"]) != {"wrong_cache"}:
        raise ValueError("Incomplete warm proof or mutation")
    stage.record(warm/"safety",row["proofs"]["safety"],"PASS","smtbmc z3",checkpoint=True,mode="bmc")
    stage.record(warm/"reachable",row["proofs"]["reachable"],"PASS","smtbmc z3",witness=True,checkpoint=True,counts=(4,4))
    stage.record(warm/"wrong-cache",row["mutation_controls"]["wrong_cache"],"FAIL","smtbmc z3",checkpoint=True)
    target = alias(root,"warm_reply")
    if not target.is_file() or target.is_symlink():
        raise ValueError("Missing historical warm alias")
    target.write_bytes((warm/"result.json").read_bytes())


def current_parent(root, name):
    path=alias(root,name)
    row=stage.load(path)
    if name=="warm_reply":
        fresh=root/"build/formal-i2c-warm/result.json"
        if path.read_bytes()!=fresh.read_bytes():
            raise ValueError("Warm parent was not freshly staged")
    else:
        group=next(key for key,value in AGGREGATES.items() if value==name)
        receipt_map=row["partition_receipt_sha256"]
        if row["identity"]!=stage.identity() or tuple(receipt_map)!=tuple(group+"-"+str(i) for i in range(4)):
            raise ValueError("Wrong staged aggregate identity")
        raw=[root/"build"/(group+"-"+str(i))/"result.json" for i in range(4)]
        if row["partitions"] != [stage.load(p) for p in raw] or list(receipt_map.values()) != [stage.digest(p) for p in raw]:
            raise ValueError("Staged aggregate differs from fresh partitions")
    return row


def partition(root, group, index):
    if group not in PARTITIONS or type(index) is not int or not 0<=index<4:
        raise ValueError("Unknown native partition")
    key,engine,script,parent=PARTITIONS[group]
    out=root/"build"/(group+"-"+str(index))
    row=stage.load(out/"result.json")
    parent_path=alias(root,parent)
    rel=parent_path.relative_to(root).as_posix()
    parent_row=current_parent(root,parent)
    required=set(parent_row["source_sha256"]) | {rel,"scripts/"+script}
    if group=="formal-i2c-native-cache-address":
        required.add("scripts/formal_i2c_l1_idle_retention.py")
    sources=verify_inputs(root,row,required)
    if type(row[key]) is not int or row[key]!=index or set(row["proofs"])!={"safety","reachable"}:
        raise ValueError("Wrong native partition identity or task roster")
    if sources[rel]!=stage.digest(parent_path):
        raise ValueError("Wrong native parent receipt identity")
    stage.record(out/"safety",row["proofs"]["safety"],"PASS",engine,checkpoint=True,mode="bmc")
    stage.record(out/"reachable",row["proofs"]["reachable"],"PASS","smtbmc z3",witness=True,checkpoint=True,counts=(2,2) if key=="grant" else (3,2))
    count=len(row["proofs"]["reachable"]["cover_steps"])
    if count != (2 if key=="grant" else 3):
        raise ValueError("Missing native partition covers")
    return row


def aggregate(root, group, run_identity):
    """Produce exact new 4-partition composition; no copying retired parent fields."""
    if group not in AGGREGATES or run_identity!=stage.identity():
        raise ValueError("Unknown native aggregation or wrong run identity")
    base=root/"build"
    candidates=sorted(p.name for p in base.glob(group+"-*") if p.is_dir())
    if candidates != [group+"-"+str(x) for x in range(4)]:
        raise ValueError("Missing or duplicate native partition")
    rows=[partition(root,group,index) for index in range(4)]
    sources=rows[0]["source_sha256"]
    if any(row["source_sha256"]!=sources for row in rows):
        raise ValueError("Native partition source inventory differs")
    receipts={group+"-"+str(index):stage.digest(base/(group+"-"+str(index))/"result.json")
              for index in range(4)}
    package={"identity":run_identity, "source_sha256":sources, "partitions":rows,
             "partition_receipt_sha256":receipts,"phase4_gate_complete":False,
             "scope":"Four exact current native grant phases only; no wire or whole-gate qualification."}
    target=alias(root,AGGREGATES[group])
    if not target.is_file() or target.is_symlink():
        raise ValueError("Missing historical native alias")
    target.write_text(json.dumps(package,indent=2)+"\n")
    saved=root/"build/formal-i2c-native-sram/current-prerequisites"/target.name
    saved.parent.mkdir(parents=True,exist_ok=True)
    saved.write_bytes(target.read_bytes())
    return package


def bridge(root,name):
    if name not in ("settle","retention"):
        raise ValueError("Unknown native bridge")
    path=alias(root,"native_pending_store")
    parent=current_parent(root,"native_pending_store")
    out=root/"build"/("formal-i2c-native-store-"+name)
    row=stage.load(out/"result.json")
    required=set(parent["source_sha256"])|{path.relative_to(root).as_posix(),"scripts/formal_i2c_native_store_"+name+".py"}
    if name=="settle":required.add("scripts/formal_i2c_native_store_retention.py")
    verify_inputs(root,row,required)
    if row["status"]!="PASS":
        raise ValueError("Native bridge failure")
    if name=="settle":
        if set(row["proofs"])!={"safety","reachable"}:
            raise ValueError("Incomplete store settle")
        stage.record(out/"safety",row["proofs"]["safety"],"PASS","abc bmc3",checkpoint=True,mode="bmc")
        stage.record(out/"reachable",row["proofs"]["reachable"],"PASS","smtbmc z3",witness=True,checkpoint=True,counts=(3,3))
        if len(row["proofs"]["reachable"]["cover_steps"])!=3:
            raise ValueError("Missing store settle covers")
    else:
        stage.record(out/"safety",row["proof"],"PASS","smtbmc z3",checkpoint=True)
        if "successful proof by k-induction." not in (out/"safety.log").read_text():
            raise ValueError("Store retention must prove induction")
    return stage.digest(out/"result.json")
