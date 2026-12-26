#!/usr/bin/env python3
"""Prove the output queue of the full pin unit's BITSYNC engine (P26, D-216).

formal/props/pin_bs_overrun.vh holds an independent list of the tokens. The proof runs on the actual pin unit, with
the production parameters, static configuration and legal timing (formal/props/pin_unit_flags.vh). Each fault below
must fail it.
"""
import json
from concurrent.futures import ThreadPoolExecutor

from formal_channels import ROOT, run, sha
from formal_pin_unit import prepare, proof_inputs
from formal_status_candidate_integration import configure_merged_outputs

FAULTS = {
    'word_keeps_the_place': (': (st_new && st_word);', ": 1'b0;"),
    'status_replaces_a_status': (': (st_new && st_word);', ': st_new;'),
    'new_token_first': ('assign rx_tag  = st_v ? st_t :', "assign rx_tag  = (st_v && !fr_want) ? st_t :"),
    'silent_loss': ('assign ovr_set = !st_open ? n_one :', "assign ovr_set = !st_open ? fr_want :"),
}


def job(name, task, expected, engine, output, fault=None):
    cwd = prepare(output / name)
    configure_merged_outputs(cwd, (output / name / 'src/trw_pin_unit.v').read_text())
    if fault:
        source = output / name / 'src/trw_pin_bs.v'
        text = source.read_text()
        if text.count(fault[0]) != 1:
            raise RuntimeError('Fault anchor missing or ambiguous: ' + name)
        source.write_text(text.replace(*fault))
    result = run('pin_unit.sby', cwd, task, output / (name + '_run'), expected, engine)
    if fault and 'pin_bs_overrun.vh' not in (output / (name + '_run.log')).read_text():
        raise RuntimeError('The fault failed for another reason: ' + name)
    return result


def main():
    output = ROOT / 'build/formal_bs_queue'
    output.mkdir(parents=True, exist_ok=True)
    before = {name: sha(path) for name, path in proof_inputs().items()}
    jobs = {'proof': ('qualified', 'PASS', 'abc pdr'), 'reachable': ('qualified_cover', 'PASS', 'smtbmc z3')}
    jobs.update({name: ('qualified', 'FAIL', 'abc pdr', output, fault) for name, fault in FAULTS.items()})
    with ThreadPoolExecutor(3) as pool:
        futures = {name: pool.submit(job, name, *spec[:3], output, *spec[4:]) for name, spec in jobs.items()}
        results = {name: future.result() for name, future in futures.items()}
    if before != {name: sha(path) for name, path in proof_inputs().items()}:
        raise RuntimeError('A source changed during the proof')
    (output / 'result.json').write_text(json.dumps(
        dict(scope=__doc__, source_sha256=before, runner_sha256=sha(__file__), results=results), indent=2) + '\n')
    print('BITSYNC output queue: proof and cover PASS,', len(FAULTS), 'faults rejected')


if __name__ == '__main__':
    main()
