"""Check every frame of a prepared BTOR proof with one terminal SAT query."""

import argparse
from functools import cache
import json
from pathlib import Path
import re
import subprocess
import time

from formal_channels import ROOT, sha
from formal_task_checkpoint import snapshot_manifest


def check_extendible_constraints(model):
    # A prefix satisfying these constraints can repeat its last valuation of
    # inputs and free states. Constant and held states also preserve it.
    nodes = {}
    next_states = {}
    for line in model.splitlines():
        tokens = line.split(';', 1)[0].split()
        if tokens:
            label, op, *args = tokens
            nodes[int(label)] = (op, args)
            if op == 'next':
                next_states[int(args[1])] = int(args[2])

    @cache
    def stable_operand(label):
        op, args = nodes[label]
        if op in ('input', 'const', 'constd', 'consth', 'zero', 'one', 'ones'):
            return True
        if op == 'state':
            return next_states.get(label, label) == label
        if op == 'slice':
            return stable_operand(int(args[1]))
        if op in ('not', 'and', 'or', 'xor', 'eq', 'neq', 'ult', 'ulte', 'ugt', 'ugte'):
            return all(stable_operand(int(value)) for value in args[1:])
        return False

    for op, args in nodes.values():
        if op == 'constraint' and not stable_operand(int(args[0])):
            raise ValueError('An environmental constraint could prevent prefix extension')


def accumulate_bad(model):
    lines = model.splitlines()
    [bad] = [(i, line.split()) for i, line in enumerate(lines)
             if re.fullmatch(r'\d+ bad \d+', line)]
    index, (_, _, predicate) = bad
    [bit] = [line.split()[0] for line in lines if re.fullmatch(r'\d+ sort bitvec 1', line)]
    label = max(int(line.split()[0]) for line in lines if re.match(r'^\d+ ', line)) + 1
    assert label > int(predicate)
    lines[index:index + 1] = [
        f'{label} zero {bit}',
        f'{label+1} state {bit} seen_bad',
        f'{label+2} init {bit} {label+1} {label}',
        f'{label+3} or {bit} {label+1} {predicate}',
        f'{label+4} next {bit} {label+1} {label+3}',
        f'{label+5} bad {label+3}',
    ]
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model_dir', type=Path, help='SBY work directory')
    parser.add_argument('--expect', choices=('PASS', 'FAIL'), default='PASS')
    args = parser.parse_args()
    root = args.model_dir.resolve()
    config = root / 'config.sby'
    config_text = config.read_text()
    if re.search(r'(?m)^mode bmc$', config_text) is None:
        raise ValueError('Expected a bounded safety configuration')
    [depth] = re.findall(r'(?m)^depth (\d+)$', config_text)
    bound = int(depth) - 1
    inputs = snapshot_manifest(config_text, root / 'src')
    original = root / 'model/design_btor_single.btor'
    out = root / 'sticky'
    out.mkdir(exist_ok=True)
    model = out / 'model.btor'
    original_text = original.read_text()
    check_extendible_constraints(original_text)
    model.write_text(accumulate_bad(original_text))
    log = out / 'solver.log'
    start = time.monotonic()
    with log.open('w') as stream:
        result = subprocess.run(['btormc', '-v', '1', '--stop-first', '1',
                                 '-kmin', str(bound), '-kmax', str(bound), str(model)],
                                stdout=stream, stderr=subprocess.STDOUT, timeout=1500)
    text = log.read_text()
    expected = (f'bad state property 0 at bound k = {bound} UNSATISFIABLE'
                if args.expect == 'PASS' else
                f'bad state property 0 reachable at bound k = {bound} SATISFIABLE')
    if result.returncode or expected not in text:
        raise ValueError(f'Expected {args.expect} at step {bound}, see {log}')
    output = dict(status=args.expect, engine='btormc', bound=bound,
                  seconds=round(time.monotonic()-start, 3),
                  model_sha256=sha(original), accumulated_model_sha256=sha(model),
                  config_sha256=sha(config), generated_inputs_sha256=inputs,
                  log_sha256=sha(log), runner_sha256=sha(Path(__file__)),
                  environment='Constraints depend only on free inputs and states or held constants.',
                  transformation='Initialize seen_bad to zero, update with '
                                 'seen_bad OR bad, and check this disjunction at the final frame.',
                  phase4_gate_complete=False)
    (out / 'result.json').write_text(json.dumps(output, indent=2) + '\n')
    print(f'{args.expect}: checked all frames through {bound} in {output["seconds"]}s')


if __name__ == '__main__':
    main()
