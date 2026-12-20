#!/usr/bin/env python3
"""Conditional native cold first ACK and complete initial cached read byte."""
import json
import shutil
from formal_channels import ROOT, sha
from formal_task_checkpoint import run_checkpoint as run_task
from formal_i2c_first_ack_release import prepare as ack_prefix
from formal_i2c_first_ack_composed import cache_dependency
from formal_i2c_first_address import projection_dependency
from formal_i2c_prefix_composition import replace_once
from tripc.response import compiled_image_hash


def prepare(folder):
    image, report = ack_prefix(folder)
    path = folder/'service.sv'; text=path.read_text()
    text=replace_once(text,'    reg done=0;', '''    reg done=0;
    reg ack_finished=0;
    wire ack_check=running && !ack_finished;
    wire is_read=want && address[0];
    reg [2:0] read_index=0;''')
    # Keep the accepted old monitor over its original ACK endpoint. Hardware,
    # fabric, producers and the cold-boundary output stream keep running.
    text=text.replace('if(running)', 'if(ack_check)').replace('else if(running)', 'else if(ack_check)')
    text=text.replace('if(running && prior_running)', 'if(ack_check && prior_running)')
    text=text.replace('if(running && command_take)', 'if(ack_check && command_take)')
    text=replace_once(text,'    reg [2:0] phase=0;', '    reg [3:0] phase=0;')
    text=replace_once(text,'wire raw_scl=phase!=2 && phase!=4 && phase!=6;',
        'wire raw_scl=phase!=2 && phase!=4 && phase!=6 && phase!=8;')
    text=replace_once(text,'if(advance && age>=limit && phase<6)', 'if(advance && age>=limit && phase<8)')
    text=replace_once(text,'                    5: phase<=6;', '''                    5: phase<=6;
                    6: if(is_read) phase<=7;
                    7: if(read_index==7) phase<=8;
                       else begin read_index<=read_index+1'b1;phase<=6;end''')
    text=replace_once(text,'if(!active) begin phase<=0; age<=0; bit_index<=0; byte_finished<=0; end',
        'if(!active) begin phase<=0; age<=0; bit_index<=0; byte_finished<=0;read_index<=0;end')
    text=replace_once(text,'if(!active) begin command_seen<=0; done<=0; take_due<=0; end',
        'if(!active) begin command_seen<=0; ack_finished<=0; take_due<=0; end')
    text=replace_once(text,'        else if(!done) begin\n            take_due', '        else if(ack_check) begin\n            take_due')
    text=replace_once(text,'                done<=1;', '                ack_finished<=1;')
    text=replace_once(text,'        else if(!done) begin\n            if(raw_scl', '        else if(ack_check) begin\n            if(raw_scl')
    first=text.index('        cover(done && commands_ok'); last=text.index('    end\n    // Keep real native behavior',first)
    text=text[:first]+text[last:]
    insertion='''
    reg [3:0] read_samples=0;
    reg [7:0] read_value=0;
    reg read_ok=1;
    always @(posedge clk) begin
        if(!active) begin done<=0;read_samples<=0;read_value<=0;read_ok<=1;end
        else if(running) begin
            assert(phase<=8 && age<=limit);
            if(phase>=7) assert(is_read && ack_finished);
            if(!ack_finished) assert(read_index==0 && read_samples==0 && read_value==0 && read_ok);
            if(ack_finished) assert(phase>=6);
            if(phase==7 && sample) begin
                assert(raw_sda && read_samples<8);
                read_samples<=read_samples+1'b1;
                read_value<={read_value[6:0],raw_sda};
                if(!raw_sda) read_ok<=0;
            end
            if(ack_finished && is_read) begin
                if(command_take || rx_request || rx_late || rx_overrun || guard_late) read_ok<=0;
                assert(!command_take && !rx_request);
                assert(lane_state==6 && !available[0] && port_last[0]==rx_seq);
                // Keep the accepted command/producer history after the ACK
                // endpoint; otherwise induction can invent an untaken word.
                assert(command_seen && second_command_seen && first_cache_consumed);
                assert(lane_valid==3 && lane_seq==0 && lane_token==36'h470ff);
                assert(!port_last[4] && released[4] && !available[4]);
                assert(lane_load==0 && lane_take==0 && lane_pending[1:0]==0 && !lane_rir);
                assert(lane_pipeline[6:5]==0 && lane_pipeline[4:3]==0 && lane_pipeline[2:0]==0);
                assert(lane_flags[1:0]==1 && !lane_flags[3] && native_lane_regs==64'h7000);
                assert(rx_valid && !rx_seq && rx_token=={`TRW_TAG_DATA,8'd0,address});
                assert(native_oe && native_quiet==0 && native_rx_override==0 && native_timed==0);
                assert(!target_low && raw_sda && !target_oe);
                assert(native_levels==2'b11);
                assert(guard_state[39:5]==0 && guard_state[2:0]==0 && guard_level && guard_oe && !guard_take);
                assert(guard_age==20 && guard_seen && guard_lows==9);
                assert(observed_tx[19:4]==16'h00ff && observed_tx[3:1]==0);
                if(phase==6 && age<3) begin
                    assert(read_index!=0);
                    assert(observed_tx[28:24]==8-read_index);
                    assert(observed_tx[23:20]==7-read_index);
                    assert(!observed_tx[29] && observed_tx[0]);
                end else begin
                    assert(observed_tx[28:24]==7-read_index);
                    assert(observed_tx[23:20]==(read_index==7 ? 15 : 6-read_index));
                    assert(observed_tx[29]==(read_index==7 && (phase!=8 || age<3)));
                    assert(observed_tx[0]==(phase!=8 || age<3));
                end
                if(phase==6) assert(read_samples==read_index);
                if(phase==7) assert(read_samples==read_index+(age!=0));
                if(phase==8) assert(read_samples==8 && read_index==7);
                assert(read_samples<=8 && read_value==((9'd1<<read_samples)-1));
                assert(count==(read_samples==8 ? 0 : read_samples));
                assert(ack_phase==(read_samples==8));
                assert(assembled==(read_samples==8 ? 0 : read_value));
                assert(observed_frame[21:0]==frame2);
                assert(observed_frame[22]==(frame2[20:16]!=0));
                assert(!rx_late && !rx_overrun && !guard_late);
                assert(port_states==90'h00000000227c1f6400f57c1 && &port_decode);
                if(phase==8 && age>=3) begin
                    assert(read_samples==8 && read_value==8'hff);
                    assert(!observed_tx[0]);
                    done<=1;
                end
            end
            if(ack_finished && !is_read) done<=1;
        end
        cover(done && is_read && !observed_tx[0] && !target_oe && lane_state==6 && rx_valid && !rx_seq && read_ok && read_samples==8 && read_value==8'hff && commands_ok && wire_ok && wire_count==9 && wire_address==address && !wire_ack);
        cover(done && want && !address[0] && commands_ok && wire_ok && !wire_ack);
        cover(done && !want && commands_ok && wire_ok && wire_ack);
    end
'''
    text=replace_once(text,'endmodule',insertion+'\nendmodule')
    path.write_text(text)
    config=folder/'proof.sby';config.write_text(config.read_text().replace('cover: depth 180','cover: depth 230'))
    return image,report


