"""Prepare an isolated replay of the existing loss oracles on fast firmware."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
REV = "7c75db9e36ae4ebc82633bd25b990f7ed64a2b21"

CHECK = """
def check_rate(scl, events, loss_bit, loss_end):
    def periods(start, stop, count):
        falls = [t for t in range(start + 1, stop) if scl[t-1] and not scl[t]]
        assert len(falls) == count, falls
        return [b-a for a, b in zip(falls, falls[1:])]
    before = periods(events[0][0], loss_end, loss_bit+1)
    assert before == [50]*loss_bit, before
    retry = periods(events[2][0], events[3][0], 19)
    assert min(retry) >= 50, retry
    assert retry[:7] == retry[9:16] == [50]*7, retry
    print("loss bit", loss_bit, "before", before, "retry", retry)
    return dict(before=before, retry=retry)
"""


def prepare(dest):
    if dest.resolve() == ROOT or any(dest.iterdir()):
        raise ValueError("use an empty scratch directory")
    folder = "test_internal/chip"
    program = "programs/i2c_controller_arbitration.trw"
    with subprocess.Popen(["git", "archive", REV, folder, "programs", "src", "macro",
                           "spec", "tools", "test", "info.yaml"], stdout=subprocess.PIPE) as proc:
        subprocess.run(["tar", "-x", "-C", dest], stdin=proc.stdout, check=True)
        if proc.wait():
            raise RuntimeError("candidate archive failed")
    (dest/program).write_bytes((ROOT/folder/"fixtures/i2c_fast_loss.trw").read_bytes())
    for model in (True, False):
        path = dest/folder/("test_i2c_arbitration_model.py" if model else "test_i2c_arbitration.py")
        src = path.read_text()
        if src.count("[500,124]") != (1 if model else 2):
            raise ValueError("unexpected arbitration matrix")
        src = src.replace("[500,124]", "[50]")
        trace = "trace" if model else "w.rec['scl']"
        marker = "    assert peer.falls==loss_bit+1"
        src = src.replace(marker, f"    loss_end=len({trace})\n"+marker)
        if model:
            src += """
    assert not any(chip.unit_flags), chip.unit_flags
    check_rate([v[0] for v in trace], events, loss_bit, loss_end)
"""
        else:
            src = src.replace("RESULTS.append(dict(period=", """rates=check_rate(w.rec['scl'], events, loss_bit, loss_end)
    RESULTS.append(dict(periods=rates,period=""")
        if src.count("loss_end") != 2:
            raise ValueError("missing rate instrumentation")
        path.write_text(src+CHECK)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
