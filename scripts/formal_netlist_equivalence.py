#!/usr/bin/env python3
"""Is the routed netlist the Verilog? A proof for every register, latch, clock gate, SRAM pin and output.

  python scripts/formal_netlist_equivalence.py NETLIST LIBERTY

Both designs are cut at their storage: flip-flops, latches, clock gates and the SRAM macro. A storage element of
the netlist stands for the element of the same name in the Verilog. ABC then proves that, for every value of the
storage and the inputs, each data, clock, enable, SRAM pin and output is the same function in both. So if the two
designs hold the same values, they still do after the next clock edge (induction over time).

A wrong pairing cannot pass: ABC would find a difference. Storage that only one side has is listed. The proof fails
if anything that is compared depends on it.

Trusted: how Yosys reads the Verilog and the netlist, the cell functions in the Liberty file, ABC, this script.
Not covered: delays (static timing covers them), power-up values, and the inside of the clock gates and the SRAM.
The idea of cutting at the storage and pairing by name is also used by Fermata (github.com/estirner/fermata).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import itertools
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
TOP = 'tt_um_tripwire'
ICG = 'sg13cmos5l_lgcp_1'
SRAM = 'RM_IHPSG13_1P_512x16_c2_bm_bist'
N = 1024                                                    # random patterns for proposing relations
MASK = (1 << N) - 1
FILL = r't:sg13cmos5l_decap_* t:sg13cmos5l_fill_* t:sg13cmos5l_antennanp'
COVER = {                                                   # Yosys gate -> inputs and BLIF cover
    '$_BUF_': ('A', '1 1'), '$_NOT_': ('A', '0 1'), '$_AND_': ('AB', '11 1'), '$_NAND_': ('AB', '0- 1\n-0 1'),
    '$_OR_': ('AB', '1- 1\n-1 1'), '$_NOR_': ('AB', '00 1'), '$_XOR_': ('AB', '10 1\n01 1'),
    '$_XNOR_': ('AB', '11 1\n00 1'), '$_ANDNOT_': ('AB', '10 1'), '$_ORNOT_': ('AB', '1- 1\n-0 1'),
    '$_MUX_': ('ABS', '1-0 1\n-11 1'),
}
GATE = {
    '$_BUF_': lambda a: a, '$_NOT_': lambda a: a ^ MASK, '$_AND_': lambda a, b: a & b,
    '$_NAND_': lambda a, b: a & b ^ MASK, '$_OR_': lambda a, b: a | b, '$_NOR_': lambda a, b: (a | b) ^ MASK,
    '$_XOR_': lambda a, b: a ^ b, '$_XNOR_': lambda a, b: a ^ b ^ MASK, '$_ANDNOT_': lambda a, b: a & (b ^ MASK),
    '$_ORNOT_': lambda a, b: a | (b ^ MASK), '$_MUX_': lambda a, b, s: a & (s ^ MASK) | b & s,
}
STUB = f'''(* blackbox *) module {ICG}(output GCLK, input CLK, input GATE); endmodule
'''


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources():
    text = (ROOT/'info.yaml').read_text()
    block = text.split('source_files:', 1)[1].split('\n\n')[0]
    return [name for name in re.findall(r'-\s+(\S+\.v)', block) if name.startswith(('trw_', 'tt_um'))]


def yosys(script, log):
    result = subprocess.run(['yosys', '-l', str(log), '-q', '-p', script], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f'yosys failed, see {log}\n{result.stderr[-2000:]}')


SIMPLE = 'simplemap; opt_expr; opt_clean; check; stat; write_json '


def read_rtl(work, src):
    files = ' '.join(str(src/name) for name in sources())
    yosys(f'read_verilog -DSYNTHESIS -I{src} {files}; read_verilog -lib {work}/stub.v {ROOT}/src/{SRAM}.v; '
          f'hierarchy -check -top {TOP}; proc; flatten -noscopeinfo; memory; opt_clean; techmap; '
          f'opt_expr; dfflegalize -cell $_DFF_P_ x -cell $_DLATCH_P_ x; {SIMPLE}{work}/rtl.json', work/'rtl.log')
    return Design(work/'rtl.json')


def read_netlist(work, netlist, liberty):
    yosys(f'read_liberty -ignore_miss_func {liberty}; read_verilog -lib {work}/stub.v {ROOT}/src/{SRAM}.v; '
          f'read_verilog {netlist}; delete {TOP}/{FILL.replace(" ", f" {TOP}/")}; '
          f'hierarchy -check -top {TOP}; proc; flatten -noscopeinfo; techmap; opt_expr; {SIMPLE}{work}/net.json', work/'net.log')
    return Design(work/'net.json')


class Design:
    """The logic between the storage. A net is a string, '0' and '1' are constants."""

    def __init__(self, path):
        module = json.loads(Path(path).read_text())['modules'][TOP]
        names = {}
        for name, net in module['netnames'].items():
            for i, bit in enumerate(net['bits']):
                if isinstance(bit, int):
                    full = name if len(net['bits']) == 1 else f"{name}[{i + net.get('offset', 0)}]"
                    names.setdefault(bit, []).append((net.get('hide_name', 0), full))
        self.gates, self.free, self.compared, self.kinds = {}, {}, {}, {}
        self.wires = {n: str(bit) for bit, group in names.items() for _, n in group}
        for port, info in module['ports'].items():
            for i, bit in enumerate(info['bits']):
                (self.free if info['direction'] == 'input' else self.compared)[f'pin {port}[{i}]'] = str(bit)
        unknown = itertools.count()
        for cell, info in module['cells'].items():
            kind = info['type']
            pins = {p: [str(b) if b not in ('x', 'z') else f'x{next(unknown)}' for b in bits]     # each x on its own
                    for p, bits in info['connections'].items()}
            one = {p: b[0] for p, b in pins.items() if len(b) == 1}
            if kind in COVER:
                self.gates[one['Y']] = (kind, [one[p] for p in COVER[kind][0]])
            elif kind in ('$_DFF_P_', '$_DFF_PN0_', '$_DLATCH_P_'):
                if kind == '$_DFF_PN0_' and one['R'] != '1':        # the library's flip-flop has a reset pin
                    sys.exit(f'{cell}: its asynchronous reset is not tied off')
                candidates = [n for hidden, n in names[info['connections']['Q'][0]] if not hidden]
                key = sorted(candidates, key=lambda n: (n.count('.'), n))[0] if candidates else cell
                kind = 'latch' if kind == '$_DLATCH_P_' else 'flop'
                # every name of the stored bit, so that both designs can find a common one
                self.kinds[key] = (kind, sorted(candidates))
                self.free[key] = one['Q']
                self.compared[key + ' D'] = one['D']
                self.compared[key + (' clock' if kind == 'flop' else ' enable')] = one['C' if kind == 'flop' else 'E']
            elif kind == ICG:
                self.kinds[cell] = ('clock gate', [cell])
                self.free[cell] = one['GCLK']
                self.compared[cell + ' GATE'], self.compared[cell + ' clock'] = one['GATE'], one['CLK']
            elif kind == SRAM:
                self.kinds[cell] = ('sram', [cell])
                for pin, bits in pins.items():
                    for i, bit in enumerate(bits):
                        (self.free if pin == 'A_DOUT' else self.compared)[f'{cell} {pin}[{i}]'] = bit
            else:
                sys.exit(f'{path}: unexpected cell {kind} {cell}')

    def cone(self, nets):
        """All nets that the given nets depend on."""
        seen, stack = set(), list(nets)
        while stack:
            net = stack.pop()
            if net not in seen:
                seen.add(net)
                stack += self.gates.get(net, (0, []))[1]
        return seen

    def simulate(self, free):
        """Values of all nets as integers of N random patterns."""
        rng = random.Random(3)                              # for bits that nobody drives or that are x
        value = {'0': 0, '1': MASK, **{self.free[k]: v for k, v in free.items()}}
        for root in list(self.gates):
            stack = [root]
            while stack:
                net = stack[-1]
                if net in value:
                    stack.pop()
                    continue
                kind, ins = self.gates.get(net, ('undriven', []))
                todo = [i for i in ins if i not in value]
                if todo:
                    if len(stack) > 200000:
                        sys.exit(f'combinational loop at {net}')
                    stack += todo
                else:
                    value[net] = rng.getrandbits(N) if kind == 'undriven' else GATE[kind](*(value[i] for i in ins))
                    stack.pop()
        return value


def relate(rtl, net, encodings):
    """For every storage bit of the Verilog, what it is in terms of the netlist's storage.

    ('is', key), ('not', key), ('const', 0 or 1), or ('or' / 'nor', [keys]) for a state machine that is now one-hot.
    This only proposes. The proof below checks every relation, and that it is kept by each clock.
    """
    relation, used, onehot = {}, set(), {}
    index = {}
    for key, (kind, names) in net.kinds.items():
        for name in names:
            index[kind, name] = key
    for register, codes in encodings.items():               # codes[i]: the old value that one-hot bit i stands for
        bits = {i: index.get(('flop', f'{register}[{i}]')) for i in range(len(codes))}
        onehot[register] = {i: k for i, k in bits.items() if k}
        used |= set(onehot[register].values())
        for b in range(len(codes[0])):
            keys = [bits[i] for i, code in enumerate(codes) if code[-1 - b] == '1']
            if None not in keys:
                relation[f'{register}[{b}]'] = ('or', keys)
            elif len(keys) == 1:                            # synthesis dropped this state's bit: all others are 0
                relation[f'{register}[{b}]'] = ('nor', sorted(onehot[register].values()))
    todo = []
    for key, (kind, names) in rtl.kinds.items():
        if key in relation:
            continue
        found = {index[kind, n] for n in names if (kind, n) in index} - used
        if len(found) == 1:
            relation[key] = ('is', found.pop())
            used.add(relation[key][1])
        else:
            todo.append(key)
    # A bit that kept only the name of a wire that carries it: find the wire in the Verilog.
    rng = random.Random(1)
    value = rtl.simulate({k: rng.getrandbits(N) for k in rtl.free})
    by_value = {value[rtl.free[key]]: key for key in todo if key in rtl.free}
    for key, (kind, names) in net.kinds.items():
        if key in used:
            continue
        for name in names:
            got = value.get(rtl.wires.get(name))
            for v, how in ((got, 'is'), (got ^ MASK if got is not None else None, 'not')):
                if v in by_value and by_value[v] in todo:
                    relation[by_value[v]] = (how, key)
                    todo.remove(by_value[v])
                    used.add(key)
                    break
            if key in used:
                break
    # What is left was merged with a register that always holds the same value, or is constant.
    for _ in range(3):
        if not todo:
            break
        shared = {k: rng.getrandbits(N) for k in set(net.free) | set(rtl.free)}
        value = rtl.simulate({k: 0 if k in todo else evaluate(relation.get(k, ('is', k)), shared) for k in rtl.free})
        nexts = {}
        for key in relation:
            if key + ' D' in rtl.compared:
                nexts.setdefault((value[rtl.compared[key + ' D']], value[rtl.compared[key + ' clock']])
                                 if key + ' clock' in rtl.compared else None, key)
        for key in list(todo):
            if key + ' clock' not in rtl.compared:
                continue
            mine = value[rtl.compared[key + ' D']], value[rtl.compared[key + ' clock']]
            if mine[0] == 0:                                # it is 0, so it stays 0
                relation[key] = ('const', 0)
            elif mine in nexts:
                relation[key] = ('same', nexts[mine])
            else:
                continue
            todo.remove(key)
    for key, (how, what) in list(relation.items()):
        if how == 'same':
            relation[key] = relation[what]
    return relation, onehot, todo, sorted(set(net.kinds) - used)


def evaluate(rule, value):
    how, what = rule
    if how == 'const':
        return MASK * what
    if how in ('or', 'nor'):
        out = 0
        for key in what:
            out |= value[key]
        return out ^ (MASK if how == 'nor' else 0)
    return value[what] ^ (MASK if how == 'not' else 0)


class Blif:
    def __init__(self, inputs):
        self.inputs, self.lines, self.outputs, self.done = inputs, [], [], {}

    def node(self, name, ins, cover):
        self.lines += [f".names {' '.join(ins + [name])}"] + ([cover] if cover else [])
        return name

    def rule(self, rule, name, look):
        """A node with the value of a relation, where look(key) gives the node of a netlist bit."""
        how, what = rule
        if how == 'const':
            return self.node(name, [], '1' if what else '')
        if how == 'or':
            ins = [look(k) for k in what]
            return self.node(name, ins, '\n'.join('-' * i + '1' + '-' * (len(ins) - 1 - i) + ' 1' for i in range(len(ins))))
        if how == 'nor':
            return self.node(name, [look(k) for k in what], '0' * len(what) + ' 1')
        return self.node(name, [look(what)], '0 1' if how == 'not' else '1 1')

    def design(self, tag, design, source):
        """Copy a design's logic. source(name) gives the node of a free value, or None."""
        net_of = {}
        for name, net in design.free.items():
            net_of[net] = name
        for net in sorted(design.cone(design.compared.values())):
            if net in design.gates:
                kind, ins = design.gates[net]
                self.node(tag + net, [tag + i for i in ins], COVER[kind][1])
            elif net in '01':
                self.node(tag + net, [], '1' if net == '1' else '')
            else:
                name = net_of.get(net)
                node = source(name) if name else None
                if node is None:                            # nobody drives it, or nothing stands for it: any value
                    node = f'any_{tag}{net}'
                    self.inputs.append(node)
                self.node(tag + net, [node], '1 1')

    def write(self, path, outputs):
        names = [f'o{i}' for i in range(len(outputs))]
        tail = [line for name, node in zip(names, outputs) for line in (f'.names {node} {name}', '1 1')]
        Path(path).write_text('\n'.join([f'.model {TOP}', '.inputs ' + ' '.join(self.inputs),
                                         '.outputs ' + ' '.join(names)] + self.lines + tail + ['.end']) + '\n')


