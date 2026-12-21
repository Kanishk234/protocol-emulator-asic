"""Close the native warm-read suffix under arbitrary controller holds."""

import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once
from formal_i2c_recovery_guard_delivery import MONITOR as DELIMITER_MONITOR
from formal_i2c_zero_delay_cursor import MEMORY, check_quotient, cursor_cone


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low', type=int, choices=(65, 37, 25))
    parser.add_argument('--all-phases', action='store_true')
    args = parser.parse_args()
    low = args.low
    high = {65: 60, 37: 13, 25: 25}[low]
    profile = f'{low}-{high}'
    suffix = '' if low == 65 else f'_{low}_{high}'
    parent = ROOT / f'docs/reports/phase4_i2c_native_readback_entry{suffix}.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    base = ROOT / ('build/i2c-native-readback-entry' if low == 65 else
                  f'build/i2c-native-readback-entry-{profile}')
    kind = 'all' if args.all_phases else 'read'
    out = ROOT / f'build/i2c-native-warm-pause-{kind}-{profile}'
    source, model = out / 'src', out / 'model'
    source.mkdir(parents=True, exist_ok=True)
    model.mkdir(exist_ok=True)
    cursor = ROOT / 'scripts/formal_i2c_zero_delay_cursor.py'
    rtl = ROOT / 'src/trw_pin_tx.v'
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    delimiter = ROOT / 'scripts/formal_i2c_recovery_guard_delivery.py'
    for path in (parent, cursor, rtl, checker, delimiter, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Warm pause source dependencies changed')
    service = base / 'src/service.sv'
    if sha(service) != prior['harness_sha256']:
        raise ValueError('Warm readback fixture changed')
    for item, digest in stamp.items():
        path = ROOT / item
        warm_base = ROOT / 'build/formal-i2c-readback-wire-65-60/safety'
        if path.is_relative_to(warm_base / 'src') and path.name != 'service.sv':
            shutil.copyfile(path, source / path.name)
    shutil.copyfile(service, source / 'service.sv')
    for name in ('design.ys', 'design_prep.ys', 'ascii.ys'):
        shutil.copyfile(base / 'model' / name, model / name)
    quotient = check_quotient(out, rtl)
    pin = source / 'trw_pin_tx.v'
    if cursor_cone(pin.read_text()) != cursor_cone(rtl.read_text()):
        raise ValueError('Native cursor differs from the checked quotient')
    text = replace_once(pin.read_text(), '            eq <= q_inc;',
                        "            eq <= q_inc[15] ? q_inc : 16'd0;")
    pin.write_text(replace_once(text, '\nendmodule',
                                "\n    always @(posedge clk) if(rst_n) assert(h_d==0);\nendmodule"))
    service = source / 'service.sv'
    text, removed = re.subn(r'(?s)\n    // BOUNDED_ENDPOINT_BEGIN.*?    // BOUNDED_ENDPOINT_END\n',
                            '', service.read_text())
    if removed != 1:
        raise ValueError('Expected one bounded-only endpoint monitor')
    text = replace_once(text, '''    (* anyseq *) reg advance;
    always @(posedge clk) assume(advance);''', '''    (* anyseq *) reg resume_read;
    wire advance=phase<28 || resume_read;''')
    if args.all_phases:
        text = replace_once(text, 'wire advance=phase<28 || resume_read;',
                            'wire advance=resume_read;')
    if low != 65:
        text = replace_once(text, '(* anyconst *) reg [1:0] start_offset;',
                            "localparam [1:0] start_offset=0;")
    text = replace_once(text, 'phase==1 ? 39 :', 'phase==39 ? 31 : phase==1 ? 39 :')
    deadline = 69 * (low + high) + 160
    terminal = f'if(tnow=={deadline})'
    if text.count(terminal) != 2:
        raise ValueError('Unexpected terminal property inventory')
    text = text.replace(terminal, 'if(phase==39 && age==20)')
    text = replace_once(text, '\nendmodule', DELIMITER_MONITOR + '''
    reg [1:0] stopped=0;
    reg [2:0] delimiters_checked=0;
    always @(posedge clk) if(active) begin
        if(loaded && lane_token[35:34]==2'd1) delimiters_checked<=delimiters_checked+1'b1;
        if(memory_take[1] && heads[71:54]=={`TRW_TAG_CTRL,16'h3002}) begin
            assert(memory_idle && (!memory_valid[0] || released[6]));
            stopped<=stopped+1'b1;
        end
        if(phase==34 && age==0 && read_index==0)
            assert(memory_valid[0] && released[6]);
        if(phase==39 && age==20) assert(stopped==2 && delimiters_checked==5);
    end
endmodule''')
    service.write_text(text)
    for directory, script in ((source, '../model/design.ys'), (model, 'design_prep.ys'),
                              (model, 'ascii.ys')):
        run_logged(['yosys', '-Q', '-T', script], directory,
                   out / (Path(script).stem + '.log'), MEMORY, 180)
    map_path = model / 'native.map'
    port_map = map_path.read_text()
    [choice] = map(int, re.findall(r'(?m)^wire (\d+) 0 resume_read$', port_map))
    if choice < 2 or choice % 2:
        raise ValueError('Resume does not map to a positive AIG input')
    latches = re.findall(r'(?m)^latch (\d+) (\d+) (\S+)$', port_map)
    by_name = {(name, int(bit)): index for index, bit, name in latches}
    ids = [by_name['written_byte', bit] for bit in range(8)]
    forgotten = sorted({int(index) for index, bit, name in latches
                        if (name == 'tnow' and int(bit) >= 2) or name == 'receiver.u_rx.tick'})
    state_budget = 45000 if low == 65 else 25000
    checker_source = out / 'checker.cpp'
    checker_source.write_text(replace_once(
        checker.read_text(), 'visited.size() + joined.size() > 10000',
        f'visited.size() + joined.size() > {state_budget}',
    ))
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-O3', str(checker_source), '-o', str(binary)],
               out, out / 'compile.log', MEMORY, 120)
    log = out / 'closure.log'
    result_path = out / 'result.json'
    previous = json.loads(result_path.read_text()) if result_path.is_file() else {}
    identical = (previous.get('status') == 'PASS' and log.is_file() and
                 previous.get('model_sha256') == sha(model / 'native.aag') and
                 previous.get('port_map_sha256') == sha(map_path) and
                 previous.get('checker_sha256') == sha(checker_source) and
                 previous.get('forgotten_latches') == forgotten and
                 previous.get('log_sha256') == sha(log))
    if not identical:
        run_logged([str(binary), 'native.aag', f'close:{choice//2-1}', *ids,
                    '--forget', *map(str, forgotten)], model, log, MEMORY//2, 600)
    [properties] = re.findall(r'(?m)^PASS: 256 assignments, closed reachable set, (\d+) properties$',
                             log.read_text())
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Warm pause sources changed during checking')
    result_path.write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', quotient=quotient, clocks=[low, high],
        properties=int(properties), assignments=256, forgotten_latches=forgotten,
        state_budget=state_budget, checker_sha256=sha(checker_source), evidence_reused=identical,
        model_sha256=sha(model / 'native.aag'), port_map_sha256=sha(map_path),
        harness_sha256=sha(service), log_sha256=sha(log), phase4_gate_complete=False,
        scope=('Compiled write, pointer reload, repeated START, warm read, NACK and STOP. '
               'Arbitrary holds across all phases. Checks five guard/memory delimiter takes, '
               'no pending native work at STOP and the retained endpoint. No progress fairness.'
               if args.all_phases else
               'Fixed write and pointer reload followed by arbitrary holds from repeated START. '
               'Checks warm read, NACK, five delimiter takes and post-STOP idle.'),
    ), indent=2)+'\n')
    print(f'PASS: 256 assignments, closed reachable set, {properties} properties')


if __name__ == '__main__':
    main()
