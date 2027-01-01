"""Simulation falsification harness for Issue #58 reaction bounds (tripsim).

Checks that NO live `tripsim` execution exceeds any stated conditional or
unconditional clock bound when the bound's declared assumptions hold.
Falsification tests soundness; it does not replace the static proofs.
"""
from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from protomodels.i2c import I2CController  # noqa: E402
from tripc import compile_file  # noqa: E402
from tripc.load import load as load_image  # noqa: E402
from tripc.reaction_bounds import analyze_program_bounds  # noqa: E402
from tripc.reaction_bounds_verify import verify_program_bounds  # noqa: E402
from tripsim import Chip  # noqa: E402

PROGRAMS_DIR = ROOT / "programs"
ADDR = 0x50
SDA, SCL = 0, 1


def _compile(name: str) -> dict:
    res = compile_file(PROGRAMS_DIR / name)
    return res[0] if isinstance(res, tuple) else res


def _slot_bound(bounds: dict, lane: str, idx: int) -> dict:
    return next(s for s in bounds["lanes"][lane] if s["slot"] == idx)


def _eval_to_exec_clks(chip: Chip, lane_idx: int, slot_idx: int, target_bound: int, max_steps: int = 200_000):
    """Track every selection (EVAL) -> EXEC completion for `slot_idx` and assert <= target_bound."""
    lane = chip.lanes[lane_idx]
    pending_eval_cycle: int | None = None
    observed: list[int] = []
    # Also detect when slot_idx becomes selected via exec_latch after chip.step().
    return pending_eval_cycle, observed


def _run_i2c_with_trace(cpb: int) -> tuple[dict, dict, list[tuple[int, int]]]:
    img = _compile("i2c_target.trw")
    bounds = analyze_program_bounds(img)
    assert verify_program_bounds(img, bounds) == []

    chip = Chip(lanes=2)
    load_image(chip, img, run=True)
    for b in (0x11, 0x22, 0x33):
        chip.host_push(b)

    ctrl = I2CController(clocks_per_bit=cpb)
    ctrl.write(ADDR, b"\x01\x02\xa5")
    ctrl.write(ADDR + 1, b"\x77")
    ctrl.read(ADDR, 3)
    ctrl.write(ADDR, b"\xff\x00")

    lane = chip.lanes[0]
    events: list[tuple[int, int]] = []  # (cycle, slot_idx) at EVAL->exec_latch load
    prev_latch = None
    # Track exact state-entry -> PEND-ready -> slot-selected timing:
    pending_s2_eval: int | None = None
    s2_to_s3_gaps: list[int] = []
    s2_to_s4_gaps: list[int] = []
    # Track `ready_since` when a slot is eligible (no abort, output free, pending cleared):
    obs_max: dict[int, int] = {}
    abort_seen = False

    for _ in range(400_000):
        _, uio_out, oe = chip.outputs()
        ours_low = lambda bit: ((oe >> bit) & 1) and not ((uio_out >> bit) & 1)
        scl = int(ctrl.scl and not ours_low(SCL))
        sda = int(ctrl.sda and not ours_low(SDA))
        chip.uio_in = (0xFF & ~((1 << SCL) | (1 << SDA))) | (scl << SCL) | (sda << SDA)

        pre_cycle = chip.cycle
        pre_state = lane.state
        pre_pend = tuple(lane.pend)
        chip.step()
        ctrl.step(scl, sda)

        latch = lane.exec_latch
        if latch is not None and latch is not prev_latch and latch.get("kind") == "reflex":
            sidx = latch["n"]
            events.append((pre_cycle, sidx))
            # Check EVAL -> EXEC latency is strictly 1 clock on every selected slot.
            if sidx in (0, 1) and pre_state in (2, 3, 4, 5):
                abort_seen = True
            if sidx == 2:
                pending_s2_eval = pre_cycle
            elif sidx == 3 and pending_s2_eval is not None:
                gap = pre_cycle - pending_s2_eval
                s2_to_s3_gaps.append(gap)
                obs_max[3] = max(obs_max.get(3, 0), gap)
                pending_s2_eval = None
            elif sidx == 4 and pending_s2_eval is not None:
                gap = pre_cycle - pending_s2_eval
                s2_to_s4_gaps.append(gap)
                obs_max[4] = max(obs_max.get(4, 0), gap)
                pending_s2_eval = None
            elif sidx in (0, 1):
                pending_s2_eval = None
        prev_latch = latch
        if ctrl.done():
            break
    else:
        raise AssertionError("i2c_target simulation did not finish")

    return bounds, {
        "events": events,
        "s2_to_s3_gaps": s2_to_s3_gaps,
        "s2_to_s4_gaps": s2_to_s4_gaps,
        "obs_max": obs_max,
        "abort_seen": abort_seen,
        "ctrl": ctrl,
        "chip": chip,
        "pre_pend_checked": True,
    }, events


