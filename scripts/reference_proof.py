"""Run a proof that a block does the same as a second one written from ARCHITECTURE.md (used by formal_*_reference.py).

The reference, a file in formal/props/, goes into a copy of the real module, before its last `endmodule`. Three kinds of runs:
  - proofs: an induction from any state in which the two agree, so it holds for any length of time after a reset,
  - known differences: the comparison without the exception for a known fault of the chip must fail,
  - planted mistakes: one line of the real source is changed. From a reset, the solver must find a difference in what other
    blocks and the host can see.
Arguments: the names of the runs, or `proofs` for the first kind only.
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

CONNECTED = '    // How the two keep the same things.'              # from here on, the reference looks at the inside of the block
SBY = """[options]
{options}
[engines]
{engine}
[script]
read_verilog -formal -sv {define} {verilog}
chparam {parameters} {top}
prep -top {top} -flatten
{lower}
[files]
{files}
"""
SOLVER = os.environ.get('SOLVER', 'bitwuzla')                 # SOLVER=yices repeats the proofs with another one
PROOF = dict(options='mode prove\ndepth 2', engine=f'smtbmc {SOLVER}', lower='opt -fast')
SEARCH = 'mode bmc\ndepth {depth}\naigsmt none'


def edit(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError(f'{path.name} has changed, this no longer fits: {old}')
    path.write_text(text.replace(old, new))


def run(what, script, reference, files, top, proofs, known, mistakes, ports=(), depth=24, jobs=4, variants={}):
    """proofs: name -> parameters for chparam. known: name -> define that removes the exception.
    mistakes: name -> (file, old text, new text), or with a define that limits the search to a few settings. ports: edits that bring the state of a block inside `top` out.
    variants: name of a mistake -> parameters, if not those of the first proof."""
    out = ROOT/'build'/script
    shutil.rmtree(out, ignore_errors=True)
    reference = ROOT/'formal/props'/reference
    inputs = [reference, *(ROOT/'src'/name for name in files)]
    before = {p.name: sha(p) for p in inputs}
    basic = next(iter(proofs.values()))

    def one(name):
        folder, proof = out/re.sub(r'\W+', '_', name), name in proofs
        define = known.get(name) or (mistakes.get(name, ()) + (None,) * 4)[3]
        folder.mkdir(parents=True)
        for file in files:
            shutil.copy(ROOT/'src'/file, folder)
        if name in mistakes:
            file, *change = mistakes[name]
            edit(folder/file, *change[:2])
        for file, *change in ports:
            edit(folder/file, *change)
        text = reference.read_text()
        if not proof:
            text = text[:text.index(CONNECTED)]
        head, tail = (folder/f'{top}.v').read_text().rsplit('endmodule', 1)
        (folder/f'{top}.v').write_text(head + text + 'endmodule' + tail)
        settings = PROOF if proof else dict(options=SEARCH.format(depth=depth), engine='abc bmc3',
                                            lower='techmap\nopt -fast\nsetundef -anyseq')
        (folder/'proof.sby').write_text(SBY.format(
            **settings, top=top, parameters=proofs.get(name, variants.get(name, basic)), define=f'-D{define}' if define else '',
            files='\n'.join(files), verilog=' '.join(f for f in files if f.endswith('.v'))))
        begin = time.monotonic()
        subprocess.run(['sby', '-f', '-d', 'run', 'proof.sby'], cwd=folder, capture_output=True, timeout=1800)
        status = (folder/'run/status').read_text().split()[0]
        seconds = round(time.monotonic() - begin, 1)
        right = status == ('PASS' if proof else 'FAIL')
        print(f'{name}: {"proven" if status == "PASS" else "found" if status == "FAIL" else status}, {seconds} s'
              f'{"" if right else "  NOT EXPECTED"}', flush=True)
        return dict(status=status, seconds=seconds, right=right)

    names = [n for n in [*proofs, *known, *mistakes] if not sys.argv[1:] or n in sys.argv[1:] or ('proofs' in sys.argv[1:] and n in proofs)]
    with ThreadPoolExecutor(jobs) as pool:
        results = dict(zip(names, pool.map(one, names)))
    if before != {p.name: sha(p) for p in inputs}:
        raise RuntimeError('inputs changed during the run')
    (out/'result.json').write_text(json.dumps(dict(sha256=before, results=results), indent=2) + '\n')
    if not all(r['right'] for r in results.values()):
        sys.exit(f'{what}: NOT as expected')
    if not sys.argv[1:]:
        but = f' but for {", ".join(known)}' if known else ''
        print(f'{what} = ARCHITECTURE.md{but}: proven; {len(mistakes)} of {len(mistakes)} planted mistakes found')
