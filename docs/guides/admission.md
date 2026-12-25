# Admission, Reader Obligations, and Throughput Diagnostics

`tripc` provides opt-in, additive admission diagnostics (`tripwire.admission.v1`) that connect the 1-slot registered-readiness channel fabric ([ARCHITECTURE.md](../design/ARCHITECTURE.md)) to explicit producer-admission, per-reader delivery, best-effort tap saturation, and asymptotic throughput reports. Existing `.trw` syntax, compiled image JSON bytes, and `--channel-schedule` / `--pipeline-schedule` CLI behavior are unchanged.

## Quick Start

```sh
PYTHONPATH=tools python -m tripc program.trw \
  --admission-schedule schedule.json \
  --admission-results admission.json \
  --throughput-graph
```

Exit code is `0` when `--admission-schedule` classifies as `conditional_pass` (and `--throughput-graph`, if enabled, does not report `deadlock`), and `2` on admission `violation` / `unknown` / invalid inputs or `--throughput-graph` `deadlock`. (`--throughput-graph` returning `asymptotic_bound` or `unsupported` exits `0`.)

## Key Hardware Semantics

- **Registered readiness (`release_latency_clocks = 1`):** A consumer taking a token on edge `t` updates `last_seq` after edge `t`, so `free()` stays false during clock `t`. Back-to-back single-producer offers require at least 2 clocks between accepted loads (`II_min = 2`).
- **Required blocking readers vs best-effort taps:** `require_delivery` bindings stay blocking and accept all tags (extracted from `.trw` source via `required_delivery_ports()` without altering compiled image JSON). A `tap` never stalls the producer; unread matching tokens overwritten by a new load increment the 8-bit saturating `DROPPED` counter (clamped at `255`, never wrapping).
- **Filtered tokens take precedence over tap drops:** Tokens excluded by a port's `accept` mask are tracked in `filtered` / `filtered_obligations` and never increment `DROPPED`.

## Supported Modes (`tripwire.admission.v1`)

1. **`mode: "periodic"`:** Fixed arrival period/phase/repeating tags and complete subscriber set (both blocking and `tap`, last-binding-wins). Uses lasso canonical-state orbit detection (`prefix_clocks`, `orbit_clocks`, `base_period`), emitting a `periodic_orbit` or `counterexample_trace` witness. When `base_period > max_cycle` on a single blocking subscriber with `accept` in `{0x0, 0xf}` and one repeating tag, `periodic_math.py` resolves feasibility in $O(\log P)$ time with a verified `gcd_certificate` (and honest `phase_shift_fix` only when a phase shift actually works).
2. **`mode: "bounded_trace"`:** Finite `horizon` with explicit `offers` or repeating `burst` envelopes and consumer `take_edges` or periodic service with optional `stall_start`/`stall_len`. Always reports `sustainable_verdict: "finite_trace_only"` and never extrapolates indefinite sustainability or future counter saturation.

## Conservation Identities

Every simulated admission run asserts exact conservation:

- `offered == accepted + rejected`
- `accepted == delivered + filtered + overwritten + pending_end` (`pending_end = pending_matched + pending_filtered`)
- `matched_obligations == delivered + overwritten + pending_matched`
- `filtered_obligations == filtered + pending_filtered`

`overwritten` is tracked as an unbounded integer alongside the saturating 8-bit `drop_counter_value`. Periodic proofs distinguish `drop_counter_saturated` (reached within checked clocks) from `drop_counter_will_saturate` (projected via `overwritten_per_orbit > 0`) and report `drop_saturation_clock`.

## Diagnostic IDs

| ID | Severity | Meaning |
| --- | --- | --- |
| `ADM-001` | `error` | Producer rejected offer (notes same-edge registered release or held filtered token) |
| `ADM-002` | `error` | Blocking subscriber culprit or collateral `required_delivery` victim |
| `ADM-003` | `warning` | Best-effort `tap` overwrite miss (does not block producer) |
| `ADM-004` | `warning` | 8-bit `DROPPED` counter saturated (`>= 255`) or will saturate |
| `ADM-005` | `warning` | Finite trace ended with unresolved pending token(s) |
| `ADM-006` | `warning` | `max_cycle` reached before periodic orbit closure (`unknown`) |
| `ADM-007` | `info` | Tag-filtered tokens excluded from delivery obligations |
| `ADM-008` | `error` | Reserved for unsupported workload/binding/topology (unsupported API/CLI inputs currently raise `ValueError`, exit `2`) |
| `ADM-009` | `info` | Single-producer rate or TEG/HSDF ceiling note (not a whole-chip bound) |

## Standalone Witness Checker & TEG Ceiling

- `tools/tripc/admission_witness.py` independently verifies `periodic_orbit`, `counterexample_trace`, and `gcd_certificate` witnesses using pure Python stdlib with zero imports from `tripc` analyzers or `tripsim`.
- `tools/tripc/throughput_graph.py` analyzes unconditional blocking forwarding lanes (keeping `U*.rx` and `U*.tx` separate, excluding `tap` edges from backpressure) using exact `Fraction` cycle-ratio iteration. It returns an **asymptotic rate ceiling** (`phase_aligned_zero_loss_proven: False`), never a phase-aligned zero-loss guarantee.

## Limitations

- Single-producer channel analysis does not prove whole-chip throughput, external host timing, or SRAM contention across unrelated rules.
- `arrival_invariants_proven` is always `False`: user-supplied arrival and service schedules are assumptions, not program-derived proofs.
- Full verification against real RTL uses `COCOTB_TEST_MODULES=test_admission_monitor` under `test_internal/chan/` in Linux/CI with Icarus Verilog and Verilator.
