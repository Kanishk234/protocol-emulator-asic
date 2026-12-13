#!/usr/bin/env python3
"""Independently accept the native full-TX carrier range proof artifacts."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT, sha
from formal_full_carrier_bound import RTL, prepare


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(result_path, output_path):
    result_path, output_path = Path(result_path), Path(output_path)
    result = json.loads(result_path.read_text())
    if result.get('phase4_gate_complete') or not result.get('native_sources_unchanged'):
        raise ValueError('Malformed or overclaimed raw proof result')
    expected_sources = {'src/' + name for name in RTL} | {'scripts/formal_full_carrier_bound.py'}
    if set(result.get('source_sha256', {})) != expected_sources:
        raise ValueError('Unexpected carrier proof source inventory')
    for name, expected in result['source_sha256'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Carrier proof source changed: ' + name)

    root = result_path.parent
    source = root / 'positive-source'
    regenerated = root / 'acceptance-regenerated'
    shutil.rmtree(regenerated, ignore_errors=True)
    prepare(regenerated)
    source_files = sorted(p.name for p in source.iterdir() if p.is_file())
    regen_files = sorted(p.name for p in regenerated.iterdir() if p.is_file())
    if source_files != regen_files:
        raise ValueError('Positive formal graph file inventory changed')
    graph_hashes = {}
    for name in source_files:
        left, right = digest(source / name), digest(regenerated / name)
        if left != right:
            raise ValueError('Positive graph differs from regeneration: ' + name)
        graph_hashes[name] = left

    positive = root / 'positive'
    positive_log = root / 'positive.log'
    positive_status = (positive / 'status').read_text().split()[0]
    if (positive_status != 'PASS' or 'Property proved.' not in positive_log.read_text()
            or 'DONE (PASS' not in positive_log.read_text()):
        raise ValueError('No actual completed PDR proof in the retained log')
    if digest(positive_log) != result['proof']['log_sha256']:
        raise ValueError('Positive proof log hash differs from result receipt')
    if result['proof'].get('engine') != 'abc pdr' or result['proof'].get('status') != 'PASS':
        raise ValueError('Unexpected positive proof engine or status')
    if result['mutation_control'].get('engine') != 'abc pdr' or result['mutation_control'].get('status') != 'FAIL':
        raise ValueError('Unexpected reset-mutation engine or result')

    control = root / 'bad-reset'
    control_log = root / 'bad-reset.log'
    vcds = sorted(control.rglob('trace.vcd'))
    if ((control / 'status').read_text().split()[0] != 'FAIL' or len(vcds) != 1
            or 'DONE (FAIL' not in control_log.read_text()):
        raise ValueError('Reset mutation lacks an actual formal counterexample')
    if (digest(control_log) != result['mutation_control']['log_sha256']
            or digest(vcds[0]) not in result['mutation_control']['witnesses_sha256'].values()):
        raise ValueError('Mutation log or VCD does not match result receipt')

    cfg = (ROOT / 'src/trw_pin_cfg.v').read_text()
    unit = (ROOT / 'src/trw_pin_unit.v').read_text()
    tb = (ROOT / 'test_internal/pin/tb_pin.v').read_text()
    makefile = (ROOT / 'test_internal/pin/Makefile').read_text()
    defs = (ROOT / 'src/trw_defs.vh').read_text()
    required = [
        '`define TRW_PC_CARRIER_LSB 208', '`define TRW_PC_CARRIER_MSB 231',
        'parameter FULL = 1', 'wire car_on = (FULL != 0) && carrier_active;',
        'reg  [24:0] ct;', 'ct <= ct - 25\'d512;',
        'if (!car_on || !nlvx[0]) begin', 'else if (!lvx) begin',
        'assign carrier_active = active_q;', '.carrier_active (carrier_active)',
        'wire [23:0] carrier    = cfg[`TRW_PC_CARRIER_MSB:`TRW_PC_CARRIER_LSB];',
        '.carrier (carrier),',
        'trw_pin_tx #(.FULL (FULL), .USE_LEVEL_CACHE(USE_LEVEL_CACHE), .FRAC (FRAC)) u_tx',
        'trw_pin_unit #(.FULL (FULL), .FRAC (FRAC)) u_unit',
        'parameter FULL = 0', '-DTRIPWIRE_CACHED_CARRIER',
    ]
    corpus = '\n'.join([cfg, unit, tb, makefile, defs, (ROOT / 'src/trw_pin_tx.v').read_text()])
    if any(anchor not in corpus for anchor in required):
        raise ValueError('Native carrier predicate, timer, or coverage fixture wiring changed')

    receipt = dict(accepted=True, phase4_gate_complete=False,
        execution_environment='local WSL; rerun in maintained formal CI remains required on freeze revision',
        source_sha256=result['source_sha256'], result_sha256=sha(result_path),
        proof_log_sha256=digest(positive_log), control_log_sha256=digest(control_log),
        control_vcd_sha256=digest(vcds[0]), regenerated_graph_sha256=graph_hashes,
        native_mapping=dict(full_tx_instance='tb_pin.u_unit.u_tx', FULL=1, FRAC=8,
            timer='ct[24:0]', cached_predicate='carrier_active == |carrier[23:9]',
            cfg_field_bits='TRW_PC_CARRIER[23:0] == cfg[231:208]',
            exact_cfg_unit_fixture_sources=['src/trw_pin_cfg.v','src/trw_pin_unit.v',
                'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','src/trw_defs.vh']),
        property=result['property'], engine='abc pdr', tool_versions=result['tool_versions'],
        assumptions=['synchronous reset',
            'coherent native cached carrier predicate; carrier otherwise arbitrary each clock'],
        scope='Native full pin TX range invariant plus exact source wiring review. The receipt alone makes no raw coverage-counter change and transfers no chip-wide credit.',
        reviewer_sha256=sha(__file__))
    output_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print('Native full TX carrier bound acceptance PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', type=Path, default=ROOT/'build/formal_full_carrier_bound/result.json')
    parser.add_argument('--output', type=Path, default=ROOT/'build/phase4-carrier-bound-accepted.json')
    args = parser.parse_args()
    main(args.result, args.output)
