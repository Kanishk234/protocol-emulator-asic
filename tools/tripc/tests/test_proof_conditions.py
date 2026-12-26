"""The proofs of the pin units hold for programs that keep a few rules (docs/reports/VERIFICATION_CLOSEOUT.md). All ours do.

The compiled registers are checked, as the host writes them. Rules, in 1/256 clocks:
  PERIOD is at least one clock, and two for clock bursts           formal/props/pin_rx_, pin_timed_tx_reference.vh
  a bit is sampled at least one clock after it starts, and within  formal/props/bitsync_rx_, bitsync_clock_reference.vh
  no command comes to a pin unit over a tap                        BUGS #190
"""

import pytest

import tripc
import tripwire_spec as S
from kernels import PROGRAMS

TXMODE = {"level": 0, "shift": 1, "clkgen": 2, "pulse": 3, "bitsync": 4}


def broken_rules(image):
    found = []
    for unit, words in image["pin_regs"].items():
        block = sum(int(word, 16) << 16 * i for i, word in enumerate(words))

        def get(name):
            bit, width, _ = S.PIN_CFG_FIELDS[name]
            return block >> bit & (1 << width) - 1
        period, mode = get("period"), get("txmode")
        if period < (512 if mode == TXMODE["clkgen"] else 256):
            found.append(f"{unit}: PERIOD")
        if mode == TXMODE["bitsync"] and not 256 <= get("sampleofs") < period:
            found.append(f"{unit}: SAMPLEOFS")
    return found + [f"{to}: tap" for to, _, kind, _ in image["connect"] if to.startswith("U") and kind != "blocking"]


@pytest.mark.parametrize("path", sorted(PROGRAMS.glob("*.trw")), ids=lambda p: p.stem)
def test_program_keeps_the_conditions_of_the_proofs(path):
    image, _ = tripc.compile_file(path)
    assert not broken_rules(image)


def test_a_broken_rule_is_seen():
    image, _ = tripc.compile_file(PROGRAMS / "can.trw")
    unit = next(u for u, words in image["pin_regs"].items() if int(words[0], 16) & 7 == TXMODE["bitsync"])
    words = image["pin_regs"][unit]
    image["pin_regs"][unit] = words[:6] + ["0000", "%04x" % (int(words[7], 16) & 0xFF00)] + words[8:]    # SAMPLEOFS = 0
    image["connect"].append([f"{unit}.tx", "L0.O0", "tap", 15])
    assert broken_rules(image) == [f"{unit}: SAMPLEOFS", f"{unit}.tx: tap"]
    image["pin_regs"][unit] = words[:4] + ["00ff", "%04x" % (int(words[5], 16) & 0xFF00)] + words[6:]    # PERIOD below 1
    assert f"{unit}: PERIOD" in broken_rules(image)
