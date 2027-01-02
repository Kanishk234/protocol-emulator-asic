"""Issue #61: Independent external judges for 4 of 7 second-draw protocols on Verilator RTL.

Covers:
1. `sbus`        — upstream libsigrokdecode `sbus_futaba` stacked on `uart` (VCD wire level)
2. `cjtag`       — upstream libsigrokdecode `cjtag` (OScan1 `TCKC`/`TMSC` VCD wire level)
3. `dynamixel_2` — 2-stage `sigrok-cli -P uart` + official ROBOTIS `dynamixel-sdk==4.1.0`
4. `profibus_dp` — 2-stage `sigrok-cli -P uart` + upstream `pyprofibus==1.13`

The other 3 second-draw passes (`i3c_sdr`, `swo`, `espi`) remain explicitly labeled
"own test only" in `docs/reports/RANDOM_DRAW.md`.

Every judge runs with `required=True` (never silently skipped) and includes deliberate
mutant negative controls proving the external judge catches real faults.
"""

import pathlib
import sys

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Timer, ValueChange
from cocotb.utils import get_sim_time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "test_internal" / "issue61"))

from chiplib import TAGS, load, start  # noqa: E402
from external_judges import (  # noqa: E402
    build_dynamixel2_tx,
    decode_sbus_strict,
    decode_uart_stage1_strict,
    judge_dynamixel2_rx,
    judge_profibus_sd1,
    parse_cjtag_idcodes,
)
from sigrok_support import decode as decode_required  # noqa: E402
from test_random_draw import (  # noqa: E402
    Bus,
    CJTAGTarget,
    host_in_step,
    profibus_line,
    sbus_frame,
    sbus_line,
)

DATA, EVENT, ERR = TAGS["DATA"], TAGS["EVENT"], TAGS["ERR"]

# Official ROBOTIS e-Manual Protocol 2.0 packets:
DXL_PING_ID1 = bytes.fromhex("FF FF FD 00 01 03 00 01 19 4E")
DXL_STATUS_ID1_XM430 = bytes.fromhex("FF FF FD 00 01 07 00 55 00 06 04 26 65 5D")

# Round-trip-verified 25-byte SBUS frame (no single pinned upstream capture URL;
# decoded directly by vendored upstream libsigrokdecode `sbus_futaba` in CI):
SBUS_VEC = bytes.fromhex(
    "0F 01 04 20 00 FF 07 40 00 02 10 80 2C 64 21 0B 59 08 40 00 02 10 80 00 00"
)
SBUS_VEC_CHANNELS = [
    1025, 1024, 1024, 1023,
    1024, 1024, 1024, 1024,
    1068, 1068, 1068, 1068,
    1024, 1024, 1024, 1024,
]


def _write_vcd(path, transitions, end_ns, signals, unit_ns=20):
    """Write a VCD from `(time_ns, bitmask)` transitions.

    `signals` maps signal name -> bit index in bitmask.
    """
    ids = {name: chr(33 + i) for i, name in enumerate(signals)}
    lines = [
        f"$timescale {unit_ns} ns $end",
        "$scope module chip $end",
    ]
    lines += [f"$var wire 1 {ids[n]} {n} $end" for n in signals]
    lines += ["$upscope $end", "$enddefinitions $end"]
    t0 = transitions[0][0]
    last_tick = -1
    for t_ns, val in transitions + [(end_ns, transitions[-1][1])]:
        tick = round((t_ns - t0) / unit_ns)
        if tick <= last_tick:
            tick = last_tick + 1
        last_tick = tick
        lines.append(f"#{tick}")
        for name, bit in signals.items():
            lines.append(f"{(val >> bit) & 1}{ids[name]}")
    out = pathlib.Path(path)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


async def _drive_and_record_ui0(p, frames, bit_ns, idle_level, pre_ns, post_ns):
    """Drive `ui0` async serial bits and return `(transitions, end_ns)`."""
    t0 = get_sim_time("ns")
    log = [(t0, idle_level)]
    p.set_ui(0, idle_level)
    await Timer(pre_ns, unit="ns")
    for frame in frames:
        for level in frame:
            p.set_ui(0, level)
            log.append((get_sim_time("ns"), level))
            await Timer(round(bit_ns, 1), unit="ns", round_mode="round")
    p.set_ui(0, idle_level)
    log.append((get_sim_time("ns"), idle_level))
    await Timer(post_ns, unit="ns")
    return log, get_sim_time("ns")


