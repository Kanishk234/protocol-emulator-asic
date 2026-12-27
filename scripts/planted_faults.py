#!/usr/bin/env python3
"""Plant random faults all over the chip and see if the random-program test notices them.

  python scripts/planted_faults.py --faults 2000 --seed 2026 TRACE...

Yosys lists every place where a wire can be inverted, stuck at 0 or 1, or mixed with another wire (about 390,000), and
draws FAULTS of them. The seed fixes the draw, so nobody picks the faults. A trace is a recording of
test_internal/l2/test_random_programs.py (RANDOM_TRACE=file): random programs in which the model agreed with the chip
after every clock. Each faulty chip replays the same inputs. It is caught if anything that the test compares differs:
the lanes' registers, channels, flags, pads, MISO or IRQ.

A fault that is not caught gets a second look. ABC compares every register input and every output of the faulty chip
with the good one, for all values of the registers and inputs. If they are all equal, the fault can never do anything
("no effect"): the wire was constant or the change does not matter. What is left needs an explanation or a better test.

  python scripts/planted_faults.py --more RECORDING.rpl...

plays more traces to the faults that are left. A recording of a chip test (fpga/pynq-z2/recordings, unpacked) will do too.
It has the pads only, so a fault is caught there if a pin does something else.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import formal_netlist_equivalence as equivalence
from formal_netlist_equivalence import sources, sha

MACRO = ROOT/'macro/RM_IHPSG13_1P_512x16_c2_bm_bist'
# What test_random_programs.py compares, without values that mean nothing (an empty RIR, a channel without a token).
PROBE = '''
module trw_probe(input wire [359:0] lanes, input wire [368:0] rest, output wire [728:0] probe);
    genvar k;
    generate for (k = 0; k < 2; k = k + 1) begin : lane
        wire [179:0] d = lanes[180*k +: 180];
        assign probe[180*k +: 180] = {d[179:162] & {18{d[143]}}, d[161:144] & {18{d[142]}}, d[143:142],
            d[141:124] & {18{d[103]}}, d[123:106] & {18{d[102]}}, d[105:101], d[100:85] & {16{d[84]}}, d[84:0]};
    end endgenerate
    assign probe[728:360] = rest;
endmodule
'''


def with_probe(text, name):
    """Add the output `probe` to a module. The faults are drawn from the original logic only."""
    head, tail = text.split('\n);', 1)
    head = head.rstrip() + '\n    , output wire [728:0] probe\n'
    if name == 'trw_chip.v':
        tail = tail.replace('\nendmodule', '''
    trw_probe u_probe(.lanes(lane_dbg), .probe(probe),
        .rest({3'd0, tnow, run, live, p_valid, p_seq, p_tok, port_state, dropped, overrun, late}));
endmodule''')
    else:
        tail = tail.replace('.ui_in (ui_in)', '.probe (probe), .ui_in (ui_in)')
    return head + '\n);' + tail


def yosys(script, log):
    result = subprocess.run(['yosys', '-q', '-l', str(log), '-p', script], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f'yosys failed: {log}\n{result.stderr[-1500:]}')


class Campaign:
    def __init__(self, out, drawn, size, jobs):
        self.out, self.drawn, self.size, self.jobs = out, drawn, size, jobs
        self.verdict = {}                                   # fault -> [trace, clock], 'no effect' or None

    def batches(self, work, faults):
        """Run work(first fault of the batch, its faults) for all batches."""
        groups = {}
        for i in faults:
            groups.setdefault(i // self.size * self.size, []).append(i)
        with ThreadPoolExecutor(self.jobs) as pool:
            for done in [pool.submit(work, start, mine) for start, mine in groups.items()]:
                done.result()

    def left(self):
        return [i for i in range(len(self.drawn)) if self.verdict.get(i) is None]

    def report(self, what):
        kinds = Counter('no effect' if v == 'no effect' else 'caught' for v in self.verdict.values() if v)
        print(f'{what}: {kinds["caught"]} caught, {kinds["no effect"]} no effect, {len(self.left())} left', flush=True)

    def build(self, start, mine):
        out, name = self.out, f'batch{start:05}'
        (out/f'{name}.ys').write_text(f'read_rtlil {out}/chip.il\n' + ''.join(
            re.sub(r' -src \S+', '', self.drawn[i]).replace('mutate ', f'mutate -ctrl mutsel 16 {i + 1} ', 1) + '\n'
            for i in mine) + f'opt_clean\nwrite_rtlil {out}/{name}.il\nwrite_verilog -noattr {out}/{name}.v\n')
        yosys(f'script {out}/{name}.ys', out/f'{name}.log')
        built = subprocess.run(['verilator', '--cc', '--exe', '--build', '-O3', '-CFLAGS', '-O2', '-j', '1', '--no-timing',
                                '--no-assert', '--top-module', 'tt_um_tripwire', '-Wno-fatal', '-Wno-lint', '-Wno-style',
                                '-DFUNCTIONAL', '-Mdir', str(out/name), '-o', 'replay', str(out/f'{name}.v'),
                                str(MACRO/f'{MACRO.name}.v'), str(MACRO/'RM_IHPSG13_1P_core_behavioral_bm_bist.v'),
                                str(ROOT/'test_internal/l2/replay_faults.cpp')], capture_output=True, text=True)
        if built.returncode:
            raise RuntimeError(f'{name}: {built.stderr[-1500:]}')

    def play(self, traces):
        """Each faulty chip gets the recorded inputs, until it does something that the good chip did not."""
        def work(start, mine):
            todo = list(mine)
            while todo:
                played = subprocess.run([str(self.out/f'batch{start:05}/replay'), ','.join(str(i + 1) for i in todo),
                                         *map(str, traces)], capture_output=True, text=True)
                if played.returncode == 2:
                    raise RuntimeError(played.stderr[-1500:])
                for line in played.stdout.splitlines():
                    if re.fullmatch(r'\d+ (-|\d+ \d+)', line):
                        number, *where = line.split()
                        todo.remove(int(number) - 1)
                        if where != ['-']:
                            self.verdict[int(number) - 1] = [Path(traces[int(where[0])]).name, int(where[1])]
                if played.returncode:                       # the fault makes a loop that never settles
                    self.verdict[todo.pop(0)] = ['no stable value', 0]
        self.batches(work, self.left())

    def look(self):
        """Which of the faults that were not caught can never do anything?"""
        folder = self.out/'second_look'
        folder.mkdir(exist_ok=True)

        def work(start, mine):
            flat = folder/f'{start}.json'
            yosys(f'read_rtlil {self.out}/batch{start:05}.il; flatten -noscopeinfo; memory; opt_clean; techmap; opt_expr; '
                  f'dfflegalize -cell $_DFF_P_ x -cell $_DLATCH_P_ x; {equivalence.SIMPLE}{flat}', folder/f'{start}.log')
            design = equivalence.Design(flat)
            flat.unlink()
            for i in mine:
                blif, var = equivalence.Blif([]), {}
                select = [blif.node('off', [], ''), blif.node('on', [], '1')]

                def source(name, fault):
                    bit = re.fullmatch(r'pin mutsel\[(\d+)\]', name)
                    if bit:
                        return select[fault >> int(bit[1]) & 1]
                    if name not in var:
                        var[name] = f'v{len(var)}'
                        blif.inputs.append(var[name])
                    return var[name]
                blif.design('a', design, lambda name: source(name, 0))
                blif.design('b', design, lambda name: source(name, i + 1))
                pairs = {name: ('a' + net, 'b' + net) for name, net in design.compared.items()}
                answer = equivalence.prove(blif, pairs, folder, f's{i}')
                if not answer['proven'] and 'counterexample' not in answer:
                    raise RuntimeError(f'fault {i}: ABC gave no answer')
                if answer['proven']:
                    self.verdict[i] = 'no effect'
                for path in folder.glob(f's{i}[_.]*'):
                    path.unlink()
        self.batches(work, self.left())


def legal(line):
    """Not in the outputs that we added for the comparison."""
    return 'trw_probe' not in line and 'u_probe' not in line and '-port probe' not in line


def start(args, out):
    shutil.rmtree(out, ignore_errors=True)
    (out/'src').mkdir(parents=True)
    for path in (ROOT/'src').iterdir():
        text = path.read_text()
        (out/'src'/path.name).write_text(with_probe(text, path.name) if path.name in ('trw_chip.v', 'tt_um_tripwire.v') else text)
    (out/'src/trw_probe.v').write_text(PROBE)
    files = ' '.join(f'{out}/src/{n}' for n in sources() + ['trw_probe.v'])
    yosys(f'read_verilog -sv -nosynthesis -DFUNCTIONAL -I{out}/src {files}; read_verilog -lib {out}/src/{MACRO.name}.v; '
          f'hierarchy -check -top tt_um_tripwire; proc; opt_clean; write_rtlil {out}/chip.il; '
          f'mutate -list 100000000 -o {out}/all.txt; '
          f'mutate -list {args.faults + args.faults//8} -seed {args.seed} -o {out}/drawn.txt', out/'draw.log')
    everywhere = sum(map(legal, (out/'all.txt').open()))
    drawn = [line.strip() for line in (out/'drawn.txt').open() if legal(line)][:args.faults]
    (out/'all.txt').unlink()
    print(f'{everywhere} possible faults, {len(drawn)} drawn with seed {args.seed}', flush=True)
    campaign = Campaign(out, drawn, args.batch, args.jobs)
    campaign.batches(campaign.build, range(len(drawn)))
    campaign.play(args.traces[:1])
    campaign.report('first trace')
    campaign.look()
    campaign.report('second look')
    for i in range(1, len(args.traces), 4):
        campaign.play(args.traces[i:i + 4])
        campaign.report(f'{min(i + 4, len(args.traces))} traces')
    campaign.everywhere = everywhere
    return campaign


def go_on(args, out, old):
    drawn = [line.strip() for line in (out/'drawn.txt').open() if legal(line)][:old['drawn']]
    campaign = Campaign(out, drawn, args.batch, args.jobs)
    campaign.everywhere = old['possible']
    campaign.verdict = {i: row['verdict'] for i, row in enumerate(old['faults']) if row['verdict']}
    kept = out/'so_far.json'                                # what a run that was stopped had found
    if kept.exists():
        found = json.loads(kept.read_text())
        campaign.verdict.update({int(i): v for i, v in found['verdict'].items()})
        old['traces'].update(found['traces'])
    if args.traces:
        campaign.batches(campaign.build, campaign.left())
    for i in range(0, len(args.traces), 10):
        campaign.play(args.traces[i:i + 10])
        old['traces'].update({p.name: sha(p) for p in args.traces[i:i + 10]})
        kept.write_text(json.dumps(dict(verdict=campaign.verdict, traces=old['traces'])))
        campaign.report(f'{min(i + 10, len(args.traces))} more traces')
    return campaign


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('traces', nargs='*', type=Path, help='with --more, none: only write the result of a run that was stopped')
    parser.add_argument('--faults', type=int, default=2000)
    parser.add_argument('--seed', type=int, default=2026)
    parser.add_argument('--batch', type=int, default=100, help='faults in one simulator')
    parser.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2)//2))
    parser.add_argument('--more', action='store_true', help='go on with what the last run left')
    parser.add_argument('--output', type=Path, default=ROOT/'build/planted_faults')
    args = parser.parse_args()
    out = args.output.resolve()
    old = json.loads((out/'result.json').read_text()) if args.more else None
    if old:
        campaign = go_on(args, out, old)
    else:
        campaign = start(args, out)
    rows = []
    for i, line in enumerate(campaign.drawn):
        module = re.search(r'-module (\S+)', line)[1]
        rows.append(dict(fault=re.sub(r' -src \S+', '', line)[7:], block=re.search(r'(trw_\w+|tt_um_\w+)$', module.split('\\NU')[0]
                         .split('\\N=')[0].split('\\W')[0].split('\\FULL')[0].split('\\FRAC')[0].split('\\EXTRA')[0])[1],
                         source=sorted({s.rsplit('/', 1)[1] for s in re.findall(r'-src (\S+)', line)}), verdict=campaign.verdict.get(i)))
    kind = lambda row: 'not caught' if not row['verdict'] else 'no effect' if row['verdict'] == 'no effect' else 'caught'
    total = Counter(map(kind, rows))
    result = dict(possible=campaign.everywhere, drawn=len(campaign.drawn), seed=old['seed'] if old else args.seed, **{k.replace(' ', '_'): v for k, v in total.items()},
                  traces={**(old['traces'] if old else {}), **{p.name: sha(p) for p in args.traces}}, faults=rows,
                  source_sha256={p.name: sha(p) for p in sorted((ROOT/'src').iterdir())})
    (out/'result.json').write_text(json.dumps(result, indent=1) + '\n')
    print(f'{"block":16} caught  no effect  not caught')
    for block in sorted({r['block'] for r in rows}):
        count = Counter(kind(r) for r in rows if r['block'] == block)
        print(f'{block:16} {count["caught"]:6} {count["no effect"]:10} {count["not caught"]:11}')
    print(dict(total))
    for i, row in enumerate(rows):
        if not row['verdict']:
            print(i, row['source'], row['fault'])


if __name__ == '__main__':
    main()
