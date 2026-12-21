"""Run the bounded warm EEPROM wire sequence at three I2C clock profiles."""

import json
import re
import subprocess
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_native_read_logic import prepare as prepare_cold
from formal_i2c_prefix_composition import replace_once
from tripc.compiler import compile_file
from tripc.linked_budget import compose_linked_response
from tripc.response import analyze_queries, compiled_image_hash

PROFILES = (('fast_at_20ns', 65, 60, 5), ('fast_plus_at_20ns', 37, 13, 3),
            ('fast_plus_at_20ns', 25, 25, 3))
PROGRAM = 'programs/i2c_target_eeprom_guard.trw'
QUERIES = 'programs/analysis/i2c_memory_response.json'
BUDGET = 'programs/analysis/i2c_memory_linked_budget.json'


def extend_cold(text):
    for old,new in (
        ('(* anyconst *) reg [7:0] address;', "wire [7:0] address=8'ha1;\n    (* anyconst *) reg controller_nack;"),
        ('phase!=2 && phase!=4 && phase!=6 && phase!=8;', 'phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=9 && phase!=11;'),
        ('phase==0 || phase>=4 ?', '(phase==9 || phase==10) ? controller_nack : phase==0 || phase>=4 ?'),
        ('age>=limit && phase<8', 'age>=limit && phase<13'),
        ('else begin read_index<=read_index+1\'b1;phase<=6;end',
         '''else begin read_index<=read_index+1'b1;phase<=6;end
                    8: phase<=9;
                    9: phase<=10;
                    10: begin read_index<=0; phase<=controller_nack ? 13 : 11;end
                    11: phase<=12;
                    12: if(read_index==7) phase<=13;
                        else begin read_index<=read_index+1;phase<=11;end'''),
        ("9'd33: initial_word=16'h00ff;", "9'd33: initial_word=16'h00a5;"),
    ):
        text=replace_once(text,old,new)
    # Use the actual lane and memory model, retaining the cold wire oracle.
    # Cold-only history assertions stop at their original endpoint, before
    # the controller publishes any further token.
    text=text.replace('always @(posedge clk) if(active) begin\n        assert(!memory_valid',
                      'always @(posedge clk) if(active && phase<=8) begin\n        assert(!memory_valid')
    text=text.replace("memory_debug_regs[31:16]==16'hff","(memory_debug_regs[31:16]==16'hff || memory_debug_regs[31:16]==16'ha5)").replace("if(memory_pipeline[5]) assert(memory_operand==16'h00ff);","if(memory_pipeline[5]) assert(memory_operand==16'h00a5);")
    a=text.index('    wire [10:0] memory_access;')
    text=text[:a]+'''    wire [10:0] memory_access;
    reg [3:0] warm_samples=0;
    reg [7:0] warm_byte=0;
    always @(posedge clk) if(active && phase>=9) begin
        if(phase==10) assert(!target_oe && raw_sda==controller_nack);
        if(phase==12 && sample) begin
            assert(warm_samples<8);
            assert(raw_sda==((8'ha5 >> (7-warm_samples)) & 1));
            warm_samples<=warm_samples+1;
            warm_byte<={warm_byte[6:0],raw_sda};
        end
        if(phase==13) begin
            if(controller_nack) assert(!target_oe && warm_samples==0);
            else assert(warm_samples==8 && warm_byte==8'ha5);
        end
        cover(phase==13 && controller_nack && !target_oe);
        cover(phase==13 && !controller_nack && warm_byte==8'ha5);
    end
endmodule
'''
    text=replace_once(text,'else if(running) begin\n            assert(phase<=8 && age<=limit);','else if(running && phase<=8) begin\n            assert(age<=limit);')
    text=replace_once(text,'                    done<=1;','                    // Continue to the warm byte.')
    text=replace_once(text,'else if(running && command_take && command_seen) begin',
        'else if(running && phase<=8 && command_take && command_seen) begin')
    text=replace_once(text,"phase==3 && bit_index==7 ? 6'd12 : 6'd3;",
        "(phase==3 && bit_index==7 || phase==10) ? 6'd12 : 6'd3;")
    text=replace_once(text,'    reg [3:0] warm_samples=0;',
        '    reg warm_command_seen=0;\n    reg [3:0] warm_samples=0;')
    text=replace_once(text,'        if(phase==10) assert(!target_oe && raw_sda==controller_nack);',
        '''        if(command_take) begin
            assert(!warm_command_seen && !controller_nack);
            assert(heads[89:72]=={`TRW_TAG_DATA,16'h70a5});
            warm_command_seen<=1;
        end
        if(phase==10) assert(!target_oe && raw_sda==controller_nack);''')
    text=replace_once(text,"else assert(warm_samples==8 && warm_byte==8'ha5);",
        "else assert(warm_command_seen && warm_samples==8 && warm_byte==8'ha5);")

    return text