def _record_uo0(dut):
    log = [(get_sim_time("ns"), int(dut.uo_out.value) & 1)]

    async def _watch():
        while True:
            await ValueChange(dut.uo_out)
            lvl = int(dut.uo_out.value) & 1
            if lvl != log[-1][1]:
                log.append((get_sim_time("ns"), lvl))

    return log, cocotb.start_soon(_watch())


def _record_bus(bus):
    log = [(get_sim_time("ns"), bus.level)]

    async def _watch():
        while True:
            await ValueChange(bus.dut.uio_in)
            lvl = bus.level
            if lvl != log[-1][1]:
                log.append((get_sim_time("ns"), lvl))

    return log, cocotb.start_soon(_watch())


# ---------------------------------------------------------------- 1. sbus (sbus_futaba)

@cocotb.test()
async def i61_sbus_external_judge(dut):
    """Verify `sbus_rx.trw` agrees with upstream libsigrokdecode `sbus_futaba` + mutants."""
    p = await start(dut)
    await load(p, "sbus_rx")
    await Timer(3, unit="ms")

    frames = [
        (SBUS_VEC, SBUS_VEC_CHANNELS, 0x00),
        (sbus_frame([2047, 0] * 8, 0x0F), [2047, 0] * 8, 0x0F),
        (sbus_frame([1 << (i % 11) for i in range(16)], 0x08), [1 << (i % 11) for i in range(16)], 0x08),
    ]
    for idx, (raw, want_ch, want_flags) in enumerate(frames):
        lines = [sbus_line(b) for b in raw]
        log, end_ns = await _drive_and_record_ui0(p, lines, 10000, idle_level=0, pre_ns=500_000, post_ns=3_000_000)
        chip_out = await host_in_step(p, 17)
        assert chip_out == [(DATA, c) for c in want_ch] + [(EVENT, want_flags)]

        vcd = _write_vcd(f"i61_sbus_good_{idx}.vcd", log, end_ns, {"DATA": 0}, unit_ns=1000)
        dec = decode_sbus_strict(
            lambda v, d, a, required=True: decode_required(v, d, a, required=required),
            vcd,
        )
        assert dec["warnings"] == [], dec
        assert dec["headers"] == [0x0F], dec
        assert dec["footers"] == [0x00], dec
        assert dec["channels"] == want_ch, dec
        assert dec["digital"] == [want_flags & 1, (want_flags >> 1) & 1], dec
        assert dec["framelost"] == [(want_flags >> 2) & 1], dec
        assert dec["failsafe"] == [(want_flags >> 3) & 1], dec

    # Negative controls: bad parity, bad header, bad footer must trigger warning in sbus_futaba AND chip drop
    good = frames[0][0]
    mutants = [
        ("bad_parity", [sbus_line(b) for b in good], (7, 4), False),
        ("bad_header", [sbus_line(b) for b in (b"\x0E" + good[1:])], None, False),
        ("bad_footer", [sbus_line(b) for b in (good[:-1] + b"\x01")], None, False),
        ("inverted_polarity", [[1 - x for x in sbus_line(b)] for b in good], None, True),
    ]
    for name, lines, spoil, invert_idle in mutants:
        if spoil:
            lines[spoil[0]][spoil[1]] ^= 1
        idle = 1 if invert_idle else 0
        log, end_ns = await _drive_and_record_ui0(p, lines, 10000, idle_level=idle, pre_ns=500_000, post_ns=3_000_000)
        assert await p.pop() is None, f"chip accepted mutant {name}"
        vcd = _write_vcd(f"i61_sbus_mutant_{name}.vcd", log, end_ns, {"DATA": 0}, unit_ns=1000)
        dec = decode_sbus_strict(
            lambda v, d, a, required=True: decode_required(v, d, a, required=required),
            vcd,
        )
        assert dec["warnings"] or dec["headers"] != [0x0F] or dec["footers"] != [0x00] or len(dec["channels"]) != 16, (
            f"sbus_futaba failed to flag mutant {name}: {dec}"
        )


