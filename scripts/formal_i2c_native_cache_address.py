"""Check the 32-clock native cache contract for arbitrary initial pointers and bytes."""

import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('offset', type=int, choices=range(4))
    args = parser.parse_args()
    parent = ROOT / 'docs/reports/phase4_i2c_warm_reply.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    idle_source = ROOT / 'scripts/formal_i2c_l1_idle_retention.py'
    for path in (parent, idle_source, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Warm reply dependencies changed')
    base = ROOT / 'build/formal-i2c-warm/native'
    if not (base / 'service.sv').exists():
        from formal_i2c_warm_reply import main as prepare
        prepare()
    config = dump_config('proof.sby', base, 'safety')
    if snapshot_manifest(config, base) != receipt['proofs']['safety']['generated_inputs_sha256']:
        raise ValueError('Warm reply snapshot changed')

    out = ROOT / f'build/formal-i2c-native-cache-address-{args.offset}'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    lane = native / 'trw_lane.v'
    lane_text = replace_once(lane.read_text(), 'output wire [1:0] formal_tag',
                             'output wire [1:0] formal_tag, output wire formal_data_read, '
                             'output wire formal_idle_wait')
    idle = idle_source.read_text().split('    wire idle_wait =', 1)[1].split(';', 1)[0]
    lane.write_text(replace_once(
        lane_text, '\nendmodule',
        f"\nassign formal_data_read = do_acc && acc_kind==2'd1;\n"
        f"assign formal_idle_wait ={idle};\nendmodule",
    ))
    service = native / 'service.sv'
    text = replace_once(service.read_text(), "direction+8'd48", "direction+8'd32")
    text = replace_once(text, '(* anyconst *) reg [1:0] offset;',
                        f"localparam [1:0] offset=2'd{args.offset};")
    text = replace_once(text, '    function [15:0] memory_word', '''    (* anyconst *) reg [7:0] initial_pointer, current_byte, successor_byte;
    wire [7:0] successor=initial_pointer+8'd1;
    wire [8:0] current_addr=9'd32+{1'b0,initial_pointer};
    wire [8:0] successor_addr=9'd32+{1'b0,successor};
    wire data_read, idle_wait;
    reg saw_read=0;
    always @(posedge clk) if(running && age<=control) begin
        if(data_read) begin
            assert(age>direction && age<cache_deadline);
            assert(memory_addr==successor_addr && !saw_read);
            saw_read<=1;
        end
        if(age==cache_deadline) assert(saw_read && idle_wait);
    end
    function [15:0] memory_word''')
    text = replace_once(text, '(* anyconst *) reg [4:0] response_delay;',
                        "localparam [4:0] response_delay=0;")
    text = replace_once(text, "    wire [1:0] release_mask=2'b11;", '''    (* anyconst *) reg [3:0] release_latency;
    always @(posedge clk) assume(release_latency<=8);
    wire [1:0] release_mask={1'b1, age<direction+2 || age>=direction+2+release_latency};''')
    # The data table has a uniform default. Keep every entry and routine word.
    def omit_table_word(match):
        return '' if 32 <= int(match[1]) < 288 else match[0]

    text = re.sub(r"(?m)^            9'd(\d+): memory_word=.*;\n", omit_table_word, text)
    text = replace_once(text, '        case(address)', '''        if(address==successor_addr) memory_word={8'd0,successor_byte};
        else if(address==current_addr) memory_word={8'd0,current_byte};
        else case(address)''')
    text = replace_once(text, '.host_wdata(memory_regs[(boot-4\'d4)&3]),',
                        """.host_wdata(boot==4 ? {8'd0,initial_pointer} :
                    boot==5 ? {8'd0,current_byte} : memory_regs[(boot-4'd4)&3]),""")
    text = replace_once(text, "memory_token[17:0]=={`TRW_TAG_DATA,16'h00ff}",
                        "memory_token[17:0]=={`TRW_TAG_DATA,8'd0,current_byte}")
    text = replace_once(text, "debug_regs[31:0]==32'h00a50001",
                        "debug_regs[31:0]=={8'd0,successor_byte,8'd0,successor}")
    text = replace_once(text, "memory_token[17:0]=={`TRW_TAG_DATA,16'h00a5}",
                        "memory_token[17:0]=={`TRW_TAG_DATA,8'd0,successor_byte}")
    text = replace_once(text, 'cover(nack && response_delay==0);', '''cover(nack && response_delay==0);
            cover(!nack && initial_pointer==8'hff && successor==0 && saw_read && release_latency==8);''')
    text = replace_once(text, '.formal_pipeline()', '.formal_pipeline(), .formal_data_read(data_read), .formal_idle_wait(idle_wait)')
    proof_config = native / 'proof.sby'
    proof_config.write_text(proof_config.read_text().replace('depth 90', 'depth 55'))
    for polarity in ('', '!'):
        text = replace_once(text,
                            f'            cover({polarity}nack && response_delay==16 && offset==3);\n',
                            '')
    service.write_text(text)
    proofs = {task: run_checkpoint('proof.sby', native, task, out / task, 'PASS',
                                   'smtbmc z3', timeout_seconds=300)
              for task in ('safety', 'reachable')}
    if len(proofs['reachable']['cover_steps']) != 3:
        raise ValueError('Expected ACK/NACK and pointer-wrap witnesses')
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Warm reply dependencies changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, offset=args.offset, proofs=proofs, phase4_gate_complete=False,
        scope='Bounded native L1 with arbitrary coherent initial cache, pointer and successor '
              'byte. One grant offset and one-clock SRAM return. Checks the '
              'single successor read address and cache by clock 32, including FF-to-00 wrap. '
              'First output can remain occupied until clock 10. ACK or NACK is injected at clock 32.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