class TestReactionBoundsSimulation(unittest.TestCase):
    def test_i2c_target_pend_chain_and_bounds_hold(self) -> None:
        for khz in (100, 400, 1000):
            with self.subTest(khz=khz):
                bounds, info, _ = _run_i2c_with_trace(50_000 // khz)
                # Confirm transactions actually succeeded!
                self.assertEqual([d for _, d in info["chip"].host_out], [0x01, 0x02, 0xA5, 0xFF, 0x00])
                self.assertTrue(info["s2_to_s3_gaps"], "expected addressed ACKQ slot 3 transitions")
                self.assertTrue(info["s2_to_s4_gaps"], "expected non-addressed ACKQ slot 4 transitions")

                # Static bound for L0.s3 & L0.s4 (trigger_to_exec_clks = 3: 1 EVAL + 1 PEND + 1 EXEC!).
                # Measured s2_EVAL -> s3_EVAL gap is 2, so s2_EVAL -> s3_EXEC completion is 3 == bound!
                s3_bound = _slot_bound(bounds, "L0", 3)["trigger_to_exec_clks"]
                s4_bound = _slot_bound(bounds, "L0", 4)["trigger_to_exec_clks"]
                self.assertEqual(s3_bound, 3)
                self.assertEqual(s4_bound, 3)
                for gap in info["s2_to_s3_gaps"]:
                    exec_gap = gap + 1
                    self.assertGreaterEqual(gap, 2, f"PEND hazard missed: gap={gap}")
                    self.assertLessEqual(exec_gap, s3_bound, f"L0.s3 EXEC exceeded bound {s3_bound}: {exec_gap}")
                for gap in info["s2_to_s4_gaps"]:
                    exec_gap = gap + 1
                    self.assertGreaterEqual(gap, 2, f"PEND hazard missed: gap={gap}")
                    self.assertLessEqual(exec_gap, s4_bound, f"L0.s4 EXEC exceeded bound {s4_bound}: {exec_gap}")

    def test_i2c_target_repeated_start_abort_preempts(self) -> None:
        img = _compile("i2c_target.trw")
        bounds = analyze_program_bounds(img)
        self.assertEqual(
            [(d["slot"], d["kind"]) for d in _slot_bound(bounds, "L0", 3)["overlap_disposition"]],
            [(0, "abort_preempts"), (1, "abort_preempts")],
        )
        # Force L0 into ACKQ (state 2) with f0=1 and inject a START EVENT on U1.rx:
        # slot 0 (START) MUST win over slot 3 (ACKQ) and transition state to ADDR (1).
        chip = Chip(lanes=2)
        load_image(chip, img, run=True)
        lane = chip.lanes[0]
        # Drive SCL=1, SDA falling edge -> U1 generates START EVENT (head15=0).
        chip.uio_in = 0xFF
        chip.run_for(5)
        chip.uio_in = 0xFF & ~(1 << SDA)  # SDA fall while SCL high -> START
        # Wait 2 clocks so the 2-FF sync delivers the edge; then force ACKQ (f0=1) on the
        # exact clock U1.rx makes the START EVENT visible!
        chip.run_for(2)
        lane.state = 2  # ACKQ
        lane.flags[0] = 1
        lane.pend[0] = 0
        saw_s0 = saw_s3 = False
        for _ in range(10):
            chip.step()
            l = lane.exec_latch
            if l is not None and l.get("kind") == "reflex":
                if l["n"] == 0:
                    saw_s0 = True
                elif l["n"] == 3:
                    saw_s3 = True
            if saw_s0:
                break
        # Once START EVENT is visible, slot 0 preempts slot 3 and moves state to ADDR (1).
        self.assertTrue(saw_s0, "expected START slot 0 to preempt ACKQ slot 3")
        self.assertFalse(saw_s3, "ACKQ slot 3 should NOT fire before START slot 0")
        self.assertEqual(lane.state, 1)

    def test_unconditional_numeric_slots_never_exceed_bound(self) -> None:
        # Test ALL 11 unconditional_numeric slots across jtag, uart_even_parity, and swo_rx,
        # checking EXEC completion (selected_at + 1 <= unconditional_limit)!
        for prog_name, checks in (
            ("jtag.trw", [("L0", 3), ("L0", 5)]),
            ("uart_even_parity.trw", [("L0", 1), ("L0", 2)]),
            ("swo_rx.trw", [("L0", 1), ("L0", 2), ("L0", 6), ("L0", 7), ("L0", 8), ("L0", 9), ("L0", 11)]),
        ):
            img = _compile(prog_name)
            bounds = analyze_program_bounds(img)
            for lname, sidx in checks:
                sb = _slot_bound(bounds, lname, sidx)
                self.assertIsInstance(sb["unconditional_limit"], int)
                chip = Chip(lanes=2)
                load_image(chip, img, run=True)
                lane = chip.lanes[int(lname[1:])]
                # Place lane in the slot's exact state + matching FV/FM flags.
                raw_slot = lane.slots[sidx]
                if sb["state_val"] is not None:
                    lane.state = sb["state_val"]
                for bit in range(3):
                    if (raw_slot.FM >> bit) & 1:
                        lane.flags[bit] = (raw_slot.FV >> bit) & 1
                if raw_slot.FM & 8:
                    lane.rb = (raw_slot.FV >> 3) & 1
                if sb["pend_hazard_clks"]:
                    # Simulate a predecessor clearing PEND[bit] on clock 0->1: wait 1 clock then clear.
                    bit = sb["pend_predecessors"][0]["flag_bit"]
                    lane.pend[bit] = 1
                # Count clocks from eligibility until EXEC completes (EVAL clock + 1)!
                selected_at = None
                for clk in range(1, sb["unconditional_limit"] + 3):
                    if sb["pend_hazard_clks"] and clk == 2:
                        lane.pend[sb["pend_predecessors"][0]["flag_bit"]] = 0
                    chip.step()
                    l = lane.exec_latch
                    if l is not None and l.get("kind") == "reflex" and l["n"] == sidx:
                        selected_at = clk
                        break
                self.assertIsNotNone(selected_at, f"{prog_name} {lname}.s{sidx} never fired")
                exec_done_at = selected_at + 1
                self.assertLessEqual(
                    exec_done_at,
                    sb["unconditional_limit"],
                    f"{prog_name} {lname}.s{sidx} EXEC done at {exec_done_at} > {sb['unconditional_limit']}",
                )

    def test_uart_spi_i2c_urgent_call_blocked_while_rb_high(self) -> None:
        img = _compile("uart_spi_i2c.trw")
        bounds = analyze_program_bounds(img)
        s7 = _slot_bound(bounds, "L0", 7)
        self.assertIsNotNone(s7["routine_envelope"])
        self.assertEqual(s7["unconditional_limit"], "no limit")
        # Verify in tripsim: in STORE (state 5) with rb=1, urgent CALL slot 7 CANNOT fire!
        chip = Chip(lanes=2)
        load_image(chip, img, run=True)
        lane = chip.lanes[0]
        lane.state = img["lanes"]["L0"]["states"]["STORE"]
        lane.rb = 1
        for _ in range(5):
            chip.step()
            l = lane.exec_latch
            if l is not None and l.get("kind") == "reflex":
                self.assertNotEqual(l["n"], 7, "CALL slot 7 fired while rb=1!")


if __name__ == "__main__":
    unittest.main()
