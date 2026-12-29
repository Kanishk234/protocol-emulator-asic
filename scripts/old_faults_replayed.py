#!/usr/bin/env python3
"""Would the recordings for the FPGA board notice the faults of v1.1.0?

  python scripts/old_faults_replayed.py FOLDER...            folders with *.rpl.gz

Puts one old fault at a time back into a copy of src/, builds the whole chip with Verilator and plays every recording on it
(test_internal/gl_replay/replay.cpp, all 24 output pins on every clock). A fault counts as noticed if a recording differs. The
chip as it is has to match all of them. The changes are those that the proofs plant ("BUGS #... again"), so each is known to
bring the fault back. Needs the project venv and Verilator. JOBS: how many builds at once (4).
"""
from concurrent.futures import ThreadPoolExecutor
import gzip
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
OUT = ROOT/'build/old_faults'
# Two that the proofs do not plant by name, because the search of a proof is shorter than they need.
MORE = {158: ('trw_pin_bs.v', "if (dcnt != 11'h7ff) ", ''),
        189: ('trw_pin_tx.v', "q_old  = q_delay ? (q_sub[15:0] == 16'h7fff) : (q_b == 16'h7fff);", "q_old  = 1'b0;")}
MACRO = next(ROOT.glob('macro/*/RM_IHPSG13_1P_core_behavioral_bm_bist.v')).parent
MODEL = 'RM_IHPSG13_1P_512x16_c2_bm_bist.v'                 # src/ has an empty module of this name, for the layout tools


def faults():
    """{number: (file, right, wrong)} from the mistakes that the proofs plant."""
    found = dict(MORE)
    for script in sorted((ROOT/'scripts').glob('formal_*.py')):
        text = script.read_text()
        if 'BUGS #' not in text or 'again' not in text:
            continue
        names = runpy.run_path(str(script), run_name='read')
        for table in names.values():
            if not isinstance(table, dict):
                continue
            for name, change in table.items():
                number = re.search(r'BUGS #(\d+) again', str(name))
                if not number:
                    continue
                flat = []
                for part in change:
                    flat += part if isinstance(part, tuple) else [part]
                file = next((Path(part).name for part in flat if str(part).endswith('.v')), None)
                pairs = [(a, b) for a, b in zip(flat, flat[1:]) if file and isinstance(a, str) and a in (ROOT/'src'/file).read_text()]
                if not pairs:
                    print(f'{script.name}, {name}: not a change of one place in src/', file=sys.stderr)
                    continue
                found[int(number[1])] = (file, *pairs[0])
    return found


def play(number, change, recordings):
    """Build the chip with this change. Returns recordings that differ. Three are enough."""
    folder = OUT/str(number)
    shutil.copytree(ROOT/'src', folder/'src')
    if change:
        file, right, wrong = change
        text = (folder/'src'/file).read_text()
        assert text.count(right) == 1, (number, text.count(right))
        (folder/'src'/file).write_text(text.replace(right, wrong))
    with (folder/'build.log').open('w') as log:
        subprocess.run(['verilator', '--cc', '--exe', '--build', '-O3', '-CFLAGS', '-O2', '-j', '2', '--no-timing', '--top-module',
                        'tt_um_tripwire', '-Wno-fatal', '-Wno-lint', '-Wno-style', '-DFUNCTIONAL', f'-I{folder}/src', '-Mdir',
                        folder/'obj', '-o', 'replay', *sorted(path for path in (folder/'src').glob('*.v') if path.name != MODEL), MACRO/MODEL,
                        MACRO/'RM_IHPSG13_1P_core_behavioral_bm_bist.v', ROOT/'test_internal/gl_replay/replay.cpp'],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    differ = []
    for some in range(0, len(recordings), 8):
        names = recordings[some:some + 8]
        done = subprocess.run([folder/'obj/replay', *names], capture_output=True, text=True, cwd=OUT/'recordings').stdout
        lines = [line.split() for line in done.split('\n') if line]
        assert [line[0] for line in lines] == names, (number, lines)
        differ += [line[0] for line in lines if line[3] != 'same']
        if change and len(differ) >= 3:
            break
    return differ


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    (OUT/'recordings').mkdir(parents=True)
    for folder in sys.argv[1:]:
        for path in Path(folder).glob('*.rpl.gz'):
            (OUT/'recordings'/path.name[:-7]).write_bytes(gzip.decompress(path.read_bytes()))
    recordings = sorted((path.name for path in (OUT/'recordings').iterdir()), key=lambda name: (not name.startswith('random'), name))
    changes = faults()
    print(f'{len(recordings)} recordings, {len(changes)} old faults', flush=True)
    missed = 0
    with ThreadPoolExecutor(int(os.environ.get('JOBS', 4))) as pool:
        jobs = {0: pool.submit(play, 0, None, recordings)}
        jobs.update({n: pool.submit(play, n, change, recordings) for n, change in sorted(changes.items())})
        for number, job in jobs.items():
            differ = job.result()
            if not number:
                print(f'the chip as it is: {len(recordings) - len(differ)} of {len(recordings)} the same', *differ[:9], flush=True)
                if differ:
                    sys.exit('It has to match all of them. Nothing can be said about the faults.')
                continue
            missed += not differ
            print(f'BUGS #{number} in {changes[number][0]}:', f'noticed by {", ".join(differ[:3])}' if differ else
                  'NOT noticed', flush=True)
    return bool(missed)


if __name__ == '__main__':
    sys.exit(main())
