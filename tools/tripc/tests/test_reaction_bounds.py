"""Unit, negative-control, verifier-tampering, and 137-program tests for Issue #58."""
from __future__ import annotations

import copy
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from tripc import compile_file, compile_text  # noqa: E402
from tripc.reaction import analyze_lane  # noqa: E402
from tripc.reaction_bounds import analyze_program_bounds, report_reaction_bounds  # noqa: E402
from tripc.reaction_bounds_verify import verify_program_bounds  # noqa: E402

PROGRAMS_DIR = ROOT / "programs"


def _compile(path_or_text, *, is_text=False):
    res = compile_text(path_or_text) if is_text else compile_file(path_or_text)
    return res[0] if isinstance(res, tuple) else res


def _slot(bounds, lane: str, idx: int) -> dict:
    return next(s for s in bounds["lanes"][lane] if s["slot"] == idx)


class TestReactionBounds(unittest.TestCase):
    def test_i2c_target_exact_contract(self) -> None:
        img = _compile(PROGRAMS_DIR / "i2c_target.trw")
        b = analyze_program_bounds(img)
        self.assertEqual(verify_program_bounds(img, b), [])

        for idx in (0, 1, 2, 6, 9, 10):
            self.assertEqual(_slot(b, "L0", idx)["comp_slots"], [])

        # Slots 3, 4, 5, 8 have [0, 1] provably as state-exit aborts.
        for idx in (3, 4, 5, 8):
            s = _slot(b, "L0", idx)
            self.assertEqual(s["comp_slots"], [0, 1])
            self.assertEqual(
                [(d["slot"], d["kind"]) for d in s["overlap_disposition"]],
                [(0, "abort_preempts"), (1, "abort_preempts")],
            )
            self.assertEqual(s["trigger_condition"], "conditional_no_abort")
            self.assertEqual(s["unconditional_limit"], "no limit")

        # Slot 3 (ACKQ, f0==1) and slot 4 (ACKQ, f0==0) incur +1 PEND hazard from slot 2 on f0.
        # Ready -> EVAL (1 + 1 PEND) -> EXEC completion (+1) = 3 clocks.
        for idx in (3, 4):
            s = _slot(b, "L0", idx)
            self.assertEqual(s["pend_hazard_clks"], 1)
            self.assertIn({"slot": 2, "flag": "f0", "flag_bit": 0}, s["pend_predecessors"])
            self.assertEqual(s["trigger_to_exec_clks"], 3)

        # Slots 3, 6 share O0 and consume U1.rx -> output_busy_shared + tx_busy_wait + conditional p2p = 8.
        for idx in (3, 6):
            s = _slot(b, "L0", idx)
            self.assertIn("output_busy_shared", s["reason_codes"])
            self.assertIn("consumer_busy_unbounded", s["reason_codes"])
            self.assertIn("tx_busy_wait", s["reason_codes"])
            self.assertEqual(s["pin_to_pin_clks"], 8)
            self.assertTrue(s["pin_to_pin_conditional"])

        # Slot 8 reads HOST_IN via I1 (not a U*.rx pin) -> host_in_wait and p2p = "no limit".
        s8 = _slot(b, "L0", 8)
        self.assertIn("host_in_wait", s8["reason_codes"])
        self.assertIn("output_busy_shared", s8["reason_codes"])
        self.assertIn("tx_busy_wait", s8["reason_codes"])
        self.assertEqual(s8["pin_to_pin_clks"], "no limit")
        self.assertFalse(s8["pin_to_pin_conditional"])

    def test_same_state_reentry_not_marked_abort(self) -> None:
        # Synthetic program where slot 0 re-enters ADDR, the EXACT state slot 1 checks.
        src = """
program same_state_reentry
pin U0: pin_a=ui0 rxmode=shift_rx nbits=8 period=100 idle=1
connect L0.I0 <- U0.rx
lane L0:
    states ADDR
    slot urgent: when I0 is EVENT do MOV none <- I0, deq then ADDR
    slot urgent: when ADDR       do MOV r0 <- r1
"""
        img = _compile(src, is_text=True)
        b = analyze_program_bounds(img)
        self.assertEqual(verify_program_bounds(img, b), [])
        s1 = _slot(b, "L0", 1)
        self.assertEqual(s1["comp_slots"], [0])
        self.assertEqual(s1["overlap_disposition"][0]["kind"], "hp_unbounded_refire")
        self.assertEqual(s1["trigger_to_exec_clks"], "no limit")
        self.assertEqual(s1["unconditional_limit"], "no limit")
        self.assertIn("hp_unbounded_refire", s1["reason_codes"])

    def test_lp_pend_reassert_starvation_is_no_limit(self) -> None:
        # Exact auditor reproducer (ISA §14 L9): slot 2 re-asserts pend[0] while slot 1 waits.
        src = """
program lp_pend_starve
lane L0:
    states S0 S1
    slot urgent: when S0 do AND none <- r0, 1 -> f0 then S1
    slot urgent: when S1, f0 == 1 do MOV r1 <- r0
    slot urgent: when S1 do AND none <- r2, 1 -> f0 then S1
"""
        img = _compile(src, is_text=True)
        b = analyze_program_bounds(img)
        self.assertEqual(verify_program_bounds(img, b), [])
        s1 = _slot(b, "L0", 1)
        self.assertIn("pend_reassert_starvation", s1["reason_codes"])
        self.assertEqual(s1["trigger_to_exec_clks"], "no limit")
        self.assertEqual(s1["unconditional_limit"], "no limit")
        self.assertTrue(any(r["slot"] == 2 and r["flag_bit"] == 0 for r in s1["pend_reassertors"]))

    def test_urgent_call_slot_requires_routine_clearance(self) -> None:
        img = _compile(PROGRAMS_DIR / "uart_spi_i2c.trw")
        b = analyze_program_bounds(img)
        self.assertEqual(verify_program_bounds(img, b), [])
        s7 = _slot(b, "L0", 7)
        self.assertEqual(s7["priority_class"], "urgent")
        self.assertIsNotNone(s7["routine_envelope"])
        self.assertEqual(s7["routine_envelope"]["kind"], "conditional_after_routine")
        self.assertIn("no_abort", s7["routine_envelope"]["assumes"])
        self.assertIn("no_self_modifying_store", s7["routine_envelope"]["assumes"])
        self.assertIn("routine_preempt_wait", s7["reason_codes"])
        self.assertEqual(s7["unconditional_limit"], "no limit")

    def test_verifier_catches_tampered_certificates(self) -> None:
        img = _compile(PROGRAMS_DIR / "i2c_target.trw")
        base = analyze_program_bounds(img)
        self.assertEqual(verify_program_bounds(img, base), [])

        # 1. False numeric unconditional_limit hiding unbounded reason
        t1 = copy.deepcopy(base)
        _slot(t1, "L0", 3)["unconditional_limit"] = 2
        self.assertTrue(any("FALSE numeric unconditional_limit" in e for e in verify_program_bounds(img, t1)))

        # 2. Dropped PEND hazard clock
        t2 = copy.deepcopy(base)
        _slot(t2, "L0", 3)["pend_hazard_clks"] = 0
        self.assertTrue(any("pend_hazard_clks" in e for e in verify_program_bounds(img, t2)))

        # 3. Missing shared-output flag
        t3 = copy.deepcopy(base)
        _slot(t3, "L0", 8)["reason_codes"].remove("output_busy_shared")
        self.assertTrue(any("output_busy_shared" in e for e in verify_program_bounds(img, t3)))

        # 4. Bogus abort_preempts on same-state re-entry
        src = """
program bogus_abort
pin U0: pin_a=ui0 rxmode=shift_rx nbits=8 period=100 idle=1
connect L0.I0 <- U0.rx
lane L0:
    states ADDR
    slot urgent: when I0 is EVENT do MOV none <- I0, deq then ADDR
    slot urgent: when ADDR       do MOV r0 <- r1
"""
        simg = _compile(src, is_text=True)
        sb = analyze_program_bounds(simg)
        _slot(sb, "L0", 1)["overlap_disposition"][0]["kind"] = "abort_preempts"
        self.assertTrue(any("FALSE abort_preempts" in e for e in verify_program_bounds(simg, sb)))

        # 5. Unconditional pin_to_pin_clks
        t5 = copy.deepcopy(base)
        _slot(t5, "L0", 3)["pin_to_pin_conditional"] = False
        self.assertTrue(any("must be marked conditional" in e for e in verify_program_bounds(img, t5)))

        # 6. Auditor reproducer: tampered trigger_to_exec_clks & pin_to_pin_clks
        t6 = copy.deepcopy(base)
        _slot(t6, "L0", 3)["trigger_to_exec_clks"] = 1
        _slot(t6, "L0", 3)["pin_to_pin_clks"] = 7
        errs6 = verify_program_bounds(img, t6)
        self.assertTrue(any("trigger_to_exec_clks" in e for e in errs6))
        self.assertTrue(any("pin_to_pin_clks" in e for e in errs6))

        # 7. Auditor reproducer: stripped reason codes on L0.s8
        t7 = copy.deepcopy(base)
        for rc in ("host_in_wait", "tx_busy_wait", "ext_arrival_unbounded", "eval_phase_wait"):
            _slot(t7, "L0", 8)["reason_codes"].remove(rc)
        self.assertTrue(verify_program_bounds(img, t7))

        # 8. Auditor reproducer: forged summary + injected bogus lane L9
        t8 = copy.deepcopy(base)
        t8["summary"]["urgent"]["unconditional_numeric"] = 999
        t8["lanes"]["L9"] = []
        errs8 = verify_program_bounds(img, t8)
        self.assertTrue(any("lanes keys" in e for e in errs8))
        self.assertTrue(any("summary mismatch" in e for e in errs8))

        # 9. Auditor reproducer: refire_tamper masking no limit as numeric 1
        sb2 = analyze_program_bounds(simg)
        s1 = _slot(sb2, "L0", 1)
        s1["selection_clks"] = 0
        s1["trigger_to_exec_clks"] = 1
        s1["trigger_condition"] = "unconditional_at_eval"
        s1["unconditional_limit"] = 1
        s1["reason_codes"] = []
        self.assertTrue(verify_program_bounds(simg, sb2))

        # 10. Auditor reproducer: uart_spi_i2c L0.s7 tampered trigger_to_exec_clks
        uimg = _compile(PROGRAMS_DIR / "uart_spi_i2c.trw")
        ub = analyze_program_bounds(uimg)
        _slot(ub, "L0", 7)["trigger_to_exec_clks"] = 1
        self.assertTrue(any("trigger_to_exec_clks" in e for e in verify_program_bounds(uimg, ub)))

        # 11. Cosmetic metadata tampering (slot_id, state, input_port, output_port)
        t11 = copy.deepcopy(base)
        _slot(t11, "L0", 8)["slot_id"] = "L0.s99"
        _slot(t11, "L0", 8)["state"] = "IDLE"
        _slot(t11, "L0", 8)["input_port"] = "I0"
        _slot(t11, "L0", 8)["output_port"] = "O1"
        errs11 = verify_program_bounds(img, t11)
        for k in ("slot_id", "state", "input_port", "output_port"):
            self.assertTrue(any(k in e for e in errs11), f"missing {k} check: {errs11}")

    def test_always_pending_pair_matches_verifier(self) -> None:
        # Raw word with SE=0, FM=0 writing f0 unconditionally vs slot 1 checking S0, f0==1.
        from tripsim.asm import reflex
        w0 = reflex(urgent=True, op="AND", dst="none", a="r0", b=1, flag=0)
        w1 = reflex(urgent=True, op="MOV", dst="r1", a="r0", state=0, flags={0: 1})
        img = {
            "program": "always_pend_raw",
            "params": {},
            "pins": {},
            "own": [],
            "connect": [],
            "pin_regs": {},
            "lanes": {"L0": {"slots": [hex(w0), hex(w1)], "k": [0, 0, 0, 0], "regs": [0, 0, 0, 0], "states": {"S0": 0}}},
            "sram": [0] * 32,
            "routines": {},
        }
        b = analyze_program_bounds(img)
        self.assertEqual(verify_program_bounds(img, b), [])
        s1 = _slot(b, "L0", 1)
        self.assertIn("pend_reassert_starvation", s1["reason_codes"])
        self.assertEqual(s1["trigger_to_exec_clks"], "no limit")
        self.assertTrue(any(r["kind"] == "always_pending" and r["slot"] == 0 and r["flag_bit"] == 0 for r in s1["pend_reassertors"]))

    def test_analyze_lane_compatibility_and_report_section(self) -> None:
        img = _compile(PROGRAMS_DIR / "i2c_target.trw")
        words = [int(w, 0) for w in img["lanes"]["L0"]["slots"]]
        rows = analyze_lane(words)
        self.assertEqual(
            set(rows[0].keys()),
            {
                "slot",
                "predicate_possible",
                "competitors_no_routine",
                "competitors_with_issuable_routine",
                "selected_if_ready",
                "selected_if_ready_with_issuable_routine",
            },
        )
        md = "\n".join(report_reaction_bounds(img))
        self.assertIn("## Worst-Case Reaction Bounds", md)
        self.assertIn("### Urgent slots", md)
        self.assertIn("### Non-urgent slots", md)

    def test_all_137_shipped_programs_verified(self) -> None:
        files = sorted(PROGRAMS_DIR.glob("*.trw"))
        self.assertEqual(len(files), 137)
        urgent_total = 0
        non_urgent_total = 0
        for p in files:
            img = _compile(p)
            b = analyze_program_bounds(img)
            errs = verify_program_bounds(img, b)
            self.assertEqual(errs, [], f"{p.name}: {errs}")
            urgent_total += b["summary"]["urgent"]["total"]
            non_urgent_total += b["summary"]["non_urgent"]["total"]
        self.assertEqual(urgent_total, 75)
        self.assertGreater(non_urgent_total, 0)


if __name__ == "__main__":
    unittest.main()
