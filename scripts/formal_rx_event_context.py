#!/usr/bin/env python3
"""Check restricted old/fixed ordinary-RX correspondence, never physical equality."""
import hashlib
import json
import shutil
import subprocess

from formal_channels import ROOT, sha, run
from formal_i2c_prefix_composition import configuration, replace_once
from formal_rx_frame_bounds import FIELDS

REFERENCE = '5f61c59e7eb225abf0c637795000d8c8a79e72cc'
REFERENCE_RECEIPT = 'docs/reports/phase3_main_official_green_47246278170.json'


def prepare(folder, profile, reference):
    if profile not in {'no_reset', 'linked_qualified'}:
        raise ValueError('Unknown RX context')
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'src/trw_pin_rx.v', folder / 'trw_pin_rx.v')
    shutil.copyfile(ROOT / 'src/trw_defs.vh', folder / 'trw_defs.vh')
    (folder / 'reference.v').write_text(replace_once(reference,
        'module trw_pin_rx #(', 'module trw_pin_rx_reference #('))
    width = sum(bits for _, bits in FIELDS)
    offset = 0
    connections = []
    for field, bits in FIELDS:
        value = f'cfg[{offset+bits-1}:{offset}]'
        if profile == 'no_reset' and field == 'ev_reset':
            value = "1'b0"
        if profile == 'linked_qualified':
            if field == 'rxmode':
                value = '`TRW_PCE_RXMODE_LINKED_RX'
            if field == 'ev_qual':
                value = '(qual_high ? `TRW_PCE_EV_QUAL_1 : `TRW_PCE_EV_QUAL_0)'
        connections.append(f'.{field}({value})')
        offset += bits
    ports = ',\n        '.join(connections)
    common = '''.clk(clk),.rst_n(rst_n),.restart(restart),.live(live),
        @CONFIG@,
        .a_in(pins[0]),.a_prev(pins[1]),.b_in(pins[2]),
        .b_rise(pins[3]),.b_fall(pins[4]),.c_in(pins[5]),.c_prev(pins[6]),
        .sel(pins[7]),.echo(pins[8]),.rxset(pins[9]),.rxset_n(rxset_n),
        .smp(@SMP@),.rx_free(pins[11]),.rx_load(@P@load),.rx_tag(@P@tag),
        .rx_data(@P@data),.ovr_set(@P@ovr)'''.replace('@CONFIG@', ports)
    common = common.replace('@SMP@', "1'b0" if profile == 'linked_qualified' else 'pins[10]')
    source = '''`include "trw_defs.vh"
module rx_event_context(input wire clk);
    reg initialized=0;
    always @(posedge clk) initialized<=1;
    wire rst_n=initialized;
    (* anyseq *) reg [@WIDTH@:0] cfg;
    (* anyconst *) reg qual_high;
    (* anyseq *) reg [11:0] pins;
    (* anyseq *) reg restart,live;
    (* anyseq *) reg [4:0] rxset_n;
    wire old_load,new_load,old_ovr,new_ovr;
    wire [1:0] old_tag,new_tag;
    wire [15:0] old_data,new_data;
    trw_pin_rx_reference old_rx(@OLD@);
    trw_pin_rx new_rx(@NEW@);
    always @(posedge clk) if (initialized) begin
        assert({old_load,old_tag,old_data,old_ovr}=={new_load,new_tag,new_data,new_ovr});
        cover(new_load && new_tag==`TRW_TAG_DATA && new_data==16'hffff);
        cover(new_load && new_tag==`TRW_TAG_EVENT);
    end
endmodule
'''.replace('@WIDTH@', str(width-1)).replace('@OLD@', common.replace('@P@', 'old_'))
    source = source.replace('@NEW@', common.replace('@P@', 'new_'))
    (folder / 'service.sv').write_text(source)
    (folder / 'proof.sby').write_text(configuration('rx_event_context',
        ['trw_pin_rx.v', 'reference.v', 'trw_defs.vh'], [], 64))


def main():
    out = ROOT / 'build/formal_rx_event_context'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True)
    reference = subprocess.check_output(['git', 'show', REFERENCE + ':src/trw_pin_rx.v'],
                                        cwd=ROOT, text=True)
    baseline = json.loads((ROOT / REFERENCE_RECEIPT).read_text())
    if hashlib.sha256(reference.encode()).hexdigest() != baseline['physical_inputs']['src/trw_pin_rx.v']:
        raise ValueError('Reference RX does not match historical qualification')
    if sha(ROOT / 'src/trw_defs.vh') != baseline['physical_inputs']['src/trw_defs.vh']:
        raise ValueError('Review changed historical RX encodings')
    old = '                ftaint <= taint;\n            end else if (evr) begin'
    fixed = replace_once(reference, old,
        '                ftaint <= taint;\n                fph <= fph_b;\n            end else if (evr) begin')
    if (ROOT / 'src/trw_pin_rx.v').read_text() != fixed:
        raise ValueError('This check requires exactly the reviewed one-assignment fix')
    names = ['src/trw_pin_rx.v', 'src/trw_defs.vh', 'scripts/formal_rx_event_context.py',
             'scripts/formal_rx_frame_bounds.py', 'scripts/formal_channels.py',
             'scripts/formal_i2c_prefix_composition.py', 'spec/tripwire.yaml',
             REFERENCE_RECEIPT]
    before = {name: sha(ROOT / name) for name in names}
    results = {}
    for profile in ['no_reset', 'linked_qualified']:
        folder = out / profile
        prepare(folder, profile, reference)
        results[profile] = {}
        for task, engine in [('safety', 'abc pdr'), ('reachable', 'smtbmc z3')]:
            results[profile][task] = run('proof.sby', folder, task,
                out / (profile + '-' + task), 'PASS', engine)
        fault = out / (profile + '-relaxed')
        shutil.copytree(folder, fault, dirs_exist_ok=True)
        p = fault / 'service.sv'
        old, new = (('.ev_reset(1\'b0)', '.ev_reset(pins[10])') if profile == 'no_reset'
                    else ('(qual_high ? `TRW_PCE_EV_QUAL_1 : `TRW_PCE_EV_QUAL_0)', '`TRW_PCE_EV_QUAL_NONE'))
        text = p.read_text()
        if text.count(old) != 2:
            raise ValueError('Changed paired context-control anchor')
        p.write_text(text.replace(old, new))
        p = fault / 'proof.sby'
        p.write_text(p.read_text().replace('proof: mode prove', 'proof: mode bmc\nproof: depth 64')
                     .replace('proof: abc pdr', 'proof: smtbmc z3'))
        results[profile]['relaxed_context'] = run('proof.sby', fault, 'safety',
            out / (profile + '-control'), 'FAIL', 'smtbmc z3')
    if before != {name: sha(ROOT / name) for name in names}:
        raise ValueError('Context proof inputs changed')
    (out / 'result.json').write_text(json.dumps(dict(source_sha256=before,
        reference_revision=REFERENCE, results=results,
        scope='Old/fixed ordinary RX output equivalence after common reset with arbitrary shared configuration changes, '
              'subject to the profile fields fixed at the native ports. '
              'Either EV_RESET=0 in any ordinary mode, or LINKED_RX with stable-B event qualification '
              'and SMP=0. Arbitrary restart/live/pins/echo/SETN/free. These premises must be established '
              'at any composition boundary; no automatic transfer of program proofs or physical qualification.',
        phase4_gate_complete=False), indent=2) + '\n')


if __name__ == '__main__':
    main()
