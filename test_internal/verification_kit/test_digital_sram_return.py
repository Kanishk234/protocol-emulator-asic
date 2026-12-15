"""Opt-in Tiny Tapeout top-level host-SPI SRAM transaction scoreboard."""
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test_internal/chip"))
from chiplib import HM, TAGS, start, tripc  # noqa: E402
from host import load_sequence  # noqa: E402

# Two adjacent initialized scratch addresses outside the compiled routine image.
ADDRESS = 0x1E0
SRAM = HM["sram"] + ADDRESS
DATA, CTRL, EVENT, ERR = (TAGS[t] for t in ("DATA", "CTRL", "EVENT", "ERR"))
FIRMWARE = """
program digital_sram_return
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O1

lane L0:
    states IDLE STORE READ_A READ_B
    slot: when IDLE, rb == 0, I0 is DATA  do MOV r0 <- I0, deq   then STORE
    slot: when IDLE, rb == 0, I0 is CTRL  do MOV none <- I0, deq then READ_A
    slot: when IDLE, rb == 0, I0 is EVENT do MOV none <- I0, deq then READ_B
    slot: when IDLE, rb == 0, I0 is ERR   do MOV none <- I0, deq
    slot: when STORE, rb == 0             do CALL store_a then IDLE
    slot: when READ_A, rb == 0            do CALL read_a  then IDLE
    slot: when READ_B, rb == 0            do CALL read_b  then IDLE

routine store_a:
    load16 r2, 0x1E0
    st r0, r2, 0
    load16 r0, 0x00FF
    load16 r3, 0x5A10
    out O1, r3, EVENT
    ret

routine read_a:
    load16 r2, 0x1E0
    load16 r1, 0x0111
    ld r1, r2, 0
    out O1, r1, DATA
    ret

routine read_b:
    load16 r2, 0x1E0
    load16 r1, 0x0222
    ld r1, r2, 1
    out O1, r1, DATA
    ret
"""


async def load_fixture(pins, seeds, *, suppress_write=False):
    code = FIRMWARE.replace("    st r0, r2, 0", "    nop") if suppress_write else FIRMWARE
    image, _ = tripc.compile_text(code)
    assert 32 <= len(image["sram"]) < ADDRESS, "routine image overlaps scratch"
    for address, words in load_sequence(image, run=False):
        await pins.write(address, words)
    # Do not assume any reset SRAM contents. The host explicitly initializes both words.
    await pins.write(SRAM, seeds)
    await check_words(pins, seeds, "HOST_INIT")
    await pins.write(HM["run"], [1])
    assert await pins.read(HM["run"]) == [0x8001], "lane0 run/live status missing"


async def check_words(pins, expected, label):
    actual = await pins.read(SRAM, 2)
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected!r}, observed {actual!r}")


async def expect(pins, tag, payload):
    for _ in range(5):
        token = await pins.pop()
        if token is not None:
            assert token == (tag, payload), f"HOST_OUT expected {(tag, payload)!r}, observed {token!r}"
            return
    raise AssertionError("HOST_OUT response timeout")


async def quiet(pins):
    for _ in range(3):
        assert await pins.pop() is None, "unexpected/stale HOST_OUT token"


async def read_lane(pins, selector, payload, distracting=0xD00D):
    await pins.push(distracting, selector, tries=4)
    await expect(pins, DATA, payload)
    await quiet(pins)


@cocotb.test()
async def test_top_sram_write_read_return(dut):
    """DATA writes scratch through lane ST; an independent tagged command reads via LD."""
    for index, (seeds, writes, override) in enumerate((
        ([0x1357, 0x2468], [0xA5C3, 0x0000, 0xFFFF], [0x369C, 0xBEEF]),
        ([0xC9A2, 0x17E5], [0x8001, 0x005A], [0x42A1, 0x5CC3]),
    )):
        pins = await start(dut, clock=index == 0)
        assert await pins.read(HM["run"]) == [0], "lane run enable not reset"
        await quiet(pins)
        await load_fixture(pins, seeds)
        await read_lane(pins, CTRL, seeds[0])
        await read_lane(pins, EVENT, seeds[1])
        for value in writes:
            await pins.push(value, DATA, tries=4)
            await expect(pins, EVENT, 0x5A10)
            await quiet(pins)
            await check_words(pins, [value, seeds[1]], "POST_LANE_STORE")
            await read_lane(pins, CTRL, value)
            await read_lane(pins, EVENT, seeds[1])

        # The lane must observe a host override after the previous lane return;
        # its saved write payload, poison register and latest input are different.
        await pins.write(SRAM, override)
        await check_words(pins, [writes[-1], seeds[1]], "ACTIVE_HOST_WRITE_REJECTED")
        await pins.write(HM["run"], [0])
        assert await pins.read(HM["run"]) == [0x8000], "halt must preserve sticky live status"
        await pins.write(SRAM, override)
        await check_words(pins, override, "HALTED_HOST_OVERRIDE")
        await pins.write(HM["run"], [1])
        assert await pins.read(HM["run"]) == [0x8001], "lane0 run/live status missing"
        await pins.push(0xF190, ERR, tries=4)
        await ClockCycles(dut.clk, 32)
        assert await pins.poll() & 0x4000, "ignored ERR was not drained"
        await quiet(pins)
        await check_words(pins, override, "IGNORED_EVENT_NO_SIDE_EFFECT")
        await read_lane(pins, CTRL, override[0])
        await read_lane(pins, EVENT, override[1])
        dut._log.info("SRAM top positive reset_epoch=%d exact_lane_stores=%d two_word_host_override=checked",
                      index + 1, len(writes))
        if index == 0:
            # Leave the next routine's completion genuinely queued before reset.
            # One status word does not consume HOST_OUT (consumption needs data).
            await pins.push(0x6BB2, DATA, tries=4)
            await ClockCycles(dut.clk, 128)
            [before_reset] = await pins.read(HM["host_status"])
            assert before_reset & 0x8000 and before_reset & 3 == EVENT, "missing pending completion before reset"
            dut._log.info("SRAM top boundary: pending completion before reset, then status empty in next epoch")


@cocotb.test()
async def test_top_sram_write_suppressed_control(dut):
    """A firmware-only removed ST still emits completion; scoreboard must reject."""
    pins = await start(dut)
    seeds = [0x192A, 0x374B]
    await load_fixture(pins, seeds, suppress_write=True)
    await pins.push(0xAC35, DATA, tries=4)
    await expect(pins, EVENT, 0x5A10)
    await quiet(pins)
    try:
        await check_words(pins, [0xAC35, seeds[1]], "POST_LANE_STORE")
    except AssertionError as exc:
        assert str(exc) == f"POST_LANE_STORE: expected {[0xAC35, seeds[1]]!r}, observed {seeds!r}"
        dut._log.info("SRAM top negative control: completion alone rejected; unchanged initialized word detected")
    else:
        raise AssertionError("suppressed-write control falsely passed")
    await read_lane(pins, CTRL, seeds[0])
    await read_lane(pins, EVENT, seeds[1])
