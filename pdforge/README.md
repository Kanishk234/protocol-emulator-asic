# PDForge

PDForge is an evidence-first, backend-independent physical design engineering
harness. This is a tested infrastructure release, **not yet a validated production
Level 3 autonomous closure system**. It preserves production hardware and official
qualification. GitHub Actions is the primary implemented remote backend; local
EDA installation is optional.

Run from the authorized worktree on `autonomous-pd`. If needed, create its venv
with `python3 -m venv .venv`; PDForge itself uses the Python standard library.

```sh
source .venv/bin/activate
python -m unittest discover -s pdforge/tests -v
python -m pdforge doctor
python -m pdforge benchmark
python -m pdforge run-mock pdforge/examples/mock-campaign.json
python -m pdforge status --db pdforge/.local/mock-campaign.sqlite
```

The mock campaign rejects a setup repair that breaks hold, accepts a subsequent
fixture only for independent promotion review, and resumes without duplicate
execution. Fixture outcomes are synthetic; no physical qualification is claimed.
All commands have `--help`, emit JSON, and fail nonzero on invalid evidence.
Raw artifacts, copies, ledgers and transcripts stay in ignored `pdforge/.local/`.

## Evidence and diagnosis

```sh
python -m pdforge ingest REPORT.rpt --stage extracted --corner CORNER --unit ns
python -m pdforge diagnose REPORT.rpt --stage extracted --corner CORNER --unit ns
python -m pdforge ingest METRICS.json --stage global_route --metrics
python -m pdforge triage pdforge/.local/metrics.json --limits LIMITS.json
python -m pdforge compare pdforge/.local/before.json pdforge/.local/after.json
python -m pdforge stagnation HISTORY.json
python -m pdforge predict SAME_PATH_SAMPLES.json
```

Only supply `--unit` after checking report provenance. Observations retain original
units, stage, corner and file/hash/line evidence. TNS is unknown for incomplete
reports. Matching uses ordered pins and rise/fall transitions, separating setup
and hold. Comparisons report arrival/required deltas and ranked incremental-delay
changes; clock paths are excluded from shared data-cone ranking. Matching pin
names does not by itself establish compatible baseline inputs.

Triage covers placement, congestion, routing, CTS, setup/hold, electrical, antenna,
DRC/LVS, PDN, area and utilization. Constraints without a universal threshold
require caller-reviewed limits. Missing metrics remain unknown. Transient route
iteration errors are kept separate from final checks. Every improvement must pass
collateral objectives; oscillation triggers re-diagnosis. Geometry/SPEF causal
attribution and reliable RTL-name mapping remain unsupported.

## Knowledge and roles

```sh
python -m pdforge fetch-references --authorize-network
python -m pdforge retrieve pdforge/knowledge/manifest.json 'hold congestion'
python -m pdforge propose PROPOSAL.json
python -m pdforge roundtable MANUAL_ROLE_CASE.json
```

Reference downloads are bounded, public, revision/hash pinned and never execute
retrieved content. Existing files are preserved on mismatch. Without network
opt-in, only already-cached verified sources are used. Seven references are
manifested; [research notes](knowledge/RESEARCH_NOTES.md) record licenses and gaps.
Six narrow role skills are packaged and validated under `skills/`; no global or
project skill installation was made.

Five separate role contexts support diagnosis, independent RTL/physical/alternative
hypotheses, and skeptical review. The roundtable is tested with manual/mock
providers; it cannot authorize dispatch. Actionable experiments still require a
materialized patch, exact hashes, correctness checks, independent review and budget
admission. The bounded Codex CLI adapter has been exercised for diagnosis only.
To honor bootstrap's no-chip-upload policy, its network path accepts registered
public synthetic fixtures; real chip reports remain local.

```sh
python -m pdforge prepare-agent pdforge/examples/agent-evidence.json > pdforge/.local/agent-proposal.json
python -m pdforge campaign pdforge/.local/agent-proposal.json --backend mock --reserve --db pdforge/.local/agent-campaign.sqlite
python -m pdforge agent EXPERIMENT_UUID pdforge/examples/agent-evidence.json --authorize-agent
```

