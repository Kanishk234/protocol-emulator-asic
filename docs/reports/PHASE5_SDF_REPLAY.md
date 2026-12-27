# Typical-corner SDF replay

**Closed on December 26:** [GATE_DELAYS.md](GATE_DELAYS.md) has the run with all delays. The text below is the history.

Official GDS run [50911089914](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50911089914)
published the typical 1.20 V, 25 °C SDF in the `GDS_logs` artifact for
`ac0f660e0fec4c66fe477c66ecccaf2ac06ab5ba`. The paired netlist matches
the submission ZIP byte for byte.

| Artifact | SHA-256 |
| --- | --- |
| `runs/wokwi/final/nl/tt_um_tripwire.nl.v` | `d8ed2821b1ed58f90569d52da245a47a96c9e50b6885b6ea564ae7b27be24b16` |
| `runs/wokwi/final/sdf/nom_typ_1p20V_25C/tt_um_tripwire__nom_typ_1p20V_25C.sdf` | `547047ab76c7f3f8d83e17a6fe1ca7f461f3ac13e66ef0418abeff8350413813` |

- Tiny Tapeout Icarus 13 compiled with `-gspecify -ginterconnect` and
  started the first of 22 pin-level cocotb cases, UART TX. At simulation
  time zero, `vvp` aborted at `vpi_iter.cc:71` after receiving a NULL
  handle in `vpi_scan`. The run produced no test XML.
- Tiny Tapeout Icarus 13 with `-gspecify` alone emitted missing-net
  diagnostics for interconnect annotation.
- OSS CAD Suite Icarus 14 compiled with both switches. Its bundled
  runtime could not load the venv's libpython 3.12 because its
  `libm.so.6` lacked `GLIBC_2.38`. Running its `libexec/vvp` with the
  host runtime and a private library directory containing only
  `libvvp.so.1` reached UART TX. It aborted at the same VPI assertion as
  version 13.
- Running the compiled Icarus 13 image directly as `vvp sim.vvp`
  reproduced the same assertion without loading the cocotb plugin.
  This isolates the abort to the simulator's annotation path.

The annotated run remains open. Official unannotated gate-level functional
tests and physical signoff retain their own passing evidence.

## Replay setup

Download `GDS_logs` for the run above and extract it into private scratch.
Use the matching PDK cell and UDP models and the same SRAM wrappers as
the [chip harness](../../test_internal/chip/Makefile). Copy
`test_internal/chip/tb_chip_gl.v` into scratch and add this before
`endmodule`, substituting the absolute SDF path.

```verilog
initial $sdf_annotate("/absolute/path/to/tt_um_tripwire__nom_typ_1p20V_25C.sdf", u_dut);
```

Activate the project venv. Set `repo` to the checkout root, `trial` to the
scratch harness directory, `iv` to the extracted Tiny Tapeout Icarus 13
root, `pdk` to the matching PDK root and `netlist` to the official
netlist. The PDK provenance is retained by the
[freeze receipt](phase4_freeze_official_ac0f660e.json).

```sh
cd "$trial"
PYTHONPATH="$repo/test_internal/chip:$repo/test:$repo/tools" \
COMPILE_ARGS="-B $iv/usr/lib/ivl -gspecify -ginterconnect" \
make -f "$repo/test_internal/chip/Makefile" GATES=yes SIM=icarus \
  MACRO_DIR="$repo/macro/RM_IHPSG13_1P_512x16_c2_bm_bist" \
  ICARUS_BIN_DIR="$iv/usr/bin" PDK_ROOT="$pdk" NETLIST="$netlist" \
  COCOTB_TEST_MODULES=test_l3 COCOTB_PLUSARGS="-sdf-info -sdf-warn" \
  SIM_BUILD="$trial/sim" \
  COCOTB_RESULTS_FILE="$trial/result.xml"
```

## Escaped instance names

GDB on standalone Icarus 14 locates the abort in `get_port_handle`,
called by `sdf_interconnect_delays` at SDF line 5487. This is the
`_29396_.Y` to `u_chip\.u_sram\.sram.A_WEN` interconnect.
A two-module Icarus 13 fixture with the same escaped name reproduces
the abort. The same fixture with a plain instance name reaches
`$finish`. This reproduces the simulator failure independently of the
SRAM implementation. Renaming only the SRAM instance in the complete
netlist and SDF still aborts.

The [scratch alias helper](../../tools/phase5_sdf_aliases.py) pairs 879
escaped instance names with unique plain identifiers. It applies the
same map to the matching Verilog declarations, SDF cell instances and
SDF interconnect endpoints. Timing values and port tokens are carried
through unchanged. The official artifacts remain the inputs to this
diagnostic, with the alias map and derived files kept in scratch.

Applying the inverse alias map to both derived files recovers the two
official files byte for byte. To produce the diagnostic inputs from
the project venv, run:

```sh
python tools/phase5_sdf_aliases.py "$netlist" "$sdf" "$trial"
```

Use `$trial/netlist.v` and `$trial/typ.sdf` in the replay setup above.

| Derived artifact | SHA-256 |
| --- | --- |
| Alias map | `d7e4cd2f17bcdd6948526a3e0ca692ba5f742cb7b897d1641f01eee44943666a` |
| Verilog file | `7d367a7494a72fe370e94a48195280c71e0b85d7fe9105c581079567821c875e` |
| SDF file | `00151b9030547d4210eb5591714290b163321f2295d99cda4e50cdf7234213e1` |