def one_hot(blif, name, nodes, all_there):
    """1 when exactly one of the nodes is 1. At most one, if synthesis dropped the bit of one state."""
    n = len(nodes)
    rows = ['0' * i + '1' + '0' * (n - 1 - i) + ' 1' for i in range(n)] + ([] if all_there else ['0' * n + ' 1'])
    return blif.node(name, nodes, '\n'.join(rows))


def prove(blif, pairs, work, tag):
    """ABC proves that the two nodes of every pair are the same function of the inputs."""
    names = sorted(pairs)
    for side in (0, 1):
        blif.write(work/f'{tag}_{side}.blif', [pairs[name][side] for name in names])
    begin = time.monotonic()
    out = subprocess.run(['yosys-abc', '-c', ''.join(f'read_blif {work}/{tag}_{i}.blif; strash; write_aiger '
                          f'{work}/{tag}_{i}.aig; ' for i in (0, 1)) + f'&cec -T 600 {work}/{tag}_0.aig {work}/{tag}_1.aig'],
                         capture_output=True, text=True).stdout
    (work/f'{tag}.log').write_text(out)
    found = re.search(r"INPUT: a = \d+'h([0-9A-F]+)", out)    # a counterexample: bit i is the value of input i
    return dict(points=len(names), proven='Networks are equivalent' in out, seconds=round(time.monotonic() - begin, 1),
                **({'counterexample': int(found[1], 16)} if found else {}))


