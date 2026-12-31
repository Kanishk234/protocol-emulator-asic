"""Whole-image warning for TRIPWIRE v1.2 rule P46 (U1 I2C answer-fence hazard).

On v1.2 (`RX_EVENT_FENCE_UNIT = 1`, `src/trw_pin_unit.v:136-158`), pin unit U1
closes an answer fence on every qualified event (START/STOP) while:
  - `ev_reset = true`
  - `rxmode = linked_rx`
  - `txmode = shift`
  - `tx_edge in {rise, fall}`
  - `ev_qual in {0, 1}`
  - `ev_edge in {rise, fall, both}` (so `qualified_event` can fire; `src/trw_pin_rx.v:90-95`)

For an I2C target this drops stale answers to aborted transactions. For an I2C
controller placed on U1 — where another pin unit owns and drives `U1.pin_b` (SCL) —
the controller's own START/STOP closes the fence and drops its own next byte.

Static / soundiness limits (0 warnings does NOT guarantee P46 cannot trigger):
- Dynamic host writes to `owners` or `pin_cfg` after program load.
- External board wiring driving `U1.pin_b` without an on-chip `own` binding.
- `pin_n` polarity inversion altering effective edge direction.
- `ev_pin=c` is warned conservatively whenever the P46 guards hold.
"""
from __future__ import annotations

from typing import Any

import tripwire_spec as S

_FENCE_UNIT = 1
_PAD_NAME_BY_INDEX = {idx: name for name, idx in getattr(S, "PADS", {}).items()}
_DRIVABLE_PADS = frozenset(p for p in range(8, 24) if p not in set(getattr(S, "HOST_PADS", ())))

P46_SOUNDINESS_LIMITS = (
    "0 P46 warnings does not cover dynamic host owner/pin_cfg writes, external wires "
    "driving U1.pin_b, or pin_n polarity inversion."
)


def _pad_label(pad: Any) -> str:
    if type(pad) is int and pad in _PAD_NAME_BY_INDEX:
        return f"{_PAD_NAME_BY_INDEX[pad]} (pad {pad})"
    return f"pad {pad}"


def _p46_local_enabled(u1_cfg: dict[str, Any]) -> bool:
    ev_qual = u1_cfg.get("ev_qual")
    return (
        bool(u1_cfg.get("ev_reset", False))
        and u1_cfg.get("rxmode") == "linked_rx"
        and u1_cfg.get("txmode") == "shift"
        and u1_cfg.get("tx_edge") in ("rise", "fall")
        and isinstance(ev_qual, int)  # bool is int subclass, matching pinregs.py encoding of true/false -> 1/0
        and ev_qual in (0, 1)
        and u1_cfg.get("ev_edge") in ("rise", "fall", "both")
    )


def check_p46_warnings(image: dict[str, Any]) -> list[str]:
    """Return non-blocking P46 warning strings for an encoded tripc image."""
    pins = image.get("pins")
    own = image.get("own")
    if not isinstance(pins, dict) or not isinstance(own, list):
        return []
    u1_cfg = pins.get(f"U{_FENCE_UNIT}")
    if not isinstance(u1_cfg, dict) or not _p46_local_enabled(u1_cfg):
        return []
    pin_b = u1_cfg.get("pin_b")
    if type(pin_b) is not int or pin_b not in _DRIVABLE_PADS:
        return []

    # Resolve final pad owner using last-write-wins order (matches hardware owner register writes).
    owners: dict[int, int] = {}
    for entry in own:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            continue
        pad, owner = entry
        if type(pad) is int and type(owner) is int and pad in _DRIVABLE_PADS:
            owners[pad] = owner

    owner = owners.get(pin_b)
    if owner is None or owner == _FENCE_UNIT:
        return []
    owner_cfg = pins.get(f"U{owner}")
    if not isinstance(owner_cfg, dict):
        return []
    # Only warn when the owning unit actually maps this pad as its output (pin_a or pin_n).
    if pin_b not in (owner_cfg.get("pin_a"), owner_cfg.get("pin_n")):
        return []
    return [
        f"[P46] U1 meets the v1.2 answer-fence conditions while U{owner} owns and drives "
        f"U1.pin_b ({_pad_label(pin_b)}). U1's START/STOP event fence will drop its own next TX byte "
        f"(src/trw_pin_unit.v:136-158). Move the I2C controller to U0 (or another unit without P46), "
        f"keeping I2C targets on U1. ({P46_SOUNDINESS_LIMITS})"
    ]
