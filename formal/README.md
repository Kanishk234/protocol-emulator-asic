# Formal verification

The formal harnesses check specific properties of TRIPWIRE under stated
conditions. For example, the fabric checks cover token delivery and
isolation, while the program-specific checks bind firmware, pin timing,
and native service assumptions to their source revisions.

| Where | What to find |
| --- | --- |
| [SymbiYosys jobs](channel.sby) | Solver setup and tasks for component and integration properties. |
| [props/](props) | Property modules and helper monitors bound to the RTL. |
| `scripts/formal_*.py` | Proofs of whole parts of the chip and of the released netlist. [What each one says](../docs/reports/VERIFICATION_CLOSEOUT.md), and the [workflow](../.github/workflows/whole-parts.yaml) that runs them. |
| [fixtures/](fixtures) | Retained inputs and counterexamples for specific checks. |
| [Formal workflow](../.github/workflows/formal.yaml) | The maintained CI entry points and solver commands. |

The [verification guide](../docs/guides/verification.md) explains how these
checks complement simulation. See the [reaction and isolation receipt](../docs/reports/phase4_reaction_isolation_acceptance.json)
and [compiled firmware receipt](../docs/reports/phase4_l5b_combined_ci_1412f52b.json)
for the accepted results. Read the assumptions before using a bound
to describe a new program or a different controller waveform.
