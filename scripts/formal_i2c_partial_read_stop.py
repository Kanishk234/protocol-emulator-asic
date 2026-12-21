"""Prove native recovery after a legal STOP during the initial read byte."""

import argparse
import json
from pathlib import Path
import re

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest
from formal_i2c_wire_btor import PROFILES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prefix', type=int, choices=range(1, 8))
    parser.add_argument('--profile', choices=PROFILES, default='fast-plus')
    args = parser.parse_args()
    low, high = map(int, PROFILES[args.profile].split('-'))
    setup = 5 if args.profile == 'fast' else 3
    report = ROOT / 'docs/reports/phase4_i2c_read_reply_service_37_13.json'
    source = json.loads(report.read_text())
    stamp = dict(source['source_sha256'])
    for path in (report, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native read sources changed')

    base = ROOT / 'build/formal-i2c-read-reply-service-37-13/native'
    config = dump_config('proof.sby', base, 'safety')
    inputs = snapshot_manifest(config, base)
    if inputs != source['proof']['generated_inputs_sha256']:
        raise ValueError('Baseline native read model changed')
    out = ROOT / f'build/formal-i2c-partial-read-stop-{args.profile}-{args.prefix}'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / name).read_bytes())
    service = native / 'service.sv'
    text = service.read_text().split('    reg warm_command_seen=0;', 1)[0]
    text = replace_once(text, 'LOW=37, HIGH=13, SETUP=3;',
                        f'LOW={low}, HIGH={high}, SETUP={setup};')
    text = replace_once(text, 'reg [3:0] phase=0;', 'reg [4:0] phase=0;')
    text = replace_once(text, "wire [7:0] address=8'ha1;", f'''
    localparam LAST={args.prefix-1};
    wire [7:0] address=8'ha1;
    wire [7:0] recovery_address=8'ha0;''')
    text = replace_once(text, 'phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=9 && phase!=11;',
                        'phase!=2 && phase!=4 && phase!=6 && phase!=15 && phase!=17 && phase!=19;')
    text = replace_once(text, '(phase==9 || phase==10) ? controller_nack : phase==0 || phase>=4 ?',
                        '''phase==14 ? 1'b0 :
        (phase==6 || phase==7) && read_index==LAST ? 1'b0 :
        (phase==15 || phase==16) ? recovery_address[7-bit_index] :
        phase==0 || phase>=4 ?''')
    text = replace_once(text, 'phase==1 ? 7\'d39 : phase==8 ? 7\'d3 : phase==9 ? LOW-5 :',
                        "phase==1 ? 7'd39 : phase==13 ? LOW-1 :")
    text = replace_once(text, 'age>=limit && phase<13', 'age>=limit && phase<19')
    text = replace_once(text, '''                    7: if(read_index==7) phase<=8;
                       else begin read_index<=read_index+1'b1;phase<=6;end
                    8: phase<=9;
                    9: phase<=10;
                    10: begin read_index<=0; phase<=controller_nack ? 13 : 11;end
                    11: phase<=12;
                    12: if(read_index==7) phase<=13;
                        else begin read_index<=read_index+1;phase<=11;end''',
                        '''                    7: if(read_index==LAST) begin bit_index<=0;phase<=13;end
                       else begin read_index<=read_index+1'b1;phase<=6;end
                    13: phase<=14;
                    14: phase<=15;
                    15: phase<=16;
                    16: if(bit_index==7) phase<=17;
                        else begin bit_index<=bit_index+1'b1;phase<=15;end
                    17: phase<=18;
                    18: phase<=19;''')
    text = replace_once(text, 'if(phase==7) assert(raw_sda);',
                        'if(phase==7) assert(raw_sda==(read_index!=LAST));')
    text = re.sub(r'^.*if\(phase==12\) assert.*\n', '', text, flags=re.M)
    deadline = (20+args.prefix)*(low+high)+140
    service.write_text(text + f'''
    reg prev_scl=1, prev_sda=1;
    always @(posedge clk) begin
        prev_scl<=raw_scl;
        prev_sda<=raw_sda;
        if(active) begin
            assert(!rx_overrun && !rx_late && !guard_late);
            assert(!(memory_en && memory_we));
            if(prev_scl && raw_scl && prev_sda!=raw_sda)
                assert(age==0 && (phase==1 || phase==13 || phase==14) &&
                       raw_sda==(phase==13));
            if((phase==17 && age>=LOW-SETUP) || phase==18) assert(!raw_sda && target_oe);
            if(phase==19 && age>=3) assert(raw_sda && !target_oe);
            if(tnow=={deadline}) assert(phase==19 && age>=3);
        end
    end
endmodule
''')
    config = replace_once(config, 'depth 1486', f'depth {deadline+16}')
    (native / 'proof.sby').write_text('[tasks]\nsafety\n' + config + '\n')
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc --checkall', timeout_seconds=1500)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native read source inputs changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, prefix_bits=args.prefix,
        profile=args.profile, phase4_gate_complete=False,
        scope='A legal STOP while the target releases the sampled initial 0xff '
              'read bit. Fixed phase timing, arbitrary prefetched byte. '
              'Checks bus-free hold, a fresh write-address ACK, and no SRAM write.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
