"""Check native cache and producer entry across the bundled 400 kHz readback."""

import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once

MONITOR = """
    reg saw_read_direction=0, saw_nack=0;
    wire memory_idle = memory_pipeline==0 && memory_debug_pending==0 &&
                       !memory_debug_rir_valid && !memory_debug_flags[3];
    always @(posedge clk) if(active) begin
        if(phase==16 && age>=20) begin
            assert(memory_debug_state==0 && memory_idle && !memory_en);
            assert(memory_debug_regs[31:0]==32'h00ff0020);
            assert(released[5] && (!memory_valid[0] || released[6]));
        end
        if(memory_take[1] && heads[71:54]=={\x60TRW_TAG_DATA,16'd1} && phase>=29 && phase<=32) begin
            assert(!saw_read_direction && memory_debug_state==1 && memory_idle);
            assert(memory_debug_regs[31:0]=={8'd0,written_byte,16'h0027});
            assert(!memory_valid[0] || released[6]);
            saw_read_direction<=1;
        end
        if(memory_take[1] && heads[71:54]=={`TRW_TAG_DATA,16'd1} && phase==36) begin
            assert(saw_read_direction && !saw_nack && memory_debug_state==7 && memory_idle);
            assert(memory_debug_regs[31:0]==32'h00ff0028 && released[6]);
            saw_nack<=1;
        end
        if(tnow==8785) begin
            assert(saw_read_direction && saw_nack && memory_debug_state==0 && memory_idle);
            assert(memory_debug_regs[31:0]==32'h00ff0028);
            assert(released[5] && (!memory_valid[0] || released[6]));
        end
    end
"""


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_readback_wire_65_60.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    runner = ROOT / 'scripts/formal_i2c_aig_bounded.py'
    checker = ROOT / 'scripts/check_aig_bounded.cpp'
    for path in (parent, runner, checker, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Readback dependencies changed')
    base = ROOT / 'build/formal-i2c-readback-wire-65-60/safety'
    bundle = json.loads((ROOT / 'L5B_BUNDLE_MANIFEST.json').read_text())
    out = ROOT / 'build/i2c-native-readback-entry'
    for folder in ('src', 'model'):
        (out / folder).mkdir(parents=True, exist_ok=True)
        for item, digest in bundle['files'].items():
            original = ROOT / item
            if not original.is_relative_to(base / folder):
                continue
            if sha(original) != digest:
                raise ValueError(f'Changed fixture input: {item}')
            stamp[item] = digest
            shutil.copyfile(original, out / original.relative_to(base))
    service = out / 'src/service.sv'
    service.write_text(replace_once(service.read_text(), '\nendmodule', MONITOR + '\nendmodule'))
    model = out / 'model'
    # Reuse the AIG lowering commands from the bounded evaluator.
    ascii_script = runner.read_text().split("aig_script.write_text('''", 1)[1].split("'''", 1)[0]
    (model / 'ascii.ys').write_text(ascii_script)
    memory = 2 * 1024**3
    for directory, script in ((out / 'src', '../model/design.ys'), (model, 'design_prep.ys'),
                              (model, 'ascii.ys')):
        run_logged(['yosys', '-Q', '-T', script], directory,
                   out / (Path(script).stem + '.log'), memory, 180)
    mapping = re.findall(r'(?m)^latch (\d+) (\d+) written_byte$', (model / 'native.map').read_text())
    indices = {int(bit): index for index, bit in mapping}
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-O3', str(checker), '-o', str(binary)],
               out, out / 'compile.log', memory, 120)
    log = out / 'solver.log'
    bound = 8785 + 4  # tnow is held at zero during the four reset frames.
    run_logged([str(binary), 'native.aag', str(bound), *(indices[i] for i in range(8))],
               model, log, memory//4, 600)
    status = re.search(rf'(?m)^PASS: 256 assignments, {bound+1} frames, (\d+) properties$',
                       log.read_text())
    if not status:
        raise ValueError('Missing complete readback entry result')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', bound=bound, assignments=256,
        properties=int(status[1]), harness_sha256=sha(service),
        model_sha256=sha(model / 'native.aag'), log_sha256=sha(log),
        phase4_gate_complete=False,
        scope='Fixed 400 kHz write, STOP, pointer reload, repeated START, warm read, '
              'controller NACK and STOP. Checks L1 cache coherence, quiescence and output '
              'availability at the monitored boundaries for all written bytes.',
    ), indent=2)+'\n')
    print(status[0])


if __name__ == '__main__':
    main()
