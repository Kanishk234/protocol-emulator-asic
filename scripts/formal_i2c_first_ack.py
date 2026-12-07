#!/usr/bin/env python3
"""Native first-address ACK wire integration; later memory remains outside scope.

Uses actual L1 with exact compiled read-only SRAM contents and one-clock reads. No reduction of
L1 DATA handling and no assumed ACK command. Production sources stay unchanged.
"""
import argparse
import json
from pathlib import Path

from formal_channels import ROOT, run, sha
from formal_i2c_first_address import prepare as prefix, RTL, projection_dependency
from formal_i2c_prefix_composition import image_files, replace_once
from tripc.response import compiled_image_hash


def generate(folder):
    image,report=prefix(folder)
    text=(folder/'service.sv').read_text()
    text=replace_once(text,'module i2c_first_address(', 'module i2c_first_ack(')
    text=replace_once(text,'    reg done=0;', '    reg done=0;\n    reg prefix_done=0;\n    wire prefix_check=running && !prefix_done;')
    text=replace_once(text,'    reg [1:0] phase=0;', '    reg [2:0] phase=0;')
    text=replace_once(text,"wire [5:0] limit=phase==1 ? 6'd39 : 6'd3;",
        "wire [5:0] limit=phase==1 ? 6'd39 : phase==3 && bit_index==7 ? 6'd12 : 6'd3;")
    text=replace_once(text,'wire raw_scl=phase!=2;', '(* keep *) wire raw_scl=phase!=2 && phase!=4 && phase!=6;')
    # Independently checked on the exact new driver: phase age now saturates
    # at twelve, not the accepted prefix driver's three. ACK oracle unchanged.
    text=replace_once(text,'assert(age==(response_age<3 ? response_age : 3));',
        'assert(age==(response_age<12 ? response_age : 12));')
    text=replace_once(text,"wire raw_sda=phase==0 ? 1'b1 : phase==1 ? 1'b0 : address[7-bit_index];",'''(* keep *) wire master_sda=phase==0 || phase>=4 ? 1'b1 : phase==1 ? 1'b0 : address[7-bit_index];
    (* keep *) wire target_out,target_oe,command_take;
    (* keep *) wire target_low=target_oe && !target_out;
    (* keep *) wire raw_sda=master_sda && !target_low;''')
    text=replace_once(text,'if(advance && age>=limit && !byte_finished)', 'if(advance && age>=limit && phase<6)')
    text=replace_once(text,'3: if(bit_index==7) byte_finished<=1;', '3: if(bit_index==7) begin byte_finished<=1; phase<=4; end')
    text=replace_once(text,'else begin bit_index<=bit_index+1\'b1; phase<=2; end',
        "else begin bit_index<=bit_index+1'b1; phase<=2; end\n                    4: phase<=5;\n                    5: phase<=6;")
    text=replace_once(text,".pads(pads),.tx_avail(1'b0),.tx_tag(2'd0),.tx_data(16'd0),.tx_take(),",
        '.pads(pads),.tx_avail(available[4]),.tx_tag(heads[89:88]),.tx_data(heads[87:72]),.tx_take(command_take),')
    text=replace_once(text,'.a_out(),.a_oe(),.n_out(),.n_oe(),', '.a_out(target_out),.a_oe(target_oe),.n_out(),.n_oe(),')
    text=replace_once(text,"wire memory_take=running && available[3] && heads[71:70]==`TRW_TAG_CTRL;",'''wire [1:0] memory_take,memory_valid,memory_seq,memory_load;
    wire [35:0] memory_token;
    reg [15:0] memory_data;
    wire memory_en,memory_we;
    wire [8:0] memory_addr;
    wire [15:0] memory_wdata;''')
    for old,new in [
        (".p_valid({3'd0,lane_valid,3'd0,rx_valid})", ".p_valid({1'b0,memory_valid,lane_valid,3'd0,rx_valid})"),
        (".p_seq({3'd0,lane_seq,3'd0,rx_seq})", ".p_seq({1'b0,memory_seq,lane_seq,3'd0,rx_seq})"),
        (".p_load({3'd0,lane_load,3'd0,rx_load})", ".p_load({1'b0,memory_load,lane_load,3'd0,rx_load})"),
        (".p_tok({54'd0,lane_token,54'd0,rx_token})", ".p_tok({18'd0,memory_token,lane_token,54'd0,rx_token})"),
        (".take({3'd0,guard_take,1'b0,memory_take,1'b0,lane_take})", ".take({3'd0,guard_take,command_take,memory_take,lane_take})"),
        ('wire complete=sample && bit_index==7;', 'wire complete=sample && bit_index==7 && phase==3;'),
        ('    else if(running) begin\n        if(start)', '    else if(prefix_check) begin\n        if(start)'),
        ('        if(running) begin\n            assert(phase<=3', '        if(prefix_check) begin\n            assert(phase<=3'),
        ('always @(posedge clk) if(running) begin\n        assert(port_states', 'always @(posedge clk) if(prefix_check) begin\n        assert(port_states'),
        ('guard_went_low<=0; response_age<=0; done<=0;', 'guard_went_low<=0; response_age<=0; prefix_done<=0;'),
        ('        else if(!done) begin\n            due<=', '        else if(prefix_check) begin\n            due<='),
        ('                done<=1;', '                prefix_done<=1;'),
        ('if(response_age==10) done<=1;', 'if(response_age==10) prefix_done<=1;'),
    ]:
        text=replace_once(text,old,new)
    text=replace_once(text,'    wire [8:0] available,released;', '    (* keep *) wire [8:0] available,released;')
    # The prefix's original safety assertions remain until its exact endpoint.
    # Subsequent native L1 DATA/routine traffic and native U0 ACK run normally.
    start=text.index('        cover(done && want && address==')
    text=text[:start]+'''    end
    reg command_seen=0;
    reg [2:0] take_due=0;
    always @(posedge clk) begin
        if(!active) begin command_seen<=0; done<=0; take_due<=0; end
        else if(!done) begin
            take_due<={take_due[1:0],command_take};
            assert(phase<=6 && age<=limit);
            assert(!rx_late && !rx_overrun && !guard_late);
            if(command_take && !command_seen) begin
                assert(want && heads[89:72]=={`TRW_TAG_DATA,16'd0});
                command_seen<=1;
            end
            if(phase==5) begin
                assert(prefix_done);
                assert(command_seen==want);
                assert(target_low==want);
            end
            if(phase==4 && age>=3) assert(target_low==want);
            if(phase<=3) assert(!target_low);
            if(!want) assert(!target_low);
            if(want && prefix_done) assert(!rx_request);
            if(phase==6 && age>=3) begin
                assert(!target_low);
                done<=1;
            end
        end
        cover(done && wire_ok && wire_count==9 && wire_address==address &&
              wire_ack==!want && command_seen==want && want && !address[0]);
        cover(done && wire_ok && wire_count==9 && wire_address==address &&
              wire_ack==!want && command_seen==want && want && address[0]);
        cover(done && wire_ok && wire_count==9 && wire_address==address &&
              wire_ack==!want && command_seen==want && !want);
    end
    // Keep real native behavior in the cover cone. Reaching driver DONE alone
    // does not witness an ACK; failed safety assertions are ignored in cover.
    reg wire_ok=1;
    reg [3:0] wire_count=0;
    reg [7:0] wire_address=0;
    reg wire_ack=1,wire_previous_scl=1;
    always @(posedge clk) begin
        wire_previous_scl<=raw_scl;
        if(!active) begin wire_ok<=1; wire_count<=0; wire_address<=0; wire_ack<=1; end
        else if(!done) begin
            if(raw_scl && !wire_previous_scl) begin
                if(wire_count<8) wire_address<={wire_address[6:0],raw_sda};
                else if(wire_count==8) wire_ack<=raw_sda;
                wire_count<=wire_count+1'b1;
            end
            if(rx_late || rx_overrun || guard_late) wire_ok<=0;
            if(phase<=3 && target_low) wire_ok<=0;
            if(!want && target_low) wire_ok<=0;
            if(phase==4 && age>=3 && target_low!=want) wire_ok<=0;
            if(phase==5 && (!prefix_done || command_seen!=want || target_low!=want)) wire_ok<=0;
            if(phase==6 && age>=3 && target_low) wire_ok<=0;
            if(want && prefix_done && rx_request) wire_ok<=0;
            if(command_take && !command_seen && (!want || heads[89:72]!={`TRW_TAG_DATA,16'd0})) wire_ok<=0;
        end
    end
endmodule
'''
    # Exact compiled initial contents at the documented synchronous SRAM
    # interface. No writes are abstracted away: any write before done fails.
    if not 0<len(image['sram'])<=512 or any(type(w) is not int or not 0<=w<=65535 for w in image['sram']):
        raise ValueError('Malformed compiled SRAM image')
    rom='\n'.join(f"            9'd{i}: initial_word=16'h{w:04x};" for i,w in enumerate(image['sram']) if w)
    memory_model='''    function [15:0] initial_word;
        input [8:0] address;
        begin
            case(address)
@ROM@
            default: initial_word=16'd0;
            endcase
        end
    endfunction
    always @(posedge clk) begin
        if(running) begin
            assert(!memory);
            assert(!memory_we);
            if(memory_en) begin
                assert(memory_addr<@LOADED@);
                memory_data<=initial_word(memory_addr);
            end
        end
    end
'''.replace('@ROM@',rom).replace('@LOADED@',f"10'd{len(image['sram'])}")
    text=replace_once(text,'    reg prior_running=0;',memory_model+'\n    reg prior_running=0;')
    # Native L1, its real output producers and real full-fabric consumers.
    files=image_files(folder,image['lanes']['L1'],'memory_')
    lane=image['lanes']['L1']
    words=[int(w,0) for w in lane['slots']]+[0]*(12-len(lane['slots']))
    invariants='\n'.join([f"        assert(memory_image[{i}]==`TRW_SLOT_BITS'h{w:014x});" for i,w in enumerate(words)]+
        [f"        assert(memory_regs[{i}]==16'h{w:04x});" for i,w in enumerate(lane['regs'])]+
        [f"        assert(memory_k[{i}]==16'h{w:04x});" for i,w in enumerate(lane['k'])])
    native='''
    reg [`TRW_SLOT_BITS-1:0] memory_image[0:11];
    reg [15:0] memory_regs[0:3],memory_k[0:3];
    initial begin
        $readmemh("memory_slots.hex",memory_image);
        $readmemh("memory_regs.hex",memory_regs);
        $readmemh("memory_k.hex",memory_k);
    end
    always @(posedge clk) begin
@INVARIANTS@
    end
    wire [12*`TRW_SLOT_BITS-1:0] memory_slots;
    generate for(genvar m=0;m<12;m=m+1) begin
        assign memory_slots[m*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=memory_image[m];
    end endgenerate
    trw_lane memory_lane(.clk(clk),.rst_n(rst_n),.run(running),.step(1'b0),
        .slots(memory_slots),.k({memory_k[3],memory_k[2],memory_k[1],memory_k[0]}),
        .time_now(tnow),.in_avail(available[3:2]),.in_head(heads[71:36]),
        .in_take(memory_take),.out_all_taken(released[7:6]),
        .out_valid(memory_valid),.out_seq(memory_seq),.out_load(memory_load),.out_tok(memory_token),
        .my_slot(tnow[1:0]==1),.mem_rdata(memory_data),.mem_en(memory_en),.mem_we(memory_we),
        .mem_addr(memory_addr),.mem_wdata(memory_wdata),
        .host_we(boot>=4 && boot<=7),.host_sel(boot-4'd4),.host_wdata(memory_regs[(boot-4'd4)&3]),
        .dbg_regs(),.dbg_state(),.dbg_flags(),.dbg_pend(),.dbg_rpc(),.dbg_rir_valid(),.dbg_rir(),.dbg_rz(),
        .formal_action(),.formal_pipeline(),.formal_operand(),.formal_tag());
'''.replace('@INVARIANTS@',invariants)
    text=replace_once(text,'    reg prior_running=0;',native+'\n    reg prior_running=0;')
    (folder/'service.sv').write_text(text)
    config=(folder/'proof.sby').read_text().replace('i2c_first_address -flatten','i2c_first_ack -flatten')
    config=config.replace('cover: depth 160','cover: depth 180')+'\n'+'\n'.join(files)+'\n'
    (folder/'proof.sby').write_text(config)
    return image,report


