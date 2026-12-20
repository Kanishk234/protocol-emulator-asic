"""Check a bounded default SPI partial-byte abort followed by a fresh byte."""

import json
import re
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash


def main():
    out = ROOT / 'build/formal-spi-partial-recovery'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    runner = ROOT / 'scripts/formal_spi_transactions.py'
    prop = ROOT / 'formal/props/spi_transactions.sv'
    firmware = ROOT / 'programs/spi_target.trw'
    source_names = ['trw_defs.vh', 'trw_assert.vh', 'trw_lane.v', 'trw_alu.v',
                    'trw_chan_prod.v', 'trw_chan_port.v', 'trw_sync.v', 'trw_pins.v',
                    'trw_pin_unit.v', 'trw_pin_io.v', 'trw_pin_tx.v', 'trw_pin_rx.v',
                    'trw_pin_bs.v']
    inputs = [runner, prop, firmware, Path(__file__).resolve(),
              ROOT / 'scripts/formal_channels.py', ROOT / 'scripts/formal_task_checkpoint.py',
              ROOT / 'scripts/formal_i2c_prefix_composition.py', ROOT / 'tools/tripwire_spec.py',
              ROOT / 'spec/tripwire.yaml']
    inputs += [ROOT / 'src' / name for name in source_names]
    for package in ('tripc', 'tripsim'):
        inputs += sorted((ROOT / 'tools' / package).rglob('*.py'))
    stamp = {str(path.relative_to(ROOT)): sha(path) for path in inputs}
    image, report = compile_file(firmware)
    expected = [['L0.I0', 'U0.rx', 'blocking', 15], ['L0.I1', 'HOST_IN', 'blocking', 15],
                ['U1.tx', 'L0.O0', 'blocking', 15], ['HOST_OUT', 'L0.O1', 'blocking', 15]]
    if image['connect'] != expected or image['own'] != [[16, 1]] or image['routines']:
        raise ValueError('Changed native SPI topology')
    text = prop.read_text()
    for key, unit in (('RX', 'U0'), ('TX', 'U1')):
        config = sum(int(word, 16) << (16 * i) for i, word in enumerate(image['pin_regs'][unit]))
        text = replace_once(text, '@' + key + '_CFG@', f"352'h{config:088x}")
    lane = image['lanes']['L0']
    slots = [int(word, 0) for word in lane['slots']]
    slots += [0] * (12-len(slots))
    for name, values, width in (('slots', slots, 14), ('regs', lane['regs'], 4), ('k', lane['k'], 4)):
        (native / f'{name}.hex').write_text(''.join(f'{value:0{width}x}\n' for value in values))
    for name in source_names:
        shutil.copyfile(ROOT / 'src' / name, native / name)

    text = replace_once(text, '''    (* anyseq *) reg advance, close_cs, mosi;
    (* anyseq *) reg [7:0] next_byte;''', '''    (* anyseq *) reg mosi;
    (* anyconst *) reg [2:0] last_prefix;
    (* anyconst *) reg [7:0] old_byte, new_byte;
    wire advance=1'b1, close_cs=1'b1;
    reg aborted=0;
    wire [7:0] next_byte=aborted ? new_byte : old_byte;
    always @(posedge clk) assume(last_prefix<7);''')
    text = replace_once(text, '(phase==0 || phase==5) && age>=4 && advance;',
                        '(phase==0 || phase==5) && age>=4 && advance && completed==0;')
    text = replace_once(text, 'if (phase==2 && age>=1 && advance) begin',
                        '''if (phase==2 && age>=1 && advance && !aborted && bit_index==last_prefix) begin
                cs<=1;phase<=5;age<=0;aborted<=1;
            end else if (phase==2 && age>=1 && advance) begin''')
    covers = '\n'.join(f"            cover(aborted && completed==1 && last_prefix==3'd{i});"
                       for i in range(7))
    text = replace_once(text, '''            cover(completed==3 && saw_continuous && saw_deselected);
            cover(completed==2 && value==8'hA5 && !cs);''', covers)
    text = replace_once(text, '\nendmodule', '''
    reg [1:0] received=0;
    reg [6:0] clock_count=0;
    always @(posedge clk) if(running) begin
        if(clock_count!=127) clock_count<=clock_count+1'b1;
        if(rx_load && rx_tag==`TRW_TAG_DATA) begin
            assert(aborted && received==0);
            received<=received+1'b1;
        end
        if(clock_count==90) assert(aborted && completed==1 && received==1 && cs && !pad_oe[8]);
    end
endmodule''')
    (native / 'transactions.sv').write_text(text)
    config = runner.read_text().split("    config = '''", 1)[1].split("'''", 1)[0]
    config = config.replace('@RTL@', ' '.join(n for n in source_names if n.endswith('.v')))
    config = config.replace('@FILES@', '\n'.join(source_names))
    config = replace_once(config, 'proof: mode prove', 'proof: mode bmc\nproof: depth 104')
    config = replace_once(config, 'proof: abc pdr', 'proof: smtbmc z3')
    config = replace_once(config, 'cover: depth 200', 'cover: depth 104')
    (native / 'proof.sby').write_text(config)
    proofs = {task: run_checkpoint('proof.sby', native, task, out / task, 'PASS', 'smtbmc z3',
                                   timeout_seconds=300)
              for task in ('safety', 'reachable')}
    reach_log = (out / 'reachable.log').read_text()
    endpoints = re.findall(r'Reached cover statement in step (\d+) at .*?transactions.sv:(\d+)\.',
                           reach_log)
    if (len({line for _, line in endpoints}) != 7 or
            len(proofs['reachable']['witnesses_sha256']) != 7):
        raise ValueError('Missing SPI abort-prefix endpoint')
    proofs['reachable']['cover_steps'] = [int(step) for step, _ in endpoints]
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('SPI proof sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, compiled_image_sha256=compiled_image_hash(image), compiler_report=report,
        proofs=proofs, depth=104, phase4_gate_complete=False,
        scope='Default mode 0. Abort on falling SCK after any of the first seven sample bits, '
              'hold CS high five clocks, then publish the next arbitrary byte. Fixed two-clock '
              'SCK phases, eight setup clocks after HOST_IN, HOST_OUT drained. Checks pad MISO, '
              'no RX overrun, exactly one RX DATA publication across abort and retry, and final deselect.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
