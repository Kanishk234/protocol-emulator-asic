"""Check independent controller response offsets on the native read path."""

import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    report = ROOT / 'docs/reports/phase4_i2c_read_reply_service_37_13.json'
    parent = json.loads(report.read_text())
    stamp = dict(parent['source_sha256'])
    for path in (report, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read reply sources changed')
    base = ROOT / 'build/formal-i2c-read-reply-service-37-13/native'
    config = dump_config('proof.sby', base, 'safety')
    inputs = snapshot_manifest(config, base)
    if inputs != parent['proof']['generated_inputs_sha256']:
        raise ValueError('Native read reply model changed')
    out = ROOT / 'build/formal-i2c-read-reply-pause-offsets'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / name).read_bytes())
    service = native / 'service.sv'
    text = replace_once(service.read_text(),
        "wire [6:0] limit = phase==1 ? 7'd39 : phase==8 ? 7'd3 : phase==9 ? LOW-5 : raw_scl ? HIGH-1 : LOW-1;",
        """(* anyconst *) reg [1:0] extra_low, extra_high;
    wire [6:0] limit = phase==1 ? 7'd39 : phase==8 ? 7'd3 :
        phase==9 ? LOW-5+extra_low : phase==10 ? HIGH-1+extra_high :
        raw_scl ? HIGH-1 : LOW-1;""")
    text = replace_once(text, 'if(tnow==1470)', 'if(tnow==1476)')
    text = replace_once(text, '\nendmodule', '''
    always @(posedge clk) if(tnow==1476) begin
        cover(phase==13 && !controller_nack && extra_low==3 && extra_high==3);
        cover(phase==13 && controller_nack && extra_low==3 && extra_high==3);
    end
endmodule''')
    service.write_text(text)
    config = replace_once(config, 'mode bmc\ndepth 1486',
        'safety: mode bmc\nsafety: depth 1492\nreachable: mode cover\nreachable: depth 1492')
    config = replace_once(config, 'btor btormc --checkall',
        'safety: btor btormc --checkall\nreachable: btor btormc')
    (native / 'proof.sby').write_text('[tasks]\nsafety\nreachable\n' + config + '\n')
    proof = {}
    for task, engine in (('reachable', 'btor btormc'), ('safety', 'btor btormc --checkall')):
        proof[task] = run_checkpoint('proof.sby', native, task, out / task,
                                     'PASS', engine, timeout_seconds=1800)
    if len(proof['reachable']['witnesses_sha256']) != 2:
        raise ValueError('Expected both longest-pause endpoint witnesses')
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read reply sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=proof, phase4_gate_complete=False,
        scope='Native initialized read at 37/13 with arbitrary second data byte and '
              'both controller responses. Independent zero through three added clocks '
              'on the low and high phases of the response bit.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