# ---------------------------------------------------------------- 2. dynamixel_2 (uart + dynamixel-sdk)

@cocotb.test()
async def i61_dynamixel2_external_judge(dut):
    """Verify `dynamixel2_ping.trw` with 2-stage sigrok UART + official ROBOTIS dynamixel-sdk."""
    p = await start(dut, uio=1)
    bus = Bus(dut)
    await load(p, "dynamixel2_ping")
    await Timer(5, unit="us")

    assert build_dynamixel2_tx(1, 0x01) == DXL_PING_ID1
    pkt_ref, res_ref, err_ref = judge_dynamixel2_rx(DXL_STATUS_ID1_XM430)
    assert res_ref == 0 and err_ref == 0 and bytes(pkt_ref) == DXL_STATUS_ID1_XM430

    # Stage 1+2 on TX (chip Ping on uio0)
    tx_log, tx_task = _record_bus(bus)
    await p.push(1)
    await Timer(115, unit="us")
    tx_task.cancel()
    tx_vcd = _write_vcd("i61_dxl_tx.vcd", tx_log, get_sim_time("ns"), {"WIRE": 0}, unit_ns=20)
    tx_bytes = decode_uart_stage1_strict(
        decode_required,
        tx_vcd,
        "uart:rx=WIRE:baudrate=1000000:data_bits=8:parity=none:stop_bits=1",
    )
    assert tx_bytes == DXL_PING_ID1, tx_bytes.hex()

    # Drive official ROBOTIS e-Manual Status packet onto uio0 and record for Stage 1+2
    rx_log = [(get_sim_time("ns"), bus.level)]
    for b in DXL_STATUS_ID1_XM430:
        for lvl in [0] + [(b >> i) & 1 for i in range(8)] + [1]:
            bus.drive(lvl)
            rx_log.append((get_sim_time("ns"), bus.level))
            await Timer(1000, unit="ns")
    bus.drive(None)
    rx_log.append((get_sim_time("ns"), bus.level))
    await Timer(200, unit="us")

    assert await host_in_step(p, 4) == [(DATA, 1), (DATA, 0), (DATA, 0x0406), (DATA, 0x26)]

    rx_vcd = _write_vcd("i61_dxl_rx.vcd", rx_log, get_sim_time("ns"), {"WIRE": 0}, unit_ns=20)
    rx_bytes = decode_uart_stage1_strict(
        decode_required,
        rx_vcd,
        "uart:rx=WIRE:baudrate=1000000:data_bits=8:parity=none:stop_bits=1",
    )
    assert rx_bytes == DXL_STATUS_ID1_XM430
    pkt_sdk, res_sdk, err_sdk = judge_dynamixel2_rx(rx_bytes)
    assert res_sdk == 0 and err_sdk == 0 and bytes(pkt_sdk) == DXL_STATUS_ID1_XM430

    # Negative controls: 1-bit CRC flip & payload flip caught by BOTH chip and official SDK
    for name, idx in (("bad_crc", 13), ("bad_payload", 9)):
        bad = bytearray(DXL_STATUS_ID1_XM430)
        bad[idx] ^= 0x01
        await p.push(1)
        await Timer(115, unit="us")
        bad_log = [(get_sim_time("ns"), bus.level)]
        for b in bad:
            for lvl in [0] + [(b >> i) & 1 for i in range(8)] + [1]:
                bus.drive(lvl)
                bad_log.append((get_sim_time("ns"), bus.level))
                await Timer(1000, unit="ns")
        bus.drive(None)
        bad_log.append((get_sim_time("ns"), bus.level))
        await Timer(400, unit="us")
        assert await p.pop() == (ERR, 1), f"chip accepted mutant {name}"
        bad_vcd = _write_vcd(f"i61_dxl_mutant_{name}.vcd", bad_log, get_sim_time("ns"), {"WIRE": 0}, unit_ns=20)
        bad_bytes = decode_uart_stage1_strict(
            decode_required,
            bad_vcd,
            "uart:rx=WIRE:baudrate=1000000:data_bits=8:parity=none:stop_bits=1",
        )
        _, bad_res, _ = judge_dynamixel2_rx(bad_bytes)
        assert bad_res != 0, f"dynamixel-sdk failed to reject mutant {name}"
    assert not bus.fights