Each CLI invocation uses isolated context/state, disabled shell/apps/plugins/web,
read-only sandboxing, schema validation, a rollout token budget, timeout and disk
limits. Credentials are copied into private temporary scratch and removed after
execution. Agent output never becomes an arbitrary shell command. Manual/local
analysis remains available when hosted-agent data policy prevents a task.

## Durable campaigns and GitHub Actions

```sh
python -m pdforge init --caps pdforge/examples/caps.json --db pdforge/.local/new-campaign.sqlite
python -m pdforge prepare-validation > pdforge/.local/next-validation.json
python -m pdforge campaign pdforge/.local/next-validation.json --backend github --dry-run
python -m pdforge campaign pdforge/.local/next-validation.json --backend github --reserve
python -m pdforge status
python -m pdforge resume
python -m pdforge export
```

Defaults: 20 experiments, one active experiment, two full flows, 12 hours elapsed
and aggregate CPU reservation, 720 remote minutes, $5 spend reservation, 10 GB disk
reservation and 100,000 agent tokens. `init --caps` configures immutable campaign
limits; zero can disable a resource category. Spend bounds are configured
reservations, not provider price estimates or measured invoices. Every failed or
abandoned attempt remains charged. Measured overruns stop further admission.
Old ledgers without an experiment-count field receive a conservative 20-experiment
admission ceiling without changing their stored policy. CPU reservations are
aggregate admission controls; local process CPU is limited/measured, while remote
aggregate CPU and billing remain provider-dependent and unqualified.

`--reserve` records a queued experiment without submitting it. `--dry-run` performs
neither mutation nor network. Full-flow reservations also require
`--allow-expensive`; physical/cloud execution is not enabled merely by reserving.
The live validation bridge requires a five-minute and $0.10 reservation and a
published exact revision. Use the UUID from reservation:

```sh
python -m pdforge remote dispatch EXPERIMENT_UUID --revision PUBLISHED_40_HEX_SHA --authorize-remote
python -m pdforge remote poll EXPERIMENT_UUID
python -m pdforge remote download EXPERIMENT_UUID
python -m pdforge remote validate EXPERIMENT_UUID --artifact-dir pdforge/.local/artifact-RUN_ID
```

This dispatches only the token-scoped PDForge infrastructure mode of the existing
non-template `repo-audit.yaml` workflow on `autonomous-pd` or `pdforge/*`. Normal
audit behavior is preserved; official jobs are unchanged. Published source and
workflow hashes, branch revision and authenticated actor are checked. Submission
intent is committed before POST; lost responses are reconciled by token instead
of retried. Artifact bytes match GitHub's digest, and results must match source,
run, attempt, token, source manifest and test evidence. A successful workflow alone
is insufficient. Cancellation requires a durable matching ownership receipt.

Existing push workflows run on every branch. Publication commits use `[skip ci]`,
then explicitly dispatch the intended validation. The GDS workflow's cancellation
policy is preserved; PDForge never dispatched it. General physical GitHub jobs,
cloud providers and native flow execution await reviewed provider adapters and
qualification. They currently fail closed.

## Optional native smoke and historical replay

```sh
python -m pdforge native-smoke --authorize-local
python -m pdforge.benchmarks.archive_replay pdforge/.local/se0.zip --sha256 12eb42aa16a457521039604eca2a6f750ffe34b20142b675dcbdac34d1f8dd36
python -m pdforge.benchmarks.archive_replay pdforge/.local/se0.zip --sha256 12eb42aa16a457521039604eca2a6f750ffe34b20142b675dcbdac34d1f8dd36 --screen pdforge/.local/se0-screen.zip --screen-sha256 5c2c0683590001b7468f7cceb9e06307dfb479e4a5ef66c1b82d9315d33d495a
```

Native smoke uses only a fixed toy counter in a network namespace and records the
actual Yosys identity. It is generic synthesis, not physical closure. Historical
archives are locally retained downloads, not shipped fixtures; their retrieval
metadata is in scratch. Known-label SE0 replay is a parser regression, not a
held-out autonomous benchmark. Stage-loss prediction stays unknown with too few
independent families; mock checkpoint equality is not native reuse evidence.

See [EVIDENCE.md](EVIDENCE.md), [STATUS.md](STATUS.md), [WORKLOG.md](WORKLOG.md) and
[MIGRATION.md](MIGRATION.md) for measured evidence and the remaining roadmap.
