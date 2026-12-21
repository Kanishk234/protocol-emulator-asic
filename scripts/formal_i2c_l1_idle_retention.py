"""Prove idle retention from a quiescent native L1 wait state."""

import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def main():
    out = ROOT / 'build/formal-i2c-l1-idle-retention'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    names = ('trw_lane.v', 'trw_alu.v', 'trw_defs.vh', 'trw_assert.vh')
    parent = ROOT / 'docs/reports/phase4_i2c_warm_prefetch.json'
    established = json.loads(parent.read_text())
    slots = ROOT / 'build/formal-i2c-warm-prefetch/native/memory_slots.hex'
    if not slots.is_file():
        from formal_i2c_warm_prefetch import main as prepare
        prepare()
    if sha(slots) != established['proofs']['safety']['generated_inputs_sha256'][slots.name]:
        raise ValueError('Compiled L1 slots differ from the prefetch proof')
    slot_values = slots.read_text().split()
    if len(slot_values) != 12:
        raise ValueError('Unexpected L1 slot count')
    packed_slots = ', '.join(f"`TRW_SLOT_BITS'h{word}" for word in reversed(slot_values))
    sources = [ROOT / 'src' / name for name in names] + [parent, Path(__file__).resolve()]
    stamp = {str(path.relative_to(ROOT)): sha(path) for path in sources}
    for name in names:
        (native / name).write_text((ROOT / 'src' / name).read_text())
    lane = native / 'trw_lane.v'
    lane.write_text(replace_once(lane.read_text(), '\nendmodule', '''
    wire idle_wait = state==4'd7 && !rb && pend==0 && resv==0 &&
                     !rir_v && !acc_v && ret==0 && !ex_slot && !ex_rt && !ex_ld;
    (* anyconst *) reg [63:0] retained_regs;
    always @(posedge clk) begin
        assume(rst_n && run && !host_we && in_avail==0);
        assume(slots=={@SLOTS@});
        if($initstate) assume(idle_wait && regs==retained_regs);
        assert(idle_wait && regs==retained_regs);
        assert(!mem_en && out_load==0);
    end
endmodule'''.replace('@SLOTS@', packed_slots)))
    (native / 'proof.sby').write_text('''[tasks]
safety
[options]
mode prove
depth 2
[engines]
smtbmc z3
[script]
read -formal -sv -I. trw_lane.v trw_alu.v
prep -top trw_lane
[files]
trw_lane.v
trw_alu.v
trw_defs.vh
trw_assert.vh
''')
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'smtbmc z3', timeout_seconds=30, require_induction=True)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('L1 idle retention sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, phase4_gate_complete=False,
        scope='Conditional unbounded native lane retention from state 7 with all '
              'executing, reserved, and pending state cleared. The compiled program '
              'must independently establish the entry invariant and absence of input.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