# ---------------------------------------------------------------- 3. profibus_dp (uart + pyprofibus)

@cocotb.test()
async def i61_profibus_external_judge(dut):
    """Verify `profibus_status.trw` with 2-stage sigrok UART (8E1) + upstream pyprofibus."""
    from pyprofibus.fdl import FdlError, FdlTelegram_FdlStat_Con, FdlTelegram_FdlStat_Req

    p = await start(dut, ui=1)
    await load(p, "profibus_status")
    bit_ns = 2000 / 3
    await Timer(50, unit="us")

    for master in (2, 1, 126):
        req = bytes(FdlTelegram_FdlStat_Req(da=5, sa=master).getRawData())
        want_con = bytes(FdlTelegram_FdlStat_Con(da=master, sa=5).getRawData())
        tx_log, tx_task = _record_uo0(dut)
        await _drive_and_record_ui0(p, [profibus_line(b) for b in req], bit_ns, idle_level=1, pre_ns=5_000, post_ns=110_000)
        tx_task.cancel()
        assert await p.pop() == (DATA, master)

        tx_vcd = _write_vcd(f"i61_profibus_tx_{master}.vcd", tx_log, get_sim_time("ns"), {"WIRE": 0}, unit_ns=20)
        tx_bytes = decode_uart_stage1_strict(
            decode_required,
            tx_vcd,
            "uart:rx=WIRE:baudrate=1500000:data_bits=8:parity=even:stop_bits=1",
        )
        assert tx_bytes == want_con, (master, tx_bytes.hex(), want_con.hex())
        tel = judge_profibus_sd1(tx_bytes)
        assert (tel.da, tel.sa, tel.fc) == (master, 5, 0x00)

    # Negative controls: bad FCS, bad ED, and flipped even-parity bit
    good = bytes(FdlTelegram_FdlStat_Req(da=5, sa=2).getRawData())
    for name, raw, spoil in (
        ("bad_fcs", good[:4] + bytes([good[4] ^ 0x01]) + good[5:], None),
        ("bad_ed", good[:5] + b"\x17", None),
        ("bad_parity", good, (2, 3)),
    ):
        lines = [profibus_line(b) for b in raw]
        if spoil:
            lines[spoil[0]][spoil[1]] ^= 1
        rx_log, end_ns = await _drive_and_record_ui0(p, lines, bit_ns, idle_level=1, pre_ns=5_000, post_ns=110_000)
        assert await p.pop() is None, f"chip answered mutant {name}"
        vcd = _write_vcd(f"i61_profibus_mutant_{name}.vcd", rx_log, end_ns, {"WIRE": 0}, unit_ns=20)
        if name == "bad_parity":
            try:
                decode_uart_stage1_strict(
                    decode_required,
                    vcd,
                    "uart:rx=WIRE:baudrate=1500000:data_bits=8:parity=even:stop_bits=1",
                )
            except AssertionError:
                pass
            else:
                raise AssertionError("sigrok UART failed to flag bad parity mutant")
        else:
            bad_bytes = decode_uart_stage1_strict(
                decode_required,
                vcd,
                "uart:rx=WIRE:baudrate=1500000:data_bits=8:parity=even:stop_bits=1",
            )
            try:
                judge_profibus_sd1(bad_bytes)
            except (FdlError, IndexError, ValueError):
                pass
            else:
                raise AssertionError(f"pyprofibus failed to reject mutant {name}")


# ---------------------------------------------------------------- 4. cjtag (libsigrokdecode cjtag)

