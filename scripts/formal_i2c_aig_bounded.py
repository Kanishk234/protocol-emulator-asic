"""Conservatively prove bounded native I2C models with low memory."""

import argparse
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess

from formal_channels import ROOT, sha
from formal_task_checkpoint import snapshot_manifest


CASES = {
    'readback': ('readback-wire-65-60', ('written_byte',),
                 'phase4_i2c_readback_profiles.json', 'formal_i2c_readback_wire_profile.py',
                 'phase4_i2c_readback_wire_65_60.json', 65, 60),
    'continuation': ('read-continue-wire-65-60', ('written_byte',),
                     'phase4_i2c_readback_profiles.json', 'formal_i2c_read_continue_wire.py',
                     'phase4_i2c_read_continue_wire_65_60.json', 65, 60),
    'reply': ('read-reply-service-65-60', ('warm_value', 'controller_nack'),
              'phase4_i2c_warm_profiles.json', 'formal_i2c_read_reply_service.py',
              'phase4_i2c_read_reply_service_65_60.json', 65, 60),
    'offsets': ('read-reply-pause-offsets',
                ('warm_value', 'controller_nack', 'extra_low', 'extra_high'),
                'phase4_i2c_read_reply_service_37_13.json', 'formal_i2c_read_reply_pause_offsets.py',
                'phase4_i2c_read_reply_pause_offsets.json', 37, 13),
    'response-pause': ('read-reply-pause-response', ('warm_value', 'controller_nack'),
                       'phase4_i2c_read_reply_service_37_13.json', 'formal_i2c_read_reply_pause.py',
                       'phase4_i2c_read_reply_response_closure.json', 37, 13),
    'all-pauses': ('read-reply-pause-response', ('warm_value', 'controller_nack'),
                   'phase4_i2c_read_reply_service_37_13.json', 'formal_i2c_read_reply_pause.py',
                   'phase4_i2c_read_reply_all_pause_closure.json', 37, 13),
    'response-wire': ('read-reply-pause-response', ('warm_value', 'controller_nack'),
                      'phase4_i2c_read_reply_service_37_13.json', 'formal_i2c_read_reply_pause.py',
                      'phase4_i2c_read_reply_response_wire_closure.json', 37, 13),
    'all-wire': ('read-reply-pause-response', ('warm_value', 'controller_nack'),
                 'phase4_i2c_read_reply_service_37_13.json', 'formal_i2c_read_reply_pause.py',
                 'phase4_i2c_read_reply_all_wire_closure.json', 37, 13),
    'fault': ('write-wire-fault', ('written_byte',),
              'phase4_i2c_write_wire_37_13.json', 'formal_i2c_write_wire_fault.py',
              None, 37, 13),
}


def limits(memory):
    def apply():
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_STACK, (1024**2, 1024**2))
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    return apply


