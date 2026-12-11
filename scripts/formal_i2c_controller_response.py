#!/usr/bin/env python3
"""Research: actual controller ACK/NACK reaches L1 after the first read byte."""
import argparse
import json
import re
import shutil
from formal_channels import ROOT,sha
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

SUFFIX='''
    reg controller_rx_seen=0,controller_lane_seen=0;
    reg [17:0] received_controller=0;
    reg controller_wait=0;
    reg [5:0] controller_age=0;
    always @(posedge clk) begin
        if(!active) begin
            controller_done<=0;controller_rx_seen<=0;controller_lane_seen<=0;
            controller_wait<=0;controller_age<=0;received_controller<=0;
        end else if(running) begin
            if(controller_wait) assert(controller_age<=20);
            if(phase==9 && sample) begin controller_wait<=1;controller_age<=1;end
            else if(controller_wait && controller_age<63) controller_age<=controller_age+1'b1;
            if(done && is_read) begin
                assert(phase>=8 && phase<=10);
                assert(!target_oe && !target_low);
                assert(!rx_late && !rx_overrun && !guard_late);
                if(rx_load) begin
                    assert(!controller_rx_seen);
                    assert(rx_tag==`TRW_TAG_DATA && rx_data=={15'd0,controller_bit});
                    controller_rx_seen<=1;
                end
                if(lane_take[0]) begin
                    assert(controller_rx_seen && !controller_lane_seen);
                    assert(heads[17:0]=={`TRW_TAG_DATA,15'd0,controller_bit});
                    controller_lane_seen<=1;
                end
                if(memory_take[1]) begin
                    assert(controller_rx_seen && controller_lane_seen && controller_wait);
                    assert(heads[71:54]=={`TRW_TAG_DATA,15'd0,controller_bit});
                    assert(lane_state==(controller_bit ? 0 : 4));
                    received_controller<=heads[71:54];
                    controller_done<=1;
                end
            end
        end
        cover(controller_done && !controller_bit && received_controller=={`TRW_TAG_DATA,15'd0,controller_bit} && controller_rx_seen && controller_lane_seen && read_ok && read_value==255 && commands_ok && wire_ok && wire_count==9 && wire_address==address && !wire_ack);
        cover(controller_done && controller_bit && received_controller=={`TRW_TAG_DATA,15'd0,controller_bit} && controller_rx_seen && controller_lane_seen && read_ok && read_value==255 && commands_ok && wire_ok && wire_count==9 && wire_address==address && !wire_ack);
    end
'''


