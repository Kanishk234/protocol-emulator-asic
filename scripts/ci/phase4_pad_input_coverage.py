"""Accept exact native pad-input coverage, disjoint from configuration/RX runs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from phase4_coverage import ROOT, sha, validate_xml
from phase4_host_coverage_delta import counters, compare
from phase4_pin_config_coverage import COMMON
from phase4_lean_state_review import validate_proof, classify as state_classify
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full

INPUTS = COMMON + ['scripts/ci/promoted_rtl.vlt', 'test_internal/pin/test_pin_pad_inputs.py']
PATTERNS = [v for bit in range(24) for v in (1 << bit, 0)] + [0xffffff, 0]
EXPECTED = {('test_pin_pad_inputs', 'test_passive_pad_inputs')}


def validate_collector(data, is_full):
    if type(data.get('full')) is not bool or data['full'] != is_full:
        raise ValueError('Wrong pad input parameter')
    expected = [[9 + 6 * i, v] for i, v in enumerate(PATTERNS)]
    observations = data.get('observations')
    if observations != expected or any(type(v) is not int for row in observations for v in row):
        raise ValueError('Incomplete or wrong pad observations')
    if set(data.get('source_sha256', {})) != set(INPUTS):
        raise ValueError('Incomplete pad source inventory')


def classify_union(old, config, rx, pads, source_rule, is_lean):
    for data in [config, rx, pads]:
        compare(old, data)
    result = compare(old, pads)
    classes = Counter()
    for key, value in old.items():
        if value:
            continue
        meta = dict(key)
        if '*' in meta.get('h', ''):
            raise ValueError('Collapsed component identity')
        if config[key]: reason = 'observed_config'
        elif rx[key]: reason = 'observed_rx_additional'
        elif pads[key]: reason = 'observed_pad_additional'
        elif source_rule(meta) != 'unresolved': reason = 'source_explanation'
        elif is_lean and state_classify(meta): reason = 'proved_disabled_state'
        else: reason = 'unresolved'
        classes[reason] += 1
    assert sum(classes.values()) == result['baseline_zero_directions']
    return dict(**result, classifications=dict(sorted(classes.items())),
        observed_union=sum(classes[name] for name in ['observed_config', 'observed_rx_additional', 'observed_pad_additional']),
        remaining_unresolved=classes['unresolved'])


def main(verilator):
    output = ROOT / 'build/phase4-pad-input-review.json'
    output.unlink(missing_ok=True)
    prior_path = ROOT / 'docs/reports/phase4_rx_word_coverage.json'
    prior = json.loads(prior_path.read_text())
    if prior['reviewer_sha256'] != sha(ROOT / 'scripts/ci/phase4_rx_word_coverage.py'):
        raise ValueError('Changed prior verifier')
    for group in ['source_sha256', 'artifact_sha256']:
        for name, digest in prior[group].items():
            if sha(ROOT / name) != digest: raise ValueError('Stale prior input: ' + name)
    proof_path = ROOT / 'docs/reports/phase4_lean_disabled_state.json'
    if sha(proof_path) != prior['lean_state_proof_sha256']: raise ValueError('Changed state proof')
    validate_proof(json.loads(proof_path.read_text()))
    stamp = {name: sha(ROOT / name) for name in INPUTS}
    if any(prior['source_sha256'][name] != stamp[name] for name in COMMON):
        raise ValueError('Changed native sources')
    version = subprocess.check_output([str(verilator), '--version'], text=True).strip()
    if version != prior['verilator_version']: raise ValueError('Wrong coverage tool')
    folder = ROOT / 'build/phase4-pad-inputs'
    artifacts = {}; result = {}
    for kind in ['full', 'lean']:
        for simulator in ['icarus', 'verilator']:
            xml = folder / f'{kind}-{simulator}.xml'
            validate_xml(xml, EXPECTED)
            path = folder / f'{kind}-{simulator}.json'
            data = json.loads(path.read_text())
            validate_collector(data, kind == 'full')
            if data['source_sha256'] != stamp: raise ValueError('Changed run sources')
            if simulator == 'verilator' and (data['simulator'], data['simulator_version']) != ('Verilator', '5.053 devel'):
                raise ValueError('Wrong coverage simulator')
            if simulator == 'icarus' and data['simulator'] != 'Icarus Verilog': raise ValueError('Wrong cross-check simulator')
            for p in [xml, path]: artifacts[str(p.relative_to(ROOT))] = sha(p)
        paths = [ROOT / f'build/phase4-coverage/pin-{kind}.dat',
            ROOT / f'build/phase4-pin-config/{kind}.dat', ROOT / f'build/phase4-rx-words/{kind}.dat', folder / f'{kind}.dat']
        for p in paths: artifacts[str(p.relative_to(ROOT))] = sha(p)
        rules = full.rules() if kind == 'full' else lean.rules()
        source_rule = (lambda m: full.classify(m, rules)) if kind == 'full' else (lambda m: lean.classify(m, rules))
        result[kind] = classify_union(*(counters(p.read_text()) for p in paths), source_rule, kind == 'lean')
    if stamp != {name: sha(ROOT / name) for name in INPUTS}: raise ValueError('Sources changed during review')
    result.update(source_sha256=stamp, artifact_sha256=artifacts, reviewer_sha256=sha(__file__),
        prior_review_sha256=sha(prior_path), verilator_version=version, phase4_gate_complete=False,
        scope='Exact component inventories; disjoint configuration, RX and pad observations. Original raw counters retained. No chip-instance, protocol, physical timing or gate closure credit.')
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({kind: result[kind] for kind in ['full', 'lean']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verilator', type=Path, required=True)
    main(parser.parse_args().verilator)
