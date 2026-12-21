"""Check compiled EEPROM write ACKs at each Phase 4 I2C clock profile."""
import argparse
import json
import re
from pathlib import Path
from subprocess import run

from check_i2c_warm_profiles import PROFILES
from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_i2c_warm_timing import prepare


def write_sequence(text):
    start=text.index("    wire [7:0] address=")
    stop=text.index("    wire [1:0] synced;",start)
    text=text[:start]+"""    wire [7:0] address=8'ha0;
    (* anyseq *) reg advance;
    always @(posedge clk) assume(advance);
    wire [7:0] pointer=8'h25;
    reg [3:0] phase=0;
    reg [5:0] age=0;
    reg [2:0] bit_index=0;
    wire [5:0] limit=phase==1 ? 6'd39 :
        ((phase==3 && bit_index==7) || (phase==7 && read_index==7)) ? 6'd12 : 6'd3;
    wire raw_scl=phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10;
    wire master_sda=phase==1 ? 1'b0 : phase==2 || phase==3 ? address[7-bit_index] :
                    phase==6 || phase==7 ? pointer[7-read_index] : 1'b1;
    wire target_out,target_oe,command_take;
    wire target_low=mux_oe[8] && !mux_out[8];
    wire raw_sda=master_sda && !target_low;
    reg byte_finished=0;
    always @(posedge clk) begin
        if(!active) begin phase<=0; age<=0; bit_index<=0; byte_finished<=0;read_index<=0;end
        else begin
            if(age<limit) age<=age+1'b1;
            if(advance && age>=limit && phase<10) begin
                age<=0;
                case(phase)
                    0: phase<=1;
                    1: phase<=2;
                    2: phase<=3;
                    3: if(bit_index==7) begin byte_finished<=1; phase<=4; end
                       else begin bit_index<=bit_index+1'b1;phase<=2;end
                    4: phase<=5;
                    5: phase<=6;
                    6: phase<=7;
                    7: if(read_index==7) phase<=8;
                       else begin read_index<=read_index+1'b1;phase<=6;end
                    8: phase<=9;
                    9: phase<=10;
                endcase
            end
        end
    end
"""+text[stop:]
    text=text.replace("            if(ack_finished && !is_read) done<=1;", "")
    text=text[:text.index('    reg warm_command_seen=0;')]+"""    always @(posedge clk) if(active) begin
        assert(!rx_overrun && !rx_late && !guard_late);
        if(phase==5 || phase==9) assert(target_low && !raw_sda);
        if(phase==7) assert(!target_oe && raw_sda==pointer[7-read_index]);
        if((phase==4 || phase==8) && age>=3) assert(target_low);
        if(phase==10 && age>=3) assert(!target_oe && raw_sda);
        if(tnow==250) assert(phase==10);
        cover(phase==10 && age>=3 && memory_debug_regs[7:0]==pointer && !target_oe);
    end
endmodule
"""
    s=text
    for old,new in [
        ("wire [7:0] pointer=8'h25;", "wire [7:0] pointer=8'h27;\n    (* anyconst *) reg [7:0] written_byte;"),
        ('(phase==7 && read_index==7))', '((phase==7 || phase==11) && read_index==7))'),
        ('phase!=8 && phase!=10;', 'phase!=8 && phase!=10 && phase!=12 && phase!=14;'),
        ("phase==6 || phase==7 ? pointer[7-read_index] : 1'b1;",
         "phase==6 || phase==7 ? pointer[7-read_index] :\n                    phase==10 || phase==11 ? written_byte[7-read_index] : 1'b1;"),
        ('age>=limit && phase<10', 'age>=limit && phase<14'),
        ('                    9: phase<=10;', '''                    9: begin read_index<=0; phase<=10;end
                    10: phase<=11;
                    11: if(read_index==7) phase<=12;
                        else begin read_index<=read_index+1'b1;phase<=10;end
                    12: phase<=13;
                    13: phase<=14;'''),
        ("    always @(posedge clk) if(active) begin\n        assert(!rx_overrun", """    reg wrote=0;
    reg [15:0] stored=16'h00ff;
    always @(posedge clk) if(running && memory_en && memory_we) begin
        assert(!wrote && memory_addr==9'd71 && memory_wdata=={8'd0,written_byte});
        wrote<=1;
        stored<=memory_wdata;
    end
    always @(posedge clk) if(active) begin
        assert(!rx_overrun"""),
        ('if(phase==5 || phase==9)', 'if(phase==5 || phase==9 || phase==13)'),
        ('        if((phase==4 || phase==8) && age>=3) assert(target_low);',
         '''        if(phase==11) assert(!target_oe && raw_sda==written_byte[7-read_index]);
        if((phase==4 || phase==8 || phase==12) && age>=3) assert(target_low);'''),
        ('''        if(phase==10 && age>=3) assert(!target_oe && raw_sda);
        if(tnow==250) assert(phase==10);
        cover(phase==10 && age>=3 && memory_debug_regs[7:0]==pointer && !target_oe);''',
         '''        if(phase==14 && age>=3) assert(!target_oe && raw_sda);
        if(tnow==390) assert(phase==14 && wrote && stored=={8'd0,written_byte}
                             && memory_debug_regs[7:0]==8'h20);
        cover(tnow==390 && wrote && stored==16'h00a6 && memory_debug_regs[7:0]==8'h20);'''),
    ]:
        s=replace_once(s,old,new)
    s=replace_once(s,'memory_data<=initial_word(memory_addr);',"""memory_data<=(memory_addr==9'd71 && wrote) ? stored : initial_word(memory_addr);""")
    return s



