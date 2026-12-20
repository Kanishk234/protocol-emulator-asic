#!/usr/bin/env python3
"""Research variant: lower literal compiled SRAM lookup without inferred ROM state."""
import json
import shutil
from formal_channels import ROOT,sha
from formal_i2c_native_read import prepare as native_prepare
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def prepare(folder):
    image,report=native_prepare(folder)
    lane=folder/'trw_lane.v';native=lane.read_text()
    native=replace_once(native,'    output wire [1:0] formal_tag\n',
        '    output wire [1:0] formal_tag,\n    output wire [10:0] formal_access\n')
    native=replace_once(native,'    assign formal_tag=a_tag;',
        '    assign formal_tag=a_tag;\n    assign formal_access={acc_kind,acc_addr};')
    lane.write_text(native)
    path=folder/'service.sv';text=path.read_text()
    # A pending return can enter RIR after the harness stops lane evaluation.
    text=replace_once(text,'assert(!memory_debug_rir_valid);',
        'if (running) assert(!memory_debug_rir_valid);')
    text=replace_once(text,'.formal_action(),.formal_pipeline(memory_pipeline),.formal_operand(memory_operand),.formal_tag()',
        '.formal_action(),.formal_pipeline(memory_pipeline),.formal_operand(memory_operand),.formal_tag(),.formal_access(memory_access)')
    refinement="""
    wire [10:0] memory_access;
    reg previous_memory_en=0;
    reg [8:0] previous_memory_addr=0;
    always @(posedge clk) begin
        previous_memory_en<=running && memory_en;
        previous_memory_addr<=memory_addr;
        if(active) begin
            // Sticky native output history survives the old ACK endpoint.
            assert(memory_valid=={1'b0,first_reply_published});
            assert(memory_seq=={1'b0,first_reply_published});
            if(first_reply_published) assert(memory_token[17:0]=={`TRW_TAG_DATA,16'h00ff});
            if (running && ack_finished && is_read) begin
                assert(memory_stage == 2);
                assert(!available[3]);
            end
            // A completed pointer increment belongs to the first read's
            // M_WAIT state. No controller ACK is delivered by this prefix.
            if(memory_debug_regs[15:0]==1)
                assert(memory_debug_state==7 && first_reply_published);
            if(memory_debug_rpc==0 || memory_debug_rpc==299)
                assert(memory_debug_regs[15:0]==0);
            if(memory_debug_rpc==300)
                assert(memory_debug_regs[15:0]==((memory_pipeline[6] || memory_pipeline[1:0]==1) ? 0 : 1));
            if(memory_debug_rpc>=301) assert(memory_debug_regs[15:0]==1);
            if(memory_debug_rpc<=300) assert(memory_debug_regs[47:32]==0);
            if(memory_pipeline[6] && memory_operand==16'h0841)
                assert(memory_debug_regs[15:0]==0);
            if(memory_pipeline[2])
                assert(memory_access=={2'd0,9'd2} || memory_access=={2'd1,9'd33});
            if(memory_pipeline[1:0]!=0) begin
                assert(previous_memory_en);
                if(memory_pipeline[1:0]==2) assert(previous_memory_addr==2 && memory_data==299);
                if(memory_pipeline[1:0]==3) assert(previous_memory_addr==33 && memory_data==255);
                if(memory_pipeline[1:0]==1)
                    assert(previous_memory_addr>=299 && previous_memory_addr<=303);
            end
            if(previous_memory_en) assert(memory_data==initial_word(previous_memory_addr));
        end
    end
"""
    text=replace_once(text,'endmodule',refinement+'\nendmodule');path.write_text(text)
    path=folder/'proof.sby'
    path.write_text(replace_once(path.read_text(),'prep -top i2c_first_ack -flatten',
        'hierarchy -top i2c_first_ack\nproc -norom\nprep -top i2c_first_ack -flatten'))
    return image,report


def check_sram_fault(folder, out):
    """Corrupt one cache refill on the concrete addressed read schedule."""
    fault = out / 'wrong-sram-fixed-address-source'
    shutil.copytree(folder, fault, dirs_exist_ok=True)
    path = fault / 'service.sv'
    text = replace_once(path.read_text(), "9'd33: initial_word=16'h00ff;",
                        "9'd33: initial_word=16'h00fe;")
    path.write_text(replace_once(text, '(* anyconst *) reg [7:0] address;',
                                 "wire [7:0] address=8'ha1;"))
    config = fault / 'proof.sby'
    text = replace_once(config.read_text(), 'proof: mode prove', 'proof: mode bmc')
    text = replace_once(text, 'proof: depth 32', 'proof: depth 230')
    config.write_text(replace_once(text, 'proof: read -formal -sv -I.',
                                   'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.'))
    return run_checkpoint('proof.sby', fault, 'safety', out / 'wrong-sram-fixed-address',
                          'FAIL', 'smtbmc z3', timeout_seconds=360)


def main():
    out=ROOT/'build/formal_i2c_native_read_logic';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_read_pad_owners.json').read_text())
    for name,digest in parent['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed accepted native parent')
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_native_read.py','scripts/formal_i2c_native_read_logic.py','docs/reports/phase4_i2c_read_pad_owners.json'}
    stamp={name:sha(ROOT/name) for name in sorted(names)}
    folder=out/'native';prepare(folder)
    safety=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=900,require_induction=True)
    reachable=run_checkpoint('proof.sby',folder,'reachable',out/'reachable','PASS',
                             'smtbmc z3',timeout_seconds=900)
    wrong_sram=check_sram_fault(folder,out)
    if stamp!={name:sha(ROOT/name) for name in stamp}:raise ValueError('Changed native logic proof inputs')
    (out/'safety_diagnostic.json').write_text(json.dumps(dict(source_sha256=stamp,safety=safety,reachable=reachable,mutation_controls=dict(wrong_sram=wrong_sram),accepted=False,
        scope='Actual L1/one-clock compiled ROM read graph with proc -norom lowering. Cold first-byte safety, reachability and SRAM fault control; later transactions are outside the endpoint.'),indent=2)+'\n')


if __name__=='__main__':main()
