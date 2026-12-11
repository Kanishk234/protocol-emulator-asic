#!/usr/bin/env python3
"""Research: PDR on the actual native-L1 cold wire-read graph.

Safety-only investigation. A solver PASS is not composition acceptance without
the complete cover/control package and independent review.
"""
import argparse
import json
from formal_channels import ROOT,sha
from formal_i2c_native_read import prepare as native_prepare
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

ENDPOINT='''
    // Connect wire completion to the actual memory-lane return boundary.
    always @(posedge clk) if(active && done && is_read) begin
        assert(memory_debug_regs==64'h000000ff00ff0001);
        assert(memory_debug_state==7 && memory_debug_flags==0);
        assert(memory_debug_rpc==304 && !memory_debug_rir_valid);
        assert(!memory_en && !memory_we);
    end
'''


def prepare(folder):
    image,report=native_prepare(folder)
    path=folder/'service.sv';original=path.read_text()
    observed=replace_once(original,'endmodule',ENDPOINT+'\nendmodule')
    if replace_once(observed,ENDPOINT+'\n','')!=original:
        raise ValueError('Changed original native graph/oracle')
    path.write_text(observed)
    config=folder/'proof.sby';text=config.read_text()
    text=replace_once(text,'prep -top i2c_first_ack -flatten',
        'hierarchy -top i2c_first_ack\nproc -norom\nprep -top i2c_first_ack -flatten')
    text=replace_once(text,'proof: smtbmc z3','proof: abc pdr')
    config.write_text(text)
    return image,report


def main(timeout_seconds=1800,prepare_only=False):
    out=ROOT/'build/formal_i2c_native_read_pdr';out.mkdir(parents=True,exist_ok=True)
    result=out/'safety_diagnostic.json';result.unlink(missing_ok=True)
    names={'scripts/formal_i2c_native_read_pdr.py','scripts/formal_i2c_native_read.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_read_pad_owners.json',
        'docs/reports/phase4_i2c_advance_read.json'}
    for name in ['phase4_i2c_read_pad_owners.json','phase4_i2c_advance_read.json']:
        parent=json.loads((ROOT/'docs/reports'/name).read_text())
        for n,h in parent['source_sha256'].items():
            if sha(ROOT/n)!=h:raise ValueError('Changed native prerequisite: '+n)
        names.update(parent['source_sha256'])
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';prepare(folder)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,
        native_harness_sha256=sha(folder/'service.sv'),original_native_graph_and_oracle_retained=True,
        actual_memory_return_required_at_wire_completion=True,
        accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Native L1/compiled SRAM/owner/wire graph prepared; no solver result claimed')
        return
    try:
        safety=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','abc pdr',
            timeout_seconds=timeout_seconds)
    except (RuntimeError,ValueError) as error:
        status=out/'safety/status'
        result.write_text(json.dumps(dict(source_sha256=before,accepted=False,
            status=status.read_text().strip() if status.exists() else 'INCOMPLETE',
            error=str(error),phase4_gate_complete=False),indent=2)+'\n')
        raise
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed native integration inputs')
    result.write_text(json.dumps(dict(source_sha256=before,safety=safety,accepted=False,
        original_native_graph_and_oracle_retained=True,phase4_gate_complete=False,
        scope='Research safety on actual native L1/compiled one-clock SRAM, raw START/address/ACK/first FF byte and native owners. Original symbolic safety oracle and premises retained, with an added actual pointer/cache/return-at-wire-completion obligation. No complete cover/control acceptance, later controller ACK/NACK, transactions, writes, queues or recovery.'),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout-seconds',type=int,default=1800)
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    if args.timeout_seconds<=0:parser.error('Runtime budget must be positive')
    main(args.timeout_seconds,args.prepare_only)
