#!/usr/bin/env python3
"""Every lane instruction does what ISA.md says: the lane against a second lane written from the documents.

formal/props/lane_reference.vh runs next to trw_lane with the same inputs. Slots, constants, memory data, input tokens,
RUN, STEP and host writes are free in every clock, so this covers every program. The proof is an induction over one clock
from any state in which the two agree, so it holds for any length of time after a reset. The only conditions: a reset at
the start, and time counts clocks and gives the lane its memory turn every fourth clock (ARCHITECTURE.md R1).

Then one mistake at a time is planted in the real lane, at least one in each instruction. The solver must find each one
starting from a reset. That also shows that the instruction can be reached.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import shutil
import subprocess
import sys
import time

from formal_channels import ROOT, sha
from reference_proof import SOLVER

LANE, ALU, REFERENCE = ROOT/'src/trw_lane.v', ROOT/'src/trw_alu.v', ROOT/'formal/props/lane_reference.vh'
# This rule needs the promise of the channels that a taken token stays taken. scripts/formal_scheduler.py proves it.
OTHER_PROOF = '`TRW_ASSERT(!load_full, "a lane loads an output whose producer is not free (L7, F3)")'
SBY = """[options]
{options}
[engines]
{engine}
[script]
read_verilog -formal -sv {define} trw_lane.v trw_alu.v
prep -top trw_lane -flatten
{lower}
[files]
trw_lane.v
trw_alu.v
trw_defs.vh
trw_assert.vh
"""
PROOF = dict(options='mode prove\ndepth 2', engine=f'smtbmc {SOLVER}', lower='opt -fast', define='')
SEARCH = dict(options='mode bmc\ndepth 13\naigsmt none', engine='abc bmc3', lower='techmap\nopt -fast\nsetundef -anyseq',
              define='-DLANE_SEARCH={clock}')
NO_MISTAKE = dict(PROOF, define='-DLANE_SEARCH=12')     # the form used for the search must accept the real lane
NAMES = ['every instruction', 'search form without a mistake']
A, L = 'alu', 'lane'
MISTAKES = {
    'MOV': (A, '`TRW_OP_MOV:   d = a;', '`TRW_OP_MOV:   d = a ^ 16\'h8000;'),
    'ADD': (A, 'd = a + b;', 'd = a + b + 16\'d1;'),
    'SUB': (A, 'd = a - b;', 'd = b - a;'),
    'AND': (A, 'd = a & b;', 'd = a & ~b;'),
    'OR': (A, 'd = a | b;', 'd = a ^ b;'),
    'XOR': (A, 'd = a ^ b;', 'd = a | b;'),
    'SHL': (A, '`TRW_OP_SHL:   d = shl;', '`TRW_OP_SHL:   d = shr;'),
    'SHR': (A, '`TRW_OP_SHR:   d = shr;', '`TRW_OP_SHR:   d = $signed(a) >>> sh;'),
    'SHOR': (A, 'd = shl | rf;', 'd = shl;'),
    'EXT': (A, "(4'd15 - f[7:4])", "(4'd14 - f[7:4])"),
    'MKCTL': (A, 'd = {f[7:4], a[11:0]};', 'd = {f[3:0], a[11:0]};'),
    'MKCTL tag': (L, '(ex_op == `TRW_OP_MKCTL) ? `TRW_TAG_CTRL', '(ex_op == `TRW_OP_MKCTL) ? ex_ot'),
    'CALL': (L, "acc_addr <= {{(AW-5){1'b0}}, s_imm[4:0]};", "acc_addr <= {{(AW-4){1'b0}}, s_imm[3:0]};"),
    'LDI': (L, "rt_ldi  ? {6'd0, rt_imm}", "rt_ldi  ? {{6{rt_imm[9]}}, rt_imm}"),
    'LDIH': (L, '{rt_imm[5:0], rd_a[9:0]}', '{rt_imm[5:0], 10\'d0}'),
    'BR': (L, '(rt_cond == `TRW_BR_NRZ) && !rz', '(rt_cond == `TRW_BR_NRZ) && rz'),
    'BR offset': (L, '{{(AW-9){rt_boff[8]}}, rt_boff}', "{1'b0, rt_boff[7:0]}"),
    'DJNZ': (L, 'rt_djnz && !alu_r', 'rt_djnz && alu_r'),
    'LD': (L, 'acc_kind <= rt_ldw ? 2\'d1 : 2\'d2;', "acc_kind <= 2'd2;"),
    'LD register': (L, 'ld_rd    <= rt_crd;', 'ld_rd    <= rt_mra;'),
    'ST': (L, 'acc_wd   <= rd_a;', 'acc_wd   <= rd_b;'),
    'OUT': (L, '{rt_otag, rd_b}', '{rt_otag, rd_a}'),
    'OUT waits': (L, '(!st_out || ofree[st_prt])', '(!st_out || ofree[0])'),
    'RET': (L, "`TRW_SYS_RET:   rb    <= 1'b0;", '`TRW_SYS_RET:   ;'),
    'SETST': (L, 'state <= rt_arg[3:0];', 'state <= rt_arg[4:1];'),
    'SETF': (L, "`TRW_SYS_SETF:  if (rt_fi != 2'd3) f[rt_fi] <= 1'b1;", "`TRW_SYS_SETF:  if (rt_fi != 2'd3) f[rt_fi] <= rz;"),
    'CLRF': (L, "`TRW_SYS_CLRF:  if (rt_fi != 2'd3) f[rt_fi] <= 1'b0;", '`TRW_SYS_CLRF:  ;'),
    'TSTF': (L, 'rz <= flags[rt_fi];', 'rz <= !flags[rt_fi];'),
    'CPYF': (L, 'f[rt_fi] <= rz;', 'f[rt_fi] <= !rz;'),
    'GETT': (L, 'w_gett  ? t_lat', 'w_gett  ? time_now'),
    'GETK': (L, 'w_getk  ? k[16*rt_arg[3:2] +: 16]', 'w_getk  ? k[16*rt_arg[1:0] +: 16]'),
    'pending flag': (L, "&& (({1'b0, pend} & fm) == 4'd0);", ';'),
    'urgent rule': (L, 'rt_ok ? first_urgent : first_ready', 'first_ready'),
    'dequeue': (L, 'fire && s_dq && s_a_in && !s_asrc[0]', 'fire && s_a_in && !s_asrc[0]'),
}

# The solver looks for an example in which this routine word is executed. Its number is from the table in ISA.md 5.1.
WORDS = {
    'LDI': '15:12] == 8',
    'LDIH': '15:12] == 9',
    'BR': '15:12] == 10',
    'BR offset': '15:12] == 10',
    'DJNZ': '15:12] == 11',
    'LD': '15:12] == 12',
    'LD register': '15:12] == 12',
    'ST': '15:12] == 13',
    'OUT': '15:12] == 14',
    'RET': "15:8] == 8'hf1",
    'SETST': "15:8] == 8'hf2",
    'SETF': "15:8] == 8'hf3",
    'CLRF': "15:8] == 8'hf4",
    'TSTF': "15:8] == 8'hf5",
    'CPYF': "15:8] == 8'hf6",
    'GETT': "15:8] == 8'hf7",
    'GETK': "15:8] == 8'hf8",
}


def build(folder, change, settings):
    folder.mkdir(parents=True)
    text = {L: LANE.read_text(), A: ALU.read_text()}
    if text[L].count(OTHER_PROOF) != 1:
        raise RuntimeError('the output rule of trw_lane.v has moved')
    text[L] = text[L].replace(OTHER_PROOF, '')
    if change:
        where, old, new = change
        if text[where].count(old) != 1:
            raise RuntimeError(f'planted mistake no longer fits: {old}')
        text[where] = text[where].replace(old, new)
    head, tail = text[L].rsplit('endmodule', 1)
    reference = REFERENCE.read_text()
    slot = change and (change[0] == A or folder.name in ('MKCTL_tag', 'CALL', 'pending_flag', 'dequeue'))
    if settings['define']:                          # one clock only
        before, original = reference.split('    always @* if (z_started) begin : comparison')
        checks, count = re.subn(r'\bassert\(', 'z_ok = z_ok & (', original)
        if count < 20:
            raise RuntimeError('the comparison has moved')
        keep = '' if change else '    always @* if (z_started) begin : proven' + original
        reference = before + keep + "    always @* begin : comparison\n    z_ok = 1'b1;\n    if (z_started) begin" + checks.rstrip() + ' end\n'
    (folder/'trw_lane.v').write_text(head + reference + 'endmodule' + tail)
    (folder/'trw_alu.v').write_text(text[A])
    for name in ('trw_defs.vh', 'trw_assert.vh'):
        shutil.copy(ROOT/'src'/name, folder)
    name = folder.name.replace('_', ' ')
    word = f'z_ex_step && !z_ex_ld && (z_ex_word[{WORDS[name]})' if name in WORDS else "1'b1"
    (folder/'trw_lane.v').write_text((folder/'trw_lane.v').read_text().replace('`LANE_STEP', word))
    (folder/'proof.sby').write_text(SBY.format(**settings).replace('{clock}', '4' if slot else '12'))


def main():
    out = ROOT/'build/formal_lane_reference'
    shutil.rmtree(out, ignore_errors=True)
    before = {p.name: sha(p) for p in (LANE, ALU, REFERENCE)}

    def one(name):
        change = MISTAKES.get(name)
        folder = out/name.replace(' ', '_')
        build(folder, change, SEARCH if change else NO_MISTAKE if name == NAMES[1] else PROOF)
        begin = time.monotonic()
        subprocess.run(['sby', '-f', '-d', 'run', 'proof.sby'], cwd=folder, capture_output=True, timeout=3600)
        status = (folder/'run/status').read_text().split()[0]
        seconds = round(time.monotonic() - begin, 1)
        if status != ('FAIL' if change else 'PASS'):
            raise RuntimeError(f'{name}: {status}')
        print(f'{name}: {"mistake found" if change else "proven"}, {seconds} s', flush=True)
        return dict(status=status, seconds=seconds)

    names = NAMES if sys.argv[1:] == ['proofs'] else [*NAMES, *MISTAKES]
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(names, pool.map(one, names)))
    if before != {p.name: sha(p) for p in (LANE, ALU, REFERENCE)}:
        raise RuntimeError('inputs changed during the run')
    (out/'result.json').write_text(json.dumps(dict(sha256=before, results=results), indent=2) + '\n')
    if not sys.argv[1:]:
        print(f'Lane = ISA.md: proven; {len(MISTAKES)} of {len(MISTAKES)} planted mistakes found')


if __name__ == '__main__':
    main()