def profile_testbench(text):
    # The cold history assertions have their own formal acceptance. Keep
    # the warm assertions and observe the full-rate address ACK directly.
    cold, warm = text.split('    reg warm_command_seen=0;', 1)
    cold, count = re.subn(r'\bassert\s*\(.*?\);', 'begin end ', cold, flags=re.S)
    if count < 100:
        raise ValueError('Unexpected cold assertion inventory')
    text = cold + """    integer ack_low_clocks=0;
    always @(posedge clk) if(active) begin
        if(phase==4) ack_low_clocks <= raw_sda ? 0 : ack_low_clocks+1;
        if(phase==4 && age>=LOW-SETUP) assert(!raw_sda);
        if(phase==5) assert(!raw_sda);
        if(phase==7) assert(raw_sda);
        if(phase==12) assert(raw_sda==((8'ha5 >> (7-read_index)) & 1));
    end
""" + '    reg warm_command_seen=0;' + warm
    text = replace_once(text, '(* anyseq *) reg advance;', "wire advance=1'b1;")
    text = replace_once(text, '(* anyconst *) reg controller_nack;',
        'wire controller_nack=`NACK;\n    localparam LOW=`LOW, HIGH=`HIGH, SETUP=`SETUP;')
    text = replace_once(text, 'reg [5:0] age=0;', 'reg [6:0] age=0;')
    text = replace_once(text, next(line for line in text.splitlines() if 'wire [5:0] limit=' in line),
        "    wire [6:0] limit = phase==1 ? 7'd39 : phase==8 ? 7'd3 : "
        "phase==9 ? LOW-5 : raw_scl ? HIGH-1 : LOW-1;")
    text = re.sub(r'(?m)^\s*cover\([^\n]*\);\n', '\n', text)
    return text + """
module profile_runner;
    reg clk=0;
    always #5 clk=~clk;
    i2c_first_ack dut(.clk(clk));
    initial begin
        repeat (3500) @(negedge clk);
        if (dut.phase!==13) $fatal(1, "Warm endpoint not reached");
        if (dut.controller_nack ? dut.target_oe!==0 : dut.warm_byte!==8'ha5)
            $fatal(1, "Unexpected warm endpoint");
        $display("profile LOW=%d HIGH=%d nack=%b byte=%h ack_setup=%0d",
                 dut.LOW,dut.HIGH,dut.controller_nack,dut.warm_byte,dut.ack_low_clocks);
        $finish;
    end
endmodule
"""


def main():
    root = ROOT / 'build/formal-i2c-warm-profiles'
    folder = root / 'native'
    root.mkdir(parents=True, exist_ok=True)
    result_path = root / 'result.json'
    result_path.unlink(missing_ok=True)
    parent = ROOT / 'docs/reports/phase4_i2c_native_read_induction.json'
    parent_stamp = json.loads(parent.read_text())['source_sha256']
    inputs = set(parent_stamp)
    inputs.update((str(parent.relative_to(ROOT)), str(Path(__file__).resolve().relative_to(ROOT)),
                   PROGRAM, QUERIES, BUDGET))
    stamp = {name: sha(ROOT / name) for name in sorted(inputs)}
    if any(stamp[name] != digest for name, digest in parent_stamp.items()):
        raise ValueError('Warm profile inputs differ from the cold proof receipt')
    native_image, _ = prepare_cold(folder)
    testbench = folder / 'profile-sim.sv'
    testbench.write_text(profile_testbench(extend_cold((folder / 'service.sv').read_text())))
    rtl = sorted(map(str, folder.glob('*.v')))
    image, _ = compile_file(ROOT / PROGRAM)
    if compiled_image_hash(image) != compiled_image_hash(native_image):
        raise ValueError('Compiled firmware differs from the native harness image')
    queries = json.loads((ROOT / QUERIES).read_text())
    budget = json.loads((ROOT / BUDGET).read_text())
    address_contract = compose_linked_response(image, analyze_queries(image, queries)['address_ack'], budget)
    if address_contract['status'] != 'conditional_pass':
        raise ValueError('Compiler address ACK timing contract did not pass')
    results = []
    for profile, low, high, setup in PROFILES:
        bound = address_contract['profiles'][profile]
        if not bound['passes'] or setup != bound['required_setup']:
            raise ValueError(f'Mismatched compiler timing profile {profile}')
        for nack in (0, 1):
            output = root / f'profile-{low}-{high}-{nack}.vvp'
            subprocess.run(['iverilog', '-g2012', '-I', str(folder), '-D', f'LOW={low}',
                            '-D', f'HIGH={high}', '-D', f'SETUP={setup}', '-D', f'NACK={nack}',
                            '-s', 'profile_runner', '-o', str(output), *rtl, str(testbench)],
                           check=True, capture_output=True, text=True)
            run = subprocess.run(['vvp', str(output)], cwd=folder, check=True,
                                 capture_output=True, text=True)
            if re.search(r'ERROR|FATAL', run.stdout + run.stderr) or 'profile LOW=' not in run.stdout:
                raise ValueError(run.stdout + run.stderr)
            measured = re.search(r'ack_setup=(\d+)', run.stdout)
            if not measured or int(measured[1]) < bound['target_low_setup_bound_clocks']:
                raise ValueError(f'Address ACK setup contradicts compiler bound: {run.stdout}')
            results.append(dict(profile=profile, low_clocks=low, high_clocks=high,
                                checked_ack_setup_clocks=setup, observed_ack_setup_clocks=int(measured[1]),
                                compiler_conditional_setup_bound_clocks=bound['target_low_setup_bound_clocks'],
                                controller_nack=bool(nack), expected_second_byte=None if nack else 0xa5,
                                simulation=run.stdout.splitlines()[0]))
    if stamp != {name: sha(ROOT / name) for name in stamp}:
        raise ValueError('Warm profile inputs changed')
    result_path.write_text(json.dumps(dict(source_sha256=stamp, testbench_sha256=sha(testbench),
        cases=results, compiled_image_sha256=compiled_image_hash(image),
        compiler_address_contract=address_contract, phase4_gate_complete=False,
        scope='Six finite native-wire simulations at 50 MHz, fixed address and clock phases. '
              'Address ACK setup/hold, first-byte wire levels, controller response, and next-byte or release. '
              'This evidence does not establish an unbounded timing property.'), indent=2) + '\n')
    print(f'{len(results)} native warm profile simulations passed')


if __name__ == '__main__':
    main()