def prepare(folder):
    image,report=owners(folder)
    p=folder/'service.sv';original=p.read_text()
    # Keep every old assertion scoped through its original first-byte endpoint.
    # Only live hardware and the external driver continue beyond that point.
    s=re.sub(r'\brunning\b','prefix_running',original)
    s=replace_once(s,'    reg done=0;', '''    reg done=0;
    reg controller_done=0;
    (* anyconst *) reg controller_bit;
    wire running=active && !controller_done;''')
    for old,new in [('.live(prefix_running)','.live(running)'),('.run(prefix_running)','.run(running)'),
        ('assign memory_take={prefix_running && available[3]', 'assign memory_take={running && available[3]'),
        ('        else if(!done) begin\n            if(age<limit)', '        else if(!controller_done) begin\n            if(age<limit)'),
        ('advance && age>=limit && phase<8','advance && age>=limit && phase<10'),
        ('phase!=2 && phase!=4 && phase!=6 && phase!=8;', 'phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10;'),
        ("wire master_sda=phase==0 || phase>=4 ? 1'b1 : phase==1 ? 1'b0 : address[7-bit_index];",
         "wire master_sda=phase>=8 ? controller_bit : phase==0 || phase>=4 ? 1'b1 : phase==1 ? 1'b0 : address[7-bit_index];"),
        ("                       else begin read_index<=read_index+1'b1;phase<=6;end",
         "                       else begin read_index<=read_index+1'b1;phase<=6;end\n                    8: phase<=9;\n                    9: phase<=10;"),
        ('(* anyseq *) reg more_response;',"wire more_response=1'b0;")]:
        s=replace_once(s,old,new)
    # The controller may change SDA during the low tail before its ACK rise.
    # Preserve target release and bus agreement; all eight data samples remain
    # independently asserted FF. Requiring SDA=1 on a low phase was a driver
    # restriction in the former no-controller prefix, not an I2C data oracle.
    s=replace_once(s,'assert(!target_low && raw_sda && !target_oe);',
        'assert(!target_low && raw_sda==master_sda && !target_oe);')
    old_goals=[line for line in s.splitlines() if line.strip().startswith('cover(done')]
    if len(old_goals)!=3:raise ValueError('Changed first-byte cover inventory')
    s='\n'.join(line for line in s.splitlines() if line not in old_goals)+'\n'
    s=replace_once(s,'endmodule',SUFFIX+'\nendmodule');p.write_text(s)
    p=folder/'proof.sby';c=p.read_text()
    c=replace_once(c,'proof: smtbmc z3','proof: abc pdr')
    c=replace_once(c,'cover: depth 230','cover: depth 280') if 'cover: depth 230' in c else replace_once(c,'cover: depth 220','cover: depth 280')
    c=replace_once(c,'prep -top i2c_first_ack -flatten','hierarchy -top i2c_first_ack\nproc -norom\nprep -top i2c_first_ack -flatten')
    p.write_text(c)
    return image,report


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_controller_response';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    names={'scripts/formal_i2c_controller_response.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py'}
    p=ROOT/'docs/reports/phase4_i2c_cold_interface.json';r=ROOT/'docs/reports/phase4_i2c_cold_interface_review.json'
    proof=json.loads(p.read_text());review=json.loads(r.read_text())
    if review.get('conditional_native_first_byte_composition_accepted') is not True or review['proof_receipt_sha256']!=sha(p):raise ValueError('Unaccepted first-byte prerequisite')
    for n,h in dict(proof['source_sha256'],**review['decoder_source_sha256']).items():
        if sha(ROOT/n)!=h:raise ValueError('Changed first-byte prerequisite: '+n)
        names.add(n)
    names.update([str(p.relative_to(ROOT)),str(r.relative_to(ROOT))]);before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';image,_=prepare(folder)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Actual wire ACK/NACK to memory-input delivery prepared; no solver acceptance')
        return
    safety=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','abc pdr',timeout_seconds=1800)
    cover=out/'cover-source';shutil.copytree(folder,cover,dirs_exist_ok=True)
    p=cover/'service.sv';p.write_text(replace_once(p.read_text(),'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};"))
    reachable=run_checkpoint('proof.sby',cover,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    controls={}
    for name,old,new in [
        ('wrong_forwarded_bit',' : rx_data;'," : (done ? rx_data ^ 16'd1 : rx_data);"),
        ('blocked_memory_take','assign memory_take={running && available[3]', 'assign memory_take={running && !done && available[3]')]:
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';c=p.read_text()
        c=replace_once(c,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 280')
        c=replace_once(c,'proof: abc pdr','proof: smtbmc z3')
        c=replace_once(c,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        p.write_text(c)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed controller proof inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=dict(safety=safety,reachable=reachable),mutation_controls=controls,
        independent_review_pending=True,phase4_gate_complete=False,
        scope='Research through cold first read byte and subsequent real controller ACK/NACK: native synchronized U0 RX/TX, compiled L0/fabric/guard/owners deliver exactly one DATA bit to memory I1 within20 clocks of raw controller sample. Prior first-byte assertion scopes retained, low-tail SDA input generalized to legal controller value while target release/data-sample oracle retained. Cold L1 boundary takes immediately with no later response before endpoint; no subsequent native-L1/warm/write/recovery or complete L5b acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
