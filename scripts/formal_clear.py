#!/usr/bin/env python3
"""After a clear without a reset (ARCHITECTURE.md §14 H2a) and a load, nothing of the old program is left.

Two copies of the chip have any two pasts: any programs, stopped in any clock. One of them may just come from a reset. From the
halt on, both get the same writes and the same pins. Proven, for any program and any length of time:
  - from the RUN write on, all output pins and all accesses to the memory are the same in every clock,
  - so are the words that the host reads, but for leftovers that say so themselves: the last words of the channels in the
    lane block, HOST_OUT and its tag while HOST_STATUS shows no word, and a memory word before it has been read once.
What the host has to do is in `writes` below: halt, then release the pads and clear IRQ_EN, clear both lanes, then DROPPED and the
ports, the settings of all units after the pads, the owners after the settings, a lane's rule store before it runs, and nothing else
before the RUN write. `follow` checks that tools/host does this for every program in programs/.
The same after a reset (H1): every register and store may hold anything when the power comes on. Two clocks of reset with the same pins, and
both chips are as after a clear, so the rest of the proof goes on from there. It needs nothing but the load of tools/host.
From the reset, or from the release of the pads, on, the pads are the same too, and until the new owners are written they are quiet.
Taken for granted: both copies are in the same clock of the global time, and a program reads only memory words that were loaded or
that it wrote.

How: each register belongs to a group, and a group counts as clean from a certain write on. `relations` says what clean means. It is
almost always "equal". One clock of the chip as a function (`expose -evert-dff`) shows: if everything that is clean is equal now, then it is in
the next clock (an induction, no limit in time). ABC answers for each register alone. The copies are built so that the relation
holds, and the solver also shows that no pair of states is left out by that ("complete").
Then mistakes are planted in the source or in the order of the writes, and the proof must not go through any more.

  python scripts/formal_clear.py [proof | WORDS]     proof: without the planted mistakes, WORDS: only the mistakes with these words in their name
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import sys
import time

from formal_channels import ROOT, sha
from reference_proof import edit

sys.path.insert(0, str(ROOT/'tools'))
OUT = ROOT/'build/formal_clear'
STAND_INS = ROOT/'formal/props/clear_stand_ins.v'
FILES = ['trw_chip.v', 'trw_host.v', 'trw_sync.v', 'trw_fabric.v', 'trw_chan_port.v', 'trw_chan_prod.v', 'trw_pins.v', 'trw_lane.v', 'trw_alu.v',
         'trw_pin_unit.v', 'trw_pin_tx.v', 'trw_pin_rx.v', 'trw_pin_io.v', 'trw_pin_bs.v']
HEADERS = ['trw_defs.vh', 'trw_assert.vh']
CHIP = '''read_verilog -formal -sv stand_ins.v {files}
hierarchy -top trw_chip
proc
flatten
chformal -remove
opt_clean -purge
expose -evert-dff
opt_clean
rename -top chip
write_rtlil chip.il
'''
QUESTIONS = '''read_rtlil {chip}; read_verilog -sv -I{src} z.v; hierarchy -top z; proc; flatten; setundef -zero; opt -full; opt_clean -purge;
techmap; setundef -zero; opt -fast; aigmap; setundef -zero; opt_clean; write_aiger z.aig'''
RESET = 'in a reset'
CASES = {RESET: None, 'before the halt': None, 'during the load': None, 'running, both lanes at work': 0, 'running, lane 0 at rest': 1, 'running, lane 1 at rest': 2,
         'running, both lanes at rest': 3}
# the groups, with their number of parts: clean (1) or not (0)
GROUPS = dict(ctl=1, hp=1, ha=1, irqen=1, irq=1, hq=1, rd=1, hrq=1, lane=2, slots=2, port=9, drop=9, own=16, cfg=4, unit=4)
# registers that both copies share: the input pads behind the synchroniser, the time, and what the host link says
SHARED = r'u_sync\.s1|s|miso|g_lane\[0\]\.u_lane\.(time_now|host_wdata)|u_host\.(u_spi\.wr|u_spi\.wr_addr|rd_req|ra|rd_ack|rd_done)'
WR, WA, WD, SLOT = 'A_u_host_u_spi_wr', 'A_u_host_u_spi_wr_addr', 'A_g_lane_0_u_lane_host_wdata', 'A_g_lane_0_u_lane_time_now[1:0]'
# outputs of the stand-ins for the two stores and the memory. That they stay equal comes from formal_proof_conditions.py
STORES = r'.*\.(slots|kk|cfg|carrier_active|bitsync_active|sample_delta|mem_rdata)'
OWNERS = "16'h0048"                                         # the two host pads: their owner cannot be written
C, L, P, H, T, X, B, U = ('trw_chip.v', 'trw_lane.v', 'trw_chan_port.v', 'trw_host.v', 'trw_pin_tx.v', 'trw_pin_rx.v', 'trw_pin_bs.v', 'trw_pin_unit.v')
MISTAKES = {                                                # name -> (file, old, new), or the name of a rule that the host breaks
    'BUGS #200 again: an inactive unit loads the word that waits': (B, 'assign rx_load = live && rx_free', 'assign rx_load = rx_free'),
    'BUGS #203 again: the pads are not released before the settings': 'pads before the settings',
    'BUGS #157 again: the lanes are not cleared': 'lanes cleared',
    'the ports are written before the lanes are cleared': 'lanes before the ports',
    'IRQ_EN is not cleared': 'IRQ_EN cleared',
    'RUN bit 15 does not make the units inactive': (H, '(live && !wd[`TRW_HA_RUN_LIVE_BIT])', 'live'),
    'lane clear: a pending flag stays': (L, '            pend      <= 3\'d0;\n', ''),
    'lane clear: a pending memory access stays': (L, '            acc_v     <= 1\'b0;\n            acc_kind', '            acc_kind'),
    'lane clear: a reservation stays': (L, '            resv      <= 2\'d0;\n', ''),
    'lane clear: RZ stays': (L, '            rz        <= 1\'b0;\n', ''),
    'a port write shows the old word': (P, 'last_seq <= w_seq;', 'last_seq <= !w_seq;'),
    'a port write keeps the old position': (P, 'last_seq <= w_seq;', 'last_seq <= last_seq;'),
    'only an even number of lost words is cleared': (P, "pending_clear ? 8'd0 : count_base", "(pending_clear && !count_base[0]) ? 8'd0 : count_base"),
    'a sender with an old word never gets free': (L, 'assign ofree[1] = !resv[1] && (!out_valid[1] || out_all_taken[1]);', 'assign ofree[1] = !resv[1] && !out_valid[1];'),
    'a rule looks at a word that is not there': (L, 'wire in_ok   = !a_in || (h_av &&', 'wire in_ok   = !a_in || ((h_av || te) &&'),
    'settings write: the receiver goes on inside a word': (X, 'fph <= 1\'b0;  ftaint <= 1\'b0;\n            fo_v', 'ftaint <= 1\'b0;\n            fo_v'),
    'settings write: LATE stays': (U, "            late    <= 1'b0;\n", ''),
    'settings write: the sender keeps its bits': (T, "p_act <= 1'b0;  bt <= {BW{1'b0}};", "bt <= {BW{1'b0}};"),
    'reset: a missed word is still counted': (P, 'unread <= rst_n && tap', 'unread <= tap'),
    'reset: the units stay active': (H, "            live   <= 1'b0;\n", ''),
    'reset: a pad keeps its owner': ('trw_pins.v', "own <= {16{3'd7}};", "own <= {own[2:0], {15{3'd7}}};"),
    'reset: a lane keeps its pending flags': (L, 'if (!rst_n || clear) begin', "if (!rst_n) begin regs <= 64'd0; end else if (clear) begin"),
    'reset: the sequence bit of a sender stays': ('trw_chan_prod.v', "                    seq   <= 1'b0;\n", ''),
    'reset: the host link stays inside a word': ('trw_spi.v', "cnt <= 4'd0;  is_wr <= 1'b0;", "is_wr <= 1'b0;"),
    'an old memory access of the host stays': (H, 'end else if (mem_en || (hp_v && hp_we && (|run)))', 'end else if (hp_v && hp_we && (|run))'),
}


def tool(command, folder, limit=600):
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=limit)


def build_chip(folder, mistake=None):
    """chip.il, and power.il for the reset, with the host link itself in place of its stand-in"""
    folder.mkdir(parents=True)
    for file in FILES + HEADERS + ['trw_spi.v']:
        shutil.copy(ROOT/'src'/file, folder)
    stand_ins = STAND_INS.read_text()
    (folder/'stand_ins.v').write_text(stand_ins)
    (folder/'stand_ins_power.v').write_text(re.sub(r'module trw_spi\(.*?endmodule\n', '', stand_ins, flags=re.S))
    if mistake:
        edit(folder/mistake[0], *mistake[1:])
    chip = CHIP.format(files=' '.join(FILES))
    (folder/'chip.ys').write_text(chip)
    (folder/'power.ys').write_text(chip.replace('stand_ins.v', 'stand_ins_power.v trw_spi.v').replace('chip.il', 'power.il'))
    for script in ('chip.ys', 'power.ys'):
        run = tool(['yosys', '-q', script], folder)
        if run.returncode:
            raise RuntimeError(run.stderr[-2000:])


def senders():
    """port -> its senders in SEL order, as the generated fabric connects them"""
    found = re.findall(r'\.src_seq \(\{(.*?)\}\)', (ROOT/'src/trw_fabric.v').read_text())
    return {port: [int(n) for n in reversed(re.findall(r'p_seq\[(\d+)\]', text))] for port, text in enumerate(found)}


def group(name):
    """The group of a register, or None if `relations` has a line of its own for it."""
    lane, unit, port = (re.match(p, name) for p in (r'g_lane\[(\d)\]\.(.*)', r'g_unit\[(\d)\]\.(.*)', r'u_fab\.u_c(\d)\.(.*)'))
    if name in ('run', 'step') or name.endswith(('.live', '.restart')):
        return 'ctl'
    if name.endswith('.mem_rdata'):
        return 'ALL'                                        # the memory: see "taken for granted"
    if lane and lane[2] not in ('ov', 'os', 'ot', 'u_lane.a_lat', 'u_lane.a_tag'):
        return f'slots[{lane[1]}]' if lane[2] in ('slots', 'kk') else f'lane[{lane[1]}]'
    if unit and not unit[2].startswith('u_prod'):
        return f'cfg[{unit[1]}]' if unit[2] in ('cfg', 'carrier_active', 'bitsync_active', 'sample_delta') else f'unit[{unit[1]}]'
    if port and port[2] not in ('count_base', 'unread', 'pending_clear', 'last_seq'):
        return f'port[{port[1]}]'
    return {'u_host.hp_v': 'hp', 'u_host.h_await': 'ha', 'u_host.h_rq': 'hrq', 'u_host.hout_avail_q': 'hq', 'u_host.out_pend': 'rd', 'u_host.st_av': 'rd',
            'u_host.st_seen': 'rd', 'u_host.irq_en': 'irqen', 'irq': 'irq'}.get(name)


class Harness:
    def __init__(self, chip, case, broken=None, complete=True):
        self.reset = case == RESET
        self.complete = complete and not self.reset         # there: P and Q themselves, any two states
        self.case, self.rest, self.broken = list(CASES).index(case) - 1, CASES[case], broken
        self.running = self.rest is not None
        self.source = senders()
        self.width = {}
        for wire in re.finditer(r'^  wire (.*?)input \d+ \\(\S+)\.q$', chip.read_text(), re.M):
            width = re.search(r'width (\d+)', wire[1])
            self.width[wire[2]] = int(width[1]) if width else 1
        self.id = {n: re.sub(r'\W+', '_', n) for n in self.width}
        self.live = next(n for n in self.width if n.endswith('.live'))
        self.told = [n for n in self.width if n.startswith('u_sram') or n.endswith('.told')]
        loose = [n for n in self.width if not re.fullmatch(SHARED, n) and not (self.reset and n.startswith('u_host.u_spi.')) and n not in self.told and not group(n) and not re.search(
            r'(\.(ov|os|ot|a_lat|a_tag|valid|seq|tok|count_base|unread|pending_clear|last_seq)|^h_(we|addr|wd)|^u_pins\.own)$', n)]
        if loose or len(set(self.id.values())) != len(self.id):
            raise RuntimeError(f'registers without a rule: {loose}')

    def g(self, name, prefix='g_'):
        return {'g_': 'all', 'n_': 'all_n'}[prefix] if name == 'ALL' else prefix + name

    # ---- what clean means
    def used(self, c, lane, name):
        """EXEC looks at the word or tag that was latched for it."""
        r = f'{c}_g_lane_{lane}_u_lane_'
        word = f'{r}ex_asrc == `TRW_ASRC_I0 || {r}ex_asrc == `TRW_ASRC_I1'
        return f'({r}ex_slot && ({word}))' if name == 'a_tag' else f'({r}ex_rt || ({r}ex_slot && ({word} || {r}ex_asrc == `TRW_ASRC_TIME)))'

    def relations(self, a, b, g):
        """(what, when, what then holds) for two states a and b. The same text for now (g_) and for the next clock (n_)."""
        every = self.g('ALL', g)
        out = [(n, self.g(group(n), g), f'{a}_{i} == {b}_{i}') for n, i in self.id.items() if group(n) and n not in self.told and not re.fullmatch(SHARED, n)]
        for k in (0, 1):
            for name in ('a_lat', 'a_tag'):
                out.append((f'lane {k}: {name}', f'{g}lane[{k}]', f'!{self.used(a, k, name)} || {a}_g_lane_{k}_u_lane_{name} == {b}_g_lane_{k}_u_lane_{name}'))
        for p in self.source:                               # both or neither have a word to read, and it is the same word
            r = f'_u_fab_u_c{p}_'
            out.append((f'port {p}: word to read', f'{g}port[{p}]', f'{a}un{p} == {b}un{p} && (!{a}un{p} || {a}{r}select_mask == 0 || '
                        f'({a}va{p} && {b}va{p} && {a}tk{p} == {b}tk{p}))'))
            out.append((f'port {p}: lost words', f'{g}drop[{p}]', f'{{{a}{r}pending_clear, {a}mi{p}}} == {{{b}{r}pending_clear, {b}mi{p}}} && '
                        f'(({a}{r}pending_clear && !{a}mi{p}) || {a}{r}count_base == {b}{r}count_base)'))
        out.append(('memory access of the host', f'{g}hp', f'!{a}_u_host_hp_v || {{{a}_h_we, {a}_h_addr, {a}_h_wd}} == {{{b}_h_we, {b}_h_addr, {b}_h_wd}}'))
        for i in range(16):
            out.append((f'owner of pad {i + 8}', f'{g}own[{i}]' if i not in (3, 6) else "1'b1", f'{a}_u_pins_own[{3*i} +: 3] == {b}_u_pins_own[{3*i} +: 3]'))
        for c in (a, b):                                    # and what is true for each copy alone
            out.append((f'{c}: the host pads have no owner', "1'b1", f"{{{c}_u_pins_own[11:9], {c}_u_pins_own[20:18]}} == 6'o77"))
            out.append((f'{c}: stopped during the load', f'{g}ctl && !{every}', f'!(|{{{c}_run, {c}_step, {c}_{self.id[self.live]}}})'))
            out.append((f'{c}: no interrupt during the load', f'{g}irqen && !{every}', f'{c}_u_host_irq_en == 0'))
            out += [(f'{c}: pad {i + 8} is free during the settings', f'{g}own[{i}] && !(&{g}unit)', f"{c}_u_pins_own[{3*i} +: 3] == 3'd7") for i in range(16)]
            for p, source in self.source.items():
                out.append((f'{c}: port {p} decodes SEL', f'{g}port[{p}]',
                            f"{c}_u_fab_u_c{p}_select_mask == ((16'd1 << {c}_u_fab_u_c{p}_sel) & 16'd{(1 << len(source)) - 1})"))
            for k in (0, 1):
                r = f'{c}_g_lane_{k}_'
                quiet = ', '.join(r + s for s in ('u_lane_ex_slot', 'u_lane_ex_rt', 'u_lane_ret', 'u_lane_rb', 'rir_v', 'u_lane_acc_v', 'u_lane_resv'))
                out.append((f'{c}: lane {k} does nothing before it runs', f'{g}lane[{k}] && !({every} && {g}slots[{k}])', f'!(|{{{quiet}}})'))
                out.append((f'{c}: lane {k} runs with a loaded rule store only', f'{g}ctl && !{g}slots[{k}]', f'!{c}_run[{k}] && !{c}_step[{k}]'))
                out.append((f'{c}: lane {k} has one step in EXEC', f'{g}lane[{k}]',
                            f'!({r}u_lane_ex_slot && {r}u_lane_ex_rt) && (!{r}u_lane_ex_ld || {r}u_lane_ex_rt)'))
        return out

    # ---- two copies for which this holds. P_ and Q_ are any values
    def first(self, n):
        i, lane = self.id[n], re.match(r'g_lane\[(\d)\]\.(?:u_lane\.)?(\w+)$', n)
        value = f'P_{i}'
        if self.reset:
            return value
        if n in ('run', 'step'):
            value = f'{value} & g_slots' if self.running else f'g_ctl ? 0 : {value}'
        elif n == self.live and not self.running:
            value = f'g_ctl ? 0 : {value}'
        elif n == 'u_host.irq_en' and not self.running:
            value = f'g_irqen ? 0 : {value}'
        elif n == 'u_pins.own':
            value = '{' + ', '.join(f"(g_own[{k}] && !(&g_unit)) ? 3'd7 : {value}[{3*k} +: 3]" if k not in (3, 6) else "3'd7" for k in reversed(range(16))) + '}'
        elif n.endswith('.select_mask'):
            value = f"g_port[{n[9]}] ? (16'd1 << A_u_fab_u_c{n[9]}_sel) : {value}"
        elif n.endswith(('.valid', '.ov')):
            value = f'{value} | {self.of_sender(n, "held[{}]")}'
        elif lane and lane[2] in ('ex_slot', 'ex_rt', 'ex_ld', 'ret', 'rb', 'rir_v', 'acc_v', 'resv'):
            k, other = lane[1], f'A_g_lane_{lane[1]}_u_lane_'
            if self.running and lane[2] in ('ex_slot', 'ex_rt'):
                value = '0' if self.rest >> int(k) & 1 else f'g_slots[{k}] && ' + (value if lane[2] == 'ex_slot' else f'!{other}ex_slot')
            else:
                value = f'(g_lane[{k}] && !(all && g_slots[{k}])) ? 0 : ' + {'ex_rt': f'({value} && !(g_lane[{k}] && {other}ex_slot))'}.get(lane[2], value)
                if lane[2] == 'ex_ld':
                    value = f'(g_lane[{k}] && !{other}ex_rt) ? 0 : {value}'
        return value

    def second(self, n):
        i, port, lane = self.id[n], re.match(r'u_fab\.u_c(\d)\.(\w+)$', n), re.match(r'g_lane\[(\d)\]\.u_lane\.(a_lat|a_tag)$', n)
        a, q = f'A_{i}', f'Q_{i}'
        if self.reset:
            return q
        if re.fullmatch(SHARED, n):
            return a
        if n in self.told:
            return q
        if group(n):
            return f'{self.g(group(n))} ? {a} : {q}'
        if lane:
            k, r = lane[1], f'A_g_lane_{lane[1]}_u_lane_'
            if self.running:                                # simpler for the solver, and the same
                if self.rest >> int(k) & 1:
                    return q
                if lane[2] == 'a_lat':
                    return f'({r}ex_slot && !{self.used("A", k, "a_lat")}) ? {q} : {a}'
            return f'(g_lane[{k}] && {self.used("A", k, lane[2])}) ? {a} : {q}'
        if port:
            p, r = port[1], f'A_u_fab_u_c{port[1]}_'
            seq = f'|(Bs{p} & B_u_fab_u_c{p}_select_mask)'  # of its sender. Two registers say what `un` and `mi` are: see views()
            free, some = f'(Q_{self.id[f"u_fab.u_c{p}.last_seq"]} != {seq})', f'(!g_port[{p}] || Aun{p})'
            unread = f'Q_{self.id[f"u_fab.u_c{p}.unread"]}'
            behind = f'(g_port[{p}] && (g_drop[{p}] || !{unread})) ? Aun{p} : ({free} && {some})'
            return {'last_seq': f'{seq} ^ ((g_drop[{p}] && Ami{p}) ? 1\'b0 : ({behind}))',
                    'unread': f'g_drop[{p}] ? (Ami{p} || ({unread} && (g_port[{p}] ? Aun{p} : {free}))) : ({unread} && {some})',
                    'count_base': f'(g_drop[{p}] && !({r}pending_clear && !Ami{p})) ? {a} : {q}'}.get(port[2], f'g_drop[{p}] ? {a} : {q}')
        if n in ('h_we', 'h_addr', 'h_wd'):
            return f'(g_hp && A_u_host_hp_v) ? {a} : {q}'
        if n == 'u_pins.own':
            return '{' + ', '.join(f'g_own[{k}] ? {a}[{3*k} +: 3] : ' + (f'((g_own[{k}] && !(&g_unit)) ? 3\'d7 : {q}[{3*k} +: 3])' if k not in (3, 6) else "3'd7")
                                   for k in reversed(range(16))) + '}'
        if n.endswith(('.valid', '.ov')):
            return f'{q} | {self.of_sender(n, "held[{}]")}'
        if n.endswith(('.tok', '.ot')):
            which = self.numbers(n)
            return '{' + ', '.join(f'held[{j}] ? {a}[{18*k} +: 18] : {q}[{18*k} +: 18]' for k, j in reversed(list(enumerate(which)))) + '}'
        return q                                            # the sequence bits

    @staticmethod
    def numbers(n):
        """The senders of the fabric that a register belongs to: units 0-3, then two for each lane, then HOST_IN."""
        return [8] if n.startswith('u_hin') else [4 + 2*int(n[7]), 5 + 2*int(n[7])] if n.startswith('g_lane') else [int(n[7])]

    def of_sender(self, n, text):
        return '{' + ', '.join(text.format(j) for j in reversed(self.numbers(n))) + '}'

    def views(self, c):
        """What the ports of copy c see: a word to read (un), if its sender ever sent one (va), the word (tk), and if it just missed one (mi)."""
        out = []
        for name, lane, width in (('valid', 'ov', 1), ('seq', 'os', 1), ('tok', 'ot', 18)):
            parts = [f'u_hin.{name}', f'g_lane[1].{lane}', f'g_lane[0].{lane}'] + [f'g_unit[{u}].u_prod.{name}' for u in (3, 2, 1, 0)]
            out.append(f'wire [{9*width - 1}:0] {c}_p_{name} = {{' + ', '.join(f'{c}_{self.id[p]}' for p in parts) + '};')
        for p, source in self.source.items():
            r, top = f'{c}_u_fab_u_c{p}_', len(source) - 1
            pick = {name: '{' + ', '.join(f'{c}_p_{name}[{s}]' for s in reversed(source)) + '}' for name in ('valid', 'seq')}
            out.append(f'wire [{top}:0] {c}v{p} = {pick["valid"]}, {c}s{p} = {pick["seq"]};')
            seq = f'|({c}s{p} & {r}select_mask)'
            out.append(f'wire {c}un{p} = {r}last_seq != {seq} || {r}unread, {c}mi{p} = {r}unread && {r}last_seq == {seq}, {c}va{p} = |({c}v{p} & {r}select_mask);')
            out.append(f'wire [17:0] {c}tk{p} = ' + ' | '.join(f'({{18{{{r}select_mask[{k}]}}}} & {c}_p_tok[{18*s} +: 18])' for k, s in enumerate(source)) + ';')
        return out

    # ---- which write makes which group clean, and what the host must not do before
    def writes(self):
        skip = lambda rule, text: "1'b1" if self.broken == rule else text
        pads = skip('pads before the settings', f'&(g_own | {OWNERS})')
        lanes = skip('lanes before the ports', '&g_lane')
        first = dict(                                       # a group can only be clean after these
            hp='g_ctl', ha='g_hp', irqen='g_ctl', irq='g_irqen', hq='g_port[8]', rd='g_hq', hrq='all', lane='g_ctl', slots='g_ctl', port=f'g_ctl && {lanes}',
            drop=f'g_ctl && {lanes}', own='g_ctl', cfg=f'g_ctl && {pads} && g_irq', unit='g_ctl')
        at = lambda base, size: f'({WR} && ({WA} - `TRW_HA_{base}) < {size})'
        off = lambda base: f'({WA} - `TRW_HA_{base})'
        event = dict(
            ctl=f'{WR} && {WA} == `TRW_HA_RUN && {WD}[1:0] == 0 && {WD}[15]', hp=f"{SLOT} == 2'd3", ha='g_hp',
            irqen=skip('IRQ_EN cleared', f'{WR} && {WA} == `TRW_HA_IRQ_EN && {WD}[10:0] == 0'), irq='g_irqen', hq='g_port[8]', rd='g_hq && A_s[4]',
            hrq='all && A_u_host_h_await', lane=skip('lanes cleared', f'{{2{{{WR}}}}} & {{{off("LANES")} == 37, {off("LANES")} == 5}}').replace("1'b1", "2'b11"),
            slots=f'{{2{{last_slot && {at("SLOTS", 1024)}}}}} & (2\'d1 << o_slot[9:8])', port=f'{at("PORTS", 9)} ? 9\'d1 << o_port[3:0] : 9\'d0',
            drop=f'{at("DROPPED", 9)} ? 9\'d1 << o_drop[3:0] : 9\'d0', own=f'({at("OWNERS", 16)} && {WD}[2:0] == 7) ? 16\'d1 << o_own[3:0] : 16\'d0',
            cfg=f'(last_word && {at("PIN_CFG", 128)} && o_cfg[4:0] < `TRW_PC_WORDS) ? 4\'d1 << o_cfg[6:5] : 4\'d0',
            unit='g_cfg & {' + ', '.join(f'A_g_unit_{u}_restart' for u in (3, 2, 1, 0)) + '}')
        lines = [f'wire [15:0] o_slot = {off("SLOTS")}, o_port = {off("PORTS")}, o_drop = {off("DROPPED")}, o_own = {off("OWNERS")}, o_cfg = {off("PIN_CFG")};']
        for name, width in GROUPS.items():
            allowed = f' & {{{width}{{{first[name]}}}}}' if name in first else ''
            lines.append(f'wire [{width - 1}:0] n_{name} = g_{name} | (({event[name]}){allowed});')
        if self.reset:                                      # what is clean after one clock of it
            lines = [f'wire [{w - 1}:0] n_{g} = {{{w}{{1\'b{int(g not in ("cfg", "unit", "slots", "hrq"))}}}}};' for g, w in GROUPS.items()]
        whole = lambda g: ' && '.join(f'&{g}{n}' if n != 'own' else f'&({g}own | {OWNERS})' for n in GROUPS if n not in ('slots', 'hrq'))
        rules = {
            'RUN and STEP only when everything is clean, and only lanes with a loaded rule store':
                f'!({WR} && {WA} <= `TRW_HA_STEP && {WD}[1:0] != 0) || (all && !({WD}[1:0] & ~g_slots))',
            'IRQ_EN stays 0 until then': f'all || !({WR} && {WA} == `TRW_HA_IRQ_EN) || {WD}[10:0] == 0',
            'no word to HOST_IN until then': f'all || !{at("HOST_IN", 4)}',
            'the host does not read until then': 'all || !(A_u_host_rd_ack || A_u_host_rd_done)',
            'new owners after the settings of all units': f'all || &g_unit || !{at("OWNERS", 16)} || {WD}[2:0] == 7'}
        if self.reset:
            rules = {}
        order = [(f'{name} after what it builds on', f'!(|G_{name}) || ({text})') for name, text in first.items()] + [('slots, cfg: units after their settings', '!(G_unit & ~G_cfg)')]
        return lines, whole, rules, order, first

    def text(self):
        lines, whole, rules, order, first = self.writes()
        o = ['`default_nettype none', '`include "trw_defs.vh"', 'module z(input wire [7:0] ui_in, uio_in, input wire last_word, last_slot,']
        o += [f'input wire [{w - 1}:0] f_{g},' for g, w in GROUPS.items()]
        o += [f'input wire [{w - 1}:0] P_{self.id[n]}, Q_{self.id[n]},' for n, w in self.width.items()]
        o += ['output wire [@@-1:0] bad, output wire possible);', 'wire all, all_n; wire [8:0] held;']
        for g, w in GROUPS.items():                         # the groups in this case
            value = f'f_{g}'
            if self.case <= 0 or (self.case == 1 and g == 'hrq'):
                value = '0'
            elif g == 'ctl' or (self.running and g not in ('slots', 'hrq', 'own')):
                value = f'{{{w}{{1\'b1}}}}'
            elif self.running and g == 'own':
                value = f'f_own | ~{OWNERS}'
            elif g in first:
                value = f'f_{g} & {{{w}{{{first[g]}}}}}' + (' & g_cfg' if g == 'unit' else '')
            o.append(f'wire [{w - 1}:0] g_{g} = {value};')
        o.append(f"assign all = 1'b{int(self.running)};")
        o += lines + [f'assign all_n = {whole("n_")};']
        ports = {c: [] for c in 'AB'}
        for n, w in self.width.items():
            i = self.id[n]
            o.append(f'wire [{w - 1}:0] A_{i} = {self.first(n)}; wire [{w - 1}:0] B_{i} = {self.second(n)}; wire [{w - 1}:0] Ad_{i}, Bd_{i};')
            for c in 'AB':
                ports[c] += [f'.\\{n}.q ({c}_{i})', f'.\\{n}.d ({c}d_{i})']
        for c in 'AB':
            o.append(f"wire [7:0] uo_{c}, uio_{c}, oe_{c}; chip {c}(.clk(1'b0), .rst_n(1'b{int(not self.reset)}), .ena(1'b1), .ui_in(ui_in), .uio_in(uio_in), "
                     f".uo_out(uo_{c}), .uio_out(uio_{c}), .uio_oe(oe_{c}), {', '.join(ports[c])});")
        for c in ('A', 'B', 'Ad', 'Bd', 'P', 'Q'):
            o += self.views(c)
        held = [f'({{9{{g_port[{p}] && Aun{p}}}}} & {{' + ', '.join(f'A_u_fab_u_c{p}_select_mask[{s.index(j)}]' if j in s else "1'b0" for j in reversed(range(9))) + '})'
                for p, s in self.source.items()]
        o.append('assign held = ' + ' | '.join(held) + ';')
        o.append('wire ok = ' + ' && '.join(["1'b1", *(f'({r})' for r in rules.values())]) + ('' if self.running or self.reset else f' && !(g_ctl && {whole("g_")})') + ';')
        # 1. the relation holds in the next clock
        goals = [(name, f'ok && ({when}) && !({then})') for name, when, then in self.relations('Ad', 'Bd', 'n_') if not re.fullmatch(STORES, name)]
        goals += [(name, 'ok && !(' + re.sub(r'\b[Gg]_', 'n_', text).replace('all', 'all_n') + ')') for name, text in order]
        if self.reset:                                      # what both copies share from then on. The second clock brings s, the pins two clocks ago
            goals += [(f'the same: {n}', f'Ad_{i} != Bd_{i}') for n, i in self.id.items() if (re.fullmatch(SHARED, n) or n.startswith('u_host.u_spi.')) and n != 's']
            goals.append(('s follows s1', 'Ad_s != A_u_sync_s1 || Bd_s != B_u_sync_s1'))
        if self.case == 1:
            owned = f'ok && &(g_own | {OWNERS}) && g_irq'
            goals += [('SEEN: pads during the load', f'{owned} && {{uo_A, uio_A, oe_A}} != {{uo_B, uio_B, oe_B}}'),
                      ('SEEN: quiet pads before the settings are written', f"{owned} && !(&g_unit) && (oe_A != 0 || (uo_A & ~8'h48) != 0)")]
        # 2. what can be seen while the program runs
        if self.running:
            ra, s = 'A_u_host_ra', '_u_sram_t_'
            old = f'({ra} >= `TRW_HA_LANES && {ra} < `TRW_HA_LANES + 64 && {ra}[4:0] >= 9 && {ra}[4:0] <= 17) || ' \
                  f'({ra} >= `TRW_HA_HOST_STATUS && {ra} <= `TRW_HA_HOST_OUT && !(Aun8 && A_u_fab_u_c8_en)) || ({ra} >= `TRW_HA_SRAM && !g_hrq)'
            goals += [('SEEN: uo pads', 'ok && uo_A != uo_B'), ('SEEN: uio pads', 'ok && {uio_A, oe_A} != {uio_B, oe_B}'),
                      ('SEEN: memory accesses', f'ok && (Ad{s}en != Bd{s}en || (Ad{s}en && {{Ad{s}we, Ad{s}addr}} != {{Bd{s}we, Bd{s}addr}}) || '
                       f'(Ad{s}en && Ad{s}we && Ad{s}wd != Bd{s}wd))'), ('SEEN: host reads', f'ok && !({old}) && Ad_u_host_u_spi_told != Bd_u_host_u_spi_told')]
        # 3. no pair of states with this relation is left out: P and Q themselves come out of `first` and `second`
        o.append("wire here;")
        if self.complete:
            goals += self.completeness(o, first)
        else:
            o.append("assign here = 1'b1;")
        o += [f'assign bad[{k}] = {text};   // {name}' for k, (name, text) in enumerate(goals)]
        possible = 'A_u_pins_own != B_u_pins_own && A_run != B_run' if self.reset else 'all_n' if self.case else 'n_ctl'
        o += [f'assign possible = ok && here && {possible};', 'endmodule']
        return '\n'.join(o).replace('@@', str(len(goals))), [name for name, _ in goals]

    def completeness(self, o, first):
        goals = []
        # (a register that is only "equal when clean" needs no more than its own line of the relation)
        now = {name: f'(!({when}) || ({then}))' for name, when, then in self.relations('P', 'Q', 'g_')}
        plain = {n for n in self.id if n in now and self.first(n) == f'P_{self.id[n]}'}
        o.append('wire related = ' + ' && '.join(text for name, text in now.items() if name not in plain) + ';')
        here = [f'P_g_lane_{k}_u_lane_ex_slot | P_g_lane_{k}_u_lane_ex_rt' if not self.rest >> k & 1 else f'!(P_g_lane_{k}_u_lane_ex_slot | P_g_lane_{k}_u_lane_ex_rt)'
                for k in (0, 1)] if self.running else []
        o.append('assign here = related' + ''.join(f' && ({h})' for h in here) + ';')
        for n, i in self.id.items():
            same = f'A_{i} == P_{i}' + ('' if re.fullmatch(SHARED, n) or n in self.told else f' && B_{i} == Q_{i}')
            goals.append((f'complete: {n}', f'{now[n] if n in plain else "here"} && !({same})'))
        for g in first:
            if not self.running and self.case == 1 and g != 'hrq':
                goals.append((f'complete: group {g}', f'&{{{", ".join(self.ordered(first))}}} && g_{g} != f_{g}'))
        return goals

    @staticmethod
    def ordered(first):
        """The same order of the groups, said of the free values f_."""
        free = lambda text: re.sub(r'\bg_', 'f_', text).replace('f_ctl', "1'b1")
        return [f'(!(|f_{g}) || ({free(text)}))' for g, text in first.items() if g != 'hrq'] + ['!(|(f_unit & ~f_cfg))']


def answers(folder, names, jobs):
    """ABC merges what is the same in both copies. What is left is answered by SAT, each output alone."""
    tool(['yosys-abc', '-c', '&r z.aig; &fraig -C 2000; &w f.aig'], folder)
    with open(folder/'f.aig', 'rb') as file:
        head = file.readline().split()
        for _ in range(int(head[3])):
            file.readline()
        literals = [int(file.readline()) for _ in range(int(head[4]))]
    assert len(literals) == len(names) + 1, 'one output for each question, and `possible`'

    def ask(k):
        said = tool(['yosys-abc', '-c', f'read f.aig; cone -O {k}; strash; fraig; sat -C 5000000'], folder).stdout
        return 'proven' if 'UNSATISFIABLE' in said else 'NOT TRUE' if 'SATISFIABLE' in said else 'NO ANSWER'
    left = [k for k, literal in enumerate(literals) if literal]
    with ThreadPoolExecutor(jobs) as pool:
        said = dict(zip(left, pool.map(ask, left)))
    if said.get(len(names)) != 'NOT TRUE':
        raise RuntimeError(f'{folder}: this case is not possible at all, so nothing is proven')
    return {name: said.get(k, 'proven') for k, name in enumerate(names)}


def prove(out, case, broken=None, jobs=3, complete=True):
    folder = out/re.sub(r'\W+', '_', case)
    folder.mkdir()
    text, names = Harness(out/('power.il' if case == RESET else 'chip.il'), case, broken, complete).text()
    (folder/'z.v').write_text(text)
    run = tool(['yosys', '-q', '-p', QUESTIONS.format(chip='../power.il' if case == RESET else '../chip.il', src='..')], folder)
    if run.returncode:
        raise RuntimeError(run.stderr[-2000:])
    return answers(folder, names, jobs)


def follow():
    """Do tools/host's clear and load, and its load after a reset, keep to `writes`, for every program? Returns the number of programs."""
    from host.host import HM, clear_sequence, load_sequence
    from tripc.compiler import compile_file
    paths = sorted((ROOT/'programs').glob('*.trw'))
    for path, reset in [(path, reset) for path in paths for reset in (False, True)]:
        singles = [(a + k, w) for a, words in ([] if reset else clear_sequence()) + load_sequence(compile_file(path)[0]) for k, w in enumerate(words)]
        clean = {'ctl': reset, 'irq': reset, 'lane': set(), 'own': set(), 'cfg': {}, 'port': set(), 'drop': set(), 'slots': {}}
        if reset:                                           # the reset cleans these, see the first case of the proof
            clean.update(lane={HM['lanes'] + 5, HM['lanes'] + 37}, own={HM['owners'] + i for i in range(16) if i not in (3, 6)},
                         port={HM['ports'] + i for i in range(9)}, drop={HM['dropped'] + i for i in range(9)})
        everything = lambda: clean['irq'] and len(clean['lane']) == 2 and len(clean['own']) == 14 and all(len(clean['cfg'].get(u, ())) == 22 for u in range(4)) and \
            len(clean['port']) == 9 and len(clean['drop']) == 9
        for a, w in singles:
            where = f'{path.name}{" after a reset" if reset else ""}: {a:#06x} <- {w:#06x}'
            settings = all(len(clean['cfg'].get(u, ())) == 22 for u in range(4))
            if a == HM['run'] and w == 0x8000:
                clean['ctl'] = True
            elif a == HM['run'] and w & 3:
                assert everything() and all(len(clean['slots'].get(k, ())) == 52 for k in (0, 1) if w >> k & 1), where
            elif a == HM['run']:
                assert clean['ctl'], where
            elif a == HM['irq_en']:
                assert clean['ctl'] and w == 0, where
                clean['irq'] = True
            elif HM['owners'] <= a < HM['owners'] + 16:
                assert clean['ctl'] and (w == 7 or settings), where
                if w == 7 and a - HM['owners'] not in (3, 6):
                    clean['own'].add(a)
            elif HM['pin_cfg'] <= a < HM['pin_cfg'] + 128:
                assert clean['irq'] and len(clean['own']) == 14, where
                clean['cfg'].setdefault((a - HM['pin_cfg']) >> 5, set()).add(a)
            elif a in (HM['lanes'] + 5, HM['lanes'] + 37):
                assert clean['ctl'], where
                clean['lane'].add(a)
            elif HM['ports'] <= a < HM['ports'] + 9 or HM['dropped'] <= a < HM['dropped'] + 9:
                assert len(clean['lane']) == 2, where
                clean['port' if a < HM['dropped'] else 'drop'].add(a)
            elif HM['slots'] <= a < HM['slots'] + 1024:
                assert clean['ctl'], where
                clean['slots'].setdefault((a - HM['slots']) >> 8, set()).add(a)
            else:                                           # registers of a halted lane, and the memory
                assert clean['ctl'] and (HM['lanes'] <= a < HM['lanes'] + 64 or HM['sram'] <= a < HM['sram'] + 512), where
    return len(paths)


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    inputs = [STAND_INS, *(ROOT/'src'/f for f in FILES + HEADERS + ['trw_spi.v']), ROOT/'tools/host/host.py']
    before, begin = {p.name: sha(p) for p in inputs}, time.monotonic()
    print(f'the clear and load of tools/host, and its load after a reset, keep to the order of the proof: {follow()} programs', flush=True)
    build_chip(OUT/'proof')
    with ThreadPoolExecutor(3) as pool:
        results = dict(zip(CASES, pool.map(lambda case: prove(OUT/'proof', case), CASES)))
    good = True
    for case, said in results.items():
        wrong = {n: a for n, a in said.items() if a != 'proven'}
        good &= not wrong
        print(f'{case}: {len(said) - len(wrong)} of {len(said)} proven' + ''.join(f'\n  {a}: {n}' for n, a in list(wrong.items())[:20]), flush=True)
    found = {}
    words = ' '.join(sys.argv[1:])
    chosen = {name: mistake for name, mistake in MISTAKES.items() if words in name}
    if words not in ('', 'proof') and not chosen:
        sys.exit(f'no mistake with this name: {words}')
    if good and words != 'proof':
        def one(item):
            number, (name, mistake) = item
            out = OUT/f'mistake{number}'
            build_chip(out, None if isinstance(mistake, str) else mistake)
            for case in sorted(CASES, key=lambda c: (c != RESET) if name.startswith('reset') else (c != 'during the load')):    # most show there
                wrong = [n for n, a in prove(out, case, mistake if isinstance(mistake, str) else None, 2, False).items() if a == 'NOT TRUE']
                if wrong:
                    print(f'{name}: found, {case}: {wrong[0]}' + (f' and {len(wrong) - 1} more' if wrong[1:] else ''), flush=True)
                    return wrong
            print(f'{name}: NOT FOUND', flush=True)
        with ThreadPoolExecutor(int(os.environ.get('JOBS', 4))) as pool:
            found = dict(zip(chosen, pool.map(one, enumerate(chosen.items()))))
        good &= all(found.values())
    if before != {p.name: sha(p) for p in inputs}:
        raise RuntimeError('inputs changed during the run')
    (OUT/'result.json').write_text(json.dumps(dict(sha256=before, proven=results, mistakes=found, seconds=round(time.monotonic() - begin)), indent=1) + '\n')
    if not good:
        sys.exit('clear = fresh chip: NOT as expected')
    print('after a reset or a clear, and a load, the chip does the same whatever was in it before: proven' + (f'; {len(found)} of {len(found)} planted mistakes found' if found else ''))


if __name__ == '__main__':
    main()
