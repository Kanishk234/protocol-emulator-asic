"""Check inter-transaction entry after a legally interrupted warm I2C read."""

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
    parser.add_argument('low', type=int, choices=(65, 37, 25), nargs='?', default=37)
    args = parser.parse_args()
    low = args.low
    high = {65: 60, 37: 13, 25: 25}[low]
    base = ROOT / f'build/i2c-native-warm-stop-{low}-{high}'
    parent = ROOT / f'docs/reports/phase4_i2c_native_warm_stop_{low}_{high}.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    if sha(base / 'src/service.sv') != prior['harness_sha256']:
        raise ValueError('Prepare the source-bound warm STOP fixture first')
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    rtl = ROOT / 'src/trw_pin_tx.v'
    for path in (parent, rtl, checker, Path(__file__).resolve(),
                 ROOT / 'scripts/formal_i2c_recovery_guard_delivery.py',
                 ROOT / 'scripts/formal_i2c_zero_delay_cursor.py'):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Recovery prerequisites changed')

    out = ROOT / f'build/i2c-native-recovery-pause-{low}-{high}'
    source, model = out / 'src', out / 'model'
    source.mkdir(parents=True, exist_ok=True)
    model.mkdir(exist_ok=True)
    baseline = ROOT / 'build/formal-i2c-readback-wire-65-60/safety'
    for item in stamp:
        path = ROOT / item
        if path.is_relative_to(baseline / 'src') and path.name != 'service.sv':
            shutil.copyfile(path, source / path.name)
    for name in ('design.ys', 'design_prep.ys', 'ascii.ys'):
        shutil.copyfile(base / 'model' / name, model / name)
    quotient = check_quotient(out, rtl)
    pin = source / 'trw_pin_tx.v'
    if cursor_cone(pin.read_text()) != cursor_cone(rtl.read_text()):
        raise ValueError('Native cursor differs from the proven quotient')
    text = replace_once(pin.read_text(), '            eq <= q_inc;',
                        "            eq <= q_inc[15] ? q_inc : 16'd0;")
    pin.write_text(replace_once(text, '\nendmodule',
                                "\n    always @(posedge clk) if(rst_n) assert(h_d==0);\nendmodule"))

    text = (base / 'src/service.sv').read_text()
    text, removed = re.subn(r'(?s)    // BOUNDED_ENDPOINT_BEGIN.*?    // BOUNDED_ENDPOINT_END\n',
                            '', text)
    if removed != 1:
        raise ValueError('Expected one bounded-only endpoint monitor')
    text = replace_once(text, '''    (* anyseq *) reg advance;
    always @(posedge clk) assume(advance);''', '''    (* anyseq *) reg resume_recovery;
    wire advance=phase<28 || resume_recovery;''')
    text = replace_once(text, '(* anyconst *) reg [1:0] start_offset;',
                        "localparam [1:0] start_offset=0;")
    text = replace_once(text, '(* anyconst *) reg [7:0] payload;',
                        '''(* anyconst *) reg [6:0] payload;
    (* anyconst *) reg [1:0] address_case;
    wire matched = address_case<2;
    wire [7:0] recovery_address = address_case==0 ? 8'ha0 :
                                  address_case==1 ? 8'ha1 : 8'ha2;''')
    text = replace_once(text, "wire [7:0] written_byte = payload | (8'h80 >> last_bit);",
                        '''wire [7:0] stop_bit = 8'h80 >> last_bit;
    wire [7:0] low_mask = stop_bit-1'b1;
    wire [7:0] data_bits = {1'b0,payload};
    wire [7:0] written_byte = (data_bits & low_mask) | stop_bit |
                             ((data_bits << 1) & ~(low_mask | stop_bit));''')
    text = replace_once(text, 'phase==47 || phase==48 ? address[7-read_index]',
                        'phase==47 || phase==48 ? recovery_address[7-read_index]')
    text = replace_once(text, 'if(phase==21 || phase==25 || phase==32 || phase==50) assert(target_low && !raw_sda);',
                        '''if(phase==21 || phase==25 || phase==32) assert(target_low && !raw_sda);
            if(phase==50) assert(target_low==matched && raw_sda!=matched);''')
    text = replace_once(text, '((phase==20 || phase==24 || phase==31 || phase==49) && age>=ACK_SETUP_START)',
                        '((phase==20 || phase==24 || phase==31) && age>=ACK_SETUP_START)')
    text = replace_once(text, '            if(phase==34) begin',
                        '''            if(phase==49 && age>=ACK_SETUP_START) assert(target_low==matched);
            if(phase==34) begin''')
    # The following low phase is terminal. Before it, the recovered address
    # ACK or NACK must have held through the complete high phase.
    text = replace_once(text, 'phase==1 ? 39 :', 'phase==51 ? 40 : phase==1 ? 39 :')
    text = replace_once(text, 'if(phase==51 && age>=3) assert(!target_oe && raw_sda);',
                        'if(phase==51 && age>=3 && address_case!=1) assert(!target_oe && raw_sda);')
    text = replace_once(text, '            assert(raw_sda && !target_oe);',
                        '            if(address_case!=1) assert(raw_sda && !target_oe);')
    deadline = 79 * (low + high) + 160
    terminal = f'if(tnow=={deadline})'
    if text.count(terminal) != 2:
        raise ValueError('Changed warm STOP endpoint inventory')
    text = text.replace(terminal, 'if(phase==51 && age==30)')
    text = replace_once(text, '''            assert(saw_read_direction && memory_debug_state==0 && memory_idle);''',
                        '''            assert(saw_read_direction && memory_debug_state==0 && memory_idle);
            assert(lane_state==0 && !available[0] && !available[1] && !available[3]);
            assert(released[4] && released[5]);
            assert(lane_pending==0 && lane_pipeline==0 && !lane_rir);
            assert(native_lane_regs[15:0]==16'h7000);
            assert(observed_frame==0 && native_rx_override==0 && native_quiet==0);
            assert(observed_tx[29:24]==0 && !observed_tx[3]);''')
    service = source / 'service.sv'
    service.write_text(replace_once(text, '\nendmodule', DELIMITER_MONITOR + '''
    always @(posedge clk) if(active && phase==34 && age==0 && read_index==0)
        assert(memory_valid[0] && released[6]);
    reg recovery_started=0, recovery_direction_seen=0;
    always @(posedge clk) if(active && phase>=46) begin
        if(memory_take[1] && heads[71:54]=={`TRW_TAG_CTRL,16'h3009}) begin
            assert(!recovery_started && phase==46 && age<=8);
            recovery_started<=1;
        end
        if(memory_take[1] && heads[71:70]==`TRW_TAG_DATA) begin
            assert(matched && recovery_started && !recovery_direction_seen && (phase>=49 || (phase==48 && read_index==7)));
            recovery_direction_seen<=1;
        end
        if(phase==51 && age==30) assert(recovery_started && recovery_direction_seen==matched);
    end
endmodule'''))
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
    checker_source = out / 'checker.cpp'
    state_budget = 45000 if low == 65 else 35000
    checker_source.write_text(replace_once(
        checker.read_text(), 'visited.size() + joined.size() > 10000',
        f'visited.size() + joined.size() > {state_budget}'))
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-O3', str(checker_source), '-o', str(binary)],
               out, out / 'compile.log', MEMORY, 120)
    log = out / 'closure.log'
    run_logged([str(binary), 'native.aag', f'close:{choice//2-1}', *ids,
                '--forget', *map(str, forgotten)], model, log, MEMORY//2, 600)
    assignments = 2**len(ids)
    [properties] = re.findall(
        rf'(?m)^PASS: {assignments} assignments, closed reachable set, (\d+) properties$',
        log.read_text())
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Recovery sources changed during checking')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', quotient=quotient, clocks=[low, high], state_budget=state_budget,
        properties=int(properties), assignments=assignments, forgotten_latches=forgotten,
        checker_sha256=sha(checker_source), model_sha256=sha(model / 'native.aag'),
        port_map_sha256=sha(map_path), harness_sha256=sha(service),
        log_sha256=sha(log), phase4_gate_complete=False,
        scope='Warm partial-read STOP at any of the first seven bits with SDA released. '
              'Arbitrary holds from the preceding repeated START through recovery. Checks '
              'both delimiter subscribers, quiescent queues and SRAM at bus-free entry, '
              'and the next matching read/write ACK or representative unmatched NACK. Native START taken by phase 46 age 8. Direction cannot be taken before the final address sample.',
    ), indent=2)+'\n')
    print(f'PASS: {assignments} assignments, closed reachable set, {properties} properties')


if __name__ == '__main__':
    main()