def run_logged(args, cwd, log, memory, timeout, expected=0):
    with log.open('w') as stream:
        result = subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                                preexec_fn=limits(memory), timeout=timeout)
    if result.returncode != expected:
        raise ValueError(f'Unexpected exit {result.returncode} from {args[0]}, see {log}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('--pause-phases', choices=('start', 'address', 'payload', 'read',
                                                  'read-from-ack', 'after-start'),
                        help='allow indefinite waits only in this wire phase group')
    args = parser.parse_args()
    if args.pause_phases and args.case != 'all-wire':
        parser.error('--pause-phases requires all-wire')
    name, parameters, parent_name, builder, report_name, low, high = CASES[args.case]
    wire_only = args.case in ('response-wire', 'all-wire')
    all_phases = args.case in ('all-pauses', 'all-wire')
    closure = wire_only or args.case in ('response-pause', 'all-pauses')
    parent = ROOT / 'docs/reports' / parent_name
    stamp = dict(json.loads(parent.read_text())['source_sha256'])
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    paths = [parent, ROOT / 'scripts' / builder, checker, Path(__file__).resolve()]
    if args.case == 'continuation':
        paths.append(ROOT / 'scripts/formal_i2c_readback_wire_profile.py')
    for path in paths:
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / key) != value for key, value in stamp.items()):
        raise ValueError('Original proof dependencies changed')

    base = ROOT / f'build/formal-i2c-{name}'
    snapshot = base / 'safety'
    config = (snapshot / 'config.sby').read_text()
    mode = 'prove' if closure else 'bmc'
    if not re.search(rf'(?m)^mode {mode}$', config):
        raise ValueError('Unexpected original safety configuration')
    depth = None if closure else int(re.search(r'(?m)^depth (\d+)$', config)[1])
    inputs = snapshot_manifest(config, snapshot / 'src')
    if snapshot_manifest(config, base / 'native') != inputs:
        raise ValueError('Native proof inputs differ from the SBY snapshot')

    variant = args.case if not args.pause_phases else f'{args.case}-{args.pause_phases}'
    if args.pause_phases:
        report_name = f'phase4_i2c_read_reply_{args.pause_phases}_wire_closure.json'
    out = ROOT / 'build/i2c-aig-bounded' / variant
    model = out / 'model'
    src = out / 'src'
    model.mkdir(parents=True, exist_ok=True)
    src.mkdir(exist_ok=True)
    for filename in inputs:
        path = src / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(snapshot / 'src' / filename, path)
    if closure:
        service = src / 'service.sv'
        text = service.read_text()
        guard = 'wire advance=(phase!=9 && phase!=10) || resume_response;'
        if 'assume(advance)' in text or text.count(guard) != 1:
            raise ValueError('Expected the corrected native pause fixture')
        if args.pause_phases:
            groups = {'start': (0, 1), 'address': (2, 3, 4, 5),
                      'payload': (6, 7, 8, 11, 12),
                      'read': tuple(range(6, 13)),
                      'read-from-ack': tuple(range(4, 13)),
                      'after-start': tuple(range(2, 13))}
            eligible = ' || '.join(f'phase=={phase}' for phase in groups[args.pause_phases])
            text = text.replace(guard, f'wire advance=!({eligible}) || resume_response;')
        elif all_phases:
            text = text.replace(guard, 'wire advance=resume_response;')
        if wire_only:
            # The wire theorem has its own assertions. The lane service
            # bound and exact delivery count remain separate obligations.
            text, _ = text.split('    reg [3:0] reply_age=0;', 1)
            text += '''    reg [4:0] reply_sda_history=0;
    reg previous_scl=1, previous_sda=1;
    always @(posedge clk) begin
        previous_scl<=raw_scl;
        previous_sda<=raw_sda;
        if(active) begin
            reply_sda_history<={reply_sda_history[3:0],raw_sda};
            if(phase==12 && age==0)
                assert(reply_sda_history=={5{warm_value[7-read_index]}});
            if(previous_scl && raw_scl && previous_sda!=raw_sda)
                assert(phase==1 && age==0 && !raw_sda);
        end
    end
endmodule
'''
        service.write_text(text)
    elaborated_inputs = snapshot_manifest(config, src)
    for script in ('design.ys', 'design_prep.ys'):
        shutil.copyfile(snapshot / 'model' / script, model / script)
    gib = 1024**3
    run_logged(['yosys', '-Q', '-T', '../model/design.ys'], src,
               out / 'elaboration.log', 2*gib, 180)
    run_logged(['yosys', '-Q', '-T', 'design_prep.ys'], model,
               out / 'preparation.log', 2*gib, 180)
    aig_script = model / 'ascii.ys'
    wire_assertions = ('''chformal -assert -remove t:$assert a:src=service.sv:* %d
select -assert-count 13 t:$assert
''' if wire_only else '')
    aig_script.write_text('''read_rtlil design_prep.il
hierarchy -simcheck
delete */t:$print
formalff -assume
flatten
setundef -undriven -anyseq
memory_map
opt -full
delete -output
''' + wire_assertions + '''techmap
opt -fast
aigmap
write_aiger -ascii -symbols -vmap native.map native.aag
''')
    run_logged(['yosys', '-Q', '-T', 'ascii.ys'], model,
               out / 'aiger.log', 2*gib, 180)
    aig = model / 'native.aag'
    port_map = model / 'native.map'
    latches = {}
    for line in port_map.read_text().splitlines():
        match = re.fullmatch(r'latch (\d+) (\d+) (\w+)', line)
        if match and match[3] in parameters:
            key = (match[3], int(match[2]))
            if key in latches:
                raise ValueError(f'Duplicate parameter mapping: {key}')
            latches[key] = match[1]
    parameter_ids = []
    widths = dict(written_byte=8, warm_value=8, controller_nack=1, extra_low=2, extra_high=2)
    for parameter in parameters:
        parameter_ids.extend(latches[(parameter, bit)] for bit in range(widths[parameter]))
    if len(parameter_ids) != len(latches):
        raise ValueError('Unexpected parameter mapping')
    abstraction = []
    partition = []
    if closure:
        [choice_literal] = map(int, re.findall(
            r'^wire (\d+) 0 resume_response$', port_map.read_text(), re.M))
        if choice_literal < 2 or choice_literal % 2:
            raise ValueError('Controller choice does not map to a positive input')
        choice = choice_literal // 2 - 1
        timing = {int(bit): index for index, bit in re.findall(
            r'^latch (\d+) (\d+) tnow$', port_map.read_text(), re.M)}
        if not {0, 1}.issubset(timing):
            raise ValueError('Missing the native SRAM grant phase bits')
        abstraction = [index for bit, index in sorted(timing.items()) if bit >= 2]
        partition = [timing[0], timing[1]]
        for register in ('boot', 'phase', 'age', 'bit_index', 'read_index'):
            bits = re.findall(rf'^latch (\d+) \d+ {register}$', port_map.read_text(), re.M)
            if not bits:
                raise ValueError(f'Missing controller partition register: {register}')
            partition.extend(bits)
        if wire_only:
            partition.extend(re.findall(
                r'^latch (\d+) \d+ (?:observed_frame|observed_tx|guard_state|synced|'
                r'warm_samples|warm_command_seen|reply_sda_history)$', port_map.read_text(), re.M))
            partition = list(dict.fromkeys(partition))
        evaluator_args = [f'close:{choice}', *parameter_ids, '--forget', *abstraction,
                          '--key', *partition]
    else:
        evaluator_args = [str(depth-1), *parameter_ids]
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O3',
                str(checker), '-o', str(binary)], out, out / 'compile.log', gib, 120)
    solver_log = out / 'solver.log'
    run_logged([str(binary), str(aig), *evaluator_args], out,
               solver_log, gib//4, 600, expected=2 if args.case == 'fault' else 0)

    text = solver_log.read_text()
    if args.case == 'fault':
        if not re.search(r'definitely bad mask [1-9a-f][0-9a-f]*', text):
            raise ValueError('Fault control did not exhibit a definite violation')
        status = 'EXPECTED_VIOLATION'
    else:
        extent = 'closed reachable set' if closure else f'{depth} frames'
        if not re.search(rf'(?m)^PASS: {1 << len(parameter_ids)} assignments, {extent}, \d+ properties$', text):
            raise ValueError('Missing complete safety result')
        status = 'PASS'
    if any(sha(ROOT / key) != value for key, value in stamp.items()):
        raise ValueError('Original proof dependencies changed during checking')
    proof = dict(status=status, engine='conservative bit-parallel AIG evaluation',
                 bound=None if closure else depth-1, generated_inputs_sha256=inputs,
                 elaborated_inputs_sha256=elaborated_inputs,
                 forgotten_time_latches=abstraction,
                 partition_latches=partition,
                 enumerated_parameters=parameters, model_sha256=sha(aig),
                 port_map_sha256=sha(port_map), log_sha256=sha(solver_log),
                 yosys_script_sha256={key: sha(model / key) for key in
                                      ('design.ys', 'design_prep.ys', 'ascii.ys')})
    result = dict(source_sha256=stamp, proof=proof,
                  profile='fast_at_20ns' if low == 65 else 'fast_plus_at_20ns',
                  low_clocks=low, high_clocks=high, setup_clocks=5 if low == 65 else 3,
                  phase4_gate_complete=False,
                  scope=(('Native initialized read with arbitrary waits in the '
                          + (f'{args.pause_phases} phases only. ' if args.pause_phases
                             else 'wire phases. ' if all_phases else 'controller response phases. ')
                          + 'Explores every controller transition to a closed reachable set. '
                          'Upper timestamp bits are forgotten; the SRAM grant phase is retained. '
                          + ('Checks the 13 harness wire, token and sample assertions. Internal '
                             'implementation assertions and the lane delivery count and release '
                             'bound are outside this scope. ' if wire_only else ''))
                         if closure else 'Every bounded frame of the prepared native safety task. ')
                        + 'Held parameters are enumerated. Other free inputs and '
                          'unknown initial state are conservatively overapproximated.')
    path = ROOT / 'docs/reports' / report_name if report_name else out / 'result.json'
    path.write_text(json.dumps(result, indent=2)+'\n')
    print(text.rstrip().splitlines()[-1])


if __name__ == '__main__':
    main()
