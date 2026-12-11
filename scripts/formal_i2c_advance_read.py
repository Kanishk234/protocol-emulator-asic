#!/usr/bin/env python3
"""Native cold L1 read/cache advance with compiled one-clock read-only SRAM.

This is a component proof attempt, not wire/memory composition acceptance.
"""
import json
from pathlib import Path
from formal_channels import ROOT,sha
from formal_i2c_first_cached_reply import prepare as prefix
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def prepare(folder):
    image=prefix(folder)
    path=folder/'service.sv';text=path.read_text()
    text=replace_once(text,'(* anyconst *) reg direction;',"wire direction=1'b1;")
    text=replace_once(text,'wire running=active && !finished;','wire running=active;')
    text=replace_once(text,"    reg [15:0] tnow=0;\n    always @(posedge clk) if(!rst_n) tnow<=0; else tnow<=tnow+1'b1;",
        '    (* anyseq *) reg [15:0] tnow;')
    text=replace_once(text,"wire [15:0] memory_data=16'd0;",'reg [15:0] memory_data;')
    text=replace_once(text,'wire memory_en,memory_we;',
        '(* keep *) wire memory_en,memory_we;')
    text=replace_once(text,'.dbg_rpc(),.dbg_rir_valid()',
        '.dbg_rpc(debug_rpc),.dbg_rir_valid(debug_rir_valid)')
    text=replace_once(text,'    wire [3:0] debug_state,debug_flags;',
        '    wire [3:0] debug_state,debug_flags;\n    wire [8:0] debug_rpc;\n    wire debug_rir_valid;')
    # Native SRAM rotation grants one lane every four clocks. Consecutive
    # grants are outside that interface contract and can repeat a request
    # before its return is consumed. Keep time data symbolic, grant cadence real.
    text=replace_once(text,'.my_slot(tnow[1:0]==1)', '.my_slot(rotation==1)')
    text=replace_once(text,'    wire [8:0] debug_rpc;',
        "    reg [1:0] rotation=0;\n    always @(posedge clk) rotation<=rotation+1'b1;\n    wire [8:0] debug_rpc;")
    text=replace_once(text,'            assert(!memory_en && !memory_we);',
        '            assert(!memory_we);')
    old='''            cover(finished && !direction);
            cover(finished && direction && !release_mask[0]);
            cover(finished && direction && release_mask[0]);'''
    new='''            cover(complete && !release_mask[0]);
            cover(complete && release_mask[0]);'''
    text=replace_once(text,old,new)
    rom='\n'.join(f"            9'd{i}: initial_word=16'h{w:04x};"
        for i,w in enumerate(image['sram']) if w)
    extension='''
    function [15:0] initial_word;
        input [8:0] address;
        begin
            case(address)
@ROM@
            default: initial_word=0;
            endcase
        end
    endfunction
    reg [3:0] reads=0;
    wire complete=stage==2 && reads==7 && debug_state==7 && !debug_flags[3];
    always @(posedge clk) begin
        if(!active) reads<=0;
        else begin
            assert(reads<=7);
            assert(debug_regs[31:16]==16'hff && debug_regs[63:48]==0);
            assert(debug_regs[15:0]<=1);
            if(memory_en) begin
                assert(memory_addr<@LOADED@);
                case(reads)
                    0: assert(memory_addr==2);
                    1: assert(memory_addr==299);
                    2: assert(memory_addr==300);
                    3: assert(memory_addr==301);
                    4: assert(memory_addr==302);
                    5: assert(memory_addr==33);
                    6: assert(memory_addr==303);
                    default: assert(0);
                endcase
                reads<=reads+1'b1;
                memory_data<=initial_word(memory_addr);
            end
            if(complete) begin
                assert(debug_regs==64'h000000ff00ff0001);
                assert(debug_flags==0 && debug_rpc==304 && !debug_rir_valid);
            end
        end
    end
'''.replace('@ROM@',rom).replace('@LOADED@',str(len(image['sram'])))
    text=replace_once(text,'endmodule',extension+'\nendmodule');path.write_text(text)
    cfg=folder/'proof.sby';s=cfg.read_text()
    s=s.replace('cover: depth 48','cover: depth 80')
    s=replace_once(s,'prep -top first_cached_reply -flatten',
        'hierarchy -top first_cached_reply\nproc -norom\nprep -top first_cached_reply -flatten')
    cfg.write_text(s)
    return image


def main():
    out=ROOT/'build/formal_i2c_advance_read';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_first_cached_reply.json').read_text())
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_advance_read.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_first_cached_reply.json'}
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';prepare(folder)
    proofs={task:run_checkpoint('proof.sby',folder,task,out/task,'PASS',engine,
        timeout_seconds=900) for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name,old,new in [
        ('bad_return','memory_data<=initial_word(memory_addr);',"memory_data<=initial_word(memory_addr) ^ 16'd1;"),
        ('bad_increment',"9'd299: initial_word=16'h0841;","9'd299: initial_word=16'h0842;")]:
        fault=out/(name+'-source');prepare(fault)
        p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 80').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed advance-read inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=proofs,
        mutation_controls=controls,phase4_gate_complete=False,
        scope='Cold compiled native L1: CTRL3009 then read direction at arbitrary publication gaps, monotone output release; one-clock compiled read-only SRAM, one grant per four clocks and arbitrary time data. Ordered seven accesses, pointer/cache/return endpoint and no writes. Component only: no native fabric delivery, wire ACK/NACK, queued/later transactions, SRAM contention or complete I2C composition.'),indent=2)+'\n')


if __name__=='__main__':main()
