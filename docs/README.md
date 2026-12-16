# Documentation guide

Read [How TRIPWIRE works](HOW_IT_WORKS.md) for the design, then choose the path
that matches what you want to do. Phase 3 is complete; Phase 4 verification and
freeze are in progress. The [phase summary](summaries/PHASE3.md) records the outcome.

## Start here

| You want to… | Read |
|---|---|
| Understand the chip | [Plain-language introduction](HOW_IT_WORKS.md), [project overview](design/OVERVIEW_TRIPWIRE.md) |
| Compile firmware or run tests | [Development guide](DEVELOPMENT.md), [firmware examples](../programs/README.md) |
| See what passed and what did not | [Development status](BRANCH_STATUS.md), [qualified baseline](BASELINE.md), [protocol scenarios](PROTOCOL_SUPPORT.md), [evidence index](reports/README.md) |
| Review the hardware contract | [Architecture](design/ARCHITECTURE.md), [ISA](design/ISA.md), [encoding source](../spec/tripwire.yaml) |
| Understand verification | [Verification plan and check IDs](design/VERIFICATION.md), [claims and limits](CLAIMS.md) |
| Build the physical design or FPGA | [Physical flow and CI](design/PHYSICAL_DESIGN_AND_CI.md), [script map](../scripts/README.md) |
| Find the next work | [Branch roadmap](BRANCH_STATUS.md#next-work-in-order), [branch audit and verification checklist](reports/BRANCH_AUDIT_20261215.md), [Phase 4 gates](design/phases/PHASE4_STRETCH_AND_FREEZE.md) |

## Which document is authoritative?

- **Architecture and ISA:** the hardware contract. RTL and the independent model
  must follow it. `spec/tripwire.yaml` is the encoding source.
- **Phase checklists:** acceptance requirements. A plan is not proof that a task
  happened. [Summaries](summaries/README.md) explain completed outcomes.
- **Baseline, claims and receipts:** accepted results, exact inputs and limits.
  Follow the current [evidence index](reports/README.md) before older reports.
- **Decisions and bugs:** [DECISIONS.md](DECISIONS.md) records choices and
  approvals; [BUGS.md](BUGS.md) records failures and their checks.
- **Worklog:** [WORKLOG.md](WORKLOG.md) is chronological session history. Old
  pending tasks and failed experiments are not current project status.

Older reports retain earlier resource counts, candidate failures and estimates.
Those are useful history, but do not override the contract or current baseline.
The [archive guide](archive/README.md) locates retired experiments without
mixing them into build instructions.

## Evidence entry points

See [development status](BRANCH_STATUS.md) for current branch CI and the historical
Phase 4 physical reference. As a historical Phase 3 checkpoint, official main
GDS 47246278170 passed all four jobs. Read-only audit 47268837447
measures +0.359268 ns slow functional setup reserve and +0.146527 ns fast hold.
Protocol replay 47269784566 passes 22 cases; showcase replay 47269784558 passes
28. The [baseline](BASELINE.md) explains the ordinary latch-limited setup result,
SRAM exceptions and absence of silicon measurements.

For a quick datasheet and pin connection guide, use [docs/info.md](info.md).
It is also the page built by the official documentation workflow.