def main(bounded=False,fixed=False):
    if fixed and not bounded: raise ValueError('Fixed schedule is diagnostic only; requires --bounded')
    out=ROOT/('build/formal_i2c_first_ack_fixed' if fixed else 'build/formal_i2c_first_ack_bounded' if bounded else 'build/formal_i2c_first_ack')
    out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    inputs=['src/'+p for p in RTL]+['scripts/formal_i2c_first_ack.py','scripts/formal_i2c_first_address.py',
        'formal/props/i2c_first_address.sv','scripts/formal_i2c_ack_rx.py',
        'scripts/formal_i2c_wire_rx.py','scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_i2c_ack_hold.py','scripts/formal_channels.py',
        'src/trw_chip.v','programs/i2c_target_eeprom_guard.trw','tools/tripwire_spec.py','spec/tripwire.yaml']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={n:sha(ROOT/n) for n in inputs}
    folder=out/'native';image,report=generate(folder)
    projection_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text()))
    if bounded:
        p=folder/'proof.sby';s=p.read_text().replace('proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 180')
        if fixed: s=s.replace('proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        p.write_text(s)
    safety=run('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3')
    if not bounded and 'successful proof by k-induction.' not in (out/'safety.log').read_text():
        raise ValueError('No unbounded inductive success')
    if before!={n:sha(ROOT/n) for n in inputs}:raise ValueError('ACK proof sources changed')
    # No acceptance receipt yet: covers and semantic controls must be added
    # after the exploratory safety task passes. Never promote this scratch run.
    print('Diagnostic safety task completed; no accepted theorem receipt',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bounded',action='store_true')
    parser.add_argument('--fixed',action='store_true',help='Fixed-schedule diagnostic; requires --bounded')
    args=parser.parse_args()
    main(args.bounded,args.fixed)