def induction(rtl, net, relation, onehot, encodings, work, tag='induction'):
    """If the relations hold and the inputs are equal, everything that is compared is equal, and the relations hold
    after the clock."""
    free = sorted(net.free)
    blif = Blif([f'v{i}' for i in range(len(free))])
    var = {name: f'v{i}' for i, name in enumerate(free)}
    blif.design('n', net, var.get)
    for i, name in enumerate(sorted(rtl.free)):
        if name in relation:
            blif.rule(relation[name], f'r_free{i}', var.__getitem__)
    order = {name: i for i, name in enumerate(sorted(rtl.free))}
    blif.design('r', rtl, lambda name: f'r_free{order[name]}' if name in relation else var.get(name))
    # Assumption, shown to be kept below: each one-hot state machine is in one state.
    whole = {reg: len(bits) == len(encodings[reg]) for reg, bits in onehot.items()}
    valid = [one_hot(blif, f'valid{i}', [var[k] for k in bits.values()], whole[reg])
             for i, (reg, bits) in enumerate(sorted(onehot.items()))]
    bad = blif.node('bad', valid, '\n'.join('-' * i + '0' + '-' * (len(valid) - 1 - i) + ' 1' for i in range(len(valid)))
                    ) if valid else blif.node('bad', [], '')
    pairs, count = {}, 0

    def pair(name, a, b):
        nonlocal count
        count += 1
        pairs[name] = tuple(blif.node(f'p{count}_{side}', [node, bad], '1- 1\n-1 1') for side, node in enumerate((a, b)))

    data = lambda key: 'n' + net.compared[key + ' D']
    for name, wire in rtl.compared.items():
        key, _, pin = name.rpartition(' ')
        rule = relation.get(key)
        if rule is None:                                    # an output, or a pin of a clock gate or the SRAM
            pair(name, 'r' + wire, 'n' + net.compared[name])
        elif rtl.kinds[key][0] == 'clock gate':
            pair(name, 'r' + wire, 'n' + net.compared[f'{rule[1]} {pin}'])
        elif pin == 'D':
            pair(name, 'r' + wire, blif.rule(rule, f'next{count}', data))
        else:                                               # the clock, or the enable of a latch
            for one in ([rule[1]] if rule[0] in ('is', 'not') else rule[1] if rule[0] != 'const' else []):
                pair(f'{name} / {one}', 'r' + wire, 'n' + net.compared[f'{one} {pin}'])
    for i, (reg, bits) in enumerate(sorted(onehot.items())):
        kept = one_hot(blif, f'kept{i}', [data(k) for k in bits.values()], whole[reg])
        pair(f'{reg} stays in one state', kept, blif.node(f'one{i}', [], '1'))
    return prove(blif, pairs, work, tag)


