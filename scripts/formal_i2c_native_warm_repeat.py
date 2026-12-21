"""Check repeated warm readback with persistent native lane and SRAM state."""

import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once
from formal_i2c_zero_delay_cursor import MEMORY


def main():
    base = ROOT / 'build/i2c-native-warm-pause-all-37-13'
    parent = base / 'result.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    stamp[str(Path(__file__).resolve().relative_to(ROOT))] = sha(Path(__file__))
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Warm pause prerequisites changed')
    if prior['status'] != 'PASS' or sha(base / 'src/service.sv') != prior['harness_sha256']:
        raise ValueError('Missing accepted warm-transaction fixture')

    out = ROOT / 'build/i2c-native-warm-repeat'
    source, model = out / 'src', out / 'model'
    shutil.copytree(base / 'src', source, dirs_exist_ok=True)
    model.mkdir(exist_ok=True)
    for name in ('design.ys', 'design_prep.ys', 'ascii.ys'):
        shutil.copyfile(base / 'model' / name, model / name)
    service = source / 'service.sv'
    text = replace_once(service.read_text(), 'wire advance=resume_read;',
                        'wire advance=phase<28 || resume_read;')
    text = replace_once(text, '    (* anyconst *) reg [7:0] written_byte;', '''    (* anyconst *) reg [7:0] initial_payload;
    reg alternate=0;
    wire [7:0] written_byte=alternate ? ~initial_payload : initial_payload;
    wire round_done=running && phase==39 && age==limit && advance;
    always @(posedge clk) if(round_done) alternate<=!alternate;''')
    text = replace_once(text, 'if(advance && age>=limit && phase<39) begin',
                        'if(advance && age>=limit) begin')
    text = replace_once(text, '                    38: phase<=39;',
                        '''                    38: phase<=39;
                    39: begin phase<=0; bit_index<=0; read_index<=0; byte_finished<=0; end''')
    text = replace_once(text, '        if(active && phase>=14) begin',
                        '''        if(round_done) begin
            delimiters<=0;
            samples<=0;
            observed_byte<=0;
        end else if(active && phase>=14) begin''')
    text = replace_once(text, '    reg wrote=0;', '    reg wrote=0, has_stored=0;')
    text = replace_once(text, 'memory_addr==9\'d71 && wrote', "memory_addr==9'd71 && has_stored")
    text = replace_once(text, '    always @(posedge clk) if(running && memory_en && memory_we) begin',
                        '''    always @(posedge clk) if(round_done) wrote<=0;
    else if(running && memory_en && memory_we) begin''')
    text = replace_once(text, '        wrote<=1;', '        wrote<=1; has_stored<=1;')
    text = replace_once(text, '        if(phase==16 && age>=20) begin',
                        '''        if(round_done) begin saw_read_direction<=0; saw_nack<=0; end
        if(phase==16 && age>=20) begin''')
    text = replace_once(text, '        if(loaded && lane_token[35:34]==2\'d1) delimiters_checked<=delimiters_checked+1\'b1;',
                        '''        if(round_done) begin stopped<=0; delimiters_checked<=0; end
        if(loaded && lane_token[35:34]==2'd1) begin
            assert(delimiters_checked<5);
            delimiters_checked<=delimiters_checked+1'b1;
        end''')
    text = replace_once(text, '            stopped<=stopped+1\'b1;',
                        '''            assert(stopped<2);
            stopped<=stopped+1'b1;''')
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
    ids = [by_name['initial_payload', bit] for bit in range(8)]
    forgotten = sorted({int(index) for index, bit, name in latches
                        if (name == 'tnow' and int(bit) >= 2) or name == 'receiver.u_rx.tick'})
    checker_source = out / 'checker.cpp'
    # A bound on exploration resources only. The successful result must close
    # the entire reachable set before either evaluator limit is reached.
    checker_source.write_text(replace_once(
        checker.read_text(), 'visited.size() + joined.size() > 10000',
        'visited.size() + joined.size() > 45000'))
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
        raise ValueError('Repeated warm sources changed during checking')
    witness = out / 'repeat-witness.sv'
    witness_code = replace_once(service.read_text(), '(* anyseq *) reg resume_read;',
                                "wire resume_read=1'b1;")
    witness_code = replace_once(witness_code, '(* anyconst *) reg [7:0] initial_payload;',
                                "wire [7:0] initial_payload=8'ha5;")
    witness.write_text(witness_code + '''
module witness;
    reg clk=0;
    always #1 clk=!clk;
    i2c_first_ack dut(clk);
    integer rounds=0;
    always @(posedge clk) if(dut.round_done) begin
        if(dut.observed_byte !== (rounds[0] ? 8'h5a : 8'ha5) ||
           dut.memory_debug_regs[7:0] !== 8'h28)
            $fatal(1,"Incorrect repeated readback");
        $display("round %0d wrote and read %02x, pointer %02x", rounds,
                 dut.observed_byte,dut.memory_debug_regs[7:0]);
        rounds<=rounds+1;
        if(rounds==2) $finish;
    end
    initial #100000 $fatal(1,"Missing repeat endpoint");
endmodule
''')
    original_tx = ROOT / 'build/formal-i2c-readback-wire-65-60/safety/src/trw_pin_tx.v'
    if stamp[str(original_tx.relative_to(ROOT))] != sha(original_tx):
        raise ValueError('Original TX witness input changed')
    simulation = out / 'repeat-witness.vvp'
    rtl = sorted(path.name for path in source.glob('trw_*.v') if path.name!='trw_pin_tx.v')
    run_logged(['iverilog', '-g2012', '-DTRW_FIRST_ADDRESS_WITNESS', '-I.', '-s', 'witness',
                '-o', str(simulation), *rtl, str(original_tx), str(witness)],
               source, out / 'iverilog.log', MEMORY, 60)
    witness_log = out / 'repeat-witness.log'
    run_logged(['vvp', str(simulation)], source, witness_log, MEMORY, 60)
    replay = witness_log.read_text()
    if replay.count('wrote and read') != 3 or re.search(r'ERROR|FATAL', replay):
        raise ValueError('Native repeat replay failed')
    result_path.write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', parent_result_sha256=sha(parent),
        properties=int(properties), assignments=256, forgotten_latches=forgotten, evidence_reused=identical,
        checker_sha256=sha(checker_source), model_sha256=sha(model / 'native.aag'),
        port_map_sha256=sha(map_path), harness_sha256=sha(service), log_sha256=sha(log),
        native_replay=dict(status='PASS', rounds=3, harness_sha256=sha(witness),
                           log_sha256=sha(witness_log), original_tx_sha256=sha(original_tx)),
        phase4_gate_complete=False,
        scope='Arbitrarily many compiled warm transactions at 37/13 with alternating '
              'symbolic payload and its complement, persistent native lane and SRAM '
              'state, fixed write/reload cadence, arbitrary pauses from repeated START '
              'through the read and STOP. Per-round monitor state alone is cleared.',
    ), indent=2)+'\n')
    print(f'PASS: 256 assignments, closed reachable set, {properties} properties')


if __name__ == '__main__':
    main()