The reduced plain-name fixture also checks a 100 ps annotated
interconnect delay. With a source transition at 1 ns, the destination
retains its old level at 1.05 ns and has changed by 1.15 ns. Removing
the annotation call triggers the early-transition assertion at
1.05 ns. This controls for silent omission of interconnect annotation
in the reduced fixture.

The first fully aliased replay used a testbench with a malformed
SDF path. A standalone `-sdf-warn` audit showed the simulator skipped
annotation. Its UART results are unannotated functional observations.
The corrected replay uses the checked absolute path and enables
`-sdf-warn`. Its companion diagnostic with `-sdf-info` records
the expected file opening and creation of interconnect delay paths.
Check this diagnostic before crediting the functional results.

### Reduced interconnect control

Save the following as `probe.v` and `probe.sdf` in the same scratch
directory. Compile with Tiny Tapeout Icarus 13 and
`-gspecify -ginterconnect -s top`.

```verilog
`timescale 1ns / 1ps
module source_cell(input A, output Y);
    not (Y, A);
endmodule
module dest_cell(input A);
    wire used_signal = ~A;
endmodule
module top;
    reg src = 0;
    wire net;
    source_cell src_gate(.A(src), .Y(net));
    dest_cell sram_probe(.A(net));
    initial begin
        $sdf_annotate("probe.sdf");
        #1 src = 1;
        #0.050 if (sram_probe.A !== 1) $fatal(1, "early transition");
        #0.100 if (sram_probe.A !== 0) $fatal(1, "late transition");
        #1 $finish;
    end
endmodule
```

```text
(DELAYFILE (SDFVERSION "3.0") (DESIGN "top") (DIVIDER .) (TIMESCALE 1ns)
  (CELL (CELLTYPE "top") (INSTANCE)
    (DELAY (ABSOLUTE
      (INTERCONNECT src_gate.Y sram_probe.A
        (0.100:0.100:0.100) (0.100:0.100:0.100))))))
```

For the escaped-name control, use `\u_chip.u_sram.sram ` for the
Verilog instance and its references and `u_chip\.u_sram\.sram.A`
for the SDF destination. Omitting the `$sdf_annotate` call gives the
early-transition control.

### Full-file audit result

The warning-enabled Icarus 13 audit created all 95,055 interconnect
delay paths. It subsequently reported unsupported conditional arcs
and timing checks. At line 647983, the SDF parser rejects the first
SRAM vector output path, `(IOPATH A_CLK A_DOUT[0] ...)`, and aborts
annotation before reaching the remaining cell records. This is a
simulator annotation failure. The timing tests that continue after
the parser error are partially annotated diagnostics. The passing
WS2812 case does not close L8-SDF.

## CVC cross-check

Built CVC 7.00b from source revision
`1c5e043ec33ef6f1fdbf38565501c944893a83cf` using `make -j4 cvc64`.
The executable SHA-256 is
`f53c2b3c49cb030813460d8f16407303dd038cb81afd0182ee6103d60e5e0f73`.
The audit used the original, unaliased official netlist and SDF, the
same PDK cell and UDP files, and the vendor SRAM timing model with
`FUNCTIONAL` undefined. The harness supplied the official SDF path
to `$sdf_annotate` at time zero. The invocation was
`cvc64 +interp +typdelays +sdfverbose +sdf_log_file sdf.log` followed
by the same source list as the Icarus replay. There was no cocotb
plugin in this annotation audit.

CVC reached the final SDF record. It issued 10,272 annotation errors
over 5,144 distinct locations. The count includes multiple attempts
to match individual timing checks.

| Unmatched item | Distinct SDF entries |
| --- | ---: |
| Standard-cell recovery and removal checks | 4,870 |
| SRAM timing checks | 258 |
| SRAM clock-to-data output paths | 16 |

A scratch diagnostic paired the adjacent RECOVERY and REMOVAL entries
into RECREM records and selected the positive clock edge for the
SRAM output path expressions. CVC still emitted 2,967 annotation
errors, including all 16 SRAM output paths. Neither diagnostic
changes the official files or qualifies as a timing replay.

The original CVC audit log SHA-256 is
`a0ccf0fc65ab2534426db8bdce87cf9121c78a26e2f02a28b5d744eb5e660d41`.
The raw logs remain in private scratch. Upstream tracks the corresponding
[Icarus indexed-port limitation](https://github.com/steveicarus/iverilog/issues/509).

## Phase exit disposition

Phase 5 uses the documented-absence option in its exit checklist.
The official SDF exists. Icarus and CVC could not fully annotate it on
the available models, and a qualified alternate simulator was
unavailable. L8-SDF retains its unverified status. Review of any
future full replay must confirm that the timing entries bind to the
models and that all 22 pin-level cases pass.

The [official freeze receipt](phase4_freeze_official_ac0f660e.json)
records the passing functional gate-level tests and static timing
signoff on the hardened design. The local diagnostics establish
simulator and model-binding limitations. They do not identify a
functional or physical-design defect. They leave the combined
timed protocol behavior unverified by L8-SDF.