def reset(rtl, net, relation, onehot, encodings, work):
    """Hold rst_n low and clock both designs from any two unrelated states, with the same inputs. Clock by clock, which
    flops are now surely related? Only what an earlier clock has proven may be used in the next one."""
    rng = random.Random(2)
    flops = sorted(k for k in relation if rtl.kinds.get(k, ('',))[0] == 'flop')
    gated = [k for k in flops if rtl.compared[k + ' clock'] != rtl.free['pin clk[0]']]
    if gated:
        sys.exit(f'flops that are not on the main clock: {gated[:5]}')
    known, rounds = set(), []
    inputs = {k for k in net.free if k.startswith('pin ')}

    def bits():
        value = rng.getrandbits(N)
        for _ in range(rng.randrange(4)):
            value &= rng.getrandbits(N)
        return value ^ rng.choice((0, MASK))

    while True:
        related = {k: relation[k] for k in known if k in relation}      # Verilog bits that are known by now

        def simulate(state, own):
            """One clock in both designs. Returns the flops that are related after it."""
            mine = {k: evaluate(related[k], state) if k in related else state[k] if k in inputs else own[k]
                    for k in rtl.free}
            a, b = rtl.simulate(mine), net.simulate(state)
            after = {k: b[net.compared[k + ' D']] for k in net.kinds if k + ' D' in net.compared}
            return {k for k in flops if a[rtl.compared[k + ' D']] == evaluate(relation[k], after)}

        proposal = set(flops)
        for _ in range(6):                                  # random runs throw out what is clearly not related yet
            state = {k: bits() for k in net.free}
            state['pin rst_n[0]'] = 0
            for reg, group in onehot.items():
                if reg in known:
                    pick, group = [rng.randrange(len(group)) for _ in range(N)], sorted(group.values())
                    for i, k in enumerate(group):
                        state[k] = sum(1 << b for b, c in enumerate(pick) if c == i)
            proposal &= simulate(state, {k: bits() for k in rtl.free})
        blif = Blif([])
        zero, var = blif.node('zero', [], ''), {}

        def source(name):
            if name == 'pin rst_n[0]':
                return zero
            if name not in var:
                var[name] = f'v{len(var)}'
                blif.inputs.append(var[name])
            return var[name]

        blif.design('n', net, source)
        ready = {name: blif.rule(related[name], f'r_free{i}', source) if name in related else
                 source(name if name in inputs else f'verilog {name}') for i, name in enumerate(sorted(rtl.free))}
        blif.design('r', rtl, ready.get)
        valid = [one_hot(blif, f'valid{i}', [source(k) for k in sorted(onehot[reg].values())],
                         len(onehot[reg]) == len(encodings[reg])) for i, reg in enumerate(sorted(onehot)) if reg in known]
        bad = blif.node('bad', valid, '\n'.join('-' * i + '0' + '-' * (len(valid) - 1 - i) + ' 1'
                                                for i in range(len(valid))))
        data = lambda key: 'n' + net.compared[key + ' D']
        pairs = {k: ('r' + rtl.compared[k + ' D'], blif.rule(relation[k], f'next{i}', data)) for i, k in enumerate(flops)}
        for i, (reg, group) in enumerate(sorted(onehot.items())):
            pairs[reg] = (one_hot(blif, f'start{i}', [data(k) for k in group.values()], len(group) == len(encodings[reg])),
                          blif.node(f'one{i}', [], '1'))
        pairs = {k: tuple(blif.node(f'q{i}_{side}', [node, bad], '1- 1\n-1 1') for side, node in enumerate(pair))
                 for i, (k, pair) in enumerate(pairs.items())}
        place = {node: i for i, node in enumerate(blif.inputs)}
        busy = {k for reg in known & set(onehot) for k in onehot[reg].values()}
        tries = 0
        while True:
            step = prove(blif, {k: v for k, v in pairs.items() if k in proposal or k in onehot}, work, f'reset{len(rounds) + 1}')
            if step['proven'] or 'counterexample' not in step or tries == 60:
                break
            # A rare case that the random runs missed. Repeat it, with small changes in all patterns but the first.
            case, tries = step.pop('counterexample'), tries + 1

            def around(name, keep=False):
                bit = MASK if name in var and case >> place[var[name]] & 1 else 0
                noise = 0 if keep else rng.getrandbits(N) & rng.getrandbits(N) & rng.getrandbits(N) & rng.getrandbits(N)
                return bit ^ noise & ~1

            state = {k: around(k, k in busy) for k in net.free}
            state['pin rst_n[0]'] = 0
            smaller = proposal & simulate(state, {k: around(f'verilog {k}') for k in rtl.free})
            if smaller == proposal:                         # not reproduced: give up, the result says "not proven"
                break
            proposal = smaller
        step['rare_cases'] = tries
        rounds.append(dict(step, related=len(proposal)))
        now = proposal | set(onehot)
        if not step['proven'] or now == known or len(rounds) == 12:
            break
        if not known <= now:
            sys.exit('a register lost its relation during reset')
        known = now
    return dict(proven=rounds[-1]['proven'] and now == known, clocks=len(rounds) - 1, rounds=rounds, flops=len(flops),
                not_settled=sorted(set(flops) - known))


