"""Accept direct native chip lane-store observations without expanding groups."""
import argparse
import json
from pathlib import Path
import subprocess
from phase4_coverage import ROOT, sha, validate_xml
from phase4_host_coverage_delta import counters, compare
from phase4_chip_config_coverage import inputs as pin_inputs
from phase4_chip_state_review import check_context, normalized, explain
from phase4_lean_state_review import validate_proof, classify as lean_state


def inputs():
    return [name.replace('test_chip_config_boundaries.py','test_chip_lane_config.py') for name in pin_inputs()]


def validate_collector(data, required):
    for name, value in dict(bursts=130,word_writes=520,checks=524,slot_bits=53,
        lanes=2,slots_per_lane=12,constants_per_lane=4).items():
        if type(data.get(name)) is not int or data[name] != value: raise ValueError('Incomplete chip lane-store observations')
    if set(data.get('source_sha256',{})) != set(required): raise ValueError('Incomplete chip lane-store sources')


def review(old, pin, lane, known):
    pin_delta = compare(old,pin); lane_delta = compare(old,lane)
    union = {key:max(pin[key],lane[key]) for key in old}
    result = explain(old,union,known)
    result.update(observed_pin_config=pin_delta['previously_zero_now_observed'],
        observed_lane_config_alone=lane_delta['previously_zero_now_observed'],
        observed_lane_config_additional=sum(not value and not pin[key] and bool(lane[key]) for key,value in old.items()),
        observed_union=result['previously_zero_now_observed'])
    return result


def main(verilator):
    output = ROOT/'build/phase4-chip-lane-config-review.json'; output.unlink(missing_ok=True)
    prior_path = ROOT/'docs/reports/phase4_chip_config_coverage.json'; prior=json.loads(prior_path.read_text())
    if prior['verifier_sha256'] != sha(ROOT/'scripts/ci/phase4_chip_config_coverage.py'): raise ValueError('Changed prior verifier')
    for group in ['source_sha256','artifact_sha256']:
        for name,digest in prior[group].items():
            if sha(ROOT/name) != digest: raise ValueError('Stale prior evidence: '+name)
    required=inputs(); stamp={name:sha(ROOT/name) for name in required}
    for name in required:
        if name.endswith('test_chip_lane_config.py'): continue
        if stamp[name] != prior['source_sha256'][name]: raise ValueError('Changed native chip source')
    version=subprocess.check_output([str(verilator),'--version'],text=True).strip()
    if version != prior['verilator_version']: raise ValueError('Wrong coverage tool')
    if sha(ROOT/'scripts/ci/promoted_rtl.vlt') != prior['lint_control_sha256']: raise ValueError('Changed lint-only input')
    folder=ROOT/'build/phase4-chip-lane-config'; artifacts={}
    for simulator in ['icarus','verilator']:
        xml=folder/(simulator+'.xml');validate_xml(xml,{('test_chip_lane_config','test_halted_lane_slot_constant_banks')})
        path=folder/(simulator+'.json');data=json.loads(path.read_text());validate_collector(data,required)
        if data['source_sha256'] != stamp: raise ValueError('Changed run sources')
        if simulator=='verilator' and (data['simulator'],data['simulator_version']) != ('Verilator','5.053 devel'):raise ValueError('Wrong coverage simulator')
        if simulator=='icarus' and data['simulator']!='Icarus Verilog':raise ValueError('Wrong cross-check simulator')
        for p in [xml,path]:artifacts[str(p.relative_to(ROOT))]=sha(p)
    proof_path=ROOT/'docs/reports/phase4_lean_disabled_state.json';validate_proof(json.loads(proof_path.read_text()));check_context()
    manifest=json.loads((ROOT/'build/phase4-coverage/combined-report.json').read_text())
    lean=ROOT/'build/phase4-coverage/pin-lean.dat'
    if sha(lean)!=manifest['artifact_sha256']['pin-lean.dat']:raise ValueError('Changed lean baseline')
    known={normalized(key) for key,value in counters(lean.read_text()).items() if not value and lean_state(dict(key))}
    if len(known)!=94:raise ValueError('Unexpected lean proof inventory')
    paths=[ROOT/'build/phase4-coverage/chip.dat',ROOT/'build/phase4-chip-config/chip.dat',folder/'chip.dat']
    if sha(paths[0]) != manifest['artifact_sha256']['chip.dat']:raise ValueError('Changed original chip baseline')
    for p in paths+[lean]:artifacts[str(p.relative_to(ROOT))]=sha(p)
    result=review(*(counters(path.read_text()) for path in paths),known)
    if stamp!={name:sha(ROOT/name) for name in required}:raise ValueError('Changed acceptance inputs')
    result.update(source_sha256=stamp,artifact_sha256=artifacts,reviewer_sha256=sha(__file__),
        prior_review_sha256=sha(prior_path),lean_proof_sha256=sha(proof_path),verilator_version=version,
        scope='Direct native chip-group observation union; each wildcard record counted once. Halted stores only, no lane execution/physical timing or inferred per-instance coverage. Original raw counters retained.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({name:result[name] for name in ['native_direction_points','baseline_zero_directions','observed_pin_config','observed_lane_config_alone','observed_lane_config_additional','observed_union','aggregate_proof_explanations','remaining_unreviewed_zeros']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verilator',type=Path,required=True)
    main(parser.parse_args().verilator)
