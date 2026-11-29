# Migration toward production Level 3 operation

The generic core is separated from `profiles/tripwire/profile.json`; a new design
should supply its own immutable input list, stage/dependency policy, corners,
metric units/limits, correctness receipts and qualification policy. Avoid copying
TRIPWIRE's SRAM/Magic exception to another design.

The current GitHub bridge is an actual token-correlated, asynchronous validation
backend. It is deliberately limited to inexpensive PDForge infrastructure jobs.
To enable general physical experiments, add a separately reviewed runner workflow
on a PDForge branch with a typed stage/input manifest, immutable container/PDK,
independent source bundle, timeout/resource limits and result schema. Use existing
pinned screen/audit scripts for the TRIPWIRE profile. Do not rewrite official jobs
or mutate their qualification settings. Preserve the submission-intent transaction
and run-token correlation; never retry an uncertain POST.

A cloud-provider adapter needs authenticated ownership, idempotency/reconciliation,
immutable image/input identities, budgets, cancellation scoped to owned runs and
bounded artifact transport. The placeholder cloud/native backend intentionally
refuses generic execution. No unknown provider is represented as working.

Before raising autonomy claims, validate full role orchestration and independent
review on real held-out cases across physical categories. The tested Codex adapter
currently performs diagnosis only. Proposal/review contracts and separate role
contexts exist, with manual and mock coverage; they are not a validated independent
multi-agent engineering team. No privileged shell is available to the diagnostic.

Obtain matching placement/CTS/global-route/extracted artifacts and netlist/ODB/DEF/
SPEF provenance to implement causal geometry and parasitic analysis. Validate
checkpoint reuse on actual clean/resumed native runs; byte-identity mock tests are
not native reuse evidence. Fit stage loss only with enough independent candidate
families and retain failures in the training/evaluation inventory.

Build a frozen family-held-out benchmark comparing ordinary Codex, retrieval-only
and the controller with equal tools/budgets. Current 13-category tests measure
anti-loop policy, and SE0 measures a known-label parser regression. Neither
establishes autonomous root-cause accuracy, first-attempt improvement, reduced
full-flow cost, timing closure or qualified silicon. Final qualification remains
an independent unchanged official flow on exact candidate hashes.