def main():
    out=ROOT/'build/formal_i2c_first_read_byte';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True);(out/'safety_diagnostic.json').unlink(missing_ok=True)
    accepted=json.loads((ROOT/'docs/reports/phase4_i2c_first_ack_release.json').read_text())
    for name,digest in accepted['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed ACK source: '+name)
    names=set(accepted['source_sha256'])|{'scripts/formal_i2c_first_read_byte.py','scripts/formal_task_checkpoint.py','docs/reports/phase4_i2c_first_ack_release.json'}
    before={name:sha(ROOT/name) for name in sorted(names)}
    folder=out/'native';image,report=prepare(folder)
    cache_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_first_cached_reply.json').read_text()))
    projection_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text()))
    safety=run_task('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=900,require_induction=True)
    if before!={name:sha(ROOT/name) for name in before}:raise ValueError('Changed byte proof inputs')
    # Cover each admissible endpoint with a separate fixed address. Safety
    # above retains its symbolic address/pauses. Child stages checkpoint as
    # soon as they finish so interruption never loses a completed result.
    import time
    cover_root=out/'reachable'
    if (cover_root/'config.sby').exists():
        archived=out/('reachable-monolithic-interrupted-'+str(time.time_ns()))
        cover_root.rename(archived)
        if (out/'reachable.log').exists():(out/'reachable.log').rename(archived.with_suffix('.log'))
    cover_root.mkdir(exist_ok=True)
    read_address=image['lanes']['L0']['k'][1] | 1
    cover_addresses=dict(read=read_address,write=read_address & 254,nack=(read_address & 254)^2)
    prefixes=dict(read='cover(done && is_read',write='cover(done && want',nack='cover(done && !want')
    cover_tasks={}
    for name,address in cover_addresses.items():
        cover_source=out/('cover-'+name+'-source');shutil.copytree(folder,cover_source,dirs_exist_ok=True)
        path=cover_source/'service.sv';text=path.read_text()
        text=replace_once(text,'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{address};")
        lines=text.splitlines();goals=[line for line in lines if line.strip().startswith('cover(done')]
        if len(goals)!=3:raise ValueError('Changed cover goal inventory')
        kept=[line for line in goals if line.strip().startswith(prefixes[name])]
        if len(kept)!=1:raise ValueError('Ambiguous native cover endpoint')
        text='\n'.join(line for line in lines if line not in goals or line in kept)+'\n'
        path.write_text(text)
        cover_tasks[name]=run_task('proof.sby',cover_source,'reachable',cover_root/name,'PASS','smtbmc z3',timeout_seconds=900)
        if len(cover_tasks[name]['witnesses_sha256'])!=1:raise ValueError('Missing native cover witness')
    cover_log=out/'reachable.log'
    cover_log.write_text('Source-bound aggregate of three completed fixed-admissible-address cover tasks; not a solver transcript.\n'+json.dumps(cover_tasks,indent=2)+'\n')
    reachable=dict(status='PASS',engine='smtbmc z3',seconds=sum(row['seconds'] for row in cover_tasks.values()),
        log_sha256=sha(cover_log),subtasks=cover_tasks,cover_addresses=cover_addresses,
        aggregation='Separate admissible cover tasks; symbolic safety unchanged',
        cover_steps=[step for row in cover_tasks.values() for step in row['cover_steps']],
        witnesses_sha256={name+'/'+path:digest for name,row in cover_tasks.items() for path,digest in row['witnesses_sha256'].items()})
    controls={}
    mutations={
        'wrong_last_bit':('trw_pin_tx.v','wire        bit_o = sreg[bi];',"wire        bit_o = sreg[bi] && !(sreg[7] && bi==0);"),
        'publish_own_read':('trw_pin_rx.v','wire emit  = done && (!taint || rx_echo);','wire emit  = done && (!taint || rx_echo || !fph_b);'),
        # Shorten the eight-bit word by one, including when the first bit
        # is already driven on the linked TX tail edge.
        'short_read': (
            'trw_pin_tx.v',
            "rem <= lk_join ? {1'b0, lenm1} : ({1'b0, lenm1} + 5'd1);",
            "rem <= lenm1 == 4'd7 ? (lk_join ? 5'd6 : 5'd7) : "
            "(lk_join ? {1'b0, lenm1} : ({1'b0, lenm1} + 5'd1));",
        ),
    }
    read_address=image['lanes']['L0']['k'][1] | 1
    if not 0<=read_address<=255:raise ValueError('Invalid control read address')
    for name,(source,old,new) in mutations.items():
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        path=fault/source;path.write_text(replace_once(path.read_text(),old,new))
        # A control needs one actual admissible counterexample, not another
        # proof over nonmatching/write addresses. Positive safety stays anyconst.
        path=fault/'service.sv'
        path.write_text(replace_once(path.read_text(),'(* anyconst *) reg [7:0] address;',
            f"wire [7:0] address=8'd{read_address};"))
        path=fault/'proof.sby'
        config=path.read_text().replace('proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 230')
        config=replace_once(config,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        path.write_text(config)
        controls[name]=run_task('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={name:sha(ROOT/name) for name in before}:raise ValueError('Changed byte proof inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,
        compiled_image_sha256=compiled_image_hash(image),compiler_report=report,
        proofs=dict(safety=safety,reachable=reachable),mutation_controls=controls,safety_kind='unbounded k-induction',
        fault_control_schedule=dict(read_address=read_address,phase_advance='fixed admissible schedule; positive safety remains symbolic'),
        scope='Raw START/address through accepted cold native ACK graph and complete first read FF byte, eight sampled bits, native TX framing and own-read RX suppression, through data-tail release before controller ACK/NACK. Actual compiled L0/full fabric/native U0/guard; proved cold L1 interface reduction, later boundary outputs unrestricted. Static configuration/owners, START hold >=40, high/low >=4 and final address high >=13 clocks; arbitrary pauses. Direct guard feedback, no full owner mux. Initial cache FF only; no controller response, later SRAM/queued/repeated/warm transaction or recovery theorem. Not whole I2C/L5b.',phase4_gate_complete=False),indent=2)+'\n')
    print('First cold read byte safety, covers and real fault controls passed',flush=True)


if __name__=='__main__':main()
