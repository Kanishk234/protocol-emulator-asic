"""Check STOP during a partial warm read of a written byte on the native path."""

import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    report = ROOT / 'docs/reports/phase4_i2c_readback_wire_37_13.json'
    prior = json.loads(report.read_text())
    stamp = dict(prior['source_sha256'])
    for path in (report, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native readback inputs changed')
    base = ROOT / 'build/formal-i2c-readback-wire-37-13/native'
    cfg = dump_config('proof.sby', base, 'safety')
    inputs = snapshot_manifest(cfg, base)
    if inputs != prior['proof']['generated_inputs_sha256']:
        raise ValueError('Native readback model differs from the accepted run')

    out = ROOT / 'build/formal-i2c-warm-read-stop'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / name).read_bytes())
    service = native / 'service.sv'
    text = replace_once(service.read_text(), '(* anyconst *) reg [7:0] written_byte;',
        '''(* anyconst *) reg [7:0] written_byte;
    // A legal STOP needs the target to release SDA at the chosen bit.
    always @(posedge clk) assume(written_byte[1]);''')
    text = replace_once(text, 'phase!=33 && phase!=35 && phase!=37;',
                        'phase!=33 && phase!=47 && phase!=49 && phase!=51;')
    text = replace_once(text, 'phase==37 || phase==38 ?',
                        '''phase==46 ||
        ((phase==33 || phase==34) && read_index==6) ?''')
    text = replace_once(text, "phase==29 || phase==30 ? ((8'ha1 >> (7-read_index)) & 1'b1) : 1'b1;",
                        '''phase==29 || phase==30 ? ((8'ha1 >> (7-read_index)) & 1'b1) :
        phase==47 || phase==48 ? address[7-read_index] : 1'b1;''')
    text = replace_once(text, 'phase<39', 'phase<51')
    text = replace_once(text, 'phase==16 ? 36 : raw_scl ?',
                        'phase==16 || phase==45 ? 36 : raw_scl ?')
    text = replace_once(text, '''                    34: if(read_index==7) phase<=35;
                        else begin read_index<=read_index+1'b1;phase<=33;end
                    35: phase<=36;
                    36: phase<=37;
                    37: phase<=38;
                    38: phase<=39;''', '''                    34: if(read_index==6) begin read_index<=0;phase<=45;end
                        else begin read_index<=read_index+1'b1;phase<=33;end
                    45: phase<=46;
                    46: phase<=47;
                    47: phase<=48;
                    48: if(read_index==7) phase<=49;
                        else begin read_index<=read_index+1'b1;phase<=47;end
                    49: phase<=50;
                    50: phase<=51;''')
    text = replace_once(text, 'phase==28 || phase==39', 'phase==28 || phase==45 || phase==46')
    text = replace_once(text, 'phase==16 || phase==39', 'phase==16 || phase==45')
    text = replace_once(text, 'if(phase==21 || phase==25 || phase==32)',
                        'if(phase==21 || phase==25 || phase==32 || phase==50)')
    text = replace_once(text, '((phase==20 || phase==24 || phase==31) && age>=ACK_SETUP_START)',
                        '((phase==20 || phase==24 || phase==31 || phase==49) && age>=ACK_SETUP_START)')
    text = replace_once(text, 'assert(raw_sda==written_byte[7-read_index]);',
                        'assert(raw_sda==(read_index==6 ? 1\'b0 : written_byte[7-read_index]));')
    text = replace_once(text, 'if(phase==36) assert(!target_oe && raw_sda);',
                        'if(phase==51 && age>=3) assert(!target_oe && raw_sda);')
    text = replace_once(text, '''if(tnow==3610) begin
            assert(phase==39 && delimiters==4 && samples==8);
            assert(observed_byte==written_byte && wrote && stored=={8'd0,written_byte});
            assert(raw_scl && raw_sda && !target_oe);''', '''if(tnow==4200) begin
            assert(phase==51 && delimiters==5 && samples==7);
            assert(observed_byte=={1'b0,written_byte[7:2],1'b0});
            assert(wrote && stored=={8'd0,written_byte});
            assert(raw_sda && !target_oe);''')
    service.write_text(text)
    cfg = replace_once(cfg, 'depth 3622', 'depth 4212')
    cfg = replace_once(cfg, 'btor btormc', 'btor btormc --checkall')
    (native / 'proof.sby').write_text('[tasks]\nsafety\n' + cfg + '\n')
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc --checkall', timeout_seconds=2400)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native readback inputs changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, profile='fast-plus', phase4_gate_complete=False,
        scope='A compiled symbolic write and warm random read at the 37/13 schedule. '
              'With bit seven released by the target, the controller sends STOP '
              'after that sampling clock, then begins a fresh write-address transaction.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
