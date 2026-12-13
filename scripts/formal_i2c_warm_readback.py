#!/usr/bin/env python3
"""Cold write then warm pointer restore/repeated-START native data readback."""
import argparse
import json
import os
from formal_channels import ROOT,sha
from formal_i2c_generic_write import prepare as cold
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

PROFILES={'internal':dict(high=8,low=8,setup=5,bound=1500),
          'fastplus':dict(high=25,low=25,setup=3,bound=2800),
          'fast':dict(high=60,low=65,setup=5,bound=5600)}

WARM='''
    reg warm_started=0,warm_done=0;
    reg [6:0] warm_phase=0,warm_age=0;
    reg [3:0] warm_reads=0,warm_publications=0,warm_commands=0,warm_bits=0;
    reg [7:0] warm_value=0;
    reg warm_prev_scl=1,warm_prev_sda=1;
    reg [7:0] warm_sda_stable=0;
    localparam [7:0] WARM_WRITE_ADDRESS=@ADDRESS@;
    wire [7:0] warm_read_pointer=write_pointer+8'd1;
    wire [8:0] warm_next_address=9'd32+{1'b0,warm_read_pointer};
    wire [63:0] warm_final_regs={16'h00f8,16'h00ff,16'h00ff,8'd0,warm_read_pointer};
    wire [6:0] warm_limit=(warm_phase==0 || warm_phase==39) ? 7'd39 :
        warm_phase==78 ? 7'd95 : (warm_phase==16 || warm_phase==34 || warm_phase==55) ? 7'd@LAST_HIGH@ : warm_scl ? 7'd@HIGH@ : 7'd@LOW@;
    wire warm_scl=warm_phase==0 || warm_phase==38 || warm_phase==39 || warm_phase>=77 ||
        (warm_phase>=1 && warm_phase<=36 && !warm_phase[0]) ||
        (warm_phase>=40 && warm_phase<=75 && warm_phase[0]);
    wire [7:0] warm_payload=warm_phase<=18 ? WARM_WRITE_ADDRESS : warm_phase<=36 ? write_pointer : (WARM_WRITE_ADDRESS|8'd1);
    wire [6:0] warm_byte_phase=warm_phase<=18 ? warm_phase-1 : warm_phase<=36 ? warm_phase-19 : warm_phase-40;
    wire warm_sda=(warm_phase==0 || warm_phase==39 || warm_phase==76 || warm_phase==77) ? 1'b0 :
        ((warm_phase>=1 && warm_phase<=16) || (warm_phase>=19 && warm_phase<=34) ||
         (warm_phase>=40 && warm_phase<=55)) ? warm_payload[7-(warm_byte_phase>>1)] : 1'b1;
    always @(posedge clk) begin
        warm_prev_scl<=raw_scl;warm_prev_sda<=raw_sda;
        if(!active) warm_sda_stable<=0;
        else if(raw_sda!=warm_prev_sda) warm_sda_stable<=1;
        else if(warm_sda_stable!=255) warm_sda_stable<=warm_sda_stable+1'b1;
        if(warm_started && !warm_done) begin
            // Count raw pad clocks, including the first observed stable value.
            // No matching latency from a supplied command boundary is used.
            if(raw_scl && !warm_prev_scl)
                assert(raw_sda==warm_prev_sda && warm_sda_stable>=@SETUP@);
            if(raw_scl && warm_prev_scl && raw_sda!=warm_prev_sda) begin
                assert((warm_phase==0 || warm_phase==39 || warm_phase==78) && warm_age==0);
                assert(!target_low && raw_sda==warm_sda);
            end
        end
        if(!active) begin
            warm_started<=0;warm_done<=0;warm_phase<=0;warm_age<=0;
            warm_reads<=0;warm_publications<=0;warm_commands<=0;warm_bits<=0;warm_value<=0;
        end else begin
            if(write_done && !warm_started) warm_started<=1;
            if(warm_started && !warm_done) begin
                assert(write_done && stored_valid && stored=={8'd0,write_data});
                assert(warm_phase<=78 && warm_age<=warm_limit);
                assert(warm_reads<=11 && warm_publications<=7 && warm_commands<=4 && warm_bits<=8);
                assert(!rx_late && !rx_overrun && !guard_late);
                if(warm_age<warm_limit) warm_age<=warm_age+1'b1;
                if(warm_age>=warm_limit && warm_phase<78) begin
                    warm_phase<=warm_phase+1'b1;warm_age<=0;
                end
                if(memory_en) begin
                    assert(!memory_we);
                    case(warm_reads)
                        0: assert(memory_addr==0);
                        1: assert(memory_addr==288);
                        2: assert(memory_addr==write_address);
                        3: assert(memory_addr==289);
                        4: assert(memory_addr==2);
                        5: assert(memory_addr==299);
                        6: assert(memory_addr==300);
                        7: assert(memory_addr==301);
                        8: assert(memory_addr==302);
                        9: assert(memory_addr==warm_next_address);
                        10: assert(memory_addr==303);
                        default: assert(1'b0);
                    endcase
                    warm_reads<=warm_reads+1'b1;
                end
                if(command_take) begin
                    assert(warm_commands<4);
                    assert(heads[89:72]=={`TRW_TAG_DATA,(warm_commands==3 ? (16'h7000|{8'd0,write_data}) : 16'd0)});
                    warm_commands<=warm_commands+1'b1;
                end
                if(rx_load) begin
                    case(warm_publications)
                        0,3: assert(rx_tag==`TRW_TAG_EVENT && !rx_data[15]);
                        1: assert(rx_tag==`TRW_TAG_DATA && rx_data=={8'd0,WARM_WRITE_ADDRESS});
                        2: assert(rx_tag==`TRW_TAG_DATA && rx_data=={8'd0,write_pointer});
                        4: assert(rx_tag==`TRW_TAG_DATA && rx_data=={8'd0,(WARM_WRITE_ADDRESS|8'd1)});
                        5: assert(rx_tag==`TRW_TAG_DATA && rx_data==1);
                        6: assert(rx_tag==`TRW_TAG_EVENT && rx_data[15]);
                        default: assert(1'b0);
                    endcase
                    warm_publications<=warm_publications+1'b1;
                end
                if(warm_age==4 && warm_scl) begin
                    if(warm_phase==18 || warm_phase==36 || warm_phase==57)
                        assert(!raw_sda && target_low && target_oe);
                    if((warm_phase>=2 && warm_phase<=16 && !warm_phase[0]) ||
                       (warm_phase>=20 && warm_phase<=34 && !warm_phase[0]) ||
                       (warm_phase>=41 && warm_phase<=55 && warm_phase[0]))
                        assert(raw_sda==warm_payload[7-(warm_byte_phase>>1)]);
                    if(warm_phase>=59 && warm_phase<=73 && warm_phase[0]) begin
                        assert(warm_bits<8 && raw_sda==write_data[7-warm_bits]);
                        warm_bits<=warm_bits+1'b1;warm_value<={warm_value[6:0],raw_sda};
                    end
                    if(warm_phase==75) assert(raw_sda && !target_low);
                end
                if(warm_phase==78 && warm_age>=94) begin
                    assert(warm_reads==11 && warm_publications==7 && warm_commands==4);
                    assert(warm_bits==8 && warm_value==write_data);
                    assert(memory_debug_regs==warm_final_regs && memory_debug_rpc==304 && !memory_debug_rir_valid);
                    assert(lane_state==0 && memory_debug_state==0 && memory_debug_flags==0 && available==0);
                    assert(!memory_en && !memory_we && raw_scl && raw_sda && !target_low && !target_oe);
                    assert(guard_level && guard_oe);
                    warm_done<=1;
                end
            end
            if(tnow==16'd@DEADLINE@) assert(warm_done);
        end
        cover(warm_done && warm_value==write_data && stored_valid);
    end
'''


