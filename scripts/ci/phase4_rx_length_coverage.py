"""Accept all native RX SETN encodings without rewriting original coverage."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from phase4_coverage import ROOT, sha, validate_xml
from phase4_host_coverage_delta import counters, compare
from phase4_pin_config_coverage import COMMON
from phase4_pad_input_coverage import classify_union as prior_union
from phase4_lean_state_review import validate_proof, classify as state_classify
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full

INPUTS = COMMON + ['scripts/ci/promoted_rtl.vlt', 'test_internal/pin/test_pin_rx_lengths.py']
EXPECTED = {('test_pin_rx_lengths', f'test_rx_setn_all_encodings/order={order}') for order in [0, 1]}


def expected_cases():
    result = []; command = 5
    for encoded in range(32):
        length = encoded if 1 <= encoded <= 16 else 16
        mask = (1 << length) - 1
        words = [0xa65d & mask, (~0xa65d) & mask]
        publications = [[command + 19 + 8*(length*(i+1)-1), 0, word] for i, word in enumerate(words)]
        result.append(dict(encoded=encoded, length=length, command_clock=command, publications=publications, words=words))
        command = publications[-1][0] + 11
    return result


def validate_collector(data, is_full, order):
    if type(data.get('full')) is not bool or data['full'] != is_full:
        raise ValueError('Wrong RX length parameter')
    if type(data.get('order')) is not int or data['order'] != order:
        raise ValueError('Wrong RX length order')
    if data.get('cases') != expected_cases(): raise ValueError('Incomplete or wrong RX lengths/words/clocks')
    # JSON booleans compare equal to integers; reject them explicitly.
    for case in data['cases']:
        values = [case['encoded'], case['length'], case['command_clock']] + case['words']
        values += [value for row in case['publications'] for value in row]
        if any(type(value) is not int for value in values): raise ValueError('Non-integer RX observation')
    if set(data.get('source_sha256', {})) != set(INPUTS): raise ValueError('Incomplete RX length sources')


def classify_union(old, config, rx, pads, lengths, source_rule, is_lean):
    prior = prior_union(old, config, rx, pads, source_rule, is_lean)
    delta = compare(old, lengths); classes = Counter(prior['classifications'])
    additional = 0
    for key, value in old.items():
        if value or not lengths[key] or any(run[key] for run in [config, rx, pads]): continue
        meta = dict(key)
        if source_rule(meta) != 'unresolved': old_reason = 'source_explanation'
        elif is_lean and state_classify(meta): old_reason = 'proved_disabled_state'
        else: old_reason = 'unresolved'
        classes[old_reason] -= 1; classes['observed_lengths_additional'] += 1; additional += 1
    assert sum(classes.values()) == delta['baseline_zero_directions']
    return dict(**delta, classifications=dict(sorted(classes.items())),
        observed_union=prior['observed_union'] + additional, remaining_unresolved=classes['unresolved'])


def main(verilator):
    output = ROOT / 'build/phase4-rx-length-review.json'; output.unlink(missing_ok=True)
    prior_path = ROOT / 'docs/reports/phase4_pad_input_coverage.json'; prior = json.loads(prior_path.read_text())
    if prior['reviewer_sha256'] != sha(ROOT / 'scripts/ci/phase4_pad_input_coverage.py'): raise ValueError('Changed prior verifier')
    for group in ['source_sha256', 'artifact_sha256']:
        for name, digest in prior[group].items():
            if sha(ROOT / name) != digest: raise ValueError('Stale prior evidence: ' + name)
    proof_path = ROOT / 'docs/reports/phase4_lean_disabled_state.json'; validate_proof(json.loads(proof_path.read_text()))
    stamp = {name: sha(ROOT / name) for name in INPUTS}
    if any(prior['source_sha256'][name] != stamp[name] for name in COMMON): raise ValueError('Changed native source')
    version = subprocess.check_output([str(verilator), '--version'], text=True).strip()
    if version != prior['verilator_version']: raise ValueError('Wrong coverage tool')
    folder = ROOT / 'build/phase4-rx-lengths'; artifacts = {}; result = {}
    for kind in ['full', 'lean']:
        for simulator in ['icarus', 'verilator']:
            xml = folder / f'{kind}-{simulator}.xml'; validate_xml(xml, EXPECTED)
            artifacts[str(xml.relative_to(ROOT))] = sha(xml)
            for order in [0, 1]:
                path = folder / f'{kind}-{simulator}-order{order}.json'; data = json.loads(path.read_text())
                validate_collector(data, kind == 'full', order)
                if data['source_sha256'] != stamp: raise ValueError('Changed run sources')
                if simulator == 'verilator' and (data['simulator'], data['simulator_version']) != ('Verilator', '5.053 devel'): raise ValueError('Wrong coverage simulator')
                if simulator == 'icarus' and data['simulator'] != 'Icarus Verilog': raise ValueError('Wrong cross-check simulator')
                artifacts[str(path.relative_to(ROOT))] = sha(path)
        paths = [ROOT / f'build/phase4-coverage/pin-{kind}.dat'] + [ROOT / f'build/{name}/{kind}.dat' for name in ['phase4-pin-config', 'phase4-rx-words', 'phase4-pad-inputs', 'phase4-rx-lengths']]
        for path in paths: artifacts[str(path.relative_to(ROOT))] = sha(path)
        rules = full.rules() if kind == 'full' else lean.rules()
        source_rule = (lambda m: full.classify(m, rules)) if kind == 'full' else (lambda m: lean.classify(m, rules))
        result[kind] = classify_union(*(counters(path.read_text()) for path in paths), source_rule, kind == 'lean')
    if stamp != {name: sha(ROOT / name) for name in INPUTS}: raise ValueError('Changed acceptance inputs')
    result.update(source_sha256=stamp, artifact_sha256=artifacts, reviewer_sha256=sha(__file__),
        prior_review_sha256=sha(prior_path), lean_state_proof_sha256=sha(proof_path), verilator_version=version,
        scope='Exact native component inventory union; disjoint observed/source/proof classifications. No raw changes, chip-instance transfer, protocol conformance or Phase4 closure.', phase4_gate_complete=False)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({kind: result[kind] for kind in ['full', 'lean']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--verilator', type=Path, required=True)
    main(parser.parse_args().verilator)
