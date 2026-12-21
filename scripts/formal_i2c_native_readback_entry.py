"""Check native cache and producer entry across 400 kHz and 1 MHz readback."""

import argparse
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


def warm_stop(text, low, deadline):
    text = replace_once(text, '(* anyconst *) reg [7:0] written_byte;', '''(* anyconst *) reg [7:0] payload;
    (* anyconst *) reg [2:0] prefix_selector;
    wire [2:0] last_bit = prefix_selector==7 ? 3'd6 : prefix_selector;
    // The target must release SDA on the clock used for STOP.
    wire [7:0] written_byte = payload | (8'h80 >> last_bit);''')
    text = replace_once(text, 'phase!=33 && phase!=35 && phase!=37;',
                        'phase!=33 && phase!=47 && phase!=49 && phase!=51;')
    text = replace_once(text, 'phase==37 || phase==38 ?',
                        '''phase==46 ||
        ((phase==33 || phase==34) && read_index==last_bit) ?''')
    text = replace_once(text, "phase==29 || phase==30 ? ((8'ha1 >> (7-read_index)) & 1'b1) : 1'b1;",
                        '''phase==29 || phase==30 ? ((8'ha1 >> (7-read_index)) & 1'b1) :
        phase==47 || phase==48 ? address[7-read_index] : 1'b1;''')
    text = replace_once(text, 'phase<39', 'phase<51')
    text = replace_once(text, f'phase==16 ? {low-1} : raw_scl ?',
                        f'phase==16 || phase==45 ? {low-1} : raw_scl ?')
    text = replace_once(text, '''                    34: if(read_index==7) phase<=35;
                        else begin read_index<=read_index+1'b1;phase<=33;end
                    35: phase<=36;
                    36: phase<=37;
                    37: phase<=38;
                    38: phase<=39;''', '''                    34: if(read_index==last_bit) begin read_index<=0;phase<=45;end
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
                        "assert(raw_sda==(read_index!=last_bit && written_byte[7-read_index]));")
    text = replace_once(text, 'if(phase==36) assert(!target_oe && raw_sda);',
                        'if(phase==51 && age>=3) assert(!target_oe && raw_sda);')
    text = replace_once(text, '''assert(phase==39 && delimiters==4 && samples==8);
            assert(observed_byte==written_byte && wrote && stored=={8'd0,written_byte});''',
                        '''assert(phase==51 && delimiters==5 && samples==last_bit+1);
            assert(wrote && stored=={8'd0,written_byte});''')
    text = replace_once(text, 'assert(raw_scl && raw_sda && !target_oe);',
                        'assert(raw_sda && !target_oe);')
    monitor = MONITOR.split('        if(memory_take[1]', 2)
    return text, monitor[0] + '        if(memory_take[1]' + monitor[1] + f'''
        if(phase==45 && age>=20) begin
            assert(saw_read_direction && memory_debug_state==0 && memory_idle);
            assert(memory_debug_regs[31:0]==32'h00ff0028);
            assert(released[5] && (!memory_valid[0] || released[6]));
        end
        if(tnow=={deadline}) assert(saw_read_direction && phase==51);
    end
'''

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low', type=int, choices=(65, 37, 25), nargs='?', default=65)
    parser.add_argument('--warm-stop', action='store_true',
                        help='Interrupt the warm read at any legal partial-byte STOP point')
    args = parser.parse_args()
    low = args.low
    high = {65: 60, 37: 13, 25: 25}[low]
    setup = 5 if low == 65 else 3
    offsets = low != 65 or args.warm_stop
    deadline = (79 if args.warm_stop else 69) * (low + high) + 160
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
    out = ROOT / ('build/i2c-native-readback-entry' if low == 65 else
                  f'build/i2c-native-readback-entry-{low}-{high}')
    if args.warm_stop:
        out = ROOT / f'build/i2c-native-warm-stop-{low}-{high}'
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
    text = service.read_text()
    if offsets:
        text = replace_once(text, '    wire [6:0] limit=phase==1 ? 39 : phase==16 ? 64 : raw_scl ? 59 : 64;',
                            f'''    (* anyconst *) reg [1:0] start_offset;
    wire [6:0] limit=phase==0 ? {high-1}+start_offset : phase==1 ? 39 :
                          phase==16 ? {low-1} : raw_scl ? {high-1} : {low-1};''')
        text = replace_once(text, 'ACK_SETUP_START=60;', f'ACK_SETUP_START={low-setup};')
        text = replace_once(text, 'if(tnow==8785)', f'if(tnow=={deadline})')
    monitor = MONITOR.replace('if(tnow==8785)', f'if(tnow=={deadline})')
    if args.warm_stop:
        text, monitor = warm_stop(text, low, deadline)
    terminal_phase = 51 if args.warm_stop else 39
    horizon_monitor = f'''
    // BOUNDED_ENDPOINT_BEGIN
    reg [15:0] elapsed=0;
    always @(posedge clk) begin
        elapsed<=elapsed+1'b1;
        if(elapsed=={deadline+6})
            assert(tnow>{deadline} && phase=={terminal_phase});
    end
    // BOUNDED_ENDPOINT_END
'''
    service.write_text(replace_once(text, '\nendmodule',
                                    monitor + horizon_monitor + '\nendmodule'))
    model = out / 'model'
    # Reuse the AIG lowering commands from the bounded evaluator.
    (model / 'ascii.ys').write_text('''read_rtlil design_prep.il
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
''')
    memory = 2 * 1024**3
    for directory, script in ((out / 'src', '../model/design.ys'), (model, 'design_prep.ys'),
                              (model, 'ascii.ys')):
        run_logged(['yosys', '-Q', '-T', script], directory,
                   out / (Path(script).stem + '.log'), memory, 180)
    widths = ({'payload': 8, 'prefix_selector': 3} if args.warm_stop else {'written_byte': 8})
    if offsets:
        widths['start_offset'] = 2
    mapping = re.findall(r'(?m)^latch (\d+) (\d+) (\w+)$',
                         (model / 'native.map').read_text())
    indices = {(name, int(bit)): index for index, bit, name in mapping if name in widths}
    ids = [indices[name, bit] for name, width in widths.items() for bit in range(width)]
    assignments = 2**len(ids)
    binary = out / 'check-aig'
    run_logged(['g++', '-std=c++17', '-O3', str(checker), '-o', str(binary)],
               out, out / 'compile.log', memory, 120)
    log = out / 'solver.log'
    # Include reset overhead and the final registered assertion observation.
    bound = deadline + 8
    run_logged([str(binary), 'native.aag', str(bound), *ids],
               model, log, memory//4, 600)
    status = re.search(rf'(?m)^PASS: {assignments} assignments, {bound+1} frames, (\d+) properties$',
                       log.read_text())
    if not status:
        raise ValueError('Missing complete readback entry result')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', bound=bound, assignments=assignments,
        clocks=dict(low=low, high=high, setup=setup), parameters=widths,
        properties=int(status[1]), harness_sha256=sha(service),
        model_sha256=sha(model / 'native.aag'), log_sha256=sha(log),
        phase4_gate_complete=False,
        scope=('Fixed-profile warm read interrupted by legal STOP after bits 1–7, then fresh '
               'write-address ACK. Symbolic payload with the STOP bit released and four '
               'initial grant offsets. Checks L1 quiescence, cache and producer release.'
               if args.warm_stop else
               'Fixed-profile write, STOP, pointer reload, repeated START, warm read, '
               'controller NACK and STOP. Checks L1 cache coherence, quiescence and output '
               'availability at the monitored boundaries for all written bytes.'),
    ), indent=2)+'\n')
    print(status[0])


if __name__ == '__main__':
    main()
