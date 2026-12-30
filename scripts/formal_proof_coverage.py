#!/usr/bin/env python3
"""Which outputs of the chip's blocks does no proof look at, and what do the proofs take for granted?

  python scripts/formal_proof_coverage.py [BLOCK ...]

Outputs: for each output of a block, a solver looks for a state of the block in which the output could have another value and no
property of the proof would notice. If there is none, the output is fixed by this proof. COUNTS says when an output means something,
for example the data of a word only while there is a word. LATER are outputs that are compared one clock later.
The proofs say nothing about a clock with a reset, and nothing about a clock in which a setting of a unit is written (`restart`).
The wires between the blocks are the subject of formal_proof_conditions.py, and they are not repeated here.
Taken for granted: each `assume` in these proofs is in GRANTED, with the place that proves or tests it.
It is an error if an output is fixed by no proof, if an assumption is not in the list, or if a line of the list is not used any more.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import sys

import faults_against_proofs as other
from formal_channels import ROOT

OUT = ROOT/'build/formal_proof_coverage'
WORD = {'rx_tag': 'a.rx_load', 'rx_data': 'a.rx_load'}
EACH = ' || '.join
# block -> its proofs, the wires to ask about (None: the outputs of its top module) and when they count.
# In a condition, a.NAME is a wire of the block. A text with b.NAME says itself what must not differ
BLOCKS = {
    'lane': (['lane'], None, dict(mem_addr='a.mem_en', mem_wdata='a.mem_en && a.mem_we', dbg_rir='a.dbg_rir_valid')),
    'pin unit': (['pin_unit'], None, dict(WORD, a_out='a.a_oe')),
    # in bit-sync mode the engine loads words too, and the proof of the pin unit fixes these outputs
    'receiver, at the outputs of the unit': (['pin_rx'], ['rx_load', 'rx_tag', 'rx_data', 'overrun'],
                                             {o: ' && '.join(filter(None, ['!a.bitsync_active', WORD.get(o)])) for o in ('rx_load', 'rx_tag', 'rx_data', 'overrun')}),
    'sender': (['pin_timed_tx'], None, dict(rxset_n='a.rxset', lvl='!a.z_link', echo='!a.z_link')),
    'sender in linked mode, at the outputs of the unit': (['pin_linked_tx'], ['n_oe', 'n_out', 'a_oe', 'a_out', 'echo_t'], dict(a_out='a.a_oe')),
    'bit-sync engine': (['bitsync_rx', 'bitsync_tx', 'bitsync_clock'], None, WORD),
    'channels': (['channel_all'], ['avail', 'head', 'dropped', 'free'], dict(
        avail=EACH(f'((a.receivers[{g}].listens || a.receivers[{g}].off) && a.avail[{g}] != b.avail[{g}])' for g in range(9)),
        head=EACH(f'(a.receivers[{g}].offered && a.head[{18*g} +: 18] != b.head[{18*g} +: 18])' for g in range(9)),
        dropped=EACH(f'(a.receivers[{g}].watched && a.dropped[{8*g} +: 8] != b.dropped[{8*g} +: 8])' for g in range(9)),
        free='a.free[SOURCE] != b.free[SOURCE]')),
    'host link': (['host_spi'], None, {}),
    'host registers': (['host_map'], ['rd_data', 'run', 'step', 'live', 'irq', 'slot_we', 'slot_waddr', 'lane_hwe', 'lane_hsel', 'wdata', 'port_we',
                                      'clr_dropped', 'pcfg_we', 'pcfg_waddr', 'clr_overrun', 'clr_late', 'own_we', 'own_waddr', 'own_raddr', 'hin_load_req',
                                      'hin_tok', 'hout_take', 'mem_en', 'mem_we', 'mem_addr', 'mem_wdata'], dict(
        slot_waddr='|a.slot_we', lane_hsel='|a.lane_hwe', pcfg_waddr='|a.pcfg_we', own_waddr='a.own_we', own_raddr="a.ra >= 16'h30c0 && a.ra <= 16'h30cf",
        hin_tok='a.hin_load_req', mem_we='a.mem_en', mem_addr='a.mem_en', mem_wdata='a.mem_en && a.mem_we')),
}
# output -> (file, property): what goes into the register at the end of a clock is compared as the register's value in the next clock
LATER = {
    ('sender', 'lvl_next'): ('pin_timed_tx_reference.vh', 'lvl == z_lvl_next'),
    ('bit-sync engine', 'tx_lvl_next'): ('bitsync_tx_reference.vh', 'tx_lvl == z_lvl_next'),
    ('bit-sync engine', 'tx_se0_next'): ('bitsync_tx_reference.vh', 'tx_se0 == z_se0_next'),
}
CHIP, UNIT, PROGRAMS = 'formal/props/proof_conditions.vh', 'formal/props/pin_unit_reference.vh', 'tools/tripc/tests/test_proof_conditions.py'
START = ('', 'the chip starts with a reset')
STABLE = (CHIP, 'settings change only with a restart of the unit')
IDLE = (CHIP, 'IDLE of the next clock is right')
SAMPLE = (CHIP, 'SAMPLEOFS - PERIOD is right. The bounds are asked of the programs')
CACHED = (CHIP, 'the values that are worked out in advance are right')
EDGE = (UNIT, 'the level of pin A one clock ago is right')
# file -> {what is assumed (the start of it, without spaces): (where that is proven or tested, in words)}
GRANTED = {
    'lane_reference.vh': {'!rst_n': START, 'time_now==z_time': (CHIP, 'all lanes see the same clock counter'),
                          'my_slot==': (CHIP, 'each lane has its turn at the memory'),
                          'slots[635:106]==0': ('', 'only in the search for planted mistakes'), 'rst_n==z_started': ('', 'only in the search for planted mistakes'),
                          '`LANE_STEP': ('', 'only in the search for planted mistakes')},
    'pin_unit_reference.vh': {'!rst_n': START, 'bitsync_active==z_bs)': CACHED, 'bitsync_active==z_bs_next&&cfg[7]==z_idle_next': IDLE, 'cfg==z_before': STABLE,
                              'cfg[351:144]==0': (CHIP, 'a basic unit has no such settings')},
    'pin_rx_reference.vh': {'!rst_n': START, "period>=24'd256": (PROGRAMS, 'asked of the programs'), 'z_cfg==cfg': STABLE, 'bitsync_active==(FULL': CACHED},
    'pin_linked_tx_reference.vh': {'!rst_n': START, 'idle_next==idle||restart': IDLE, 'idle==z_idle_next': IDLE, '!bitsync_active&&!bitsync_next&&carrier_active': CACHED,
                                   "txmode==3'd1&&(tx_edge": ('formal/props/pin_timed_tx_reference.vh', 'the other modes are there, and the commands in this mode too'),
                                   'z_cfg==cfg': STABLE},
    'pin_timed_tx_reference.vh': {'!rst_n': START, "period>=(z_clock?24'd512:24'd256)": (PROGRAMS, 'asked of the programs'), 'carrier_active==': CACHED,
                                  'idle==z_idle_next': IDLE, 'z_settings==z_before': STABLE},
    'bitsync_rx_reference.vh': {'!rst_n': START, 'active)': (UNIT, 'in all other modes the engine is silent'), "sampleofs>=24'd256&&sampleofs<period&&sample_delta": SAMPLE,
                                'a_prev==z_a_before': EDGE, "delim==2'd1&&stuff_n": ('', 'only in the search for planted mistakes'), 'z_settings==z_before': STABLE,
                                'z_rst||!z_rst2)': ('docs/design/ARCHITECTURE.md', 'a reset lasts two clocks (H1)')},
    'bitsync_tx_reference.vh': {'!rst_n': START, 'active)': (UNIT, 'in all other modes the engine is silent'), 'idle==z_idle_next': IDLE, '{z_settings,z_more}==z_before': STABLE},
    'bitsync_clock_reference.vh': {'!rst_n': START, "active&&period>=24'd256": SAMPLE, 'a_prev==z_a_before': EDGE, 'z_settings==z_before': STABLE,
                                   'z_rst||!z_rst2)': ('docs/design/ARCHITECTURE.md', 'a reset lasts two clocks (H1)')},
    'host_spi_reference.vh': {'!rst_n': START},
    'host_map.vh': {'!rst_n': START, '!(wr&&rd_req)': ('formal/props/host_spi_reference.vh', 'a transfer writes or reads')},
    'channel_all.sv': {},
}
NORMAL = dict.fromkeys(['rst_n', 'started', 'z_on', 'z_started', 'z_was'], 1) | dict.fromkeys(['z_new', 'z_new_cfg', 'restart'], 0)    # in the clocks that a proof is about


def yosys(script, folder):
    run = subprocess.run(['yosys', '-q', '-p', script], cwd=folder, capture_output=True, text=True)
    if run.returncode:
        raise RuntimeError(f'{folder}: {run.stderr[-1500:]}')


def cell(kind, name, **ports):
    widths = ports.pop('widths')
    return (f'  cell ${kind} $cov{name}\n' + ''.join(f'    parameter \\{p}_SIGNED 0\n' for p in 'AB' if p in ports)
            + ''.join(f'    parameter \\{p}_WIDTH {w}\n' for p, w in widths.items()) + ''.join(f'    connect \\{p} {net}\n' for p, net in ports.items()) + '  end\n')


def prepare(text, wanted):
    """The proof as a plain circuit: `broken` has a bit for each property that does not hold, `against` for each assumption, o.NAME are
    the wires to ask about, and free values are inputs."""
    checks, extra = {'assert': [], 'assume': []}, []

    def take(match):
        kind, body = match[1], match[2]
        port = lambda name: re.search(rf'connect \\{name} (.*)', body)[1]
        if kind == 'check':
            kind = re.search(r'FLAVOR "(\w+)"', body)[1]
        if kind in checks:
            checks[kind].append((port('A'), port('EN')))
        elif kind.startswith('any'):
            extra.append(f'  wire width {re.search(r"WIDTH (.*)", body)[1]} input {70000 + len(extra)} \\free{len(extra)}\n  connect {port("Y")} \\free{len(extra)}\n')
        return ''
    text = re.sub(r'(?:  attribute [^\n]*\n)*  cell \$(assert|assume|cover|live|fair|check|print|anyconst|anyseq) [^\n]*\n(.*?)  end\n', take, text, flags=re.S)
    text = re.sub(r'^(  wire .*?)output \d+ ', r'\1', text, flags=re.M)
    width = {m[2]: int(m[1] or 1) for m in re.finditer(r'^  wire (?:width (\d+) )?(?:input \d+ )?\\(\S+)$', text, re.M)}
    for name in wanted:
        net = name
        extra.append(f'  wire width {width[net]} output {80000 + len(extra)} \\o.{name}\n'
                     + cell('pos', len(extra), A='\\' + net, Y='\\o.' + name, widths=dict(A=width[net], Y=width[net])))
    for name, kind in (('broken', 'assert'), ('against', 'assume')):
        bits = []
        for number, (what, when) in enumerate(checks[kind]):
            bits.append(f'\\{name}{number}')
            extra.append(f'  wire \\{name}{number}\n  wire \\{name}{number}n\n' + cell('logic_not', f'{name}{number}n', A=what, Y=bits[-1] + 'n', widths=dict(A=1, Y=1))
                         + cell('logic_and', f'{name}{number}', A=bits[-1] + 'n', B=when, Y=bits[-1], widths=dict(A=1, B=1, Y=1)))
        extra.append(f'  wire width {len(bits) + 1} output {90000 + len(extra)} \\{name}\n  connect \\{name} {{ {" ".join(bits)} 1\'0 }}\n')
    end = text.rindex('\nend') + 1
    return text[:end] + ''.join(extra) + text[end:], len(checks['assert'])


def ports(path):
    found = {'input': {}, 'output': {}}
    for m in re.finditer(r'^  wire (?:width (\d+) )?(input|output) \d+ \\(\S+)$', path.read_text(), re.M):
        found[m[2]][m[3]] = int(m[1] or 1)
    return found['input'], found['output']


def wire(text):
    """a.NAME -> the wire of copy a, as Verilog writes it"""
    return re.sub(r'\b([ab])\.((?:receivers\[\d\]\.)?\w+)', r'\\\1.\2 ', text)


class Proof:
    def __init__(self, block, name, variant, settings):
        _, asked, self.counts = BLOCKS[block]
        self.title, self.top = f'{name}, {variant}', settings['top']
        self.folder = OUT/re.sub(r'\W+', '_', self.title)
        self.folder.mkdir(parents=True)
        settings['write'](self.folder, 'proof')
        files, parameters = ' '.join(f for f in settings['files'] if not f.endswith('.vh')), settings['proofs'][variant]
        self.source = (re.search(r'SOURCE (\d+)', parameters) or [0, '0'])[1]
        yosys(f'read_verilog -formal -sv {files}; ' + (f'chparam {parameters} {self.top}; ' if parameters else '') + f'hierarchy -check -top {self.top}; proc; '
              'flatten -noscopeinfo; memory_map; ' + ''.join(f'expose w:{o}; ' for o in asked or ())
              + 'insbuf o:*; setattr -set keep 1 t:$_BUF_; opt_clean; write_rtlil flat.il', self.folder)       # an output is never just a name for another wire
        text = (self.folder/'flat.il').read_text()
        self.outputs = asked or [m[1] for m in re.finditer(r'^  wire .*output \d+ \\(\S+)$', text, re.M) if not m[1].startswith('z')]
        watched = sorted({m for when in self.counts.values() for m in re.findall(r'\ba\.((?:receivers\[\d\]\.)?\w+)', when)} - set(self.outputs))
        self.normal = [n for n in NORMAL if re.search(rf'^  wire (?:.*?put \d+ )?\\{n}$', text, re.M)]
        text, self.properties = prepare(text, self.outputs + watched + self.normal)
        (self.folder/'plain.il').write_text(text)

    def ask(self, output):
        """True: fixed by the properties. Two copies in the same state with the same inputs, and in the second one the output is free."""
        folder = self.folder/output
        folder.mkdir()
        for copy, cut in (('a', ''), ('b', f'cutpoint w:{output}; ')):
            yosys(f'read_rtlil ../plain.il; hierarchy -top {self.top}; {cut}expose -evert-dff; opt_clean; rename -top copy_{copy}; write_rtlil {copy}.il', folder)
        sides = {c: ports(folder/f'{c}.il') for c in 'ab'}
        inputs = {**sides['a'][0], **sides['b'][0]}
        text = ['`default_nettype none\nmodule both(' + ', '.join(f'input wire [{w - 1}:0] \\i.{n} ' for n, w in inputs.items()) + ', output wire different, output wire possible);']
        for c, (ins, outs) in sides.items():
            own = {n: w for n, w in outs.items() if n.startswith('o.') or n in ('broken', 'against')}
            text += [f'wire [{w - 1}:0] \\{c}.{n.removeprefix("o.")} ;' for n, w in own.items()]
            text.append(f'copy_{c} {c}(' + ', '.join([f'.\\{n} (\\i.{n} )' for n in ins] + [f'.\\{n} (\\{c}.{n.removeprefix("o.")} )' for n in own]) + ');')
        when = self.counts.get(output, "1'b1").replace('SOURCE', self.source)
        when = f'a.{output} != b.{output} && ({when})' if 'b.' not in when else when
        text.append(wire('assign possible = !(|a.broken) && !(|a.against)' + ''.join(f' && a.{n} == {NORMAL[n]}' for n in self.normal) + ';'))
        text.append(wire(f'assign different = possible && !(|b.broken) && !(|b.against) && ({when});') + '\nendmodule')
        (folder/'both.v').write_text('\n'.join(text))
        yosys('read_rtlil a.il; read_rtlil b.il; read_verilog both.v; hierarchy -top both; proc; flatten; opt; techmap; opt -fast; aigmap; opt_clean; '
              'setundef -anyseq; write_aiger both.aig', folder)
        said = []
        for number in (0, 1):
            log = subprocess.run(['yosys-abc', '-c', f'read both.aig; cone -O {number}; strash; fraig; sat -C 1000000'], cwd=folder, capture_output=True, text=True).stdout
            if 'SATISFIABLE' not in log:
                raise RuntimeError(f'{self.title}, {output}: no answer\n{log[-500:]}')
            said.append('UNSATISFIABLE' not in log)
        if not said[1]:
            raise RuntimeError(f'{self.title}: the assumptions leave nothing')
        return not said[0]


def assumptions():
    """Every assumption has its line in GRANTED, and every line is used."""
    for file, known in GRANTED.items():
        text = re.sub(r'//.*', '', (ROOT/'formal/props'/file).read_text())
        found = [re.sub(r'\s+', '', text[m.end():m.end() + 300]) for m in re.finditer(r'\bassume\s*\(', text)]
        for start in known:
            if not any(f.startswith(start) for f in found):
                raise SystemExit(f'{file}: not there any more: assume ({start}')
        for f in found:
            if not any(f.startswith(start) for start in known):
                raise SystemExit(f'{file}: this is taken for granted, and GRANTED does not say why: {f[:80]}')
        for where, _ in known.values():
            assert not where or (ROOT/where).exists(), where
    return sum(map(len, GRANTED.values()))


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    print(f'{assumptions()} assumptions, each with a proof, a test or a reason', flush=True)
    chosen = {b: v for b, v in BLOCKS.items() if not sys.argv[1:] or b in sys.argv[1:]}
    settings = {name: other.settings_of(name) for proofs, _, _ in chosen.values() for name in proofs}       # not in threads
    good, result = bool(chosen), {}
    with ThreadPoolExecutor(int(os.environ.get('JOBS', 4))) as pool:
        made = {b: [pool.submit(Proof, b, name, v, settings[name]) for name in proofs for v in settings[name]['proofs']] for b, (proofs, _, _) in chosen.items()}
        asked = {}
        for block, waiting in made.items():
            for proof in (w.result() for w in waiting):
                asked[block, proof.title] = {o: pool.submit(proof.ask, o) for o in proof.outputs}
        for block, (proofs, _, _) in chosen.items():
            fixed = {title: {o for o, answer in answers.items() if answer.result()} for (b, title), answers in asked.items() if b == block}
            outputs = [*dict.fromkeys(o for (b, _), answers in asked.items() if b == block for o in answers)]
            # variants (full or basic unit, each sender) must all fix it. Several proofs of a block share the work
            by_proof = {o: [p for p in proofs if all(o in fixed[t] for (b, t) in asked if b == block and t.startswith(p + ','))] for o in outputs}
            for o in outputs:
                later = LATER.get((block, o))
                if not by_proof[o] and later and re.sub(r'\s+', ' ', later[1]) in (ROOT/'formal/props'/later[0]).read_text():
                    by_proof[o] = [later[0].removesuffix('_reference.vh') + ', one clock later']
            open_ones = [o for o in outputs if not by_proof[o]]
            good &= not open_ones
            result[block] = by_proof
            print(f'{block}: {len(outputs) - len(open_ones)} of {len(outputs)} outputs fixed' + (f'. NOT FIXED: {", ".join(open_ones)}' if open_ones else ''), flush=True)
    (OUT/'result.json').write_text(json.dumps(result, indent=1) + '\n')
    if not good:
        sys.exit('some outputs are not looked at by any proof')


if __name__ == '__main__':
    main()
