#!/usr/bin/env python3
"""Would the proofs notice the faults that the random programs and the chip tests did not?

  python scripts/faults_against_proofs.py RESULT.json CHIP.il     both from scripts/planted_faults.py

Takes the faults that no test caught, and puts each one into the block that a proof against ARCHITECTURE.md or ISA.md looks at
(formal_*_reference.py, formal_proof_conditions.py, formal_host_link.py, formal_channel_all.py). There are three answers:
  found     from a reset, the solver finds inputs that make the faulty block do something else than the document says,
  fails     no such inputs in the time given, but the proof does not go through any more,
  harmless  all proofs of this block still go through. Under their conditions the fault changes nothing.
The proofs run on another copy of the block, so a fault is looked up there by its cell: the type, the width, the place in the
source and the signal that it works for.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import difflib
import functools
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import formal_channel_all as channels
import formal_host_link as host
import formal_lane_reference as lane
import formal_proof_conditions as conditions
import reference_proof
from reference_proof import CONNECTED, PROOF, SEARCH, edit

PROOFS = {'trw_pin_bs': ['bitsync_rx', 'bitsync_tx', 'bitsync_clock'], 'trw_pin_tx': ['pin_timed_tx', 'pin_linked_tx'],
          'trw_pin_rx': ['pin_rx'], 'trw_lane': ['lane'], 'trw_alu': ['lane'], 'trw_pin_unit': ['pin_unit'], 'trw_pin_io': ['pin_unit'],
          'trw_host': ['host_map', 'conditions'], 'trw_spi': ['host_spi'],
          **dict.fromkeys(['trw_fabric', 'trw_chan_port', 'trw_chan_prod'], ['channel_all']),
          **dict.fromkeys(['trw_pin_cfg', 'trw_slots', 'trw_pins', 'trw_sync', 'trw_sram', 'trw_chip', 'tt_um_tripwire'], ['conditions'])}
SBY = '[options]\n{options}\n[engines]\n{engine}\n[script]\nread_rtlil design.il\n{fault}\nprep -top {top} -flatten\n{lower}\n[files]\n{design}\n'
TWO_HALVES = {'proof': dict(options='mode prove\ndepth 6\nmulticlock on', engine='smtbmc bitwuzla', lower='opt -fast'),
              'search': dict(options='mode bmc\ndepth 16\nmulticlock on', engine='smtbmc bitwuzla', lower='opt -fast')}


@functools.cache
def lines(file):
    """The simulated chip has a few lines more than src/ (planted_faults.py). Its line number -> ours."""
    ours, theirs = (ROOT/'src'/file.name).read_text().split('\n'), file.read_text().split('\n')
    blocks = difflib.SequenceMatcher(None, theirs, ours, autojunk=False).get_matching_blocks()
    return {str(a + i + 1): str(b + i + 1) for a, b, size in blocks for i in range(size)}


def place(source):
    file, _, at = source.rpartition(':')
    file = Path(file)
    if file.is_absolute() and (ROOT/'src'/file.name).exists():
        at = re.sub(r'\d+(?=\.)', lambda n: lines(file).get(n[0], '?'), at)
    return f'{file.name}:{at}'


def modules(path):
    """RTLIL -> module: {(cell type, place in the source, output width, the signal it works for, how many before it): cell}"""
    found, cells = {}, None
    for line in path.open():
        word = line.split()
        if line.startswith('module '):
            cells = found.setdefault(word[1].lstrip('\\'), [])
            source = ''
        elif line.startswith('  attribute \\src '):
            source = '|'.join(map(place, line.split('"')[1].split('|')))
        elif line.startswith('  cell '):
            cells.append(dict(kind=base(word[1]), source=source, name=word[2].lstrip('\\'), ports={}, width=''))
            source = ''
        elif line.startswith('    parameter ') and word[-2] in ('\\WIDTH', '\\Y_WIDTH'):
            cells[-1]['width'] = word[-1]
        elif line.startswith('    connect '):
            cells[-1]['ports'][word[1]] = line.split(None, 2)[2].strip()
        elif line.startswith('  wire '):
            source = ''
    return {module: named(cells) for module, cells in found.items()}


def named(cells):
    """A case statement becomes one row of multiplexers for each signal, all at the same place in the source."""
    into = {}
    for cell in cells:
        for port in ('\\A', '\\B'):
            for net in re.findall(r'\$procmux\$\d+_\w+', cell['ports'].get(port, '') if 'mux' in cell['kind'] else ''):
                into.setdefault(net, cell)
    out, seen = {}, Counter()
    for cell in cells:
        net, last = '', cell
        for _ in range(1000):
            net = last['ports'].get('\\Y') or last['ports'].get('\\Q') or ''
            if net not in into:
                break
            last = into[net]
        key = cell['kind'], cell['source'], cell['width'], re.sub(r'\$\d+|(?<=\$)/\S*/|:\d+', '', net)
        out[(*key, seen[key])] = cell['name']
        seen[key] += 1
    return out


def base(module):
    found = re.search(r'(?:^|\\)(trw_\w+)', module)
    return found[1] if found else module


class Proof:
    """One proof with one set of parameters: the design as RTLIL, for the search and for the induction."""

    def __init__(self, name, variant, out, settings):
        self.name, self.out = f'{name}, {variant}', out/re.sub(r'\W+', '_', f'{name}_{variant}')
        self.top, self.kinds = settings['top'], {}
        for kind in ('search', 'proof'):
            folder = self.out/kind
            folder.mkdir(parents=True)
            settings['write'](folder, kind)
            files = ' '.join(f for f in settings['files'] if not f.endswith('.vh'))
            parameters = settings['proofs'][variant]
            script = (f'read_verilog -formal -sv {files}; ' + (f'chparam {parameters} {self.top}; ' if parameters else '')
                      + f'hierarchy -check -top {self.top}; proc; opt_clean; write_rtlil design.il')
            subprocess.run(['yosys', '-q', '-p', script], cwd=folder, check=True, capture_output=True)
            run = settings['runs'][kind] if 'runs' in settings else PROOF if kind == 'proof' else dict(options=SEARCH.format(depth=settings['depth']), engine='abc bmc3',
                                                    lower='techmap\nopt -fast\nsetundef -anyseq')
            self.kinds[kind] = folder/'design.il', modules(folder/'design.il'), run

    def ask(self, kind, number, fault, key, limit):
        """True: fails. False: goes through. None: no answer in the time given, or the cell is not in this copy."""
        design, inside, run = self.kinds[kind]
        places = [(m, cells[key]) for m, cells in inside.items() if base(m) == base(fault['-module']) and key in cells]
        places = [p for p in places if p[0] == fault['-module']] or places
        if len(places) != 1:
            return None
        change = ' '.join(f'{k} {v}' for k, v in {**fault, '-module': places[0][0], '-cell': places[0][1]}.items())
        folder = self.out/f'{kind}{number}'
        folder.mkdir()
        (folder/'proof.sby').write_text(SBY.format(**run, fault=f'mutate {change}' if number >= 0 else '', top=self.top, design=design))
        try:
            subprocess.run(['timeout', str(limit), 'sby', '-f', '-d', 'run', 'proof.sby'], cwd=folder, capture_output=True)
            status = (folder/'run/status').read_text().split()[0] if (folder/'run/status').exists() else 'TIMEOUT'
        finally:
            shutil.rmtree(folder)
        if status == 'ERROR':
            print(f'{self.name}, fault {number}: error', file=sys.stderr)
        return {'PASS': False, 'FAIL': True, 'UNKNOWN': True}.get(status)


def settings_of(name):
    """What formal_NAME_reference.py passes to reference_proof.run()."""
    if name == 'lane':
        return dict(top='trw_lane', files=['trw_lane.v', 'trw_alu.v'], proofs={'any program': ''}, depth=12,
                    write=lambda folder, kind: (folder.rmdir(), lane.build(folder, None, lane.PROOF)))
    if name == 'conditions':
        return dict(top='z_top', files=[conditions.PROPS[1], *conditions.FILES], proofs={'whole chip': ''}, depth=16, runs=TWO_HALVES,
                    write=lambda folder, kind: conditions.build(folder, flat=True))
    if name == 'channel_all':
        def write_channels(folder, kind):
            for file in channels.RTL:
                shutil.copy(ROOT/'src'/file, folder)
            shutil.copy(ROOT/'formal/props/channel_all.sv', folder)
        names = channels.S.FABRIC_PRODUCERS
        return dict(top='channel_all', files=[*channels.RTL, 'channel_all.sv'], depth=20, write=write_channels,
                    proofs={n: f"-set SOURCE {i} -set CODE 36'h{channels.code(i):09x} -set WIRES 36'h{channels.WIRES:09x}" for i, n in enumerate(names)},
                    runs={'search': dict(options=SEARCH.format(depth=20), engine='abc bmc3', lower='techmap\nopt -fast\nsetundef -anyseq'),
                          'proof': dict(options='mode prove', engine='abc pdr', lower='')})
    if name.startswith('host_'):
        path, properties, _ = host.JOBS[name[5:]]
        top, files = path.stem, [path.name, 'trw_defs.vh'] + (['trw_spi.v'] if path == host.HOST else [])

        def write_host(folder, kind):
            shutil.copy(ROOT/'src/trw_defs.vh', folder)
            if path == host.HOST:
                (folder/'trw_spi.v').write_text(host.ANY_WORD)
            head, tail = path.read_text().rsplit('endmodule', 1)
            (folder/path.name).write_text(head + (ROOT/'formal/props'/properties).read_text() + 'endmodule' + tail)
        return dict(top=top, files=files, proofs={'any word': '-set NL 2 -set NU 4 -set NC 9' if path == host.HOST else ''},
                    depth=12 if path == host.HOST else 90, write=write_host)
    given, original = {}, reference_proof.run

    def note(what, script, reference, files, top, proofs, known, mistakes, ports=(), depth=24, jobs=4, variants={}):
        def write(folder, kind):
            for file in files:
                shutil.copy(ROOT/'src'/file, folder)
            for file, old, new in ports:                    # on as many lines as before: faults are looked up by line
                lines, same = new.split('\n'), old.count('\n')
                edit(folder/file, old, '\n'.join(lines[:same] + [' '.join(lines[same:])]))
            text = (ROOT/'formal/props'/reference).read_text()
            head, tail = (folder/f'{top}.v').read_text().rsplit('endmodule', 1)
            (folder/f'{top}.v').write_text(head + (text if kind == 'proof' else text[:text.index(CONNECTED)]) + 'endmodule' + tail)
        given.update(top=top, files=files, proofs=proofs, depth=depth, write=write)
    reference_proof.run = note
    try:
        runpy.run_path(str(ROOT/f'scripts/formal_{name}_reference.py'), run_name='__main__')
    finally:
        reference_proof.run = original
    return given


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('result', type=Path)
    parser.add_argument('chip', type=Path)
    parser.add_argument('--every', type=int, default=1, help='only every Nth of these faults')
    parser.add_argument('--only', type=int, nargs='*', help='only the faults with these numbers')
    parser.add_argument('--caught', action='store_true', help='take the faults that the tests did catch, as a check of this script')
    parser.add_argument('--blocks', nargs='*', default=list(PROOFS), help='only faults in these modules')
    parser.add_argument('--output', type=Path, default=ROOT/'build/faults_against_proofs')
    parser.add_argument('--jobs', type=int, default=8)
    parser.add_argument('--seconds', type=int, default=60, help='for one search')
    args = parser.parse_args()
    out = args.output.resolve()
    shutil.rmtree(out, ignore_errors=True)
    chip = modules(args.chip)
    names = {m: {cell: key for key, cell in cells.items()} for m, cells in chip.items()}
    wanted = []
    for number, row in enumerate(json.loads(args.result.read_text())['faults']):
        caught = row['verdict'] and row['verdict'] != 'no effect'
        if row['block'] in args.blocks and (caught if args.caught else not row['verdict']):
            word = row['fault'].split()
            wanted.append((number, dict(zip(word[::2], word[1::2])), row['block']))
    wanted = [w for w in wanted if not args.only or w[0] in args.only][::args.every]
    proofs = {name: [] for block in {w[2] for w in wanted} for name in PROOFS[block]}
    for name in proofs:
        settings = settings_of(name)
        proofs[name] = [Proof(name, variant, out, settings) for variant in settings['proofs']]
    with ThreadPoolExecutor(args.jobs) as pool:
        # Without a fault, every proof must go through and no search may find anything.
        for p, right in [(p, pool.submit(p.ask, 'proof', -1, *any_cell(p), 900)) for ps in proofs.values() for p in ps]:
            if right.result() is not False:
                sys.exit(f'{p.name}: the proof does not go through without a fault')
        print(f'{len(wanted)} faults, {sum(map(len, proofs.values()))} proofs', flush=True)

        def judge(number, fault, block):
            key = names[fault['-module']][fault['-cell']]
            here = [p for name in PROOFS[block] for p in proofs[name] if same_block(p, fault['-module'], chip)]
            kinds = ['proof'] if block in ('trw_lane', 'trw_alu') else ['search', 'proof']
            answer = 'no answer', ''
            for kind in kinds:
                got = []
                for p in here:
                    got.append(p.ask(kind, number, fault, key, args.seconds if kind == 'search' else 900))
                    if got[-1]:
                        answer = 'found' if kind == kinds[0] else 'fails', p.name
                        break
                else:
                    if got and all(g is False for g in got):
                        answer = 'harmless', ''
                    continue
                break
            print(number, block, *answer, flush=True)
            with (out/'so_far.txt').open('a') as file:
                print(number, block, *answer, sep='\t', file=file)
            return dict(block=block, answer=answer[0], proof=answer[1])
        jobs = {w[0]: pool.submit(judge, *w) for w in wanted}
        answers = {number: job.result() for number, job in jobs.items()}
    total = defaultdict(Counter)
    for a in answers.values():
        total[a['block']][a['answer']] += 1
    for block, count in sorted(total.items()):
        print(f'{block:12}', dict(count))
    print(dict(Counter(a['answer'] for a in answers.values())))
    (out/'result.json').write_text(json.dumps(answers, indent=1) + '\n')


def any_cell(proof):
    module, cells = next((m, c) for m, c in proof.kinds['proof'][1].items() if c)
    return {'-module': module}, next(iter(cells))


def same_block(proof, module, chip):
    """A pin unit is full or basic, and the full one has all cells of the basic one. Is the proof's copy this kind?"""
    kind = re.search('(full|basic) unit', proof.name)
    sizes = {m: len(cells) for m, cells in chip.items() if base(m) == base(module)}
    if kind and len(sizes) > 1:
        return (module == max(sizes, key=sizes.get)) == (kind[1] == 'full')
    if module in proof.kinds['search'][1] or base(module) == proof.top:
        return True
    copy = [cells for m, cells in proof.kinds['search'][1].items() if base(m) == base(module)]
    kinds = [m for m in chip if 'trw_' in m and base(m) == base(module) and len(copy) == 1 and set(chip[m]) <= set(copy[0])]
    return bool(kinds) and module == max(kinds, key=lambda m: len(chip[m]))


if __name__ == '__main__':
    main()
