"""Explain exact chip lean-TX aggregate records; never expand wildcard groups."""
from collections import Counter
import json
import re
from phase4_coverage import ROOT,sha
from phase4_host_coverage_delta import counters,compare
from phase4_component_coverage_review import check_baseline_annotation
from phase4_full_pin_constant_review import require
from phase4_lean_state_review import validate_proof,classify

GROUP='tb_chip.u_chip.g_unit[*].u_unit.u_tx'
INPUTS=['src/trw_chip.v','src/trw_pin_unit.v','src/trw_pin_tx.v','src/trw_defs.vh',
        'test_internal/chip/tb_chip.v','test_internal/chip/Makefile',
        'test_internal/pin/tb_pin.v','test_internal/pin/Makefile']


def check_context():
    header=(ROOT/'src/trw_defs.vh').read_text()
    require(header,["`define TRW_PC_UNITS_PULSE 4'b0001"],'qualified unit mask')
    require((ROOT/'src/trw_chip.v').read_text(),[
        'localparam FULL = (`TRW_PC_UNITS_PULSE >> u) & 1;',
        'parameter integer RX_EXTRA_SLOT_UNIT = -1,'
        'parameter integer RX_EVENT_FENCE_UNIT = -1,'
        'parameter integer ENABLE_AUTONOMOUS = 0) (',
        'trw_host #(.NL (NL), .NU (NU), .NC (NC), .LDW (LDW), .ENABLE_AUTONOMOUS(ENABLE_AUTONOMOUS)) u_host (',
        'trw_pin_unit #(.FULL (FULL), .USE_MERGED_LEVEL(1), .USE_LEVEL_CACHE(1), .USE_SAMPLE_DELTA(1), .USE_BITSYNC_ACTIVE(1),'
        '.RX_EVENT_TX_FENCE(u == RX_EVENT_FENCE_UNIT && u != RX_EXTRA_SLOT_UNIT)) u_unit (',
        'trw_chan_prod #(.EXTRA_SLOT(u == RX_EXTRA_SLOT_UNIT)) u_prod (',
        '.clk (clk), .rst_n (rst_n), .restart (restart), .live (live), .cfg (cfg), .idle_next(idle_next),'], 'chip FULL/cache/reset mapping')
    require((ROOT/'src/trw_pin_unit.v').read_text(),[
        'parameter FRAC = 8',
        'trw_pin_tx #(.FULL (FULL), .USE_LEVEL_CACHE(USE_LEVEL_CACHE), .FRAC (FRAC)) u_tx ('], 'native TX parameter forwarding')
    require((ROOT/'src/trw_pin_tx.v').read_text(),['parameter FULL = 0,','parameter FRAC = 8'], 'native TX defaults')
    require((ROOT/'test_internal/chip/tb_chip.v').read_text(),[
        'module tb_chip #(parameter integer RX_EXTRA_SLOT_UNIT = -1, RX_EVENT_FENCE_UNIT = -1, ENABLE_AUTONOMOUS=0) (',
        'trw_chip #(.RX_EXTRA_SLOT_UNIT (RX_EXTRA_SLOT_UNIT), .RX_EVENT_FENCE_UNIT (RX_EVENT_FENCE_UNIT), .ENABLE_AUTONOMOUS(ENABLE_AUTONOMOUS)) u_chip (',
        '.ena (ena), .clk (clk), .rst_n (rst_n)'], 'default native chip bench')


def normalized(identity):return tuple((k,v) for k,v in identity if k!='h')


def explain(old,new,known):
    result=compare(old,new);by_signal=Counter()
    for identity,hits in old.items():
        meta=dict(identity)
        if meta.get('h')!=GROUP or normalized(identity) not in known:continue
        if hits or new[identity]:raise ValueError('Observed counter contradicts proposed reset-qualified zero explanation')
        signal=re.fullmatch(r'(\w+)(?:\[\d+\])?',meta['o'].rsplit(':',1)[0])[1]
        by_signal[signal]+=1
    result.update(aggregate_proof_explanations=sum(by_signal.values()),explained_by_signal=dict(sorted(by_signal.items())),
        remaining_unreviewed_zeros=result['still_zero_in_both']-sum(by_signal.values()))
    return result


def main():
    output=ROOT/'build/phase4-chip-state-review.json';output.unlink(missing_ok=True)
    proof_path=ROOT/'docs/reports/phase4_lean_disabled_state.json';proof=json.loads(proof_path.read_text());validate_proof(proof)
    check_context()
    path=ROOT/'build/phase4-coverage/combined-report.json';baseline=json.loads(path.read_text())
    check_baseline_annotation(baseline,json.loads((ROOT/'docs/reports/phase4_combined_coverage.json').read_text()))
    stamps={n:sha(ROOT/n) for n in INPUTS}
    if any(baseline['source_sha256'].get(n)!=h for n,h in stamps.items()):raise ValueError('Changed historical chip context')
    directed_path=ROOT/'build/phase4-chip-config-review.json';directed=json.loads(directed_path.read_text())
    if directed['verifier_sha256']!=sha(ROOT/'scripts/ci/phase4_chip_config_coverage.py'):raise ValueError('Changed chip verifier')
    for n,h in directed['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed chip directed source')
    for n,h in directed['artifact_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed chip artifact')
    raw=ROOT/'build/phase4-coverage/chip.dat';lean=ROOT/'build/phase4-coverage/pin-lean.dat';new=ROOT/'build/phase4-chip-config/chip.dat'
    for p in [raw,lean]:
        if sha(p)!=baseline['artifact_sha256'][p.name]:raise ValueError('Changed raw baseline')
    known={normalized(k) for k,h in counters(lean.read_text()).items() if not h and classify(dict(k))}
    if len(known)!=94:raise ValueError('Unexpected exact lean proof identities')
    result=explain(counters(raw.read_text()),counters(new.read_text()),known)
    if stamps!={n:sha(ROOT/n) for n in INPUTS}:raise ValueError('Chip context changed during review')
    result.update(source_sha256=stamps,reviewer_sha256=sha(__file__),
        proof_receipt_sha256=sha(proof_path),chip_directed_review_sha256=sha(directed_path),
        baseline_chip_sha256=sha(raw),baseline_lean_sha256=sha(lean),directed_chip_sha256=sha(new),
        scope='Exact native lean-TX parameter group only, matched in every metadata field except hierarchy to proved lean specialization and checked chip parameter/reset mapping. Count each wildcard aggregate record once; no per-instance exercised coverage inferred. Original counters retained.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='source_sha256'},indent=2))


if __name__=='__main__':main()
