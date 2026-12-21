"""Prove that late delimiters preserve a drained native store state."""

import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


DRAINED = (
    "!rb && !acc_v && !rir_v && ret==0 && !ex_rt && !ex_ld && pend==0 && resv==0 && "
    "(!ex_slot || (ex_op==`TRW_OP_MOV && ex_dst==`TRW_DST_NONE))"
)


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_native_pending_store.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Store-retention prerequisites changed')
    base = ROOT / 'build/formal-i2c-native-pending-store-0/native'
    slots = base / 'memory_slots.hex'
    expected = prior['partitions'][0]['proofs']['safety']['generated_inputs_sha256']['memory_slots.hex']
    if sha(slots) != expected:
        raise ValueError('Compiled L1 slots changed')
    values = slots.read_text().split()
    if len(values) != 12:
        raise ValueError('Unexpected slot image length')
    packed = ', '.join(f"`TRW_SLOT_BITS'h{word}" for word in reversed(values))
    out = ROOT / 'build/formal-i2c-native-store-retention'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    files = ('trw_lane.v', 'trw_alu.v', 'trw_defs.vh', 'trw_assert.vh')
    for name in files:
        shutil.copyfile(ROOT / 'src' / name, native / name)
    lane = native / 'trw_lane.v'
    lane.write_text(replace_once(lane.read_text(), '\nendmodule', f'''
    wire drained = {DRAINED};
    wire admit_delimiters = state==0 || state==1 || state==4;
    (* anyconst *) reg [63:0] retained_registers;
    reg monitored=0;
    always @(posedge clk) begin
        monitored<=1;
        assume(rst_n && run && !step && !host_we);
        assume(slots=={{{packed}}});
        assume(!in_avail[0] && (!in_avail[1] || in_head[35:34]==`TRW_TAG_CTRL));
        if($initstate) assume(drained && admit_delimiters && regs==retained_registers);
        assert(drained && admit_delimiters && regs==retained_registers);
        assert(!mem_en && out_load==0);
        if(in_avail[1]) assert(in_take==2'b10);
        if(monitored && $past(in_avail[1]))
            assert(state==($past(in_head[18]) ? 4'd1 : 4'd0));
    end
endmodule'''))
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
''' + '\n'.join(files) + '\n')
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'smtbmc z3', timeout_seconds=60, require_induction=True)
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Store-retention sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', proof=proof, idle_predicate=DRAINED,
        phase4_gate_complete=False,
        scope='Unbounded retention of all architectural registers from drained compiled L1 '
              'in M_IDLE, M_DIR or M_WRITE. Arbitrary CTRL-only arrivals, native lane '
              'continuously running, no host mutation. CTRL is consumed immediately and '
              'changes the state as encoded, with no memory operation or publication.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