@cocotb.test()
@cocotb.parametrize(check=[0, 4])
async def i61_cjtag_external_judge(dut, check):
    """Verify `cjtag_idcode.trw` OScan1 IDCODE capture against upstream libsigrokdecode `cjtag`."""
    p = await start(dut, uio=1)
    bus = Bus(dut)
    await load(p, "cjtag_idcode", CHECK=check)
    idcode = 0x4BA00477
    target = CJTAGTarget(dut, bus, idcode)

    samples = [(get_sim_time("ns"), (int(dut.uo_out.value) & 1) | ((bus.level & 1) << 1))]

    async def _watch_signal(sig):
        while True:
            await ValueChange(sig)
            v = (int(dut.uo_out.value) & 1) | ((bus.level & 1) << 1)
            if v != samples[-1][1]:
                samples.append((get_sim_time("ns"), v))

    # Record exact TCKC rising edges during real SHIFT-DR (after CAPTURE-DR) so the mutant
    # flips a single TDO-phase sample while leaving nTDI/TMS completely intact.
    tdo_edge_times = []
    saw_cdr = [False]
    orig_rise = target.rise

    def _recording_rise():
        if target.online == "oscan1" and target.state == "cdr":
            saw_cdr[0] = True
        if saw_cdr[0] and target.online == "oscan1" and target.state == "shdr" and target.phase == 2:
            tdo_edge_times.append(get_sim_time("ns"))
        orig_rise()

    target.rise = _recording_rise

    t1 = cocotb.start_soon(_watch_signal(dut.uo_out))
    t2 = cocotb.start_soon(_watch_signal(dut.uio_in))
    await p.push(0, EVENT)
    await Timer(300, unit="us")
    t1.cancel()
    t2.cancel()

    assert await host_in_step(p, 2) == [(DATA, idcode & 0xFFFF), (DATA, idcode >> 16)]
    assert target.log == [10, 6, check << 8 | 0x8C], target.log
    assert not bus.fights

    vcd = _write_vcd(f"i61_cjtag_check{check}.vcd", samples, get_sim_time("ns"), {"TCKC": 0, "TMSC": 1}, unit_ns=20)
    out = decode_required(vcd, "cjtag:tckc=TCKC:tmsc=TMSC", required=True)
    seen_oscan1, dr_tdo = parse_cjtag_idcodes(out)
    dut._log.info(f"cjtag check={check}: seen_oscan1={seen_oscan1}, dr_tdo={dr_tdo}")
    assert seen_oscan1, f"libsigrokdecode cjtag did not enter OSCAN1:\n{out[:1200]}"
    assert any(val == idcode and width == 32 for _, val, width in dr_tdo), (
        f"libsigrokdecode cjtag DR TDO mismatch for 0x{idcode:08x}: {dr_tdo}\n{out[-1200:]}"
    )

    # Negative control: invert TMSC only across a single TDO-phase rising edge inside SHIFT-DR
    # (leaving nTDI and TMS untouched) and confirm `cjtag` stays in OSCAN1, emits a full 32-bit
    # DR TDO word, and differs from `idcode` by exactly 1 bit.
    assert len(tdo_edge_times) == 32, f"Expected 32 SHIFT-DR TDO edges, got {len(tdo_edge_times)}"
    target_t = tdo_edge_times[16]
    fall_after = next(t for t, v in samples if t > target_t and (v & 1) == 0)
    before = [v for t, v in samples if t < target_t][-1]
    mut = [(t, v ^ 2) if (target_t - 20 <= t < fall_after) else (t, v) for t, v in samples]
    if not any(t == target_t - 20 for t, _ in mut):
        mut.append((target_t - 20, before ^ 2))
    mut = sorted(mut, key=lambda x: x[0])
    mut_vcd = _write_vcd(f"i61_cjtag_mutant_check{check}.vcd", mut, get_sim_time("ns"), {"TCKC": 0, "TMSC": 1}, unit_ns=20)
    mut_out = decode_required(mut_vcd, "cjtag:tckc=TCKC:tmsc=TMSC", required=True)
    mut_seen_oscan1, mut_tdo = parse_cjtag_idcodes(mut_out)
    assert mut_seen_oscan1, "cjtag mutant unexpectedly broke OSCAN1 entry"
    assert len(mut_tdo) == 1 and mut_tdo[0][2] == 32, f"cjtag mutant should still emit 32-bit DR TDO: {mut_tdo}"
    flipped = mut_tdo[0][1] ^ idcode
    assert bin(flipped).count("1") == 1, (
        f"Expected single-bit TDO flip, got got=0x{mut_tdo[0][1]:08x} vs want=0x{idcode:08x} (xor=0x{flipped:08x})"
    )
