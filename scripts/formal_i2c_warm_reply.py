"""Native L1 controller response probe with real four-clock grant and one-clock SRAM."""
import json
import shutil
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_first_cached_reply import prepare, RTL
from formal_i2c_prefix_composition import configuration, replace_once
from formal_task_checkpoint import run_checkpoint


def main():
    out = ROOT / 'build/formal-i2c-warm'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True)
    sources = json.loads((ROOT / 'docs/reports/phase4_i2c_first_cached_reply.json').read_text())['source_sha256']
    inputs = set(sources) | {str(Path(__file__).resolve().relative_to(ROOT))}
    before = {name: sha(ROOT / name) for name in sorted(inputs)}
    folder = out / 'native'
    image = prepare(folder)
    path = folder / 'service.sv'
    old = path.read_text()
    native = old[old.index('    reg [`TRW_SLOT_BITS-1:0] memory_image'):old.index('    reg prior_active')]
    rom = '\n'.join(f"            9'd{i}: memory_word=16'h{word:04x};"
                    for i, word in enumerate(image['sram']) if i != 33)
    text = """`include "trw_defs.vh"
module warm_reply(input wire clk);
    reg [3:0] boot=0;
    always @(posedge clk) if(boot!=15) boot<=boot+1'b1;
    wire rst_n=boot>=4, running=boot>=10;
    reg [15:0] tnow=0;
    always @(posedge clk) if(!rst_n) tnow<=0; else tnow<=tnow+1'b1;
    (* anyconst *) reg nack;
    (* anyconst *) reg [1:0] offset;
    (* anyconst *) reg [4:0] response_delay;
    always @(posedge clk) assume(response_delay <= 16);
    reg [7:0] age=0;
    always @(posedge clk) if(running && age!=255) age<=age+1'b1;
    wire [7:0] delimiter=8'd1+offset;
    wire [7:0] direction=delimiter+4;
    wire [7:0] cache_deadline=direction+8'd48;
    wire [7:0] control=cache_deadline+{3'd0,response_delay};
    wire pending=age==delimiter || age==direction || age==control;
    wire [17:0] token=age==delimiter ? {`TRW_TAG_CTRL,16'h3009} :
                      age==direction ? {`TRW_TAG_DATA,16'd1} :
                      {`TRW_TAG_DATA,15'd0,nack};
    wire [1:0] release_mask=2'b11;
    wire [1:0] memory_take,memory_valid,memory_seq,memory_load;
    wire [35:0] memory_token;
    wire memory_en,memory_we;
    wire [8:0] memory_addr;
    wire [15:0] memory_wdata;
    wire [63:0] debug_regs;
    wire [3:0] debug_state,debug_flags;
    reg [15:0] memory_data=0;
    function [15:0] memory_word(input [8:0] address);
        case(address)
@ROM@
            // A distinct previously written byte makes stale-cache output visible.
            9'd33: memory_word=16'h00a5;
            default: memory_word=16'd0;
        endcase
    endfunction
    always @(posedge clk) if(memory_en) memory_data<=memory_word(memory_addr);
@NATIVE@
    always @(posedge clk) if(running && age<=control+3) begin
        assert(!memory_we);
        if(pending) assert(memory_take==2'b10);
        if(age==direction+2)
            assert(memory_valid[0] && memory_token[17:0]=={`TRW_TAG_DATA,16'h00ff});
        if(age>=cache_deadline && age<=control) begin
            assert(debug_state==7 && !debug_flags[3]);
            assert(debug_regs[31:0]==32'h00a50001);
        end
        if(age==control+2) begin
            assert(memory_seq[0]==nack);
            if(nack) assert(debug_state==0);
            else assert(memory_token[17:0]=={`TRW_TAG_DATA,16'h00a5});
            cover(nack && response_delay==0);
            cover(!nack && response_delay==0);
            cover(nack && response_delay==16 && offset==3);
            cover(!nack && response_delay==16 && offset==3);
        end
    end
endmodule

    """.replace('@ROM@', rom).replace('@NATIVE@', native)
    path.write_text(text)
    config = configuration('warm_reply', RTL, ['memory_slots.hex','memory_regs.hex','memory_k.hex'], 90)
    config = replace_once(config,'proof: mode prove','proof: mode bmc\nproof: depth 90')
    config = replace_once(config,'proof: abc pdr','proof: smtbmc z3')
    config = replace_once(config,'prep -top warm_reply -flatten','hierarchy -top warm_reply\nproc -norom\nprep -top warm_reply -flatten')
    (folder/'proof.sby').write_text(config)
    tasks = {task: run_checkpoint('proof.sby', folder, task, out / task,
                                  'PASS', 'smtbmc z3', timeout_seconds=360)
             for task in ('safety', 'reachable')}
    fault = out / 'wrong-cache-source'
    shutil.copytree(folder, fault, dirs_exist_ok=True)
    fault_path = fault / 'service.sv'
    fault_path.write_text(replace_once(fault_path.read_text(),
        "9'd33: memory_word=16'h00a5;", "9'd33: memory_word=16'h005a;"))
    wrong_cache = run_checkpoint('proof.sby', fault, 'safety', out / 'wrong-cache',
                                 'FAIL', 'smtbmc z3', timeout_seconds=360)
    if before != {name: sha(ROOT / name) for name in before}:
        raise ValueError('Warm reply inputs changed during the run')
    result = dict(source_sha256=before, proofs=tasks, mutation_controls=dict(wrong_cache=wrong_cache),
                  phase4_gate_complete=False,
                  scope='Bounded native L1 controller response, four grant offsets, ready output, '
                        'one-clock SRAM with byte 0xa5 at address 33 and any ACK/NACK delay from 48 to 64 clocks. '
                        'Checks cache, reply token and idle state. Wire deadline and later transactions remain open.')
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