def prepare(folder,pointer=None,data=None,profile="internal"):
    if profile not in PROFILES:raise ValueError("Unknown warm timing profile")
    timing=PROFILES[profile]
    image,report=cold(folder,pointer,data)
    p=folder/'service.sv';text=p.read_text()
    text=replace_once(text,'wire running=active && !write_done;','wire running=active && !warm_done;')
    text=replace_once(text,'if(write_done) begin','if(write_done && !warm_started) begin')
    text=replace_once(text,'if(running && command_take) begin','if(running && !write_done && command_take) begin')
    text=replace_once(text,'if(running && memory_en) begin','if(running && !write_done && memory_en) begin')
    text=replace_once(text,'wire raw_scl=write_started ? write_scl :','wire raw_scl=warm_started ? warm_scl : write_started ? write_scl :')
    text=replace_once(text,'wire master_sda=write_started ? write_sda :','wire master_sda=warm_started ? warm_sda : write_started ? write_sda :')
    # Cold terminal-idle obligations end when a new transaction starts. Its
    # native store and all cold endpoint checks remain; new warm checks take
    # over while the actual lanes/guard/pins keep running without reset.
    extra=WARM.replace('@ADDRESS@',f"8'd{image['lanes']['L0']['k'][1]&254}")
    for key,value in dict(HIGH=timing['high']-1,LOW=timing['low']-1,LAST_HIGH=max(13,timing['high'])-1,SETUP=timing['setup'],DEADLINE=timing['bound']-10).items():extra=extra.replace('@'+key+'@',str(value))
    text=replace_once(text,'endmodule',extra+'\nendmodule')
    p.write_text(text)
    p=folder/'proof.sby';p.write_text(replace_once(replace_once(p.read_text(),'proof: depth 650','proof: depth '+str(timing['bound'])),'cover: depth 650','cover: depth '+str(timing['bound'])))
    return image,report


