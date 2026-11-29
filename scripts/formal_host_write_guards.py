#!/usr/bin/env python3
"""Check shared write guards on exact host and SPI RTL, including fault controls."""
import argparse
import json
from pathlib import Path
import subprocess

from formal_channels import ROOT, sha


FAULTS = (
    ('no-slot-guard', ' && !run[g];', ';'),
    ('no-pin-guard', 'wire w_pc   = wr && !(|run)', 'wire w_pc   = wr'),
    ('no-sram-issue-guard', 'host_slot && hp_v && (!hp_we || !(|run))', 'host_slot && hp_v'),
    ('no-sram-discard', 'mem_en || (hp_v && hp_we && (|run))', 'mem_en'),
)


def main(rtl_dir, output):
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / 'result.json'
    if receipt.exists():
        receipt.unlink()
    sources = ('trw_host.v', 'trw_spi.v', 'trw_defs.vh')
    hashes = {name: sha(rtl_dir / name) for name in sources}
    for name in sources:
        (output / name).write_bytes((rtl_dir / name).read_bytes())
    source = (output / 'trw_host.v').read_text()
    properties = ROOT / 'formal/props/host_write_guards.vh'
    if source.count('endmodule') != 1:
        raise ValueError('Expected one host module')
    instrumented = source.replace('endmodule', properties.read_text() + 'endmodule')
    variants = {'native': instrumented}
    for name, old, new in FAULTS:
        if instrumented.count(old) != 1:
            raise ValueError(f'Missing or ambiguous {name} mutation anchor')
        variants[name] = instrumented.replace(old, new)

    results = {}
    for lanes, units, consumers in ((2, 4, 9), (3, 6, 13)):
        profile = f'{lanes}x{units}'
        results[profile] = {}
        for name, text in variants.items():
            native = name == 'native'
            options = '-seq 2 -tempinduct -maxsteps 4 -verify' if native else '-seq 3'
            expected = 'Induction step proven: SUCCESS!' if native else 'model found: FAIL!'
            rtl = f'{name}.v'
            (output / rtl).write_text(text)
            command = (
                f'read_verilog -formal -sv -I. {rtl} trw_spi.v; '
                f'chparam -set NL {lanes} -set NU {units} -set NC {consumers} trw_host; '
                'prep -top trw_host -flatten; chformal -lower; '
                f'sat {options} -prove-asserts'
            )
            run = subprocess.run(['yosys', '-QT', '-p', command], cwd=output,
                                 capture_output=True, text=True)
            log = output / f'{profile}-{name}.log'
            log.write_text(run.stdout + run.stderr)
            if run.returncode or expected not in run.stdout:
                raise RuntimeError(f'Unexpected {profile} {name} proof result, see {log}')
            results[profile][name] = 'proved' if native else 'counterexample'
            print(f'{profile} {name}: {results[profile][name]}')

    if any(sha(rtl_dir / name) != digest or sha(output / name) != digest
           for name, digest in hashes.items()):
        raise RuntimeError('Host proof sources changed during verification')
    receipt.write_text(json.dumps({
        'source_sha256': hashes,
        'properties_sha256': sha(properties),
        'runner_sha256': sha(__file__),
        'yosys_version': subprocess.check_output(['yosys', '-V'], text=True).strip(),
        'results': results,
    }, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rtl-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/formal_host_write_guards')
    args = parser.parse_args()
    main(args.rtl_dir.resolve(), args.output.resolve())