OTHER = {'$_AND_': '$_OR_', '$_OR_': '$_AND_', '$_NAND_': '$_NOR_', '$_NOR_': '$_NAND_', '$_XOR_': '$_XNOR_',
         '$_XNOR_': '$_XOR_', '$_NOT_': '$_BUF_', '$_BUF_': '$_NOT_', '$_ANDNOT_': '$_AND_', '$_ORNOT_': '$_OR_'}


def controls(rtl, net, relation, onehot, encodings, work, count):
    """The proof must refuse a netlist with one wrong gate, and a wrong hint."""
    rng = random.Random(4)
    gates = [n for n in sorted(net.cone(net.compared.values())) if n in net.gates and net.gates[n][0] in OTHER]

    def one(i, gate):
        broken = copy.copy(net)
        kind, ins = net.gates[gate]
        broken.gates = {**net.gates, gate: (OTHER[kind], ins)}
        return dict(gate=f'{kind} {gate} -> {OTHER[kind]}',
                    refused=not induction(rtl, broken, relation, onehot, encodings, work, f'control{i}')['proven'])

    register = sorted(encodings)[0]
    wrong = {**encodings, register: encodings[register][::-1]}
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(one, i, gate) for i, gate in enumerate(rng.sample(gates, count))]
        relation, onehot, *_ = relate(rtl, net, wrong)
        hint = dict(gate=f'wrong state codes for {register}',
                    refused=not induction(rtl, net, relation, onehot, wrong, work, 'control_hint')['proven'])
        return [job.result() for job in jobs] + [hint]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('netlist'), parser.add_argument('liberty')
    parser.add_argument('--output', type=Path, default=ROOT/'build/netlist_equivalence')
    parser.add_argument('--encodings', type=Path, default=ROOT/'formal/netlist_encodings_v1.1.0.json',
                        help='state machines that synthesis made one-hot; only a hint, a wrong one makes the proof fail')
    parser.add_argument('--controls', type=int, default=12, help='how many wrong gates to plant, each must be refused')
    args = parser.parse_args()
    work = args.output.resolve()
    work.mkdir(parents=True, exist_ok=True)
    (work/'stub.v').write_text(STUB)
    with ThreadPoolExecutor() as pool:
        rtl = pool.submit(read_rtl, work, ROOT/'src')
        net = pool.submit(read_netlist, work, args.netlist, args.liberty)
        rtl, net = rtl.result(), net.result()
    encodings = json.loads(args.encodings.read_text())['state_machines']
    relation, onehot, unexplained, extra = relate(rtl, net, encodings)
    kinds = lambda d: {k: sum(kind == k for kind, _ in d.kinds.values()) for k in ('flop', 'latch', 'clock gate', 'sram')}
    result = dict(
        netlist_sha256=sha(args.netlist), liberty_sha256=sha(args.liberty),
        source_sha256={name: sha(ROOT/'src'/name) for name in sources() + ['trw_defs.vh']},
        storage=dict(verilog=kinds(rtl), netlist=kinds(net)),
        relations={how: sum(rule[0] == how for rule in relation.values()) for how in ('is', 'not', 'const', 'or', 'nor')},
        merged=len(relation) - sum(r[0] != 'is' for r in relation.values())
        - len({r[1] for r in relation.values() if r[0] == 'is'}),
        one_hot_state_machines=len(onehot), verilog_storage_without_relation=unexplained, netlist_storage_not_used=extra)
    result['induction'] = induction(rtl, net, relation, onehot, encodings, work)
    result['reset'] = reset(rtl, net, relation, onehot, encodings, work)
    good = not unexplained and not extra and result['induction']['proven'] and result['reset']['proven']
    result['equivalent'] = good
    if args.controls:
        result['controls'] = controls(rtl, net, relation, onehot, encodings, work, args.controls)
        good = good and all(c['refused'] for c in result['controls'])
    (work/'result.json').write_text(json.dumps(result, indent=2) + '\n')
    for key in ('storage', 'relations', 'merged', 'one_hot_state_machines', 'induction'):
        print(f'{key}: {result[key]}')
    print(f"reset: proven={result['reset']['proven']} after {result['reset']['clocks']} clocks, "
          f"{len(result['reset']['not_settled'])} of {result['reset']['flops']} flops wait for a write")
    print(f"controls refused: {sum(c['refused'] for c in result.get('controls', []))} of {len(result.get('controls', []))}")
    print('The netlist is the Verilog: PROVEN' if good else 'NOT proven')
    return 0 if good else 1


if __name__ == '__main__':
    sys.exit(main())
