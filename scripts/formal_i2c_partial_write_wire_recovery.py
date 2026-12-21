"""Prove that an interrupted native write leaves memory intact and recovers ACK."""

import argparse
import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest
from formal_i2c_wire_btor import PROFILES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('delimiter', choices=('stop', 'restart'))
    parser.add_argument('prefix', type=int, choices=range(1, 8))
    parser.add_argument('--profile', choices=PROFILES, default='fast-plus')
    args = parser.parse_args()
    low, high = map(int, PROFILES[args.profile].split('-'))
    setup = 5 if args.profile == 'fast' else 3
    parent = ROOT / f'docs/reports/phase4_i2c_write_wire_{low}_{high}.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native write sources changed')
    base = ROOT / f'build/formal-i2c-write-wire-{low}-{high}/btor-trial'
    config = dump_config('btor.sby', base, 'safety')
    inputs = snapshot_manifest(config, base)
    if inputs != prior['proof']['generated_inputs_sha256']:
        raise ValueError('Native write proof inputs changed')
    out = ROOT / f'build/formal-i2c-partial-write-{args.delimiter}-{args.profile}-{args.prefix}'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / name).read_bytes())

    service = native / 'service.sv'
    text = service.read_text()
    text = replace_once(text, 'reg [3:0] phase=0;', 'reg [4:0] phase=0;')
    text = replace_once(text, '    wire [7:0] address=', f'''
    localparam RESTART={int(args.delimiter == 'restart')};
    localparam LAST={args.prefix-1};
    wire [7:0] address=''')
    text = replace_once(text, f'phase==1 ? 39 : raw_scl ? {high-1} : {low-1};',
        f'phase==1 ? 39 : phase==15 && !RESTART ? {low-1} : raw_scl ? {high-1} : {low-1};')
    text = replace_once(text, 'phase!=8 && phase!=10 && phase!=12 && phase!=14;',
                        'phase!=8 && phase!=10 && phase!=17 && phase!=19 && phase!=21;')
    text = replace_once(text, 'phase==10 || phase==11 ? written_byte[7-read_index] : 1\'b1;',
                        '''phase==10 || phase==11 ?
                        (read_index==LAST ? RESTART : written_byte[7-read_index]) :
                    phase==15 ? !RESTART :
                    phase==16 ? 1'b0 :
                    phase==17 || phase==18 ? address[7-bit_index] : 1'b1;''')
    text = replace_once(text, 'age>=limit && phase<14', 'age>=limit && phase<21')
    text = replace_once(text, '''                    11: if(read_index==7) phase<=12;
                        else begin read_index<=read_index+1'b1;phase<=10;end
                    12: phase<=13;
                    13: phase<=14;''', '''                    11: if(read_index==LAST) begin phase<=15;bit_index<=0;end
                        else begin read_index<=read_index+1'b1;phase<=10;end
                    15: phase<=RESTART ? 17 : 16;
                    16: phase<=17;
                    17: phase<=18;
                    18: if(bit_index==7) phase<=19;
                        else begin bit_index<=bit_index+1'b1;phase<=17;end
                    19: phase<=20;
                    20: phase<=21;''')
    text = replace_once(text, 'if(phase==5 || phase==9 || phase==13)',
                        'if(phase==5 || phase==9 || phase==20)')
    text = replace_once(text, 'if(phase==11) assert(!target_oe && raw_sda==written_byte[7-read_index]);',
                        'if(phase==11 || phase==18) assert(!target_oe && raw_sda==master_sda);')
    text = replace_once(text, f'if((phase==4 || phase==8 || phase==12) && age>={low-setup})',
                        f'if((phase==4 || phase==8 || phase==19) && age>={low-setup})')
    deadline = (29+args.prefix)*(low+high)+120
    original = 29*(low+high)+100
    text = replace_once(text, f'''        if(phase==14 && age>=3) assert(!target_oe && raw_sda);
        if(tnow=={original}) assert(phase==14 && wrote && stored=={{8'd0,written_byte}}
                             && memory_debug_regs[7:0]==8'h20);''', f'''        assert(!wrote);
        if(phase==21 && age>=3) assert(!target_oe && raw_sda);
        if(tnow=={deadline}) assert(phase==21 && !wrote);''')
    text = replace_once(text, 'assert(phase==1 && age==0 && !raw_sda);',
                        '''assert(age==0 && (phase==1 || phase==15 || phase==16) &&
                   raw_sda==(phase==15 && !RESTART));''')
    service.write_text(text)
    config = replace_once(config, f'depth {original+20}', f'depth {deadline+16}')
    config = replace_once(config, 'btor btormc', 'btor btormc --checkall')
    (native / 'proof.sby').write_text('[tasks]\nsafety\n' + config + '\n')
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc --checkall', timeout_seconds=1500)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native write sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, delimiter=args.delimiter,
        prefix_bits=args.prefix, profile=args.profile, phase4_gate_complete=False,
        scope='Fixed cadence and address, an addressed pointer write, '
              'symbolic partial data with last bit set for a legal delimiter, '
              'then a fresh address and ACK. Asserts no SRAM write occurred.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
