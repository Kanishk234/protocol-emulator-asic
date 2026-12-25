#!/usr/bin/env python3
"""Record chip-level simulations as pin vectors for the PYNQ-Z2 replay block.

Each test in test_internal/chip and test_internal/fpga/replay, and one model-level test per program from
tools/kernels/tests, runs unchanged on the ASIC RTL with the SRAM macro model. A test that fails, or that reaches inside the chip, is not recorded. Needs Icarus and the venv, and
greenlet in the Python that cocotb runs under.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import contextlib
import gzip
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
CHIP = ROOT / 'test_internal/chip'
EXTRA = ROOT / 'test_internal/fpga/replay'


def tests(pattern):
    for path in sorted([*CHIP.glob('test_*.py'), *EXTRA.glob('test_*.py')]):
        if path.stem == 'test_profiles':
            continue
        source = path.read_text()
        if re.search(r'\bu_chip\b|\bGATES\b.*skip', source):
            continue                                        # looks at signals the board cannot reach
        for node in ast.parse(source).body:
            if isinstance(node, ast.AsyncFunctionDef) and node.name.startswith('test_') and node.decorator_list:
                marks = ' '.join(ast.unparse(mark) for mark in node.decorator_list)
                if 'stage=99' not in marks and re.search(pattern, f'{path.stem}.{node.name}'):
                    yield path.stem, node.name


def profiles(pattern, env):
    """The model-level firmware tests, one per program, run on the RTL by test_profiles.py."""
    listing = subprocess.check_output([sys.executable, str(EXTRA / 'test_profiles.py')], env=env, text=True)
    for line in listing.splitlines():
        program, profile = line.split(maxsplit=1)
        if re.search(pattern, f'profile.{program}'):
            yield 'test_profiles', 'test_profile', program, profile


class Runner:
    """Runs each command in its own process group. Stopping only make would leave the simulator running."""

    def __init__(self):
        self.lock, self.active, self.stopped = threading.Lock(), set(), False

    def run(self, command, timeout, **options):
        with self.lock:
            if self.stopped:
                raise InterruptedError
            process = subprocess.Popen(command, start_new_session=True, **options)
            self.active.add(process)
        try:
            process.wait(timeout)
        except subprocess.TimeoutExpired:
            self.kill(process)
            process.wait()
            raise
        finally:
            with self.lock:
                self.active.discard(process)

    def stop(self):
        """Stop everything that still runs, and start nothing new."""
        with self.lock:
            self.stopped = True
            for process in self.active:
                self.kill(process)

    @staticmethod
    def kill(process):
        if process.poll() is None:
            with contextlib.suppress(ProcessLookupError):   # it ended just now
                os.killpg(process.pid, signal.SIGKILL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--match', default='', help='regular expression on module.test')
    parser.add_argument('--src', type=Path, default=ROOT / 'src', help='chip RTL directory')
    parser.add_argument('--missing', action='store_true', help='skip tests that already have a recording')
    parser.add_argument('--jobs', type=int, default=10)
    parser.add_argument('--timeout', type=int, default=900)
    args = parser.parse_args()
    out = args.output.resolve()
    (out / 'work').mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, COMPILE_ARGS='-s recorder -gno-strict-declaration', PYTHONDONTWRITEBYTECODE='1',
               PYTHONPATH=f'{EXTRA}:{CHIP}:{ROOT / "tools"}:{os.environ.get("PYTHONPATH", "")}')
    # Some tests insist on a path for their own result file.
    for name in ('I2C_ARBITRATION', 'I2C_ARBITRATION_1MHZ', 'I2C_NORMAL', 'I2C_STANDARD', 'SPI_MODES', 'UART_PARITY',
                 'UART_RATES'):
        env.setdefault(f'TRIPWIRE_{name}_RESULT', str(out / 'work' / f'{name.lower()}.json'))
    base = ['make', '-C', str(CHIP), f'SIM_BUILD={out}/work/sim', f'SRC_DIR={args.src.resolve()}',
            f'EXTRA_VERILOG_SOURCES={EXTRA}/recorder.v']
    subprocess.run([*base, f'{out}/work/sim/sim.vvp'], env=env, check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)

    def record(item):
        module, test, *profile = item
        name, start = f'{module[5:]}.{test[5:]}', time.time()
        extra = {}
        if profile:
            name, extra = f'profile.{profile[0]}', {'REPLAY_PROFILE': profile[1]}
        trace, log = out / 'work' / f'{name}.hex', out / 'work' / f'{name}.log'
        if args.missing and (out / f'{name}.rpl.gz').is_file():
            return f'KEPT {name}'
        attempts = [extra, dict(extra, REPLAY_EAGER='1')] if profile else [extra]
        for settings in attempts:
            with log.open('w') as stream:
                try:
                    runner.run([*base, f'COCOTB_TEST_MODULES={module}', f'COCOTB_PLUSARGS=+trace={trace} -none',
                                f'COCOTB_RESULTS_FILE={out}/work/{name}.xml'], args.timeout,
                               env=dict(env, **settings, COCOTB_TEST_FILTER=rf'\.{test}\\b'),
                               stdout=stream, stderr=subprocess.STDOUT)
                except subprocess.TimeoutExpired:
                    return f'TIMEOUT {name}'
            summary = re.search(r'TESTS=(\d+) PASS=(\d+) FAIL=0 SKIP=0', log.read_text())
            if trace.is_file() and summary and summary[1] == summary[2] != '0':
                break
        else:
            return f'SKIP {name}: the simulation did not pass ({log})'
        words = b''.join(int(line, 16).to_bytes(8, 'little') for line in trace.read_text().split())
        trace.unlink()
        (out / f'{name}.rpl.gz').write_bytes(gzip.compress(words, 6, mtime=0))
        clocks = sum(int.from_bytes(words[i:i + 8], 'little') >> 43 for i in range(0, len(words), 8))
        return f'OK {name}: {summary[1]} tests, {clocks} clocks, {len(words) // 8} words, {time.time() - start:.0f} s'

    runner = Runner()
    for number in (signal.SIGTERM, signal.SIGHUP):          # end like Ctrl-C, so that the simulators stop too
        if signal.getsignal(number) != signal.SIG_IGN:      # nohup ignores SIGHUP
            signal.signal(number, lambda *_: sys.exit(1))
    with ThreadPoolExecutor(args.jobs) as pool:
        try:
            for line in pool.map(record, [*tests(args.match), *profiles(args.match, env)]):
                print(line, flush=True)
        finally:
            runner.stop()


if __name__ == '__main__':
    main()
