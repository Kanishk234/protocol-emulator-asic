"""Stage only fresh, source-bound formal prerequisite receipts in an ephemeral CI checkout.

Historical committed receipts are never changed in Git. Workflows must use a clean
checkout and never publish overlays. All downstream checks consume identical bytes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
ROOTS = ("protocol_service", "event_projection", "first_cached_reply", "prefix_composition", "first_address")
COLD = ("first_command", "first_read_command", "first_ack_release", "first_read_byte", "read_pad_owners")
NAMES = ROOTS + COLD + ("lean_disabled_state",)
PARENTS = {
    "first_address": ("event_projection", "prefix_composition"),
    "first_command": ("event_projection", "first_cached_reply", "first_address"),
    "first_read_command": ("event_projection", "first_cached_reply", "first_address"),
    "first_ack_release": ("event_projection", "first_cached_reply", "first_address"),
    "first_read_byte": ("event_projection", "first_cached_reply", "first_ack_release"),
    "read_pad_owners": ("first_read_byte",),
}
CONTROLS = {
    "event_projection": {"lose_polarity", "erase_data"},
    "first_cached_reply": {"wrong_reply"},
    "first_address": {"missing_guard", "corrupt_rx", "no_dequeue"},
    "first_command": {"blocked_tx", "wrong_command", "missing_release"},
    "first_read_command": {"blocked_reply", "wrong_forward", "missing_read_release"},
    "lean_disabled_state": {"bad_reset", "enable_carrier", "enable_pulse"},
    "first_ack_release": {"suppress_ack", "publish_own_ack", "wrong_forward"},
    "first_read_byte": {"wrong_last_bit", "publish_own_read", "short_read"},
    "read_pad_owners": {"stolen_owner"},
}
MANIFEST = "build/current-proof-prerequisites.json"
# Exact static stage inventories copied from and checked against the maintained
# script input constructions; dynamic compiler/simulator package files come from
# the current checkout, including newly added .py files.
STATIC_INPUTS = {'event_projection': ['formal/props/i2c_event_projection.sv',
                      'programs/i2c_target_eeprom_guard.trw',
                      'scripts/formal_channels.py',
                      'scripts/formal_i2c_event_projection.py',
                      'scripts/formal_i2c_prefix_composition.py',
                      'spec/tripwire.yaml',
                      'src/trw_alu.v',
                      'src/trw_assert.vh',
                      'src/trw_defs.vh',
                      'src/trw_lane.v',
                      'tools/tripwire_spec.py'],
 'first_ack_release': ['docs/reports/phase4_i2c_event_projection.json',
                       'docs/reports/phase4_i2c_first_address.json',
                       'docs/reports/phase4_i2c_first_cached_reply.json',
                       'docs/reports/phase4_i2c_prefix_composition.json',
                       'formal/props/i2c_first_address.sv',
                       'programs/i2c_target_eeprom_guard.trw',
                       'scripts/formal_channels.py',
                       'scripts/formal_i2c_ack_hold.py',
                       'scripts/formal_i2c_ack_rx.py',
                       'scripts/formal_i2c_delimiter_service.py',
                       'scripts/formal_i2c_first_ack.py',
                       'scripts/formal_i2c_first_ack_composed.py',
                       'scripts/formal_i2c_first_ack_release.py',
                       'scripts/formal_i2c_first_address.py',
                       'scripts/formal_i2c_first_cached_reply.py',
                       'scripts/formal_i2c_first_read_command.py',
                       'scripts/formal_i2c_prefix_composition.py',
                       'scripts/formal_i2c_wire_rx.py',
                       'scripts/formal_task_runtime.py',
                       'spec/tripwire.yaml',
                       'src/trw_alu.v',
                       'src/trw_assert.vh',
                       'src/trw_chan_port.v',
                       'src/trw_chan_prod.v',
                       'src/trw_chip.v',
                       'src/trw_defs.vh',
                       'src/trw_fabric.v',
                       'src/trw_lane.v',
                       'src/trw_pin_bs.v',
                       'src/trw_pin_io.v',
                       'src/trw_pin_rx.v',
                       'src/trw_pin_tx.v',
                       'src/trw_pin_unit.v',
                       'src/trw_sync.v',
                       'tools/tripwire_spec.py'],
 'first_address': ['docs/reports/phase4_i2c_event_projection.json',
                   'docs/reports/phase4_i2c_prefix_composition.json',
                   'formal/props/i2c_first_address.sv',
                   'programs/i2c_target_eeprom_guard.trw',
                   'scripts/formal_channels.py',
                   'scripts/formal_i2c_ack_hold.py',
                   'scripts/formal_i2c_ack_rx.py',
                   'scripts/formal_i2c_delimiter_service.py',
                   'scripts/formal_i2c_first_address.py',
                   'scripts/formal_i2c_prefix_composition.py',
                   'scripts/formal_i2c_wire_rx.py',
                   'spec/tripwire.yaml',
                   'src/trw_alu.v',
                   'src/trw_assert.vh',
                   'src/trw_chan_port.v',
                   'src/trw_chan_prod.v',
                   'src/trw_chip.v',
                   'src/trw_defs.vh',
                   'src/trw_fabric.v',
                   'src/trw_lane.v',
                   'src/trw_pin_bs.v',
                   'src/trw_pin_io.v',
                   'src/trw_pin_rx.v',
                   'src/trw_pin_tx.v',
                   'src/trw_pin_unit.v',
                   'src/trw_sync.v',
                   'tools/tripwire_spec.py'],
 'first_cached_reply': ['formal/props/i2c_first_address.sv',
                        'programs/i2c_target_eeprom_guard.trw',
                        'scripts/formal_channels.py',
                        'scripts/formal_i2c_first_ack.py',
                        'scripts/formal_i2c_first_address.py',
                        'scripts/formal_i2c_first_cached_reply.py',
                        'scripts/formal_i2c_prefix_composition.py',
                        'spec/tripwire.yaml',
                        'src/trw_alu.v',
                        'src/trw_assert.vh',
                        'src/trw_defs.vh',
                        'src/trw_lane.v',
                        'tools/tripwire_spec.py'],
 'first_command': ['docs/reports/phase4_i2c_event_projection.json',
                   'docs/reports/phase4_i2c_first_address.json',
                   'docs/reports/phase4_i2c_first_cached_reply.json',
                   'docs/reports/phase4_i2c_prefix_composition.json',
                   'formal/props/i2c_first_address.sv',
                   'programs/i2c_target_eeprom_guard.trw',
                   'scripts/formal_channels.py',
                   'scripts/formal_i2c_ack_hold.py',
                   'scripts/formal_i2c_ack_rx.py',
                   'scripts/formal_i2c_delimiter_service.py',
                   'scripts/formal_i2c_first_ack.py',
                   'scripts/formal_i2c_first_ack_composed.py',
                   'scripts/formal_i2c_first_address.py',
                   'scripts/formal_i2c_first_cached_reply.py',
                   'scripts/formal_i2c_first_command.py',
                   'scripts/formal_i2c_prefix_composition.py',
                   'scripts/formal_i2c_wire_rx.py',
                   'scripts/formal_task_runtime.py',
                   'spec/tripwire.yaml',
                   'src/trw_alu.v',
                   'src/trw_assert.vh',
                   'src/trw_chan_port.v',
                   'src/trw_chan_prod.v',
                   'src/trw_chip.v',
                   'src/trw_defs.vh',
                   'src/trw_fabric.v',
                   'src/trw_lane.v',
                   'src/trw_pin_bs.v',
                   'src/trw_pin_io.v',
                   'src/trw_pin_rx.v',
                   'src/trw_pin_tx.v',
                   'src/trw_pin_unit.v',
                   'src/trw_sync.v',
                   'tools/tripwire_spec.py'],
 'first_read_byte': ['docs/reports/phase4_i2c_event_projection.json',
                     'docs/reports/phase4_i2c_first_ack_release.json',
                     'docs/reports/phase4_i2c_first_address.json',
                     'docs/reports/phase4_i2c_first_cached_reply.json',
                     'docs/reports/phase4_i2c_prefix_composition.json',
                     'formal/props/i2c_first_address.sv',
                     'programs/i2c_target_eeprom_guard.trw',
                     'scripts/formal_channels.py',
                     'scripts/formal_i2c_ack_hold.py',
                     'scripts/formal_i2c_ack_rx.py',
                     'scripts/formal_i2c_delimiter_service.py',
                     'scripts/formal_i2c_first_ack.py',
                     'scripts/formal_i2c_first_ack_composed.py',
                     'scripts/formal_i2c_first_ack_release.py',
                     'scripts/formal_i2c_first_address.py',
                     'scripts/formal_i2c_first_cached_reply.py',
                     'scripts/formal_i2c_first_read_byte.py',
                     'scripts/formal_i2c_first_read_command.py',
                     'scripts/formal_i2c_prefix_composition.py',
                     'scripts/formal_i2c_wire_rx.py',
                     'scripts/formal_task_checkpoint.py',
                     'scripts/formal_task_runtime.py',
                     'spec/tripwire.yaml',
                     'src/trw_alu.v',
                     'src/trw_assert.vh',
                     'src/trw_chan_port.v',
                     'src/trw_chan_prod.v',
                     'src/trw_chip.v',
                     'src/trw_defs.vh',
                     'src/trw_fabric.v',
                     'src/trw_lane.v',
                     'src/trw_pin_bs.v',
                     'src/trw_pin_io.v',
                     'src/trw_pin_rx.v',
                     'src/trw_pin_tx.v',
                     'src/trw_pin_unit.v',
                     'src/trw_sync.v',
                     'tools/tripwire_spec.py'],
 'first_read_command': ['docs/reports/phase4_i2c_event_projection.json',
                        'docs/reports/phase4_i2c_first_address.json',
                        'docs/reports/phase4_i2c_first_cached_reply.json',
                        'docs/reports/phase4_i2c_prefix_composition.json',
                        'formal/props/i2c_first_address.sv',
                        'programs/i2c_target_eeprom_guard.trw',
                        'scripts/formal_channels.py',
                        'scripts/formal_i2c_ack_hold.py',
                        'scripts/formal_i2c_ack_rx.py',
                        'scripts/formal_i2c_delimiter_service.py',
                        'scripts/formal_i2c_first_ack.py',
                        'scripts/formal_i2c_first_ack_composed.py',
                        'scripts/formal_i2c_first_address.py',
                        'scripts/formal_i2c_first_cached_reply.py',
                        'scripts/formal_i2c_first_read_command.py',
                        'scripts/formal_i2c_prefix_composition.py',
                        'scripts/formal_i2c_wire_rx.py',
                        'scripts/formal_task_runtime.py',
                        'spec/tripwire.yaml',
                        'src/trw_alu.v',
                        'src/trw_assert.vh',
                        'src/trw_chan_port.v',
                        'src/trw_chan_prod.v',
                        'src/trw_chip.v',
                        'src/trw_defs.vh',
                        'src/trw_fabric.v',
                        'src/trw_lane.v',
                        'src/trw_pin_bs.v',
                        'src/trw_pin_io.v',
                        'src/trw_pin_rx.v',
                        'src/trw_pin_tx.v',
                        'src/trw_pin_unit.v',
                        'src/trw_sync.v',
                        'tools/tripwire_spec.py'],
 'lean_disabled_state': ['scripts/formal_channels.py',
                         'scripts/formal_i2c_prefix_composition.py',
                         'scripts/formal_lean_disabled_state.py',
                         'src/trw_defs.vh',
                         'src/trw_pin_tx.v'],
 'prefix_composition': ['programs/i2c_target_eeprom_guard.trw',
                        'scripts/formal_channels.py',
                        'scripts/formal_i2c_ack_hold.py',
                        'scripts/formal_i2c_delimiter_service.py',
                        'scripts/formal_i2c_guard_service.py',
                        'scripts/formal_i2c_prefix_composition.py',
                        'scripts/formal_task_runtime.py',
                        'spec/tripwire.yaml',
                        'src/trw_alu.v',
                        'src/trw_assert.vh',
                        'src/trw_chan_port.v',
                        'src/trw_chan_prod.v',
                        'src/trw_defs.vh',
                        'src/trw_fabric.v',
                        'src/trw_lane.v',
                        'src/trw_pin_tx.v',
                        'tools/tripwire_spec.py'],
 'protocol_service': ['programs/i2c_target_eeprom_guard.trw',
                      'programs/spi_target.trw',
                      'scripts/formal_channels.py',
                      'scripts/formal_protocol_service.py',
                      'spec/tripwire.yaml',
                      'src/trw_alu.v',
                      'src/trw_assert.vh',
                      'src/trw_chan_port.v',
                      'src/trw_chan_prod.v',
                      'src/trw_defs.vh',
                      'src/trw_lane.v',
                      'tools/tripwire_spec.py'],
 'read_pad_owners': ['docs/reports/phase4_i2c_event_projection.json',
                     'docs/reports/phase4_i2c_first_ack_release.json',
                     'docs/reports/phase4_i2c_first_address.json',
                     'docs/reports/phase4_i2c_first_cached_reply.json',
                     'docs/reports/phase4_i2c_first_read_byte.json',
                     'docs/reports/phase4_i2c_prefix_composition.json',
                     'formal/props/i2c_first_address.sv',
                     'programs/i2c_target_eeprom_guard.trw',
                     'scripts/formal_channels.py',
                     'scripts/formal_i2c_ack_hold.py',
                     'scripts/formal_i2c_ack_rx.py',
                     'scripts/formal_i2c_delimiter_service.py',
                     'scripts/formal_i2c_first_ack.py',
                     'scripts/formal_i2c_first_ack_composed.py',
                     'scripts/formal_i2c_first_ack_release.py',
                     'scripts/formal_i2c_first_address.py',
                     'scripts/formal_i2c_first_cached_reply.py',
                     'scripts/formal_i2c_first_read_byte.py',
                     'scripts/formal_i2c_first_read_command.py',
                     'scripts/formal_i2c_prefix_composition.py',
                     'scripts/formal_i2c_read_pad_owners.py',
                     'scripts/formal_i2c_wire_rx.py',
                     'scripts/formal_task_checkpoint.py',
                     'scripts/formal_task_runtime.py',
                     'spec/tripwire.yaml',
                     'src/trw_alu.v',
                     'src/trw_assert.vh',
                     'src/trw_chan_port.v',
                     'src/trw_chan_prod.v',
                     'src/trw_chip.v',
                     'src/trw_defs.vh',
                     'src/trw_fabric.v',
                     'src/trw_lane.v',
                     'src/trw_pin_bs.v',
                     'src/trw_pin_io.v',
                     'src/trw_pin_rx.v',
                     'src/trw_pin_tx.v',
                     'src/trw_pin_unit.v',
                     'src/trw_pins.v',
                     'src/trw_sync.v',
                     'tools/tripwire_spec.py']}
COVER_COUNTS = {
    "event_projection": (2,2), "first_cached_reply": (3,3),
    "first_address": (3,3), "first_command": (3,3),
    "first_read_command": (3,3), "first_ack_release": (3,3),
    "first_read_byte": (3,3), "read_pad_owners": (1,1),
    "lean_disabled_state": (2,2),
}
CHECKPOINT_STAGES = {"first_read_byte", "read_pad_owners"}


def expected_sources(root, name):
    fixed=set(STATIC_INPUTS[name])
    if name!="lean_disabled_state":
        for package in ("tripc","tripsim"):
            files={p.relative_to(root).as_posix() for p in (root/"tools"/package).rglob("*.py")}
            if not files:
                raise ValueError("Missing current compiler or simulator source inventory")
            fixed.update(files)
    return fixed



def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def child(root, name):
    # Reject absolute, dot and traversal paths, including Windows separators.
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("Unsafe proof path")
    rel = Path(name)
    if rel.is_absolute() or any(x in ("", ".", "..") for x in name.split("/")):
        raise ValueError("Unsafe proof path")
    path = root / rel
    if not path.resolve().is_relative_to(root.resolve()) or any(p.is_symlink() for p in [path, *path.parents] if p != root and p.is_relative_to(root)):
        raise ValueError("Unsafe proof path")
    return path


def load(path):
    def unique(pairs):
        out = {}
        for name, value in pairs:
            if name in out:
                raise ValueError("Duplicate JSON key: " + name)
            out[name] = value
        return out
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def folder(root, name):
    if name not in NAMES:
        raise ValueError("Unknown proof stage")
    return child(root, "build/" + ("formal_" + name if name in ("protocol_service", "lean_disabled_state") else "formal_i2c_" + name))


def alias(root, name):
    if name not in NAMES:
        raise ValueError("Unknown proof stage")
    return child(root, "docs/reports/" + ("phase4_" + name + ".json" if name in ("protocol_service", "lean_disabled_state") else "phase4_i2c_" + name + ".json"))


def script(name):
    return "scripts/formal_" + (name if name in ("protocol_service", "lean_disabled_state") else "i2c_" + name) + ".py"


# The guard proof simplifies the circuit first and does not use slices of real time (BUGS #192). No other proof may.
GUARD_SETTING = "abc dc2; scorr; dc2; pdr -l"


def record(base, data, status, engine, *, witness=False, counts=None, checkpoint=False, mode=None, setting=None):
    if data["status"] != status or data["engine"] != engine:
        raise ValueError("Wrong proof result or engine: " + str(base))
    child(base.parent,base.name)
    log=child(base.parent,base.with_suffix(".log").name)
    if digest(log) != data["log_sha256"]:
        raise ValueError("Invalid proof log")
    text=log.read_text()
    traces=data["witnesses_sha256"]
    steps=data["cover_steps"]
    if not isinstance(steps,list) or any(type(x) is not int or x<0 for x in steps):
        raise ValueError("Invalid cover steps")
    if counts is None and status=="PASS" and not witness:
        counts=(0,0)
    if counts is not None and (len(steps),len(traces)) != counts:
        raise ValueError("Wrong cover cardinality")
    if (witness or status == "FAIL") and not traces:
        raise ValueError("Missing trace")
    actual={p.relative_to(base).as_posix() for p in base.rglob("*.vcd")}
    if set(traces)!=actual:
        raise ValueError("Missing or unexpected proof trace")
    for name,value in traces.items():
        path=child(base,name)
        if digest(path)!=value or path.stat().st_size==0:
            raise ValueError("Invalid proof trace")
        with path.open("rb") as stream:
            header=stream.read(65536)
        if b"$var" not in header or b"$scope" not in header:
            raise ValueError("Invalid VCD header")
    # First-byte cover is an explicit aggregate, NOT an outer solver task.
    if "subtasks" in data:
        if status!="PASS" or not witness or set(data["subtasks"])!={"read","write","nack"}:
            raise ValueError("Incomplete cover aggregate")
        a,b=text.split("\n",1)
        if a!="Source-bound aggregate of three completed fixed-admissible-address cover tasks; not a solver transcript." or json.loads(b)!=data["subtasks"]:
            raise ValueError("Wrong aggregate cover log")
        addr=data["cover_addresses"]
        if (set(addr)!={"read","write","nack"} or any(type(v)is not int or not 0<=v<=255 for v in addr.values())
                or addr["read"]%2!=1 or addr["write"]!=(addr["read"]&254) or addr["nack"]!=(addr["write"]^2)):
            raise ValueError("Wrong fixed cover address roster")
        flattened={}
        all_steps=[]
        for name in ("read","write","nack"):
            task=data["subtasks"][name]
            record(child(base,name),task,"PASS",engine,witness=True,counts=(1,1),checkpoint=True,mode="cover")
            all_steps.extend(task["cover_steps"])
            flattened.update({name+"/"+k:v for k,v in task["witnesses_sha256"].items()})
        if steps!=all_steps or traces!=flattened:
            raise ValueError("Wrong flattened cover aggregate")
        return
    state=child(base,"status").read_text().split()
    if len(state)<2 or state[0]!=status or (int(state[1])==0)!=(status=="PASS"):
        raise ValueError("Wrong solver completion status")
    done=re.findall(r"DONE \((PASS|FAIL), rc=(\d+)\)",text)
    if not done or done[-1]!=(status,state[1]):
        raise ValueError("Missing matching terminal solver result")
    if status=="FAIL" and "failed assertion" not in text:
        raise ValueError("Missing semantic fault assertion")
    cfg=child(base,"config.sby").read_text()
    engines=cfg.split("[engines]",1)[1].split("[script]",1)[0].strip()
    options=cfg.split("[options]",1)[1].split("[engines]",1)[0]
    actual_mode=re.search(r"(?m)^mode (\w+)$",options)
    expected_mode=mode or ("cover" if witness else "bmc" if status=="FAIL" else "prove")
    if engines!=(setting or engine) or not actual_mode or actual_mode[1]!=expected_mode:
        raise ValueError("Wrong solver engine/mode")
    fields={"generated_inputs_sha256","task_config_sha256","status_sha256"}
    if (checkpoint or fields.intersection(data)) and not fields.issubset(data):
        raise ValueError("Missing raw checkpoint metadata")
    if fields.issubset(data):
        inventory=data["generated_inputs_sha256"]
        expected={p.relative_to(base/"src").as_posix() for p in (base/"src").rglob("*") if p.is_file()}
        if not expected or set(inventory)!=expected:
            raise ValueError("Incomplete generated proof source inventory")
        for name,value in inventory.items():
            if digest(child(base/"src", name))!=value:
                raise ValueError("Invalid generated proof snapshot")
        if digest(base/"config.sby")!=data["task_config_sha256"] or digest(base/"status")!=data["status_sha256"]:
            raise ValueError("Invalid task status/config")
    if status=="PASS" and engine=="abc pdr" and "Property proved." not in text:
        raise ValueError("Missing PDR proof completion")


def validate(root, name):
    out = folder(root, name)
    path = out / "result.json"
    row = load(path)
    sources = row["source_sha256"]
    if set(sources)!=expected_sources(root,name) or row["phase4_gate_complete"] is not False:
        raise ValueError("Missing input identity or incorrect qualification claim")
    for p, h in sources.items():
        if not re.fullmatch("[a-f0-9]{64}", h) or digest(child(root, p)) != h:
            raise ValueError("Stale proof source: " + p)
    if name == "protocol_service":
        rows = row["results"]
        if set(rows) != {"spi_payload", "i2c_address", "i2c_write"}:
            raise ValueError("Incomplete service roster")
        for case, val in rows.items():
            record(out / (case + "-safety"), val["safety"], "PASS", "abc pdr")
            record(out / (case + "-reachable"), val["reachable"], "PASS", "smtbmc z3", witness=True,
                   counts={"spi_payload":(3,2),"i2c_address":(2,2),"i2c_write":(1,1)}[case])
            record(out / (case + "-control"), val["wrong_response"], "FAIL", "smtbmc z3")
    elif name == "prefix_composition":
        rows = row["results"]
        if set(rows) != {"memory", "guard", "no_dequeue", "memory_emits", "missing_guard"}:
            raise ValueError("Incomplete prefix roster")
        for case in ("memory", "guard"):
            record(out / (case + "-safety"), rows[case]["safety"], "PASS", "abc pdr",
                   setting=GUARD_SETTING if case=="guard" else None)
            record(out / (case + "-reachable"), rows[case]["reachable"], "PASS", "smtbmc z3", witness=True,
                   counts=(2,2) if case=="memory" else (3,3))
        for case in ("no_dequeue", "memory_emits", "missing_guard"):
            record(out / case.replace("_", "-"), rows[case], "FAIL", "smtbmc z3")
    else:
        if set(row["proofs"]) != {"safety", "reachable"} or set(row["mutation_controls"]) != CONTROLS[name]:
            raise ValueError("Incomplete proof or fault roster")
        engine = "abc pdr" if name in ("event_projection", "first_cached_reply", "lean_disabled_state") else "smtbmc z3"
        if engine == "smtbmc z3" and (row.get("safety_kind") != "unbounded k-induction" or "successful proof by k-induction." not in (out / "safety.log").read_text()):
            raise ValueError("Missing unbounded induction")
        record(out / "safety", row["proofs"]["safety"], "PASS", engine, checkpoint=name in CHECKPOINT_STAGES)
        record(out / "reachable", row["proofs"]["reachable"], "PASS", "smtbmc z3", witness=True,
               counts=COVER_COUNTS[name],checkpoint=name in CHECKPOINT_STAGES)
        for key, value in row["mutation_controls"].items():
            record(out / key, value, "FAIL", "smtbmc z3", checkpoint=name in CHECKPOINT_STAGES)
    if name == "lean_disabled_state":
        # Coverage classification remains scoped to exact native reset-qualified lean proof.
        from phase4_lean_state_review import validate_proof
        validate_proof(row)
    if not alias(root, name).is_file() or alias(root, name).is_symlink():
        raise ValueError("Missing historical receipt alias")
    for parent in PARENTS.get(name, ()):
        expected = folder(root, parent) / "result.json"
        if not expected.is_file() or expected.read_bytes() != alias(root, parent).read_bytes():
            raise ValueError("Missing freshly staged parent: " + parent)
        rel = alias(root, parent).relative_to(root).as_posix()
        if sources.get(rel) != digest(expected):
            raise ValueError("Unbound current parent: " + parent)
    return path.read_bytes()


def stage(root, name):
    data = validate(root, name)
    alias(root, name).write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def identity():
    sha, run, attempt = (os.environ[k] for k in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))
    if not re.fullmatch("[a-f0-9]{40}", sha) or not run.isdecimal() or not attempt.isdecimal():
        raise ValueError("Missing CI identity")
    return {"sha": sha, "run": run, "attempt": attempt}


def require_ephemeral(root):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("Only a disposable Actions checkout may be overlaid")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() != identity()["sha"]:
        raise ValueError("Wrong CI SHA")
    dirty=subprocess.check_output(["git","diff","--name-only","HEAD"],cwd=root,text=True).splitlines()
    allowed={alias(root,name).relative_to(root).as_posix() for name in NAMES}
    allowed.update("docs/reports/phase4_i2c_"+n+".json" for n in ("warm_reply","native_cache_address","native_pending_store"))
    if not set(dirty).issubset(allowed):
        raise ValueError("Unexpected modified tracked input in CI overlay")
    for name in NAMES:
        rel=alias(root,name).relative_to(root).as_posix()
        if rel in dirty:
            result=folder(root,name)/"result.json"
            if not result.is_file() or result.read_bytes()!=alias(root,name).read_bytes():
                raise ValueError("Unexpected overlay bytes: "+name)
    if subprocess.check_output(["git","ls-files","--others","--exclude-standard"],cwd=root,text=True).strip():
        raise ValueError("Unexpected untracked source in CI checkout")


def run_stage(root, name):
    require_ephemeral(root)
    if folder(root, name).exists():
        raise ValueError("Proof output already exists: " + name)
    subprocess.run([sys.executable, script(name)], cwd=root, check=True)
    if name in ("first_read_byte", "read_pad_owners"):
        decoder = "phase4_i2c_" + ("read_byte_witness" if name == "first_read_byte" else "owner_witness") + ".py"
        subprocess.run([sys.executable, "scripts/ci/" + decoder], cwd=root, check=True)
    stage(root, name)


def seal(root, run_identity):
    out = root / MANIFEST
    if out.exists():
        raise ValueError("Prior bundle manifest exists")
    mapped = {}
    for name in ROOTS:
        data = validate(root, name)
        if data != alias(root, name).read_bytes():
            raise ValueError("Unstaged prerequisite")
        mapped[name] = hashlib.sha256(data).hexdigest()
    out.write_text(json.dumps({"identity": run_identity, "orchestrator_sha256": digest(Path(__file__)), "receipts": mapped}, indent=2) + "\n")


def restore(root, run_identity):
    row = load(root / MANIFEST)
    if set(row)!={"identity","receipts","orchestrator_sha256"} or row["identity"] != run_identity or row["orchestrator_sha256"] != digest(Path(__file__)) or tuple(row["receipts"]) != ROOTS:
        raise ValueError("Wrong CI identity or missing/duplicate prerequisite")
    for name in ROOTS:
        data = validate(root, name)
        if hashlib.sha256(data).hexdigest() != row["receipts"][name]:
            raise ValueError("Receipt bundle altered")
        stage(root, name)


def seal_cold(root, run_identity):
    """Machine-readable six-stage completion; finite witness is NOT safety."""
    rows = {}
    for name in COLD:
        data = validate(root, name)
        if data != alias(root, name).read_bytes():
            raise ValueError("Missing exact cold-stage receipt: " + name)
        rows[name] = {"status": "PASS", "receipt_sha256": hashlib.sha256(data).hexdigest()}
        if name in ("first_read_byte", "read_pad_owners"):
            witness = load(folder(root, name) / "wire_review.json")
            if witness["proof_receipt_sha256"] != rows[name]["receipt_sha256"]:
                raise ValueError("Wrong independent cold witness receipt")
            proof=load(folder(root,name)/"result.json")
            trace_hashes=proof["proofs"]["reachable"]["witnesses_sha256"]
            if {n:v["vcd_sha256"] for n,v in witness["covers"].items()}!=trace_hashes:
                raise ValueError("Missing independently decoded cold witness")
            if name=="first_read_byte":
                decoders={"scripts/ci/phase4_i2c_read_byte_witness.py":witness["decoder_sha256"],
                          "scripts/ci/phase4_i2c_ack_witness.py":witness["native_parser_sha256"]}
            else:
                decoders=witness["decoder_source_sha256"]
                if set(decoders)!={"scripts/ci/phase4_i2c_owner_witness.py","scripts/ci/phase4_i2c_read_byte_witness.py","scripts/ci/phase4_i2c_ack_witness.py"}:
                    raise ValueError("Missing independent owner decoder inputs")
            for path,value in decoders.items():
                if digest(child(root,path))!=value:
                    raise ValueError("Changed cold witness decoder")
            rows[name]["wire_review_sha256"] = digest(folder(root, name) / "wire_review.json")
    base = root / "build/formal_i2c_native_read"
    native = load(base / "native_wire_review.json")
    if native["phase4_gate_complete"] is not False:
        raise ValueError("Finite witness cannot qualify full gate")
    if len(native["covers"]) != 1:
        raise ValueError("Missing finite native witness")
    expected=set(load(alias(root,"read_pad_owners"))["source_sha256"]) | {
        "docs/reports/phase4_i2c_read_pad_owners.json","scripts/formal_i2c_native_read.py",
        "scripts/ci/phase4_i2c_native_read_witness.py","scripts/ci/phase4_i2c_owner_witness.py",
        "scripts/ci/phase4_i2c_read_byte_witness.py","scripts/ci/phase4_i2c_ack_witness.py"}
    if set(native["source_sha256"])!=expected:
        raise ValueError("Incomplete finite witness source inventory")
    for path, value in native["source_sha256"].items():
        if digest(child(root, path)) != value:
            raise ValueError("Stale native witness dependency")
    observation = base / "read_cover_observed_diagnostic.json"
    if native["cover_receipt_sha256"] != digest(observation):
        raise ValueError("Wrong finite cover identity")
    diagnostic = load(observation)
    if diagnostic["accepted"] is not False:
        raise ValueError("Finite witness cannot qualify induction")
    record(base / "read_cover_observed", diagnostic["reachable"], "PASS", "smtbmc z3", witness=True,counts=(1,1),checkpoint=True)
    if {n:v["vcd_sha256"] for n,v in native["covers"].items()}!=diagnostic["reachable"]["witnesses_sha256"]:
        raise ValueError("Missing native decoded witness identity")
    if native["cover_record"] != diagnostic["reachable"]:
        raise ValueError("Wrong finite cover record")
    rows["native_read_witness"] = {"status": "PASS", "scope": "finite cover only",
                                  "receipt_sha256": digest(base / "native_wire_review.json")}
    (root / "build/current-cold-results.json").write_text(json.dumps(
        {"identity": run_identity, "stages": rows, "phase4_gate_complete": False}, indent=2)+"\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("run", "seal", "restore", "seal-cold"))
    p.add_argument("name", nargs="?", choices=NAMES)
    args = p.parse_args()
    require_ephemeral(ROOT)
    if args.command == "run":
        if not args.name:
            p.error("Proof stage required")
        run_stage(ROOT, args.name)
    elif args.command == "seal":
        seal(ROOT, identity())
    elif args.command == "restore":
        restore(ROOT, identity())
    else:
        seal_cold(ROOT, identity())


if __name__ == "__main__":
    main()
