# Linked RX event / TX fence (P6)

**On v1.2 the fence is on for U1** (D-215, rule P46 in `ARCHITECTURE.md`). The software model has it, and
`scripts/formal_pin_unit_reference.py` proves the unit against the rule. The text below is from the first experiment on v1.1.0,
where it was off. The limits under "Scope and limitations" still hold, except for the ones about the model and the layout.

`trw_chip.RX_EVENT_FENCE_UNIT` is an elaboration-time selector, default `-1` (off); stock production top does not select it. This experimental option uses existing pin/event configuration, without adding firmware image or host register bits. It activates only for a selected pin running LINKED_RX with EV_RESET, a clock-qualified delimiter, and rising/falling-edge SHIFT TX. P2’s additional RX entry and this fence cannot be active on the same unit: if both selectors designate that unit, P2 takes precedence and its fence is disabled. Select distinct units to use the experiments together.

A qualified physical delimiter pends the fence even when its RX record cannot be published. It aborts active linked DATA shifting through its existing abort path, stops shifter intake and consumes/discards any TX port heads while fenced. The delimiter must have published and a later complete DATA word must publish before the fence opens. Further delimiters take precedence and replace the previous boundary, including when publication of the newer delimiter fails. A lost delimiter leaves an overrun and the fence closed until a subsequent admitted delimiter followed by a complete word, or reset/restart. Fence state is local to the unit and does not roll back or retransmit anything.

## Scope and limitations

The policy is intended for DATA-only linked reply streams in which a complete post-delimiter input word authorizes the first new response. For the qualified legacy EEPROM image this word is the address; the output idles released and no scheduled TX LEVEL/OE/WAIT commands override that behavior. The linked abort does **not** cancel arbitrary pending timed control actions or actively driven custom idle levels. It does not tag firmware replies with transaction identity: stale upstream words must reach the fenced port before a complete post-delimiter word publishes. A reply generated later by an arbitrary stalled or reordered payload routine is outside this guarantee; proving end-to-end freshness for that system would need a producer protocol or epoch/fence handshake. Host hot reconfiguration, protocol-independent use claims, enabled-mode functional-model parity, physical timing and signoff are not qualified. The guarded two-unit profile remains unchanged and is still an alternative. Already committed memory is retained; the eighth sample made while preparing STOP can be a legitimate write byte.

## Tests

Use stable bindings and distinct simulation build/result directories for each backend and selector:

- Component: `make -C test_internal/pin SIM=icarus FULL=1 RX_EVENT_TX_FENCE=1 COCOTB_TEST_MODULES=test_p6_event_fence`.
- Chip: `make -C test_internal/chip SIM=icarus RX_EVENT_FENCE_UNIT=1 COCOTB_TEST_MODULES=test_p6_event_fence`, repeat with selector `-1` for the expected legacy gap and `SIM=verilator` for independent emulation. Use normal project cocotb dependencies. The intentional diagnostic controls are not in default CI.
