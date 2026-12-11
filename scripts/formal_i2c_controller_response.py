#!/usr/bin/env python3
"""Research: actual controller ACK/NACK reaches L1 after the first read byte."""
import argparse
import json
import os
import re
import shutil
from formal_channels import ROOT,sha
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint,recover,dump_config
from formal_i2c_first_address import S

INVARIANTS='''
    reg controller_output_seen=0;
    always @(posedge clk) begin
        // Compiled L0 never writes f2. Its reset-cleared pending bit cannot
        // be invented at the controller boundary after a long idle interval.
        if(active) assert(!lane_pending[2]);
        if(active) assert(port_states==90'h00000000227c1f6400f57c1 && &port_decode);
        if(active && done && is_read) assert(phase>=8 && ack_finished);
        // No later reply is requested in this context. Preserve the actual
        // first producer and consumer state across the long read-data phase,
        // including the interval after the earlier ACK checker has stopped.
        if(active && first_reply_published) begin
            assert(memory_stage==2 && want && address[0] && !response_due);
            assert(memory_valid==1 && memory_seq==1 && memory_token[17:0]=={`TRW_TAG_DATA,16'hff});
        end
        if(active && first_cache_consumed) begin
            assert(first_reply_published && port_last[1] && released[6] && !available[1]);
        end
        // These observers only record the controller suffix. Prove their
        // untouched history before its entry, rather than leaving arbitrary
        // induction values that later masquerade as observed packets.
        if(active && !done) begin
            assert(!controller_done && !controller_rx_seen && !controller_lane_seen && !controller_output_seen);
            assert(!controller_wait && controller_age==0 && received_controller==0);
        end
        if(active && phase>=9) assert(done && is_read);
        if(active && phase>=7) assert(is_read && ack_finished);
        if(active && controller_done) assert(done && is_read);
        if(!active) controller_output_seen<=0;
        else if(running && done && is_read && lane_load[1]) begin
            assert(!controller_output_seen);
            controller_output_seen<=1;
        end
        if(running && done && is_read) begin
            assert(port_states==90'h00000000227c1f6400f57c1 && &port_decode);
            assert(command_seen && second_command_seen && first_cache_consumed);
            assert(memory_stage==2 && first_reply_published && !response_due);
            assert(memory_valid==1 && memory_seq==1 && memory_token[17:0]=={`TRW_TAG_DATA,16'hff});
            assert(port_last[1] && released[6] && !available[1]);
            assert(!available[2] && !available[4] && !command_take);
            assert(!port_last[4] && released[4]);
            assert(native_lane_regs==64'h7000 && !lane_rir && !lane_flags[3]);
            assert(lane_flags[1:0]==1 && lane_pending==0);
            assert(lane_valid==3 && !lane_seq[0] && lane_token[17:0]=={`TRW_TAG_DATA,16'h70ff});
            assert(lane_seq[1]==controller_output_seen);
            assert(lane_token[35:18]=={`TRW_TAG_DATA,(controller_output_seen ? {15'd0,controller_bit} : 16'd1)});
            assert(port_last[0]==controller_lane_seen);
            assert(available[0]==(controller_rx_seen && !controller_lane_seen));
            assert(!port_last[3] && !port_last[5]);
            assert(available[3]==controller_output_seen && released[5]==!controller_output_seen);
            assert(heads[17:0]==rx_token && heads[71:54]==lane_token[35:18]);
            assert(rx_valid && rx_seq==controller_rx_seen);
            assert(rx_token=={`TRW_TAG_DATA,(controller_rx_seen ? {15'd0,controller_bit} : {8'd0,address})});
            assert(lane_state==(controller_lane_seen ? (controller_bit ? 0 : 4) : 6));
            assert(lane_pipeline[6:5]==0 && lane_pipeline[2:0]==0);
            assert(lane_pipeline[4:3]==lane_load && !lane_load[0]);
            assert(lane_pipeline[7]==(controller_lane_seen && !controller_output_seen));
            if(lane_pipeline[7]) begin
                assert(lane_operand=={15'd0,controller_bit} && lane_operand_tag==`TRW_TAG_DATA);
                assert(lane_action==(controller_bit ? @ACTION1@ : @ACTION0@));
            end
            assert(native_oe && native_levels==3 && native_quiet==0 && native_rx_override==0 && native_timed==0);
            assert(observed_tx==30'h00f00ff0);
            assert(observed_frame==(controller_rx_seen ? 23'd0 : 23'h200000));
            assert(guard_seen && guard_age==20 && guard_lows==9 && guard_level && guard_oe && !guard_take);
            assert(guard_state[39:5]==0 && guard_state[2:0]==0);
            assert(input_history[5:4]=={2{controller_bit}} && input_history[1:0]==3);
            assert(synced_s1[0]==controller_bit && synced[0]==controller_bit);
            assert(input_history[3]==synced[1]);
            assert(controller_wait==(controller_age!=0) && controller_age<6);
            assert(controller_rx_seen==(controller_age>=3));
            assert(controller_lane_seen==(controller_age>=4));
            assert(controller_output_seen==(controller_age>=5));
            assert(rx_load==(phase==9 && controller_age==2));
            if(phase==8) begin
                assert(controller_age==0 && !synced_s1[1] && !synced[1] && !input_history[2]);
            end else if(phase==9) begin
                assert(synced_s1[1]==(controller_age>=1));
                assert(synced[1]==(controller_age>=2));
                assert(input_history[2]==(controller_age>=3));
                assert(sample==(controller_age==0));
            end else if(phase==10) begin
                assert(controller_age>=4);
                assert(synced_s1[1]==(age==0));
                assert(synced[1]==(age<2));
                assert(input_history[2]==(age<3));
            end
        end
    end
'''


