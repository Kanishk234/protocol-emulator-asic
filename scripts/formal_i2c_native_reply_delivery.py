"""Check L1 reply identity and L0 ownership on the bundled offset partitions."""

import argparse
import json
import re
import shutil
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_aig_bounded import run_logged
from formal_i2c_prefix_composition import replace_once

MONITOR = """
    reg [17:0] held_reply;
    reg held_seq;
    reg reply_taken=0;
    always @(posedge clk) if(active) begin
        if(outstanding && reply_age==0) begin
            held_reply<=memory_token[17:0];
            held_seq<=memory_seq[0];
        end
        if(outstanding && reply_age!=0) begin
            assert(memory_token[17:0]==held_reply);
            assert(memory_seq[0]==held_seq);
        end
        if(lane_take[1]) begin
            assert(outstanding && !reply_taken && available[1]);
            assert(heads[35:18]==memory_token[17:0]);
            assert(memory_token[17:0]=={\x60TRW_TAG_DATA,
                   (reply_count==0 ? 16'h00ff : {8'h00,warm_value})});
            reply_taken<=1;
        end
        if(outstanding && released[6]) assert(reply_taken);
        if(memory_load[0]) reply_taken<=0;
    end
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fault', action='store_true', help='Corrupt the expected first byte')
    args = parser.parse_args()
    bundle = json.loads((ROOT / 'L5B_BUNDLE_MANIFEST.json').read_text())
    receipt = ROOT / 'docs/reports/phase4_i2c_read_reply_pause_offsets.json'
    stamp = json.loads(receipt.read_text())['source_sha256']
    base = ROOT / 'build/formal-i2c-read-reply-pause-offsets/safety'
    out = ROOT / 'build/i2c-native-reply-delivery' / ('fault' if args.fault else 'safety')
    source = out / 'src'
    model = out / 'model'
    source.mkdir(parents=True, exist_ok=True)
    model.mkdir(exist_ok=True)
    for name, digest in bundle['files'].items():
        path = ROOT / name
        if path.is_relative_to(base):
            if sha(path) != digest:
                raise ValueError(f'Bundle input changed: {name}')
            stamp[name] = digest
            relative = path.relative_to(base)
            if relative.parts[0] in ('src', 'model'):
                shutil.copyfile(path, out / relative)
    for path in (receipt, Path(__file__), ROOT / 'scripts/formal_i2c_aig_bounded.py',
                 ROOT / 'scripts/check_aig_bounded.cpp'):
        stamp[str(path.resolve().relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native reply dependencies changed')
    service = source / 'service.sv'
    monitor = MONITOR.replace("16'h00ff", "16'h00fe") if args.fault else MONITOR
    service.write_text(replace_once(service.read_text(), '\n    reg [3:0] reply_age=0;',
                                   '\n    reg [3:0] reply_age=0;' + monitor))
    depth = int(re.search(r'(?m)^depth (\d+)$', (base / 'config.sby').read_text())[1])
    (model / 'ascii.ys').write_text("""read_rtlil design_prep.il
hierarchy -simcheck
delete */t:$print
formalff -assume
flatten
setundef -undriven -anyseq
memory_map
opt -full
delete -output
techmap
opt -fast
aigmap
write_aiger -ascii -symbols -vmap native.map native.aag
""")
    memory = 2 * 1024**3
    for directory, script in ((source, '../model/design.ys'), (model, 'design_prep.ys'),
                              (model, 'ascii.ys')):
        run_logged(['yosys', '-Q', '-T', script], directory,
                   out / (Path(script).stem + '.log'), memory, 180)
    parameters = {'warm_value': 8, 'controller_nack': 1, 'extra_low': 2, 'extra_high': 2}
    mapping = re.findall(r'(?m)^latch (\d+) (\d+) (\w+)$',
                         (model / 'native.map').read_text())
    indices = {(name, int(bit)): index for index, bit, name in mapping if name in parameters}
    ids = [indices[name, bit] for name, width in parameters.items() for bit in range(width)]
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-O3', str(ROOT / 'scripts/check_aig_bounded.cpp'),
                '-o', str(binary)], out, out / 'compile.log', memory, 120)
    log = out / 'solver.log'
    run_logged([str(binary), 'native.aag', str(depth-1), *ids], model, log, memory//4,
               600, expected=2 if args.fault else 0)
    result = log.read_text()
    expected = (r'definitely bad mask [1-9a-f][0-9a-f]*' if args.fault else
                rf'(?m)^PASS: {2**len(ids)} assignments, {depth} frames, \d+ properties$')
    if not re.search(expected, result):
        raise ValueError('Missing conclusive solver result')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, base_commit=bundle['base_commit'], bound=depth-1,
        parameters=parameters, model_sha256=sha(model / 'native.aag'),
        harness_sha256=sha(service), log_sha256=sha(log),
        status='EXPECTED_VIOLATION' if args.fault else 'PASS',
    ), indent=2)+'\n')
    print(result.rstrip().splitlines()[-1])


if __name__ == '__main__':
    main()
