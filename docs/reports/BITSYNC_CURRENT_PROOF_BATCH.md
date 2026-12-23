# BITSYNC draft: lint-clean timing and current-source proof orchestration batch

Scope: follow-up to reviewed BITSYNC draft timing experiment 75031ddcfcb388dce014699762710d6c3c36051b. This batch retains the pending flag/abort priority fix and original 20 ns physical target. No other functional RTL, default profile, physical constraint, historic receipt or manifest is changed.

## Timing experiment follow-up

The prior exact-source GDS run [51197566373](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51197566373) is not stopped or rerun. Its lint job failed solely on mid_sub[0] and high_sub[0] unused-bit warnings. This revision directly computes the necessary modular widths (8-bit midpoint/9-bit high portion and explicit borrow), without suppressing warnings. Midpoint carry comparison is unchanged. Exact cfg SHA256 f2b032ce1d4a925960be36f70328dce424a8fb5565ff2954e90a470c34522507.

- Exhaustive arithmetic SAT equivalence: PASS for all 33 arbitrary input bits; full behavioral cfg equivalence with latch-aware clock conversion: 887/887 PASS (863 direct, 24 induction).
- Icarus FULL=1 FRAC=8, seed 4194304, same targeted BITSYNC, configuration, clock/timer and wide-frame roster: 63/63 PASS, no skips. XML SHA d14ac949ecdf119b804555e92de58e6082d7c602536dabd90a4c3674c2a18c05.
- Full-design repository lint invocation with exact info.yaml roster and promoted_rtl.vlt, installed Verilator 5.049 devel: PASS exit 0; original experiment reproduces both warnings and exit 1. No lint suppressions added.
- Generic Yosys synth -top calc isolated arithmetic structural proxy differs: prior split 110 cells, 26 maximum levels; direct subtraction 131 cells, 23 levels. Only 1/17 structural signatures match. This is not PDK timing and no physical qualification carries over. Fresh official GDS, routed checks and gate-level tests are required.

## Maintain proofs and historical qualification

Current-source formal staging infrastructure is shared with the data-loss draft as an independently reviewed experimental CI batch. Original helper patch SHA256 d75e0459e746e986b6e563806d950fbb991d4cd099a20df0a0e4ba7a6a8437e2. Three redundant terminal blank lines were removed without semantic changes; exact shared normalized patch SHA256 47ca321c1e188e74b16abbea043c08c0152c0699b153c904ce225cd07c92b634.

- Generate and validate current-source prerequisite artifacts using pinned toolchain, with exact commit/run identity, source and model bindings, logs, witnesses, and acceptance controls. Downstream cold proofs consume same-run artifacts in dependency order rather than blindly using stale historical parent hashes.
- Native SRAM L5b current-source mode executes the original scoped obligations, checking per-stage proof/cover data and aggregate admission. Existing workflow checks remain required.
- Historical repository qualified-input audit remains strict. Maintained helper tests use the immutable historical snapshot and current proof prerequisites; no historic receipt is rewritten in Git to force green.
- Full helper regression passed 44/44 both before and after the three-line EOF normalization; tests cover artifact admission/integrity and workflow preservation using synthetic fixtures, not ASIC signoff. Combined batch staged diff check clean and strict Verilator lint passed.
- Prior diagnostic cold proof chain completed on identical static-config model source inputs; it is not canonical new-tip hosted evidence. Current-source formal, L5b, qualified-input and physical runs must be verified on the actual candidate.

This batch is a draft experimental run only. Do not merge until team review and exact current-source verification finish. No assumption, assertion, proof bound, negative control or physical target is relaxed; no claim of full chip signoff.