def observe_inputs(folder):
    changes={
        'trw_sync.v': [('    output reg  [W-1:0] q\n','    output reg  [W-1:0] q,\n    output wire [W-1:0] formal_s1\n'),
                      ('    reg [W-1:0] s1;','    reg [W-1:0] s1;\n    assign formal_s1=s1;')],
        'trw_pin_unit.v': [('    output wire [39:0] formal_timed\n','    output wire [39:0] formal_timed,\n    output wire [5:0] formal_input_history\n'),
                          ('    wire b_rise =','    assign formal_input_history={a_in,a_prev,b_in,b_prev,sel,sel_q};\n    wire b_rise =')]}
    for name,edits in changes.items():
        p=folder/name;original=p.read_text();text=original
        for a,b in edits:text=replace_once(text,a,b)
        restored=text
        for a,b in reversed(edits):restored=replace_once(restored,b,a)
        if restored!=original:raise ValueError('Input observation changed native logic')
        p.write_text(text)


def action(word):
    result=0
    for name in ['OP','DST','ASRC','BSEL','IMM','DFE','DF','OT','KT']:
        shift,width=S.SLOT_FIELDS[name];result=(result<<width)|((word>>shift)&((1<<width)-1))
    return f"26'h{result:07x}"

SUFFIX='''
    reg controller_rx_seen=0,controller_lane_seen=0;
    reg [17:0] received_controller=0;
    reg controller_wait=0;
    reg [5:0] controller_age=0;
    always @(posedge clk) if(active) assert(phase<=10 && age<=limit);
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
    dfe_shift,dfe_width=S.SLOT_FIELDS['DFE'];df_shift,df_width=S.SLOT_FIELDS['DF']
    for word in image['lanes']['L0']['slots']:
        word=int(word,0)
        if ((word>>dfe_shift)&((1<<dfe_width)-1)) and ((word>>df_shift)&((1<<df_width)-1))==2:
            raise ValueError('Controller f2 pending invariant requires no compiled L0 f2 writer')
    p=folder/'service.sv';original=p.read_text()
    # Keep every old assertion scoped through its original first-byte endpoint.
    # Only live hardware and the external driver continue beyond that point.
    s=re.sub(r'\brunning\b','prefix_running',original)
    s=replace_once(s,'    reg done=0;', '''    reg done=0;
    reg controller_done=0;
    (* anyconst *) reg controller_bit;
    wire running=active && !controller_done && (!done || is_read);''')
    for old,new in [('.live(prefix_running)','.live(running)'),('.run(prefix_running)','.run(running)'),
        ('assign memory_take={prefix_running && available[3]', 'assign memory_take={running && available[3]'),
        ('        else if(!done) begin\n            if(age<limit)', '        else if(running) begin\n            if(age<limit)'),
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
    observe_inputs(folder)
    s=replace_once(s,'wire [1:0] synced;','wire [1:0] synced,synced_s1;\n    wire [5:0] input_history;')
    s=replace_once(s,'.q(synced));','.q(synced),.formal_s1(synced_s1));')
    s=replace_once(s,'.formal_timed(native_timed));','.formal_timed(native_timed),.formal_input_history(input_history));')
    inv=INVARIANTS.replace('@ACTION0@',action(int(image['lanes']['L0']['slots'][9],0))).replace('@ACTION1@',action(int(image['lanes']['L0']['slots'][10],0)))
    s=replace_once(s,'endmodule',SUFFIX+inv+'\nendmodule');p.write_text(s)
    p=folder/'proof.sby';c=p.read_text()
    c=replace_once(c,'cover: depth 230','cover: depth 280') if 'cover: depth 230' in c else replace_once(c,'cover: depth 220','cover: depth 280')
    c=replace_once(c,'prep -top i2c_first_ack -flatten','hierarchy -top i2c_first_ack\nproc -norom\nprep -top i2c_first_ack -flatten')
    p.write_text(c)
    return image,report


def main(prepare_only=False,stage='all',assemble=False):
    out=ROOT/'build/formal_i2c_controller_response';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    names={'scripts/formal_i2c_controller_response.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
           '.github/workflows/i2c-controller-response.yaml'}
    p=ROOT/'docs/reports/phase4_i2c_cold_interface.json';r=ROOT/'docs/reports/phase4_i2c_cold_interface_review.json'
    proof=json.loads(p.read_text());review=json.loads(r.read_text())
    if review.get('conditional_native_first_byte_composition_accepted') is not True or review['proof_receipt_sha256']!=sha(p):raise ValueError('Unaccepted first-byte prerequisite')
    for n,h in dict(proof['source_sha256'],**review['decoder_source_sha256']).items():
        if sha(ROOT/n)!=h:raise ValueError('Changed first-byte prerequisite: '+n)
        names.add(n)
    names.update([str(p.relative_to(ROOT)),str(r.relative_to(ROOT))]);before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';image,_=prepare(folder)
    provenance=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'))
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,stage=stage,accepted=False,**provenance),indent=2)+'\n')
    if prepare_only:
        print('Actual wire ACK/NACK to memory-input delivery prepared; no solver acceptance')
        return
    stage_origins={}
    if assemble:
        if stage!='all':raise ValueError('Assembly requires the complete stage set')
        for label in ['witness','induction','controls']:
            saved=json.loads((out/('stage-'+label+'.json')).read_text())
            if saved['stage']!=label or saved['source_sha256']!=before:raise ValueError('Different staged proof inputs')
            stage_origins[label]={n:saved.get(n) for n in ['ci_run','source_revision']}
    cover=out/'cover-source';shutil.copytree(folder,cover,dirs_exist_ok=True)
    p=cover/'service.sv';p.write_text(replace_once(p.read_text(),'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};"))
    proofs={};controls={}
    def run(cwd,task,label,expect,induction=False):
        if assemble:
            return recover(dump_config('proof.sby',cwd,task),cwd,out/label,expect,'smtbmc z3',require_induction=induction)
        return run_checkpoint('proof.sby',cwd,task,out/label,expect,'smtbmc z3',timeout_seconds=900,require_induction=induction)
    if stage in ['all','witness']:proofs['reachable']=run(cover,'reachable','reachable','PASS')
    if stage in ['all','induction']:proofs['safety']=run(folder,'safety','safety','PASS',True)
    if stage=='diagnostic':
        diagnostic=out/'diagnostic-source';shutil.copytree(cover,diagnostic,dirs_exist_ok=True)
        p=diagnostic/'proof.sby';c=p.read_text()
        c=replace_once(c,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 250')
        c=replace_once(c,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        p.write_text(c);proofs['diagnostic']=run(diagnostic,'safety','diagnostic','PASS')
    for name,old,new in [
        ('wrong_forwarded_bit',' : rx_data;'," : (done ? rx_data ^ 16'd1 : rx_data);"),
        ('blocked_memory_take','assign memory_take={running && available[3]', 'assign memory_take={running && !done && available[3]')]:
        if stage not in ['all','controls']:continue
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        p=fault/'service.sv';text=replace_once(p.read_text(),old,new)
        # Counterexample controls need one legal matching read, not every
        # nonmatching/write address. Symbolic positive safety is unchanged.
        text=replace_once(text,'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};")
        p.write_text(text)
        p=fault/'proof.sby';c=p.read_text()
        c=replace_once(c,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 280')
        c=replace_once(c,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        p.write_text(c)
        controls[name]=run(fault,'safety',name,'FAIL')
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed controller proof inputs')
    (out/('result.json' if stage=='all' else 'stage-'+stage+'.json')).write_text(json.dumps(dict(source_sha256=before,stage=stage,proofs=proofs,mutation_controls=controls,
        stage_origins=stage_origins,**provenance,
        independent_review_pending=True,phase4_gate_complete=False,
        scope='Research through cold first read byte and subsequent real controller ACK/NACK: native synchronized U0 RX/TX, compiled L0/fabric/guard/owners deliver exactly one DATA bit to memory I1 within20 clocks of raw controller sample. Prior first-byte assertion scopes retained, low-tail SDA input generalized to legal controller value while target release/data-sample oracle retained. Cold L1 boundary takes immediately with no later response before endpoint; no subsequent native-L1/warm/write/recovery or complete L5b acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--stage',choices=['all','witness','diagnostic','induction','controls'],default='all')
    p.add_argument('--assemble',action='store_true',help='Only recover matching completed checkpoints; never launch a solver')
    args=p.parse_args();main(args.prepare_only,args.stage,args.assemble)
