"""Check warm partial-read recovery via a direct repeated START on compiled I2C."""

import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once
from formal_i2c_zero_delay_cursor import MEMORY


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low', type=int, choices=(65, 37, 25), nargs='?', default=37)
    args = parser.parse_args()
    low = args.low
    high = {65: 60, 37: 13, 25: 25}[low]
    base = ROOT / f'build/i2c-native-recovery-pause-{low}-{high}'
    parent = ROOT / f'docs/reports/phase4_i2c_native_recovery_pause_{low}_{high}.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    for path in (Path(__file__).resolve(), parent):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / path) != digest for path, digest in stamp.items()):
        raise ValueError('Warm recovery sources changed')
    if sha(base / 'src/service.sv') != prior['harness_sha256']:
        raise ValueError('Prepare the accepted STOP recovery model first')

    out = ROOT / ('build/i2c-native-recovery-restart' if low == 37 else
                  f'build/i2c-native-recovery-restart-{low}-{high}')
    source, model = out / 'src', out / 'model'
    shutil.copytree(base / 'src', source, dirs_exist_ok=True)
    model.mkdir(exist_ok=True)
    for name in ('design.ys', 'design_prep.ys', 'ascii.ys'):
        shutil.copyfile(base / 'model' / name, model / name)
    service = source / 'service.sv'
    text = service.read_text()
    for before, after in (
        ('''phase==28 || phase==46 ||
        ((phase==33 || phase==34) && read_index==last_bit) ?''',
         'phase==28 || phase==45 ?'),
        ('45: phase<=46;', '45: phase<=47;'),
        ('raw_sda == (phase==16 || phase==45)', 'raw_sda == (phase==16)'),
        ('raw_sda==(read_index!=last_bit && written_byte[7-read_index])',
         'raw_sda==written_byte[7-read_index]'),
        ('delimiters==5 && samples==last_bit+1', 'delimiters==4 && samples==last_bit+1'),
        ('saw_read_direction && memory_debug_state==0', 'saw_read_direction && memory_debug_state==1'),
        ('assert(lane_state==0 &&', 'assert(lane_state==1 &&'),
        ('if(active && phase>=46)', 'if(active && phase>=45)'),
        ('!recovery_started && phase==46', '!recovery_started && phase==45'),
    ):
        text = replace_once(text, before, after)
    service.write_text(text)
    for directory, script in ((source, '../model/design.ys'), (model, 'design_prep.ys'),
                              (model, 'ascii.ys')):
        run_logged(['yosys', '-Q', '-T', script], directory,
                   out / (Path(script).stem + '.log'), MEMORY, 180)
    map_path = model / 'native.map'
    port_map = map_path.read_text()
    [choice] = map(int, re.findall(r'(?m)^wire (\d+) 0 resume_recovery$', port_map))
    if choice < 2 or choice % 2:
        raise ValueError('Resume does not map to a positive AIG input')
    latches = re.findall(r'(?m)^latch (\d+) (\d+) (\S+)$', port_map)
    by_name = {(name, int(bit)): index for index, bit, name in latches}
    widths = {'payload': 7, 'prefix_selector': 3, 'address_case': 2}
    ids = [by_name[name, bit] for name, width in widths.items() for bit in range(width)]
    forgotten = sorted({int(index) for index, bit, name in latches
                        if (name == 'tnow' and int(bit) >= 2) or name == 'receiver.u_rx.tick'})
    checker = base / 'checker.cpp'
    if sha(checker) != prior['checker_sha256']:
        raise ValueError('Changed recovery checker')
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-O3', str(checker), '-o', str(binary)],
               out, out / 'compile.log', MEMORY, 120)
    log = out / 'closure.log'
    result_path = out / 'result.json'
    previous = json.loads(result_path.read_text()) if result_path.is_file() else {}
    identical = (previous.get('status') == 'PASS' and log.is_file() and
                 previous.get('model_sha256') == sha(model / 'native.aag') and
                 previous.get('port_map_sha256') == sha(map_path) and
                 previous.get('checker_sha256') == sha(checker) and
                 previous.get('forgotten_latches') == forgotten and
                 previous.get('log_sha256') == sha(log))
    if not identical:
        run_logged([str(binary), 'native.aag', f'close:{choice//2-1}', *ids,
                    '--forget', *map(str, forgotten)], model, log, MEMORY//2, 600)
    assignments = 2**len(ids)
    [properties] = re.findall(
        rf'(?m)^PASS: {assignments} assignments, closed reachable set, (\d+) properties$',
        log.read_text())
    if any(sha(ROOT / path) != digest for path, digest in stamp.items()):
        raise ValueError('Restart proof sources changed')
    result_path.write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', clocks=[low, high], evidence_reused=identical, properties=int(properties),
        assignments=assignments, parent_model_sha256=prior['model_sha256'],
        checker_sha256=sha(checker), harness_sha256=sha(service),
        model_sha256=sha(model / 'native.aag'), port_map_sha256=sha(map_path),
        log_sha256=sha(log), forgotten_latches=forgotten, phase4_gate_complete=False,
        scope='Direct repeated START after one through seven warm read bits where the '
              'target releases SDA. Arbitrary holds from the prior repeated START. '
              'Checks both guard subscribers, cleared partial frame and TX activity, '
              'coherent SRAM entry, and matching read/write ACK or representative NACK.',
    ), indent=2)+'\n')
    print(f'PASS: {assignments} assignments, closed reachable set, {properties} properties')


if __name__ == '__main__':
    main()