def extend_readback(text):
    """Append STOP, a random-read pointer update, repeated START, and readback."""
    text = replace_once(text, 'reg [3:0] phase=0;', 'reg [5:0] phase=0;')
    text = replace_once(text, 'phase!=12 && phase!=14;', '''phase!=12 && phase!=14 &&
        phase!=18 && phase!=20 && phase!=22 && phase!=24 && phase!=26 &&
        phase!=29 && phase!=31 && phase!=33 && phase!=35 && phase!=37;''')
    text = replace_once(text, "phase==10 || phase==11 ? written_byte[7-read_index] : 1'b1;", """
        phase==10 || phase==11 ? written_byte[7-read_index] :
        phase==14 || phase==15 || phase==17 || phase==28 || phase==37 || phase==38 ? 1'b0 :
        phase==18 || phase==19 ? address[7-read_index] :
        phase==22 || phase==23 ? pointer[7-read_index] :
        phase==29 || phase==30 ? ((8'ha1 >> (7-read_index)) & 1'b1) : 1'b1;""")
    text = replace_once(text, 'phase<14', 'phase<39')
    text = replace_once(text, '                    13: phase<=14;', '''                    13: phase<=14;
                    14: phase<=15;
                    15: phase<=16;
                    16: phase<=17;
                    17: begin read_index<=0;phase<=18;end
                    18: phase<=19;
                    19: if(read_index==7) phase<=20;
                        else begin read_index<=read_index+1'b1;phase<=18;end
                    20: phase<=21;
                    21: begin read_index<=0;phase<=22;end
                    22: phase<=23;
                    23: if(read_index==7) phase<=24;
                        else begin read_index<=read_index+1'b1;phase<=22;end
                    24: phase<=25;
                    25: phase<=26;
                    26: phase<=27;
                    27: phase<=28;
                    28: begin read_index<=0;phase<=29;end
                    29: phase<=30;
                    30: if(read_index==7) phase<=31;
                        else begin read_index<=read_index+1'b1;phase<=29;end
                    31: phase<=32;
                    32: begin read_index<=0;phase<=33;end
                    33: phase<=34;
                    34: if(read_index==7) phase<=35;
                        else begin read_index<=read_index+1'b1;phase<=33;end
                    35: phase<=36;
                    36: phase<=37;
                    37: phase<=38;
                    38: phase<=39;''')
    text = replace_once(text, '    reg wrote=0;', '''    reg prior_sda, prior_scl;
    reg [7:0] observed_byte=0;
    reg [3:0] samples=0;
    reg [2:0] delimiters=0;
    always @(posedge clk) begin
        prior_sda <= raw_sda;
        prior_scl <= raw_scl;
        if(active && phase>=14) begin
            if(prior_scl && raw_scl && prior_sda!=raw_sda) begin
                assert(age==0 && (phase==16 || phase==17 || phase==28 || phase==39));
                assert(raw_sda == (phase==16 || phase==39));
                delimiters <= delimiters+1'b1;
            end
            if(phase==21 || phase==25 || phase==32) assert(target_low && !raw_sda);
            if((phase==20 || phase==24 || phase==31) && age>=ACK_SETUP_START)
                assert(target_low);
            if(phase==34) begin
                assert(raw_sda==written_byte[7-read_index]);
                if(age==0) begin
                    observed_byte<={observed_byte[6:0],raw_sda};
                    samples<=samples+1'b1;
                end
            end
            if(phase==36) assert(!target_oe && raw_sda);
        end
    end
    reg wrote=0;''')
    return replace_once(text, 'if(phase==14 && age>=3) assert(!target_oe && raw_sda);',
                        'if(phase==14 && age>=3) assert(!target_oe);')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--readback', action='store_true')
    readback = parser.parse_args().readback
    root = ROOT / ('build/formal-i2c-readback-profiles' if readback else
                   'build/formal-i2c-write-profiles')
    receipt = root / 'result.json'
    receipt.unlink(missing_ok=True)
    parent = ROOT / 'docs/reports/phase4_i2c_native_read_induction.json'
    required = json.loads(parent.read_text())['source_sha256']
    sources = set(required) | {
        'scripts/check_i2c_warm_profiles.py', 'scripts/formal_i2c_warm_timing.py',
        str(Path(__file__).resolve().relative_to(ROOT)), str(parent.relative_to(ROOT)),
    }
    stamp = {name: sha(ROOT / name) for name in sorted(sources)}
    if any(stamp[name] != digest for name, digest in required.items()):
        raise ValueError('Write profile inputs differ from the cold proof receipt')
    prepare(root)
    source = write_sequence((root / 'service.sv').read_text())
    if readback:
        source = extend_readback(source)
    cases = []
    for profile, low, high, setup in PROFILES:
        for byte in (0, 0xa6, 0xff):
            text = source.replace('(* anyconst *) reg [7:0] written_byte;', f"wire [7:0] written_byte=8'h{byte:02x};").replace('(* anyseq *) reg advance;', "wire advance=1'b1;").replace('reg [5:0] age', 'reg [6:0] age')
            text = re.sub(r'wire \[5:0\] limit=.*?;', f"wire [6:0] limit=phase==1 ? 39 : raw_scl ? {high-1} : {low-1};", text, flags=re.S)
            text = re.sub(r'^.*(?:assume\(|cover\().*\n', '', text, flags=re.M)
            text = text.replace(' && age>=3) assert(target_low)', f' && age>={low-setup}) assert(target_low)').replace('if(tnow==390)', 'if(phase==14 && age==10)')
            text = text.replace('    reg wrote=0;', '''    integer ack_address=0, ack_pointer=0, ack_data=0;
            always @(posedge clk) if(active) begin
                if(phase==4) ack_address <= target_low ? ack_address+1 : 0;
                if(phase==8) ack_pointer <= target_low ? ack_pointer+1 : 0;
                if(phase==12) ack_data <= target_low ? ack_data+1 : 0;
            end
            reg wrote=0;''')
            text += """
    module runner;
     reg clk=0;
     always #5 clk=~clk;
     i2c_first_ack dut(.clk(clk));
     initial begin
       repeat (3700) @(negedge clk);
       if (dut.phase!==14 || dut.wrote!==1 || dut.target_oe!==0 ||
           dut.stored!=={8'd0,dut.written_byte} || dut.memory_debug_regs[7:0]!==8'h20)
           $fatal(1, "write endpoint failed");
       $display("passed %0h ack setup clocks %0d %0d %0d", dut.written_byte,
                dut.ack_address, dut.ack_pointer, dut.ack_data);
       $finish;
     end
    endmodule
    """
            if readback:
                text = replace_once(text, f'39 : raw_scl ? {high-1} : {low-1};',
                                    f'39 : phase==16 ? {low-1} : raw_scl ? {high-1} : {low-1};')
                text = replace_once(text, '    reg prior_sda, prior_scl;',
                    f'    localparam ACK_SETUP_START={low-setup};\n    reg prior_sda, prior_scl;')
                text = replace_once(text, 'repeat (3700)', 'repeat (10000)')
                text = replace_once(text, " || dut.memory_debug_regs[7:0]!==8'h20", "")
                text = replace_once(text, "dut.phase!==14", "dut.phase!==39 || dut.delimiters!==4 ||\n           dut.samples!==8 || dut.observed_byte!==dut.written_byte")
            tb = root/'profile-sim.sv'
            tb.write_text(text)
            sim = root/'profile.vvp'
            run(['iverilog','-g2012','-I',str(root),'-s','runner','-o',str(sim),*map(str,sorted(root.glob('*.v'))),str(tb)], check=True,capture_output=True,text=True)
            result=run(['vvp',str(sim.resolve())],cwd=root,check=False,capture_output=True,text=True)
            measured = re.search(r'ack setup clocks (\d+) (\d+) (\d+)', result.stdout)
            if result.returncode or not measured or re.search(r'ERROR|FATAL', result.stdout + result.stderr):
                raise ValueError(result.stdout + result.stderr)
            counts = list(map(int, measured.groups()))
            if min(counts) < setup:
                raise ValueError(f'ACK setup below {setup} clocks: {counts}')
            print(profile, low, high, result.stdout.splitlines()[0])
            cases.append(dict(profile=profile, low_clocks=low, high_clocks=high,
                              byte=byte, required_setup_clocks=setup,
                              address_pointer_data_setup_clocks=counts))
            if readback:
                cases[-1].update(readback_byte=byte, checked_warm_ack_windows=3,
                                 checked_post_write_delimiters=4)
    if stamp != {name: sha(ROOT / name) for name in stamp}:
        raise ValueError('Write profile inputs changed')
    scope = ('Finite native I2C write of one byte at the end of an EEPROM page. '
             'Checks three ACK windows, one SRAM write, page-pointer wrap, and SDA release.')
    if readback:
        scope += (' Then checks STOP, a fresh START and pointer update, repeated START, '
                  'three warm ACK windows, readback from writable SRAM, controller '
                  'NACK with target SDA released, and final STOP.')
    receipt.write_text(json.dumps(dict(cases=cases, source_sha256=stamp,
        scope=scope, phase4_gate_complete=False),
        indent=2) + '\n')


if __name__ == '__main__':
    main()
