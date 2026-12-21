"""Check the raw ACK edge to native U0 offer and its wire consequences."""

import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once
from formal_i2c_zero_delay_cursor import MEMORY, check_quotient, cursor_cone
from formal_task_checkpoint import snapshot_manifest


MONITOR = '''
    reg pending_pin_offer=0;
    reg contract_scl=1, contract_sda=1;
    always @(posedge clk) begin
        contract_scl<=raw_scl;
        contract_sda<=raw_sda;
        if(active && contract_scl && raw_scl && contract_sda!=raw_sda)
            assert(phase==1 && age==0 && !raw_sda);
        if(active && !controller_nack) begin
            if(phase==10 && age==12) begin
                assert(warm_command_seen || (available[4] &&
                       heads[89:72]=={`TRW_TAG_DATA,8'h70,warm_value}));
                if(!warm_command_seen && !command_take) pending_pin_offer<=1;
            end
            if(command_take) pending_pin_offer<=0;
            if(pending_pin_offer)
                assert(available[4] && heads[89:72]=={`TRW_TAG_DATA,8'h70,warm_value});
        end
    end
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low', type=int, choices=(65, 37, 25))
    args = parser.parse_args()
    low = args.low
    high, setup = {65: (60, 5), 37: (13, 3), 25: (25, 3)}[low]
    parent = ROOT / 'docs/reports/phase4_i2c_read_reply_response_wire_closure.json'
    parent_receipt = json.loads(parent.read_text())
    stamp = dict(parent_receipt['source_sha256'])
    rtl = ROOT / 'src/trw_pin_tx.v'
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    for path in (parent, rtl, checker, Path(__file__).resolve(),
                 ROOT / 'scripts/formal_i2c_zero_delay_cursor.py',
                 ROOT / 'scripts/formal_i2c_native_reply_delivery.py'):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / path) != digest for path, digest in stamp.items()):
        raise ValueError('Native offer source dependencies changed')

    base = ROOT / 'build/formal-i2c-read-reply-pause-response/safety'
    config = (base / 'config.sby').read_text()
    inputs = snapshot_manifest(config, base / 'src')
    if inputs != parent_receipt['proof']['generated_inputs_sha256']:
        raise ValueError('Native response snapshot differs from the wire receipt')
    out = ROOT / f'build/formal-i2c-wire-native-offer-{low}-{high}'
    source, model = out / 'src', out / 'model'
    shutil.copytree(base / 'src', source, dirs_exist_ok=True)
    model.mkdir(exist_ok=True)
    scripts = ('design.ys', 'design_prep.ys')
    for name in scripts:
        path = base / 'model' / name
        if sha(path) != parent_receipt['proof']['yosys_script_sha256'][name]:
            raise ValueError(f'Changed formal snapshot command file: {name}')
        shutil.copyfile(path, model / name)

    quotient = check_quotient(out, rtl)
    pin = source / 'trw_pin_tx.v'
    text = pin.read_text()
    if cursor_cone(text) != cursor_cone(rtl.read_text()):
        raise ValueError('Native cursor differs from the checked quotient')
    text = replace_once(text, '            eq <= q_inc;',
                        "            eq <= q_inc[15] ? q_inc : 16'd0;")
    pin.write_text(replace_once(text, '\nendmodule',
                                '\n    always @(posedge clk) if(rst_n) assert(h_d==0);\nendmodule'))

    service = source / 'service.sv'
    text = replace_once(service.read_text(), 'LOW=37, HIGH=13, SETUP=3;',
                        f'LOW={low}, HIGH={high}, SETUP={setup};')
    text = replace_once(text, 'wire advance=(phase!=9 && phase!=10) || resume_response;',
                        'wire advance=resume_response;')
    service.write_text(replace_once(text, '\nendmodule', MONITOR + '\nendmodule'))
    ascii_script = model / 'ascii.ys'
    ascii_script.write_text('''read_rtlil design_prep.il
hierarchy -simcheck
delete */t:$print
formalff -assume
flatten
setundef -undriven -anyseq
memory_map
opt -full
delete -output
techmap
opt -fast
aigmap
write_aiger -ascii -symbols -vmap native.map native.aag
''')
    for directory, script in ((source, '../model/design.ys'), (model, 'design_prep.ys'),
                              (model, 'ascii.ys')):
        run_logged(['yosys', '-Q', '-T', script], directory,
                   out / (Path(script).stem + '.log'), MEMORY, 180)
    mapping = (model / 'native.map').read_text()
    [choice] = map(int, re.findall(r'(?m)^wire (\d+) 0 resume_response$', mapping))
    if choice < 2 or choice % 2:
        raise ValueError('Resume does not map to a positive AIG input')
    latches = re.findall(r'(?m)^latch (\d+) (\d+) (\S+)$', mapping)
    by_name = {(name, int(bit)): index for index, bit, name in latches}
    parameters = [by_name['warm_value', bit] for bit in range(8)] + [by_name['controller_nack', 0]]
    forgotten = sorted({int(index) for index, bit, name in latches
                        if (name == 'tnow' and int(bit) >= 2) or name == 'receiver.u_rx.tick'})
    state_budget = 25000 if low == 65 else 10000
    checker_source = out / 'checker.cpp'
    checker_source.write_text(replace_once(
        checker.read_text(), 'visited.size() + joined.size() > 10000',
        f'visited.size() + joined.size() > {state_budget}'))
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O3',
                str(checker_source), '-o', str(binary)], out, out / 'compile.log', MEMORY, 120)
    log = out / 'closure.log'
    run_logged([str(binary), 'native.aag', f'close:{choice//2-1}', *parameters,
                '--forget', *map(str, forgotten)], model, log, MEMORY//4, 180)
    [properties] = re.findall(r'(?m)^PASS: 512 assignments, closed reachable set, (\d+) properties$',
                             log.read_text())
    if any(sha(ROOT / path) != digest for path, digest in stamp.items()):
        raise ValueError('Native offer sources changed during checking')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, quotient=quotient, status='PASS', assignments=512,
        properties=int(properties), offer_edge_bound=12, state_budget=state_budget,
        low_clocks=low, high_clocks=high, setup_clocks=setup,
        generated_inputs_sha256=snapshot_manifest(config, source),
        yosys_script_sha256={name: sha(model / name) for name in (*scripts, 'ascii.ys')},
        checker_sha256=sha(checker_source), forgotten_latches=forgotten,
        model_sha256=sha(model / 'native.aag'), port_map_sha256=sha(model / 'native.map'),
        log_sha256=sha(log), phase4_gate_complete=False,
        scope='Compiled initialized read, symbolic successor, and either controller response. '
              'Arbitrary holds in all fixture phases from idle through the read. '
              'Checks the correct successor U0 offer by raw ACK rise plus twelve, '
              'port stability until take, wire safety and native implementation assertions. '
              'The guard, SRAM and legal sequence premises of the original harness apply. '
              'No STOP/restart or liveness after indefinitely withheld SCL edges.',
    ), indent=2)+'\n')
    print(log.read_text().splitlines()[-1])


if __name__ == '__main__':
    main()
