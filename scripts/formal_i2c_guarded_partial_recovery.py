"""Check native guard, fabric and ACK after a partial address."""
import json
from pathlib import Path

from check_i2c_write_profiles import write_sequence
from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_i2c_warm_timing import prepare
from formal_task_checkpoint import run_checkpoint


def main():
    parents = [ROOT/'docs/reports'/name for name in (
        'phase4_i2c_write_profiles.json','phase4_i2c_partial_rx_restart_bounded.json')]
    stamp = {}
    for path in parents:
        for name,digest in json.loads(path.read_text())['source_sha256'].items():
            if sha(ROOT/name)!=digest:
                raise ValueError(f'Changed recovery input: {name}')
            stamp[name]=digest
        stamp[str(path.relative_to(ROOT))]=sha(path)
    name=str(Path(__file__).resolve().relative_to(ROOT))
    stamp[name]=sha(ROOT/name)
    out=ROOT/'build/formal-i2c-guarded-partial-recovery'
    native=out/'native'
    prepare(native)
    service=native/'service.sv'
    text=write_sequence(service.read_text())
    a=text.index('    wire [7:0] address=')
    b=text.index('    wire [1:0] synced;',a)
    text=text[:a]+'''    (* anyconst *) reg [2:0] prefix_length;
    (* anyconst *) reg [7:0] prefix_bits;
    (* anyconst *) reg repeated_start, unmatched;
    always @(posedge clk) assume(prefix_length>=1);
    wire [7:0] address=unmatched ? 8'ha2 : 8'ha0;
    reg [3:0] phase=0;
    reg [5:0] age=0;
    reg [2:0] bit_index=0;
    reg byte_finished=0;
    wire final_prefix=bit_index==prefix_length-1'b1;
    wire raw_scl=phase!=2 && phase!=6 && phase!=8 && phase!=10;
    wire master_sda=phase==0 || (phase==4 && !repeated_start) || phase>=8 ? 1'b1 :
        phase==2 || phase==3 ? (final_prefix ? repeated_start : prefix_bits[7-bit_index]) :
        phase==6 || phase==7 ? address[7-bit_index] : 1'b0;
    wire target_out,target_oe,command_take;
    wire target_low=mux_oe[8] && !mux_out[8];
    wire raw_sda=master_sda && !target_low;
    wire [5:0] limit=phase==1 || phase==5 || (phase==4 && repeated_start) ? 39 :
        phase==4 ? 24 : phase==8 ? 24 : phase==9 ? 12 :
        (phase==3 && final_prefix) || (phase==7 && bit_index==7) ? 12 : 3;
    always @(posedge clk) if(active) begin
        if(age<limit) age<=age+1'b1;
        if(age==limit && phase<10) begin
            age<=0;
            case(phase)
                0: phase<=1;
                1: phase<=2;
                2: phase<=3;
                3: if(final_prefix) begin phase<=4;bit_index<=0;end
                   else begin phase<=2;bit_index<=bit_index+1'b1;end
                4: phase<=repeated_start ? 6 : 5;
                5: phase<=6;
                6: phase<=7;
                7: if(bit_index==7) begin phase<=8;byte_finished<=1;end
                   else begin phase<=6;bit_index<=bit_index+1'b1;end
                8: phase<=9;
                9: phase<=10;
            endcase
        end
    end
'''+text[b:]
    a=text.index('    reg wrote=0;')
    text=text[:a]+'''    reg accepted_ack=0;
    always @(posedge clk) if(active) begin
        assert(!rx_overrun && !rx_late && !guard_late);
        if(phase<=7) assert(!target_oe);
        if(command_take) begin
            assert(!unmatched && !accepted_ack && phase==7 && bit_index==7);
            assert(heads[89:72]=={`TRW_TAG_DATA,16'd0});
            accepted_ack<=1;
        end
        if((phase==8 && age>=22) || phase==9) begin
            assert(raw_sda==unmatched);
            assert(target_oe==!unmatched && accepted_ack==!unmatched);
        end
        if(phase==10 && age>=3) assert(raw_sda && !target_oe);
        if(tnow==310) assert(phase==10 && age>=3 && accepted_ack==!unmatched);
        cover(tnow==310 && phase==10 && prefix_length==7 && repeated_start && !unmatched && accepted_ack);
        cover(tnow==310 && phase==10 && prefix_length==7 && !repeated_start && unmatched && !accepted_ack);
    end
endmodule
'''
    text=replace_once(text,"memory_data<=(memory_addr==9'd71 && wrote) ? stored : initial_word(memory_addr);",
                      'memory_data<=initial_word(memory_addr);')
    service.write_text(text)
    cfg=native/'proof.sby'
    config=replace_once(cfg.read_text(),'proof: depth 420','proof: depth 325')
    cfg.write_text(config)
    proofs={task:run_checkpoint('proof.sby',native,task,out/task,'PASS',engine,timeout_seconds=1800)
            for task,engine in (('safety','abc bmc3'),('reachable','smtbmc z3'))}
    if len(proofs['reachable']['cover_steps'])!=2:
        raise ValueError('Missing recovery witnesses')
    if stamp!={p:sha(ROOT/p) for p in stamp}:
        raise ValueError('Recovery proof sources changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=stamp,proofs=proofs,
        phase4_gate_complete=False,scope='Bounded native guarded partial-address recovery '
            'with one to seven prefix bits, arbitrary prefix payload, either STOP/fresh '
            'START or repeated START, and matching or unmatched write address. '
            'Synthetic data-clock phases, 25/13-clock ACK period phases.'),
        indent=2)+'\n')


if __name__=='__main__':
    main()
