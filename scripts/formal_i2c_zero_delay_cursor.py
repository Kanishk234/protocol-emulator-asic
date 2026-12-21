"""Prove a cursor quotient and test it in the native I2C pause fixture."""

import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once
from formal_i2c_native_reply_delivery import MONITOR as DELIVERY_MONITOR

OBSERVATIONS = ('q_uf', 'late', 'at_m1', 'pend_go')
CURSOR_WIRES = (
    'q_eff', 'r_eff', 'q_b', 'r_b', 'q_sub_eq', 'q_sub_zero', 'q_sub_m1',
    'q_sub', 'q_uf', 'late_eq', 'late_pe', 'late', 'at_m1', 'pend_go',
    'base_wrap', 'base_inc', 'delay_inc', 'q_inc',
)
MEMORY = 2 * 1024**3


def cursor_cone(text):
    cone = []
    for name in CURSOR_WIRES:
        [assignment] = re.findall(rf'(?m)^    (wire\s+(?:\[[^\]]+\]\s+)?{name}\s*=.*?;)',
                                  text)
        cone.append(assignment)
    return cone


def check_quotient(out, rtl):
    out.mkdir(parents=True, exist_ok=True)
    cone = cursor_cone(rtl.read_text())
    interface = '''input [15:0] eq, input [7:0] er, presc,
    input use_pe, pe_m1, w_fire, pend_v, q_reset, q_delay'''
    check = out / 'quotient.v'
    check.write_text(f'''
module cursor({interface}, output [3:0] observations, output [15:0] next_class);
    wire [11:0] h_d=0;
    {' '.join(cone)}
    assign observations={{{', '.join(OBSERVATIONS)}}};
    assign next_class=q_inc[15] ? q_inc : 16'd0;
endmodule
module quotient({interface}, output equivalent);
    wire [3:0] concrete_observations, reduced_observations;
    wire [15:0] concrete_next, reduced_next;
    cursor concrete(eq,er,presc,use_pe,pe_m1,w_fire,pend_v,q_reset,q_delay,
                    concrete_observations,concrete_next);
    cursor reduced(eq[15] ? eq : 16'd0,er,presc,use_pe,pe_m1,w_fire,pend_v,q_reset,q_delay,
                   reduced_observations,reduced_next);
    assign equivalent={{concrete_observations,concrete_next}}==
                      {{reduced_observations,reduced_next}};
endmodule
''')
    log = out / 'quotient.log'
    run_logged(['yosys', '-Q', '-T', '-p',
                'read_verilog quotient.v; prep -top quotient -flatten; '
                'sat -verify -prove equivalent 1'], out, log, MEMORY, 30)
    if 'SUCCESS' not in log.read_text():
        raise ValueError('Missing cursor quotient SAT result')
    return dict(status='PASS', engine='Yosys SAT', rtl_sha256=sha(rtl),
                miter_sha256=sha(check), log_sha256=sha(log))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quotient-only', action='store_true')
    parser.add_argument('--all-pauses', action='store_true')
    parser.add_argument('--low', type=int, choices=(65, 37, 25), default=37)
    args = parser.parse_args()
    low = args.low
    high = {65: 60, 37: 13, 25: 25}[low]
    setup = 5 if low == 65 else 3
    kind = 'all-pauses' if args.all_pauses else 'response-pauses'
    out = ROOT / f'build/i2c-zero-delay-cursor/{kind}-{low}-{high}'
    rtl = ROOT / 'src/trw_pin_tx.v'
    quotient = check_quotient(out, rtl)
    (out / 'quotient.json').write_text(json.dumps(quotient, indent=2)+'\n')
    if args.quotient_only:
        print('PASS: zero-delay cursor quotient')
        return

    bundle = json.loads((ROOT / 'L5B_BUNDLE_MANIFEST.json').read_text())
    base = ROOT / 'build/formal-i2c-read-reply-pause-response/safety'
    runner = ROOT / 'scripts/formal_i2c_aig_bounded.py'
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    parent = ROOT / 'docs/reports/phase4_i2c_read_reply_service_37_13.json'
    stamp = dict(json.loads(parent.read_text())['source_sha256'])
    delivery = ROOT / 'scripts/formal_i2c_native_reply_delivery.py'
    for path in (rtl, runner, checker, parent, delivery, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    for folder in ('src', 'model'):
        (out / folder).mkdir(exist_ok=True)
        for item, digest in bundle['files'].items():
            file = ROOT / item
            if file.is_relative_to(base / folder):
                stamp[item] = digest
                shutil.copyfile(file, out / file.relative_to(base))
    if any(sha(ROOT / path) != digest for path, digest in stamp.items()):
        raise ValueError('Changed source or fixture')
    source = out / 'src'
    model = out / 'model'
    pin = source / 'trw_pin_tx.v'
    if cursor_cone(pin.read_text()) != cursor_cone(rtl.read_text()):
        raise ValueError('Native TX cursor arithmetic differs from the SAT proof')
    text = replace_once(pin.read_text(), '            eq <= q_inc;',
                        "            eq <= q_inc[15] ? q_inc : 16'd0;")
    text = replace_once(text, '\nendmodule',
                        "\n    always @(posedge clk) if(rst_n) assert(h_d==0);\nendmodule")
    pin.write_text(text)
    service = source / 'service.sv'
    text = replace_once(service.read_text(), 'LOW=37, HIGH=13, SETUP=3;',
                        f'LOW={low}, HIGH={high}, SETUP={setup};')
    if args.all_pauses:
        text = replace_once(text, 'wire advance=(phase!=9 && phase!=10) || resume_response;',
                            'wire advance=resume_response;')
    text = replace_once(text, 'reply_age<=7', 'reply_age<=6')
    text = replace_once(text, '\nendmodule', DELIVERY_MONITOR + '''
    always @(posedge clk) if(active && previous_scl && raw_scl && previous_sda!=raw_sda)
        assert(phase==1 && age==0 && !raw_sda);
endmodule''')
    service.write_text(text)
    (model / 'ascii.ys').write_text('''read_rtlil design_prep.il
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
        f'visited.size() + joined.size() > {state_budget}',
    ))
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-O3', str(checker_source), '-o', str(binary)],
               out, out / 'compile.log', MEMORY, 120)
    log = out / 'closure.log'
    run_logged([str(binary), 'native.aag', f'close:{choice//2-1}', *parameters,
                '--forget', *map(str, forgotten)], model, log, MEMORY//4, 600)
    status = re.search(r'(?m)^PASS: 512 assignments, closed reachable set, (\d+) properties$',
                       log.read_text())
    if not status:
        raise ValueError('Missing complete closure result')
    if any(sha(ROOT / path) != digest for path, digest in stamp.items()):
        raise ValueError('Sources changed during closure')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, quotient=quotient, mode=kind, status='PASS',
        properties=int(status[1]), clocks=dict(low=low, high=high, setup=setup),
        release_edge_bound=7, state_budget=state_budget,
        checker_sha256=sha(checker_source), forgotten_latches=forgotten,
        model_sha256=sha(model / 'native.aag'), port_map_sha256=sha(model / 'native.map'),
        log_sha256=sha(log), phase4_gate_complete=False,
        scope='Initialized read, symbolic successor and controller response. '
              'Arbitrary holds at existing harness phase boundaries. The zero-delay '
              'condition is asserted on the compiled model. No progress fairness claim.',
    ), indent=2)+'\n')
    print(status[0])


if __name__ == '__main__':
    main()
