"""Native cold read with each second-byte phase stretched in isolation."""
import json
import subprocess

from phase4_i2c_rotation_replay import TB, ROOT, prepare, replace_once
from formal_channels import sha

SCHEDULE = """
    integer delay_count, pause_phase, pause_length;
    initial begin
        if (!$value$plusargs("delay=%d",delay_count)) $fatal;
        if (!$value$plusargs("phase=%d",pause_phase)) $fatal;
        if (!$value$plusargs("length=%d",pause_length)) $fatal;
    end
    integer stalled=0;
    wire hold_phase=second_command_done && second_phase==pause_phase &&
                    second_age==second_limit && stalled<pause_length;
    always @(posedge clk) if(hold_phase) stalled<=stalled+1;
    wire advance=tnow>=9+delay_count && !hold_phase;
"""


def main():
    folder = ROOT/"build/i2c-pause-replay"
    folder.mkdir(parents=True, exist_ok=True)
    result = folder/"result.json"
    result.unlink(missing_ok=True)
    prepare(folder)
    source = folder/"service.sv"
    text = replace_once(source.read_text(), "(* anyconst *) reg [7:0] address;",
                        "wire [7:0] address=161;")
    source.write_text(replace_once(text, "(* anyseq *) reg advance;", SCHEDULE))
    bench = replace_once(TB, "assert(admitted &&", """
            assert(u.stalled==u.pause_length);
            assert(u.second_wire_done && u.second_nack_taken && u.second_value==255);
            assert(u.stop_rx_seen && u.stop_lane_seen && u.stop_memory_seen && u.stop_guard_seen);
            assert(admitted &&""")
    (folder/"tb.sv").write_text(bench)
    files = sorted(p.name for p in folder.glob("*.v")) + ["service.sv", "tb.sv"]
    subprocess.run(["iverilog", "-g2012", "-DFORMAL", "-s", "tb", "-o", "probe",
                    *files], cwd=folder, check=True, timeout=30)
    lengths = [1, 2, 3, 16]
    count = 0
    for delay in range(4):
        for phase in range(21):
            for length in lengths:
                run = subprocess.run(["vvp", "probe", f"+delay={delay}", f"+phase={phase}",
                                      f"+length={length}"], cwd=folder, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, check=True, timeout=30)
                (folder/f"{delay}-{phase}-{length}.log").write_text(run.stdout)
                events = [s for s in run.stdout.splitlines() if s.startswith(("ADMIT", "DONE"))]
                if "ERROR:" in run.stdout or events != [f"ADMIT {(delay+1)%4}", "DONE"]:
                    raise ValueError((delay, phase, length, run.stdout[:500]))
                count += 1
    inputs = files + sorted(p.name for p in folder.glob("*.hex")) + ["trw_defs.vh", "trw_assert.vh"]
    result.write_text(json.dumps(dict(
        cases=count, rotations=[0, 1, 2, 3], single_pause_phases=list(range(21)),
        extra_clocks=lengths, address=161, phase4_gate_complete=False,
        scope="Finite cold two-byte read, second NACK and STOP, 14 native reads.",
        replay_sha256=sha(__file__), inputs={name: sha(folder/name) for name in inputs}),
        indent=2)+"\n")
    print(count, "single-pause cases passed")


if __name__ == "__main__":
    main()
