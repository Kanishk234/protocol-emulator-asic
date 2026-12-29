# Design reference

Start with [How TRIPWIRE works](../guides/architecture.md) for a walkthrough of
the chip and its data paths. The references here specify behavior and
document the consequences for implementation.

| Reference | Use it to answer |
| --- | --- |
| [Architecture](ARCHITECTURE.md) | How do pin units, lanes, channels and the host interact? What happens on each clock? |
| [Instruction set](ISA.md) | How are reflexes and routines encoded and executed? |
| [Verification plan](VERIFICATION.md) | Which properties and test scopes do we track? |
| [Physical design and CI](PHYSICAL_DESIGN_AND_CI.md) | How are the ASIC constraints, SRAM and official flow configured? |
| [Plan for v1.2](V1_2_PLAN.md) | What changes in the next chip, in which order, and when may it replace v1.1.0? |

The [encoding specification](../../spec/tripwire.yaml) is the input for
generated software and RTL tables. The [verification guide](../guides/verification.md)
and [physical design guide](../guides/physical-design.md) point to current
release results. [Maintainer records](../MAINTAINERS.md) link to the
phase plans and engineering history.
