# Research decisions and evidence limits

The local index uses exact revisions and content hashes in `manifest.json`. Raw
reference documents stay in ignored `.local/references/`. No third-party code was
vendored. License texts were downloaded alongside the indexed project documents.

- OpenROAD **dcf36133a369abc8f3c5e5738cd4d82e4903c0e0**: the
  [resizer manual](https://github.com/The-OpenROAD-Project/OpenROAD/blob/dcf36133a369abc8f3c5e5738cd4d82e4903c0e0/src/rsz/README.md)
  distinguishes setup and hold repair and documents utilization limits. PDForge
  requires collateral checks and stage provenance instead of treating a slack
  improvement as sufficient. The
  [global-routing manual](https://github.com/The-OpenROAD-Project/OpenROAD/blob/dcf36133a369abc8f3c5e5738cd4d82e4903c0e0/src/grt/README.md)
  exposes congestion reports and repair iterations. PDForge retains transient
  iteration identities separately from final DRC results. Commands documented
  there have **not** been help-verified in a local pinned OpenROAD executable.
- ORFS **8ba54e723175036fbe1a3541c7a1141cfc4f83b9**:
  [AutoTuner instructions](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/8ba54e723175036fbe1a3541c7a1141cfc4f83b9/docs/user/InstructionsForAutoTuner.md)
  describe sweep and search strategies including PBT, HyperOpt, AxSearch, Optuna
  and Nevergrad. The useful design pattern is separating parameter-space search,
  trial metrics and execution. PDForge currently uses deterministic bounded
  admission; it does not claim Bayesian optimization, Ray integration or a
  superior search algorithm. The downloaded ORFS license expressly covers
  build/run scripts; do not infer licenses for every platform or flow dependency.
- AutoDMP **866a1cb286a0c037ddf27feeeea1e12b68c9161c**:
  [project README](https://github.com/NVlabs/AutoDMP/blob/866a1cb286a0c037ddf27feeeea1e12b68c9161c/README.md)
  describes simultaneous macro/standard-cell placement and multi-objective
  Bayesian parameter tuning. This motivates joint-objective gates, but gives no
  evidence that its method improves TRIPWIRE's frozen single-macro floorplan.
  PDForge adds no GPU dependency or AutoDMP execution path. Project license:
  Apache-2.0, verified from the pinned license file.
- The [ISPD 2026 survey](https://vlsicad.ucsd.edu/Publications/Conferences/423/c423.pdf)
  frames agentic PD across algorithm development, search and tool workflows. Its
  CC-BY-4.0 notice and bibliography were inspected online. It informs the
  separation between roles and execution; none of its benchmark performance
  claims were reproduced here. The paper is not yet in the pinned local index.
- [ChatEDA DOI](https://doi.org/10.1109/TCAD.2024.3383347): the publisher returned a
  JavaScript/robot challenge. The full paper was unavailable; no numerical
  results or verified implementation behavior are attributed to it.
- OpenSTA, LibreLane, Yosys and IHP are integrated through the existing repository's
  engine pins and audit scripts rather than newly chosen versions. Existing
  `verify_integrated_candidate.py` and `audit_promotion_inputs.py` were executed
  read-only and passed. This verifies frozen input consistency, not new signoff.
  Geometry/SPEF/RTL-name reconstruction remains unsupported. The research
  starting-point parasitic-estimation URL returned 404 and is not a command
  source for the implementation.
- Codex CLI **0.172.0**: installed `exec --help`, `features list`, authentication
  status, and the [official configuration reference](https://developers.openai.com/codex/config-reference/)
  were checked for schema output, disabling execution tools, and rollout budgets.
  A real synthetic diagnostic succeeded with shell/apps/plugins/search disabled,
  isolated credential/state scratch, and a token budget. Prompt/context overhead
  exhausted an earlier 12,000-token budget; the successful run reported 12,348
  input + 190 output tokens under a 32,000-token reservation. The CLI's selected
  model identity was not exposed in the captured JSON; reproducibility is limited.

Additional implemented techniques are conservative empirical stage-loss envelopes
with entire-family holdouts, explicit cross-objective oscillation detection,
content-addressed duplication checks, durable submission intent before remote
POST, and artifact digest verification. Their current evidence is synthetic
policy tests and one known historical timing replay, not a real closure study.
