"""Check the native read continuation at the U0 command interface."""

import json
import re
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest



def close_reachable_set(native, out, checker, *, corrupted_reply=False):
    model = out / 'model'
    model.mkdir(exist_ok=True)
    config = dump_config('proof.sby', native, 'safety')
    inputs = snapshot_manifest(config, native)
    script = config.split('[script]', 1)[1].split('[files]', 1)[0].strip()
    design = model / 'design.ys'
    design.write_text(script + """
memory_nordff
async2sync
chformal -assume -early
formalff -setundef -clk2ff -ff2anyinit -hierarchy
chformal -live -fair -cover -remove
setundef -undriven -anyseq
opt -fast
formalff -assume
flatten
opt -full
delete -output
techmap
opt -fast
aigmap
write_aiger -ascii -symbols -vmap ../model/native.map ../model/native.aag
""")
    gib = 1024**3
    run_logged(['yosys', '-Q', '-T', '../model/design.ys'], native,
               out / 'aiger.log', gib, 60)
    mapping = (model / 'native.map').read_text()
    [choice_literal] = map(int, re.findall(r'^wire (\d+) 0 advance$', mapping, re.M))
    if choice_literal < 2 or choice_literal % 2:
        raise ValueError('Controller advance does not map to a positive input')
    registers = {}
    for index, bit, name in re.findall(r'^latch (\d+) (\d+) (\w+)$', mapping, re.M):
        registers.setdefault(name, {})[int(bit)] = index
    widths = dict(reply=8, nack_first=1, command_delay=3, reply_delay=4)
    parameters = [registers[name][bit] for name, width in widths.items()
                  for bit in range(width)]
    keys = ('boot', 'age', 'phase', 'index', 'second', 'sent', 'reply_sent',
            'reply_pending', 'previous_sda', 'previous_seq', 'received', 'synced')
    partition = list(dict.fromkeys(index for name in keys
                                  for index in registers.get(name, {}).values()))
    aig = model / 'native.aag'
    log = out / 'solver.log'
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O3',
                str(checker), '-o', str(binary)], out, out / 'compile.log', gib, 60)
    run_logged([str(binary), str(aig), f'close:{choice_literal // 2 - 1}', *parameters,
                '--key', *partition], out, log, gib // 4, 120,
               expected=2 if corrupted_reply else 0)
    result = log.read_text()
    if corrupted_reply:
        if not re.search(r'definitely bad mask [1-9a-f][0-9a-f]*', result):
            raise ValueError('Corrupted successor did not produce a definite violation')
    elif result.splitlines()[-1] != 'PASS: 65536 assignments, closed reachable set, 17 properties':
        raise ValueError('Missing completed two-byte safety result')
    return dict(status='EXPECTED_VIOLATION' if corrupted_reply else 'PASS',
                engine='conservative bit-parallel AIG evaluation',
                generated_inputs_sha256=inputs,
                model_sha256=sha(aig), design_script_sha256=sha(design),
                port_map_sha256=sha(model / 'native.map'), log_sha256=sha(log))


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_read_command_slack.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read continuation proof sources changed')
    base = ROOT / 'build/formal-i2c-read-command-slack/native'
    if not (base / 'service.sv').exists():
        from formal_i2c_read_command_slack import main as prepare
        prepare()
    if snapshot_manifest(dump_config('proof.sby', base, 'safety'), base) != (
        receipt['proofs']['safety']['generated_inputs_sha256']
    ):
        raise ValueError('Read command proof model changed')

    out = ROOT / 'build/formal-i2c-wire-two-read-bytes'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    service = native / 'service.sv'
    text = service.read_text()
    for before, after in (
        ('    (* anyconst *) reg nack;', '''
    (* anyconst *) reg nack_first;
    (* anyconst *) reg [3:0] reply_delay;
    (* anyconst *) reg [7:0] reply;
    reg second=0, reply_pending=0, reply_sent=0;
    wire nack=second || nack_first;
    wire [7:0] byte_on_wire=second ? reply : payload;'''),
        ('    wire offered=running && !sent &&', '    wire first_offer=running && !sent &&'),
        ('    always @(posedge clk) begin\n        if(running)', '''
    wire reply_offer=running && !reply_sent && !nack_first &&
                     (reply_pending || (phase==3 && index==8 &&
                                        !second && (age>=reply_delay || age>=12)));
    wire offered=first_offer || reply_offer;
    always @(posedge clk) begin
        if (reply_offer) reply_pending<=!tx_take;
        if (reply_offer && tx_take) reply_sent<=1;
    end
    always @(posedge clk) begin
        if(running)'''),
        ('if(index==8) phase<=4;', '''
                    if(index==8) begin
                        if(nack) phase<=4;
                        else begin second<=1; index<=0; phase<=2; end
                    end'''),
        (".tx_data({8'h70,payload})", ".tx_data({8'h70,reply_offer ? reply : payload})"),
        ('payload[7-index]}', 'byte_on_wire[7-index]}'),
        ('assert(raw_sda==payload[7-index]);', 'assert(raw_sda==byte_on_wire[7-index]);'),
        ('if(index<8) assert(raw_sda==payload[7-index]);',
         'if(index<8) assert(raw_sda==byte_on_wire[7-index]);'),
        ('assert(valid && received<2);', 'assert(valid && received<(nack_first ? 2 : 3));'),
        ('''if(phase==4) assert(sent && received==2);
        cover(phase==4 && payload==8'ha5 && nack);
        cover(phase==4 && payload==8'h5a && !nack);''', '''
        if(phase==4) begin
            assert(sent && received==(nack_first ? 2 : 3));
            assert(reply_sent==!nack_first);
            assert(!tx_oe && !tx_take);
        end
        cover(phase==4 && nack_first);
        cover(phase==4 && !nack_first && reply==8'ha5);'''),
    ):
        if before == 'assert(raw_sda==payload[7-index]);':
            # Match the standalone sample-edge check, not the hold check.
            before = '            ' + before
            after = '            ' + after
        text = replace_once(text, before, after)
    text = replace_once(text, '(* anyconst *) reg [7:0] payload;',
                        "localparam [7:0] payload=8'hff;")
    service.write_text(text)
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    driver = ROOT / 'scripts/formal_i2c_aig_bounded.py'
    for path in (checker, driver):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    safety = close_reachable_set(native, out, checker)
    safety.update(assignments=65536, properties=17)
    control = out / 'corrupted-reply'
    control_native = control / 'native'
    shutil.copytree(native, control_native, dirs_exist_ok=True)
    control_service = control_native / 'service.sv'
    control_service.write_text(replace_once(
        control_service.read_text(), "reply_offer ? reply : payload",
        "reply_offer ? (reply ^ 8'h01) : payload"))
    fault = close_reachable_set(control_native, control, checker, corrupted_reply=True)
    witness = out / 'witness'
    shutil.copytree(native, witness, dirs_exist_ok=True)
    service = witness / 'service.sv'
    text = replace_once(service.read_text(), '(* anyseq *) reg advance;', "wire advance=1'b1;")
    text = replace_once(text, '(* anyconst *) reg [3:0] reply_delay;',
                        "localparam [3:0] reply_delay=12;")
    text = replace_once(text, '(* anyconst *) reg [2:0] command_delay;',
                        "localparam [2:0] command_delay=7;")
    service.write_text(text)
    config = witness / 'proof.sby'
    config.write_text(replace_once(config.read_text(), 'cover: depth 380', 'cover: depth 720'))
    cover = run_checkpoint('proof.sby', witness, 'reachable', out / 'reachable',
                           'PASS', 'smtbmc z3', timeout_seconds=100)
    if len(cover['cover_steps']) != 2:
        raise ValueError('Missing first-NACK and second-NACK witnesses')
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read continuation proof sources changed during checking')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=dict(safety=safety, reachable=cover),
        mutation_controls=dict(corrupted_reply=fault),
        phase4_gate_complete=False,
        scope='Native U0 with fixed guard and drained RX. First byte offers up to seven '
              'clocks after START with an initialized 0xff byte. Following controller ACK, '
              'the second byte offer appears up to twelve clocks after the response edge and holds '
              'until take. Each data and response phase can pause independently with '
              'at least 25 low and 13 high clocks. Checks data setup and high hold, '
              'response publication, terminal NACK and drive release. The lane/fabric '
              'must establish the offer premises.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
