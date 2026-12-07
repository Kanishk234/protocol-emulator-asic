#!/usr/bin/env python3
"""First ACK wire composition with proved cold L1 boundary and later overapproximation."""
import argparse
import json
import re
from formal_channels import ROOT,sha
from formal_task_runtime import run_task
from formal_i2c_first_ack import generate
from formal_i2c_first_address import projection_dependency
from formal_i2c_prefix_composition import replace_once
from tripc.response import compiled_image_hash


def cache_dependency(image,receipt):
    required={'src/'+n for n in ['trw_lane.v','trw_alu.v','trw_defs.vh','trw_assert.vh']}
    required.update(['scripts/formal_i2c_first_cached_reply.py','scripts/formal_i2c_first_ack.py',
        'scripts/formal_i2c_first_address.py','formal/props/i2c_first_address.sv',
        'scripts/formal_i2c_prefix_composition.py','scripts/formal_channels.py',
        'programs/i2c_target_eeprom_guard.trw','spec/tripwire.yaml','tools/tripwire_spec.py'])
    for package in ['tripc','tripsim']:
        required.update(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    if set(receipt.get('source_sha256',{}))!=required:raise ValueError('Incomplete cold-cache source inventory')
    for name,digest in receipt['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Stale cold-cache source: '+name)
    if receipt['compiled_image_sha256']!=compiled_image_hash(image):raise ValueError('Changed cold-cache image')
    if receipt['proofs']['safety']['status']!='PASS' or receipt['proofs']['safety']['engine']!='abc pdr':
        raise ValueError('Missing unbounded cold-cache proof')
    if receipt['proofs']['reachable']['status']!='PASS' or len(receipt['proofs']['reachable']['witnesses_sha256'])!=3:
        raise ValueError('Missing cold-cache covers')
    control=receipt['mutation_controls']['wrong_reply']
    if control['status']!='FAIL' or not control['witnesses_sha256']:raise ValueError('Missing wrong-cache control')
    return receipt


def prepare(folder):
    image,report=generate(folder)
    text=(folder/'service.sv').read_text()
    first=text.index('    function [15:0] initial_word;')
    last=text.index('    reg prior_running=0;',first)
    abstract='''    // Cold native-L1 interface theorem: immediate CTRL3009 then direction
    // takes, and read DATA00FF loaded at the next EXEC. All these input
    // premises are asserted on the actual fabric. Later O0 emissions are
    // unconstrained (native FIFO admission only), not assumed absent.
    reg [1:0] memory_stage=0;
    reg response_due=0,first_reply_published=0;
    reg first_cache_consumed=0;
    (* anyseq *) reg more_response;
    (* anyseq *) reg [17:0] more_word;
    wire memory_free;
    wire first_reply=response_due && !first_reply_published;
    wire memory_request=first_reply || ((first_reply_published || (memory_stage==2 && !address[0])) && more_response && memory_free);
    assign memory_take={running && available[3],1'b0};
    assign memory_valid[1]=0;
    assign memory_seq[1]=0;
    assign memory_load[1]=0;
    assign memory_token[35:18]=0;
    trw_chan_prod memory_boundary(.clk(clk),.rst_n(rst_n),.load_req(memory_request),
        .tok_in(first_reply ? {`TRW_TAG_DATA,16'h00ff} : more_word),
        .all_taken(released[6]),.free(memory_free),.load(memory_load[0]),
        .valid(memory_valid[0]),.seq(memory_seq[0]),.tok(memory_token[17:0]));
    reg prior_memory_release=0,prior_memory_seq=0;
    always @(posedge clk) begin
        prior_memory_release<=released[6]; prior_memory_seq<=memory_seq[0];
        if(!active) begin memory_stage<=0;response_due<=0;first_reply_published<=0;first_cache_consumed<=0;end
        else if(running) begin
            assert(!available[2] && !memory);
            assert(memory_stage<=2);
            // The first-address endpoint occurs strictly after the initial
            // CTRL has been consumed. Preserve that proved history even
            // after the matching direction token changes sequence parity.
            if(prefix_done) assert(memory_stage>=1);
            assert(port_last[3]==(memory_stage==1));
            assert((first_reply_published || response_due)==(memory_stage==2 && address[0]));
            if(!want && prefix_done) assert(memory_stage==1);
            if(!first_reply_published && (address[0] || memory_stage<2))
                assert(!memory_valid[0] && !memory_seq[0]);
            if(lane_take[1]) first_cache_consumed<=1;
            if(!first_cache_consumed) begin
                assert(!port_last[1]);
                if(first_reply_published) begin
                    assert(memory_valid[0] && memory_seq[0]);
                    assert(memory_token[17:0]=={`TRW_TAG_DATA,16'h00ff});
                end
            end
            if(first_cache_consumed) assert(want && address[0] && lane_state==6);
            if(first_reply_published) assert(memory_stage==2 && address[0]);
            if(response_due) assert(memory_stage==2 && address[0] && !first_reply_published);
            if(!prefix_done) begin
                assert(memory_stage==(start_age>=6 ? 1 : 0));
                assert(!memory_valid[0] && !first_reply_published && !response_due);
            end
            response_due<=0;
            if(available[3]) begin
                assert(memory_stage<2);
                if(memory_stage==0) assert(heads[71:54]=={`TRW_TAG_CTRL,16'h3009});
                else begin
                    assert(heads[71:54]=={`TRW_TAG_DATA,15'd0,address[0]});
                    response_due<=address[0];
                end
                memory_stage<=memory_stage+1'b1;
            end
            if(first_reply) begin assert(memory_free);first_reply_published<=1;end
            if(memory_seq[0]==prior_memory_seq) assert(!prior_memory_release || released[6]);
        end
    end
'''
    text=text[:first]+abstract+text[last:]
    # Observe native level caches and pending pad actions. C_OE can hide an
    # unreachable low level during guard deselection unless it is related too.
    edits={
        'trw_pin_tx.v':[
            ('    output wire [16:0] formal_cursor\n',
             '    output wire [16:0] formal_cursor,\n    output wire [5:0] formal_quiet\n'),
            ('    wire m_shift =',
             '    assign formal_quiet={due_lvl_v,due_oe_v,pend_v,w_v,rxset,smp};\n    wire m_shift =')],
        'trw_pin_unit.v':[
            ('    output wire [29:0] formal_tx\n',
             '    output wire [29:0] formal_tx,\n    output wire [1:0] formal_levels,\n    output wire [5:0] formal_quiet\n'),
            ('    wire lvl_t, lvl_t_next,',
             '    assign formal_levels={lvl,lvl_t};\n    wire lvl_t, lvl_t_next,'),
            ('.formal_tx(formal_tx)', '.formal_tx(formal_tx), .formal_quiet(formal_quiet)')]
    }
    for name,changes in edits.items():
        path=folder/name;original=path.read_text();observed=original
        for old,new in changes:observed=replace_once(observed,old,new)
        restored=observed
        for old,new in reversed(changes):restored=replace_once(restored,new,old)
        if restored!=original:raise ValueError('Native level observation changed function')
        path.write_text(observed)
    overrides={
        'trw_pin_rx.v':[
            ('    output wire [22:0] formal_frame\n',
             '    output wire [22:0] formal_frame,\n    output wire [5:0] formal_rx_override\n'),
            ('    assign formal_frame = {ftaint,fph,fc,fw};',
             '    assign formal_frame = {ftaint,fph,fc,fw};\n    assign formal_rx_override={fo_v,fo_n};')],
        'trw_pin_unit.v':[
            ('    output wire [5:0] formal_quiet\n',
             '    output wire [5:0] formal_quiet,\n    output wire [5:0] formal_rx_override\n'),
            ('.formal_frame(formal_frame)',
             '.formal_frame(formal_frame),.formal_rx_override(formal_rx_override)')]
    }
    for name,changes in overrides.items():
        path=folder/name;original=path.read_text();observed=original
        for old,new in changes:observed=replace_once(observed,old,new)
        restored=observed
        for old,new in reversed(changes):restored=replace_once(restored,new,old)
        if restored!=original:raise ValueError('RX override observer changed native function')
        path.write_text(observed)
    path=folder/'trw_pin_unit.v';original=path.read_text()
    old='    output wire [5:0] formal_rx_override\n'
    new='    output wire [5:0] formal_rx_override,\n    output wire formal_oe\n'
    export='    assign formal_oe=oe;\n'
    observed=replace_once(original,old,new)
    observed=replace_once(observed,'    wire lvl_t, lvl_t_next,',export+'    wire lvl_t, lvl_t_next,')
    if replace_once(replace_once(observed,export,''),new,old)!=original:
        raise ValueError('OE observation changed native function')
    path.write_text(observed)
    path=folder/'trw_pin_unit.v';original=path.read_text()
    old='    output wire formal_oe\n'
    new='    output wire formal_oe,\n    output wire [39:0] formal_timed\n'
    observed=replace_once(original,old,new)
    observed=replace_once(observed,'.formal_quiet(formal_quiet)',
        '.formal_quiet(formal_quiet),.formal_guard(formal_timed)')
    restored=replace_once(replace_once(observed,
        '.formal_quiet(formal_quiet),.formal_guard(formal_timed)',
        '.formal_quiet(formal_quiet)'),new,old)
    if restored!=original:raise ValueError('Timed-state observer changed native function')
    path.write_text(observed)
    text=replace_once(text,'    wire [29:0] observed_tx;',
        '    wire [29:0] observed_tx;\n    wire [1:0] native_levels;\n    wire native_oe;\n    wire [39:0] native_timed;\n    wire [5:0] native_quiet,native_rx_override;')
    text=replace_once(text,'.formal_tx(observed_tx));',
        '.formal_tx(observed_tx),.formal_levels(native_levels),.formal_quiet(native_quiet),.formal_rx_override(native_rx_override),.formal_oe(native_oe),.formal_timed(native_timed));')
    text=replace_once(text,'    wire [29:0] observed_tx;',
        '    wire [63:0] native_lane_regs;\n    wire [29:0] observed_tx;')
    text=replace_once(text,'.dbg_regs(),.dbg_state(lane_state)',
        '.dbg_regs(native_lane_regs),.dbg_state(lane_state)')
    text=replace_once(text,'if(count==7) begin count<=0; assembled<=0; ack_phase<=1; end',
        'if(ack_phase) begin count<=0;assembled<=0;ack_phase<=0;end\n            else if(count==7) begin count<=0; assembled<=0; ack_phase<=1; end')
    compiled_regs=sum(value<<(16*i) for i,value in enumerate(image['lanes']['L0']['regs']))
    port_invariant=re.findall(r'assert\(port_states==[^;]+;',text)
    if len(port_invariant)!=1:raise ValueError('Changed static fabric assertion boundary')
    invariants='''    reg second_command_seen=0;
    always @(posedge clk) begin
        if(!active) second_command_seen<=0;
        else if(running && command_take && command_seen) begin
            assert(!second_command_seen);
            second_command_seen<=1;
        end
    end
    always @(posedge clk) if(running) begin
        if(second_command_seen) assert(want && address[0] && command_seen && first_cache_consumed);
        if(command_seen) assert(port_last[4]==!second_command_seen);
        if(prefix_done) begin
            assert(rx_valid && rx_token[17:16]==`TRW_TAG_DATA);
            if(want) assert(rx_token[15:0]=={8'd0,address} && !rx_seq);
            else assert(rx_token[15:0]=={8'd0,address} || rx_token[15:0]==1);
        end
        if(want && ((phase==4 && age>=3) || phase==5 || (phase==6 && age<3)))
            assert(observed_tx==(second_command_seen ? 30'h28700ff1 : 30'h20f00001));
        if(want && phase>=5) assert(second_command_seen==address[0]);
        if(want && phase==6 && age>=3)
            assert(observed_tx==(second_command_seen ? 30'h07600ff1 : 30'h00f00000));

        @PORT_INVARIANT@
        assert(&port_decode);
        // The native subscriber also advances its sequence when filtering
        // DATA. Relate the consumed CTRL to its producer sequence, rather
        // than incorrectly requiring the consumer sequence to stay one.
        if(guard_seen && lane_seq[1]) assert(port_last[5]);
        if(lane_valid[1]) begin
            if(lane_seq[1]) assert(lane_token[35:18]=={`TRW_TAG_CTRL,16'h3009});
            else assert(lane_token[35:34]==`TRW_TAG_DATA);
        end
        if(prefix_done) assert(start_age==31 && guard_age==20);
        assert(native_lane_regs==@REGS@);
        assert(lane_pipeline[4:3]==lane_load);
        if(want && prefix_done) begin
            assert((lane_state==6)==first_cache_consumed);
            if(phase>=4 || (phase==3 && age>=9)) begin
                assert(!lane_pending[1] && lane_flags[1]==!address[0]);
                assert(lane_valid[1] && !lane_seq[1]);
                assert(lane_token[35:18]=={`TRW_TAG_DATA,15'd0,address[0]});
            end
        end
        if(first_cache_consumed) assert(lane_seq[0]==lane_load[0]);
        if(lane_valid[0] && !lane_seq[0]) assert(first_cache_consumed);
        if(!want && prefix_done) begin
            assert(lane_state==0 && !lane_flags[0] && !lane_pending[0]);
            assert(!lane_valid[0] && !lane_seq[0]);
        end
        assert(!lane_flags[3] && !lane_rir && lane_pipeline[6:5]==0 && lane_pipeline[2:0]==0);
        assert(!observed_frame[22] && observed_frame[21:0]==frame2);
        assert(count<=7 && (assembled>>count)==0);
        assert(assembled==(count==0 ? 8'd0 : address>>(8-count)));
        if(phase<=1) assert(count==0 && !ack_phase);
        if(phase==2 || (phase==3 && age==0)) assert(count==bit_index && !ack_phase);
        if(phase==3 && age!=0) begin
            assert(count==(bit_index==7 ? 0 : bit_index+1'b1));
            assert(ack_phase==(bit_index==7));
        end
        if(phase>=4) begin
            assert(count==0);
            assert(ack_phase==(phase==4 || (phase==5 && age==0)));
        end
        if(want && prefix_done) begin
            assert(lane_flags[0] && !lane_pending[0]);
            assert(lane_state==(address[0] && lane_state==6 ? 6 : 4));
            if(!lane_pending[1]) assert(lane_flags[1]==!address[0]);
        end

        assert(native_quiet==0 && native_rx_override==0);
        assert(native_oe);
        assert(native_timed==0);
        assert(native_levels[0]==native_levels[1]);
        assert(command_seen==(want && prefix_done));
        assert(byte_finished==(phase>=4));
        if(phase>=4) assert(bit_index==7);
        if(!prefix_done) begin
            assert(response_age<=(want ? 7 : 10));
            if(phase==3 && bit_index==7) assert(age==response_age);
        end
        if(prefix_done) assert((phase==3 && bit_index==7 && age>=(want ? 7 : 10)) || phase>=4);
        if(phase>=4) assert(prefix_done);
        if(want && prefix_done) begin
            assert(!available[0]);
            assert(port_last[0]==rx_seq);
        end
        if(lane_valid[0]) begin
            if(lane_seq[0]) assert(lane_token[17:0]=={`TRW_TAG_DATA,16'd0});
            else assert(want && address[0] && lane_token[17:0]=={`TRW_TAG_DATA,16'h70ff});
        end
        if(phase<=3 || (phase==4 && age<3)) begin
            assert(native_levels==2'b11);
            if(command_seen) assert(observed_tx==30'h1000000);
        end
        if(!want) assert(observed_tx==0 && native_levels==2'b11);
        if(command_take) begin
            assert(heads[89:88]==`TRW_TAG_DATA);
            if(command_seen) assert(address[0] && heads[87:72]==16'h70ff);
        end
    end
'''
    invariants=invariants.replace('@REGS@',f"64'h{compiled_regs:016x}").replace('@PORT_INVARIANT@',port_invariant[0])
    text=replace_once(text,'    reg prior_running=0;',invariants+'\n    reg prior_running=0;')
    # No need for the concrete unused SRAM response register in the reduction.
    (folder/'service.sv').write_text(text)
    return image,report


def main(timeout_seconds=900):
    out=ROOT/'build/formal_i2c_first_ack_composed';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    (out/'safety_diagnostic.json').unlink(missing_ok=True)
    cache_path=ROOT/'docs/reports/phase4_i2c_first_cached_reply.json'
    cached=json.loads(cache_path.read_text())
    names=set(cached['source_sha256'])|{'scripts/formal_i2c_first_ack_composed.py','scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_first_cached_reply.json','docs/reports/phase4_i2c_event_projection.json'}
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';image,report=prepare(folder)
    dependency=cache_dependency(image,cached)
    projection_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text()))
    safety=run_task('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',
        timeout_seconds=timeout_seconds,require_induction=True)
    if 'successful proof by k-induction.' not in (out/'safety.log').read_text():raise ValueError('No inductive success')
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Composition inputs changed')
    (out/'safety_diagnostic.json').write_text(json.dumps(dict(source_sha256=before,safety=safety,
        compiled_image_sha256=compiled_image_hash(image),accepted=False,
        remaining=['endpoint covers','semantic controls','scope review']),indent=2)+'\n')
    print('Safety diagnostic passed; covers and semantic controls still required before acceptance',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout-seconds',type=int,default=900,
        help='Per-task runtime budget; default 900 seconds. Does not change proof depth or premises.')
    args=parser.parse_args()
    if args.timeout_seconds<=0:parser.error('--timeout-seconds must be positive')
    main(args.timeout_seconds)
