#!/usr/bin/env python3
"""The sender of a pin unit in linked mode (SPI and I2C targets) does what ARCHITECTURE.md says.

formal/props/pin_linked_tx_reference.vh, a second sender written from the document, runs next to the real one inside
trw_pin_unit, for the basic and for the full unit. The settings of this mode, pads and tokens are free in every clock.
The proof is an induction from any state in which the two agree, so it holds for any length of time after a reset.
Conditions: the settings change only with a restart, and the carrier is off.

The chip differs from the document in one known case, BUGS #165. The same comparison without this exception must fail.
Then one mistake at a time is planted in the real sender, and the solver must find each one starting from a reset.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import shutil
import subprocess
import sys
import time

from formal_channels import ROOT, sha

REFERENCE = ROOT/'formal/props/pin_linked_tx_reference.vh'
FILES = ['trw_pin_unit.v', 'trw_pin_rx.v', 'trw_pin_tx.v', 'trw_pin_io.v', 'trw_pin_bs.v', 'trw_defs.vh', 'trw_assert.vh']
CONNECTED = '    // How the two keep the same things.'
SBY = """[options]
{options}
[engines]
{engine}
[script]
read_verilog -formal -sv {define} {verilog}
chparam -set FULL {full} -set USE_MERGED_LEVEL 1 -set USE_LEVEL_CACHE 1 -set USE_SAMPLE_DELTA 1 -set USE_BITSYNC_ACTIVE 1 trw_pin_unit
prep -top trw_pin_unit -flatten
{lower}
[files]
{files}
"""
PROOF = dict(options='mode prove\ndepth 2', engine='smtbmc bitwuzla', lower='opt -fast')
SEARCH = dict(options='mode bmc\ndepth 24\naigsmt none', engine='abc bmc3', lower='techmap\nopt -fast\nsetundef -anyseq')
T, U = 'trw_pin_tx.v', 'trw_pin_unit.v'
MISTAKES = {
    'wrong edge': (T, "(tx_edge == `TRW_PCE_TX_EDGE_RISE) ? b_rise : b_fall", "(tx_edge == `TRW_PCE_TX_EDGE_RISE) ? b_fall : b_rise"),
    'moves while not selected': (T, 'wire lk_edge  = linked && sel &&', 'wire lk_edge  = linked &&'),
    'no abort': (T, "wire lk_abort = linked && sel_fall &&", "wire lk_abort = 1'b0 &&"),
    'abort keeps the bits': (T, "else if (lk_abort)\n                rem <= 5'd0;", "else if (1'b0)\n                rem <= 5'd0;"),
    'preload forgotten': (T, 'lk_pre <= tk && h_lk && tx_preload &&', "lk_pre <= 1'b0 &&"),
    'preload although a bit is still out': (T, "tx_preload && (rem == 5'd0) && !lk_ret;", "tx_preload && (rem == 5'd0);"),
    'no joined words': (T, 'wire lk_join = !lk_abort && lk_edge && lk_ret && tk && h_lk;', "wire lk_join = 1'b0;"),
    'joined word sends bit 0 twice': (T, "lk_join ? {1'b0, lenm1} : ({1'b0, lenm1} + 5'd1)", "{1'b0, lenm1} + 5'd1"),
    'joined word of one bit': (T, "lk_ret <= (lenm1 == 4'd0);", "lk_ret <= 1'b0;"),
    'no return to idle': (T, "else if (lk_bit && (rem == 5'd1))\n                    lk_ret <= 1'b1;", "else if (1'b0)\n                    lk_ret <= 1'b1;"),
    'taken too early': (T, "((rem == 5'd0) && !lk_pre)", "(rem <= 5'd1)"),
    'bit order': (T, "order ? bi - 4'd1 : bi + 4'd1", "order ? bi + 4'd1 : bi - 4'd1"),
    'first bit of MSB first': (T, '(order ? lenm1 : 4\'d0);', "(order ? 4'd15 : 4'd0);"),
    'length in the token ignored': (T, 'tx_lentok ? tx_data[15:12] : (ntx_v ? ntx : nbits)', '(ntx_v ? ntx : nbits)'),
    'SETN ignored': (T, '(ntx_v ? ntx : nbits)', 'nbits'),
    'SETN 0': (T, "((arg[4:0] == 5'd0) || (arg[4:0] > 5'd16)) ? 4'd15", "(arg[4:0] > 5'd16) ? 4'd14"),
    'LEVEL beats a bit': (T, "d_hi ? (d_hi_v ^ idle) : due_lvl_v ? (due_lvl ^ idle)", "due_lvl_v ? (due_lvl ^ idle) : d_hi ? (d_hi_v ^ idle)"),
    'idle beats LEVEL': (T, "due_lvl_v ? (due_lvl ^ idle) : d_lo ? 1'b0 : lvx", "d_lo ? 1'b0 : due_lvl_v ? (due_lvl ^ idle) : lvx"),
    'own bits not marked': (T, '(lk_join || s_bit || lk_bit || pb1 || pb2) :', '(lk_join || s_bit || pb1 || pb2) :'),
    'mark stays after the word': (T, "(due_lvl_v || d_lo) ? 1'b0 : echo", "due_lvl_v ? 1'b0 : echo"),
    'open drain drives high': (U, 'od ? (en && !lvl) : en', 'en'),
    'C_OE ignored': (U, '(!c_oe || sel_q)', "1'b1"),
    'pin N not the complement': (U, 'assign n_out = n_level_q;', 'assign n_out = !n_level_q;'),
}
PROOFS = {'basic unit': (0, ''), 'full unit': (1, '')}


def edit(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError(f'{path.name} has changed, this no longer fits: {old}')
    path.write_text(text.replace(old, new))


def build(folder, full, define, change, settings):
    folder.mkdir(parents=True)
    for name in FILES:
        shutil.copy(ROOT/'src'/name, folder)
    if change:
        edit(folder/change[0], *change[1:])
    # bring the state of the sender out
    edit(folder/'trw_pin_tx.v', '    output wire        late_set\n);', """    output wire        late_set,
    output wire r_lvl_now, output wire r_lvl, output wire r_oe_now, output wire r_oe_v, output wire r_busy,
    output wire [29:0] r_shift, output wire [4:0] r_rem, output wire [2:0] r_other
);
    assign {r_lvl_now, r_lvl, r_oe_now, r_oe_v} = {due_lvl_v, due_lvl, due_oe_v, due_oe};
    assign r_busy = pend_v || w_v;
    assign r_shift = {3'd0, lk_ret, lk_pre, ntx_v, ntx, bi, sreg};
    assign r_rem = rem;
    assign r_other = {p_act, pend_v && pend_k == K_START, cph};""")
    edit(folder/'trw_pin_unit.v', '.late_set (late_t)\n', '.late_set (late_t), .r_lvl_now(r_lvl_now), .r_lvl(r_lvl), '
         '.r_oe_now(r_oe_now), .r_oe_v(r_oe_v), .r_busy(r_busy), .r_shift(r_shift), .r_rem(r_rem), .r_other(r_other)\n')
    reference = REFERENCE.read_text()
    if settings is SEARCH:                                  # only what other blocks and the host can see
        reference = reference[:reference.index(CONNECTED)]
    head, tail = (folder/'trw_pin_unit.v').read_text().rsplit('endmodule', 1)
    (folder/'trw_pin_unit.v').write_text(head + reference + 'endmodule' + tail)
    (folder/'proof.sby').write_text(SBY.format(**settings, full=full, define=define, files='\n'.join(FILES),
                                               verilog=' '.join(f for f in FILES if f.endswith('.v'))))


def main():
    out = ROOT/'build/formal_pin_linked_tx_reference'
    shutil.rmtree(out, ignore_errors=True)
    inputs = [REFERENCE, *(ROOT/'src'/name for name in FILES)]
    before = {p.name: sha(p) for p in inputs}

    def one(name):
        folder, change = out/re.sub(r'\W+', '_', name), MISTAKES.get(name)
        full, define = PROOFS.get(name, (0, '-DSTRICT_P9' if name == 'BUGS #165' else ''))
        build(folder, full, define, change, PROOF if name in PROOFS else SEARCH)
        begin = time.monotonic()
        subprocess.run(['sby', '-f', '-d', 'run', 'proof.sby'], cwd=folder, capture_output=True, timeout=1800)
        status = (folder/'run/status').read_text().split()[0]
        seconds = round(time.monotonic() - begin, 1)
        right = status == ('PASS' if name in PROOFS else 'FAIL')
        print(f'{name}: {"proven" if status == "PASS" else "found" if status == "FAIL" else status}, {seconds} s'
              f'{"" if right else "  NOT EXPECTED"}', flush=True)
        return dict(status=status, seconds=seconds, right=right)

    names = [n for n in [*PROOFS, 'BUGS #165', *MISTAKES] if not sys.argv[1:] or n in sys.argv[1:]]
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(names, pool.map(one, names)))
    if before != {p.name: sha(p) for p in inputs}:
        raise RuntimeError('inputs changed during the run')
    (out/'result.json').write_text(json.dumps(dict(sha256=before, results=results), indent=2) + '\n')
    if not all(r['right'] for r in results.values()):
        sys.exit('The linked sender: NOT as expected')
    if not sys.argv[1:]:
        print(f'The linked sender = ARCHITECTURE.md but for BUGS #165: proven; '
              f'{len(MISTAKES)} of {len(MISTAKES)} planted mistakes found')


if __name__ == '__main__':
    main()
