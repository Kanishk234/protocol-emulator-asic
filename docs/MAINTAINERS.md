# Contributing to TRIPWIRE

Start with the [development guide](DEVELOPMENT.md) to set up the tools
and choose a check. See [project status](HANDOFF.md) for open release work.

## Where a change belongs

| If you’re changing… | Start with… |
| --- | --- |
| A protocol example | [Firmware recipes](../programs/RECIPES.md) and the [protocol matrix](guides/protocols.md) |
| Firmware tooling or the simulator | [Toolchain guide](guides/toolchain.md) and the [ISA](design/ISA.md) |
| RTL behavior or encodings | [Architecture contract](design/ARCHITECTURE.md), [RTL source map](guides/rtl.md), and [encoding definitions](../spec/tripwire.yaml) |
| A test or formal check | [Verification guide](guides/verification.md) and the [script map](../scripts/README.md) |
| ASIC inputs or CI | [Physical design and CI](design/PHYSICAL_DESIGN_AND_CI.md) and the [qualified baseline](BASELINE.md) |

Top-port tests in `test/` run on RTL and the gate-level netlist.
Put checks that inspect internal signals in `test_internal/`.
When a change affects both the model and RTL, use the architecture
contract to guide each implementation and compare them in tests.

For a fix, update the relevant [bug entry](BUGS.md) with the reproducer
and the check that covers it. For a design or flow change, capture the
reason and tradeoffs in [Decisions](DECISIONS.md). Link the exact source
revision and verification result when updating a [claim](CLAIMS.md).

[Phase checklists](design/phases/) · [Phase summaries](summaries/README.md) · [Worklog](WORKLOG.md) · [Release evidence](reports/README.md) · [Archive](archive/README.md)
