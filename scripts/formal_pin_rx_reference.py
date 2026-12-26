#!/usr/bin/env python3
"""The receiver of a pin unit does what ARCHITECTURE.md says: against a second receiver written from the document.

formal/props/pin_rx_reference.vh runs next to the real one inside trw_pin_unit, for the basic and for the full unit. The
settings, pads, tokens and the channel are free in every clock. The proof is an induction from any state in which the two
agree, so it holds for any length of time after a reset. Conditions: PERIOD is at least one clock, the settings change
only with a restart, and U0 is not in bit-sync mode.

The chip differs from the document in one known case, BUGS #160 (rule P37). The proof has this exception in it, so there is
no second one. The same comparison without the exception must fail. Then one mistake at a time is planted in the real
receiver, and the solver must find each one starting from a reset.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import shutil
import subprocess
import sys
import time

from formal_channels import ROOT, sha

REFERENCE = ROOT/'formal/props/pin_rx_reference.vh'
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
R, IO = 'trw_pin_rx.v', 'trw_pin_io.v'
MISTAKES = {
    'event on the wrong edge': (R, 'wire rise = es && !ep;', 'wire rise = es;'),
    'event with the wrong level': (R, '{es, tick}', '{ep, tick}'),
    'event without its condition': (R, 'wire ev = edge_ok && qual_ok;', 'wire ev = edge_ok;'),
    'event condition for one clock only': (R, '&& !(b_rise || b_fall));', ');'),
    'time counts one clock too many per tick': (R, 'pr == presc', "pr == presc + 8'd1"),
    'event does not restart the word': (R, 'wire        evr      = ev && ev_reset;', "wire        evr      = 1'b0;"),
    'event loses the priority': (R, 'assign rx_tag  = ev ?', 'assign rx_tag  = (ev && !emit) ?'),
    'start on any level': (R, '(sst == S_START) && (a_in != idle)', '(sst == S_START)'),
    'no wait for idle': (R, 'S_IDLE:  if (a_in == idle) sst <= S_START;', 'S_IDLE:  sst <= S_START;'),
    'sample point one clock late': (R, 'wire start_due = sofs[RW-1:FRAC] == 16\'d0;', "wire start_due = 1'b0;"),
    'period without its carry': (R, 'track_frac[FRAC] ? per_hi : per_minus_one', 'per_minus_one'),
    'never rearms': (R, 'S_SAMP:  if (srx_smp && done) sst <= autorearm ? S_IDLE : S_STOP;', 'S_SAMP:  if (srx_smp && done) sst <= S_STOP;'),
    'SETN does not rearm': (R, 'default: if (rxset) sst <= S_IDLE;', 'default: ;'),
    'linked mode on the wrong edge': (R, 'rx_edge ? b_fall : b_rise', 'rx_edge ? b_rise : b_fall'),
    'linked mode without selection': (R, 'm_lrx && sel &&', 'm_lrx &&'),
    'two bits in a clock not reported': (R, '|| smp_lost)', ')'),
    'SAMPLE while not selected': (R, 'wire smp_ok  = smp && sel;', 'wire smp_ok  = smp;'),
    'bit order': (R, 'if (order)\n', 'if (!order)\n'),
    'second length forgotten': (R, '(two && fph_b) ? n2 : n1', 'n1'),
    'length 0': (R, "{1'b0, nbits} + 5'd1 :", "{1'b0, nbits} :"),
    'length above 16': (R, "(rx_nbits > 5'd16) ? 5'd16 : rx_nbits", "(rx_nbits > 5'd16) ? 5'd2 : rx_nbits"),
    'own bits not marked': (R, 'wire taint = ftaint_b || echo;', 'wire taint = echo;'),
    'own words not dropped': (R, '(!taint || rx_echo)', "1'b1"),
    'SETN keeps the partial word': (R, 'wire rst_fr = !sel || rxset;', 'wire rst_fr = !sel;'),
    'deselection keeps the partial word': (R, 'wire rst_fr = !sel || rxset;', 'wire rst_fr = rxset;'),
    'SETN length not kept': (R, "fo_v <= 1'b1;", "fo_v <= 1'b0;"),
    'lost word not reported': (R, '(want && !rx_free) ||', ''),
    'pin S ignored': (IO, 'wire [4:0] a_idx = s_on ? pin_s : pin_a;', 'wire [4:0] a_idx = pin_a;'),
    'open pin A reads 0': (IO, 'a_on ? a_banked : idle', "a_on && a_banked"),
    'open pin C deselects': (IO, 'assign sel = !c_on || (c_banked == c_active);', 'assign sel = c_banked == c_active;'),
    'overrun flag not sticky': ('trw_pin_unit.v', 'ovr_set || (overrun && !clr_overrun)', 'ovr_set'),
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
    if settings is PROOF:                                   # bring the state of the receiver out
        edit(folder/'trw_pin_rx.v', '    output wire        ovr_set\n);', """    output wire        ovr_set,
    output wire [22:0] r_time, output wire [28:0] r_frame, output wire [23:0] r_rt, output wire [1:0] r_sst
);
    assign r_time = {pr, tick};
    assign r_frame = {fo_v, ftaint, fph, fo_n, fc, fw};
    assign r_rt = rt;
    assign r_sst = sst;""")
        edit(folder/'trw_pin_unit.v', '.ovr_set (ovr_h)\n', '.ovr_set (ovr_h), '
             '.r_time(r_time), .r_frame(r_frame), .r_rt(r_rt), .r_sst(r_sst)\n')
    reference = REFERENCE.read_text()
    if settings is SEARCH:                                  # only what other blocks and the host can see
        reference = reference[:reference.index(CONNECTED)]
    head, tail = (folder/'trw_pin_unit.v').read_text().rsplit('endmodule', 1)
    (folder/'trw_pin_unit.v').write_text(head + reference + 'endmodule' + tail)
    (folder/'proof.sby').write_text(SBY.format(**settings, full=full, define=define, files='\n'.join(FILES),
                                               verilog=' '.join(f for f in FILES if f.endswith('.v'))))


def main():
    out = ROOT/'build/formal_pin_rx_reference'
    shutil.rmtree(out, ignore_errors=True)
    inputs = [REFERENCE, *(ROOT/'src'/name for name in FILES)]
    before = {p.name: sha(p) for p in inputs}

    def one(name):
        folder, change = out/re.sub(r'\W+', '_', name), MISTAKES.get(name)
        full, define = PROOFS.get(name, (0, '-DSTRICT_P37' if name == 'BUGS #160' else ''))
        build(folder, full, define, change, PROOF if name in PROOFS else SEARCH)
        begin = time.monotonic()
        subprocess.run(['sby', '-f', '-d', 'run', 'proof.sby'], cwd=folder, capture_output=True, timeout=1800)
        status = (folder/'run/status').read_text().split()[0]
        seconds = round(time.monotonic() - begin, 1)
        right = status == ('PASS' if name in PROOFS else 'FAIL')
        print(f'{name}: {"proven" if status == "PASS" else "found" if status == "FAIL" else status}, {seconds} s'
              f'{"" if right else "  NOT EXPECTED"}', flush=True)
        return dict(status=status, seconds=seconds, right=right)

    names = [n for n in [*PROOFS, 'BUGS #160', *MISTAKES] if not sys.argv[1:] or n in sys.argv[1:]]
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(names, pool.map(one, names)))
    if before != {p.name: sha(p) for p in inputs}:
        raise RuntimeError('inputs changed during the run')
    (out/'result.json').write_text(json.dumps(dict(sha256=before, results=results), indent=2) + '\n')
    if not all(r['right'] for r in results.values()):
        sys.exit('The receiver: NOT as expected')
    if not sys.argv[1:]:
        print(f'The receiver = ARCHITECTURE.md but for BUGS #160: proven; '
              f'{len(MISTAKES)} of {len(MISTAKES)} planted mistakes found')


if __name__ == '__main__':
    main()
