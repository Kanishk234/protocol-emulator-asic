"""Replay the four native SRAM alignments through cold two-byte read and STOP."""
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT
from formal_i2c_prefix_composition import replace_once
from formal_i2c_second_read_wire import prepare

TB = """
module tb;
    reg clk=0;
    always #5 clk=~clk;
    i2c_first_ack u(.clk(clk));
    reg admitted=0;
    always @(posedge clk) begin
        if(u.second_command_done && u.second_phase==0 && u.second_age==0) begin
            assert(!admitted);
            admitted <= 1;
            assert(u.memory_debug_state==7 && u.memory_debug_flags==8 && !u.memory_we);
            assert(u.memory_en==(u.tnow[1:0]==1));
            case(u.tnow[1:0])
                1: assert(u.total_reads==7 && u.memory_debug_rpc==304 &&
                          u.memory_pipeline==4 && u.memory_addr==2);
                2: assert(u.total_reads==8 && u.memory_debug_rpc==304 &&
                          u.memory_pipeline==2 && u.memory_data==299);
                3,0: assert(u.total_reads==8 && u.memory_debug_rpc==299 && u.memory_pipeline==0);
            endcase
            $display("ADMIT %0d",u.tnow[1:0]);
        end
        if(u.transaction_done) begin
            assert(admitted && u.total_reads==14 && u.available==0);
            $display("DONE");
            $finish;
        end
        if(u.tnow>460) $fatal;
    end
endmodule
"""


def main():
    folder = ROOT / "build/i2c-rotation-replay"
    prepare(folder)
    source = folder / "service.sv"
    text = replace_once(source.read_text(), "(* anyconst *) reg [7:0] address;",
                        "wire [7:0] address=161;")
    text = replace_once(text, "(* anyseq *) reg advance;", """
    integer delay_count;
    initial if (!$value$plusargs("delay=%d",delay_count)) $fatal;
    wire advance=tnow>=9+delay_count;
    """)
    source.write_text(text)
    (folder / "tb.sv").write_text(TB)
    files = sorted(path.name for path in folder.glob("*.v"))
    subprocess.run(["iverilog", "-g2012", "-DFORMAL", "-s", "tb", "-o", "probe",
                    *files, "service.sv", "tb.sv"], cwd=folder, check=True, timeout=30)
    for delay in range(4):
        run = subprocess.run(["vvp", "probe", f"+delay={delay}"], cwd=folder,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, check=True, timeout=30)
        (folder / f"delay-{delay}.log").write_text(run.stdout)
        events = [line for line in run.stdout.splitlines() if line.startswith(("ADMIT", "DONE"))]
        if "ERROR:" in run.stdout or events != [f"ADMIT {(delay+1)%4}", "DONE"]:
            raise ValueError(f"Unexpected replay for delay {delay}: {run.stdout}")
    print("All four cold SRAM alignments reached STOP and drained idle with 14 reads")


if __name__ == "__main__":
    main()