def main(task,prepare_only=False,profile="internal"):
    out=ROOT/'build/formal_i2c_warm_readback'/(profile+'-'+task);out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    paths=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_warm_readback.py','scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py','docs/reports/phase4_i2c_cold_interface.json',
        '.github/workflows/i2c-warm-readback.yaml'}
    before={n:sha(ROOT/n) for n in sorted(paths)}
    native=out/'native';image,report=prepare(native,profile=profile);check_direct_graph(native,context)
    inputs=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),source_sha256=before,
        source_context=context,task=task,accepted=False,profile=profile,timing=PROFILES[profile],bound_clocks=PROFILES[profile]['bound'],
        schedule='Fixed cold write/STOP, warm A0/pointer/repeated-START/A1/read/NACK/STOP; all65536 pointer/data pairs; completion deadline ten clocks before bound')
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    expect='PASS'
    if task=='wrong_readback':
        p=native/'service.sv';p.write_text(replace_once(p.read_text(),
            'memory_data<=(stored_valid && memory_addr==write_address) ? stored : initial_word(memory_addr);',
            "memory_data<=(stored_valid && memory_addr==write_address) ? (stored ^ 16'd1) : initial_word(memory_addr);"));expect='FAIL'
    result=run_checkpoint('proof.sby',native,'safety',out/'safety',expect,'smtbmc z3',timeout_seconds=7200)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Warm readback inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,result=result,compiler_report=report,phase4_gate_complete=False,
        scope='Research bounded all-byte cold write followed without reset by pointer restore, repeated-START and actual stored-data readback/NACK/STOP. Native compiled lanes/fabric/guard/synchronized pins/owners, literal SRAM plus one persistent mutable word. Fixed peer schedule/static config/initial FF. Not unbounded or arbitrary repeated/queued/error-recovery/full timing/L5b acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--task',choices=['bounded','wrong_readback'],required=True);p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--profile',choices=list(PROFILES),default='internal')
    a=p.parse_args();main(a.task,a.prepare_only,a.profile)
