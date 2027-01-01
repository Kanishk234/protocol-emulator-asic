"""Issue #29 multi-offset 3-protocol load benchmark (zero RTL edits).

Modes (via env var I29_MODE):
  d1       : uart_spi_i2c_d1.trw   + IRQ-gated 6-byte direct HOST_OUT (401 clks/word, unpacked 1B/word)
  d2       : uart_spi_i2c_fast.trw + stock chiplib poll()             (529 clks/tok, 2B/word SPI pack)
  d3       : uart_spi_i2c_fast.trw + IRQ-gated CS-tightened poll()    (522 clks/tok, 2B/word SPI pack)
  d4       : uart_spi_i2c_ring.trw + stock chiplib poll()             (529 clks/tok, 2B pack + 32W ring + DRR)
  d4_tight : uart_spi_i2c_ring.trw + IRQ-gated CS-tightened poll()    (522 clks/tok, 2B pack + 32W ring + DRR)
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "test_internal" / "chip"))

import metrics as M  # noqa: E402
from chiplib import CSN, H, HM, MISO, MOSI, SCK, TAGS, Wire, frame_read, load, start  # noqa: E402
from protomodels import uart  # noqa: E402
from protomodels.i2c import I2CController  # noqa: E402
from protomodels.spi import SPIController  # noqa: E402

DATA, CTRL, EVENT, ERR = (TAGS[n] for n in ("DATA", "CTRL", "EVENT", "ERR"))
CPB = 50_000_000 / 115_200
ADDR = 0x50
IRQ_BIT = 6  # uo_out[6] = IRQ (trw_chip.v)


async def _xfer_tight(p, data: bytes, t_hold: int = 1, t_high: int = 4) -> bytes:
    """SPI host transfer honoring H=4 (SCK=clk/8) with tighter CS_n inter-frame gap."""
    d = p.d
    await FallingEdge(d.clk)
    p.set_ui(CSN, 0)
    await ClockCycles(d.clk, H, rising=False)
    reply = []
    for byte in data:
        r = 0
        for i in range(7, -1, -1):
            p.set_ui(MOSI, byte >> i & 1)
            await ClockCycles(d.clk, H, rising=False)
            v = d.uo_out.value
            assert v.is_resolvable, f"uo_out has X/Z: {v}"
            r = r << 1 | (int(v) >> MISO & 1)
            p.set_ui(SCK, 1)
            await ClockCycles(d.clk, H, rising=False)
            p.set_ui(SCK, 0)
        reply.append(r)
    await ClockCycles(d.clk, t_hold, rising=False)
    p.set_ui(CSN, 1)
    await ClockCycles(d.clk, t_high, rising=False)
    return bytes(reply)


def _parse_rates(mode: str) -> list[tuple[str, int]]:
    raw = os.environ.get("I29_RATES", "").strip()
    if raw:
        return [(a.strip(), int(b.strip())) for a, b in (item.split(":") for item in raw.split(","))]
    if mode == "d1":
        return [("417k", 60), ("556k", 45), ("625k", 40), ("781k", 32)]
    if mode == "d4":
        return [("417k", 60), ("556k", 45), ("625k", 40), ("781k", 32)]
    if mode == "d4_tight":
        return [("556k", 45), ("625k", 40), ("781k", 32)]
    return [("417k", 60), ("556k", 45), ("625k", 40), ("781k", 32), ("1042k", 24), ("1250k", 20)]


def _parse_offsets() -> list[int]:
    raw = os.environ.get("I29_OFFSETS", "").strip()
    return [int(x.strip()) for x in raw.split(",") if x.strip()] if raw else list(M.DEFAULT_OFFSETS_CLK)


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _proto_summary(offered, rx, offered_ts, rx_ts) -> dict:
    m = M.match_forward_scan(offered, rx, offered_ts, rx_ts)
    lats = list(m["latencies_by_offered_idx"].values())
    cons = M.conservation_check(len(offered), len(rx), m["dropped_count"], m["tail_unmatched_count"])
    return {
        "offered": len(offered),
        "rx": len(rx),
        "matched": m["matched"],
        "dropped_count": m["dropped_count"],
        "tail_unmatched_count": m["tail_unmatched_count"],
        "unmatched_rx_count": m["unmatched_rx_count"],
        "in_order_ok": m["in_order_ok"],
        "ambiguous_match_count": m["ambiguous_match_count"],
        "conservation": cons,
        "latency_all": M.percentiles(lats),
    }


async def _run_one(dut, mode: str, rname: str, spi_half: int, offset_clk: int, spi_n: int, odd_tail: bool, *, is_first: bool) -> dict:
    if mode == "d1":
        prog = "uart_spi_i2c_d1"
    elif mode in ("d4", "d4_tight"):
        prog = "uart_spi_i2c_ring"
    else:
        prog = "uart_spi_i2c_fast"
    n_spi = spi_n + (1 if odd_tail else 0)
    spi_in = [M.non_repeating_byte(i, salt=17) for i in range(n_spi)]
    if n_spi >= 4:
        # Stress 0x00-safe flag logic on every run!
        spi_in[0], spi_in[1], spi_in[2], spi_in[3] = 0x00, 0x00, 0xFF, 0x00
    spi_clks_total = n_spi * 16 * spi_half + offset_clk + 6000
    uart_n = max(8, math.ceil(spi_clks_total / (10.0 * CPB)))
    uart_in = [M.non_repeating_byte(i, salt=73) for i in range(uart_n)]
    i2c_chunk = 8
    i2c_txns = max(4, math.ceil(spi_clks_total / (500 * 9 * (i2c_chunk + 1) + 1200)))
    i2c_blocks = [
        [M.non_repeating_byte(k * i2c_chunk + b, salt=149) for b in range(i2c_chunk)]
        for k in range(i2c_txns)
    ]
    i2c_in = [b for blk in i2c_blocks for b in blk]
    i2c_wait = 1000 + ((offset_clk * 3) % 1000)

    p = await start(dut, ui=(1 << 2) | 1, uio=0xFF, clock=is_first)
    await load(p, prog, run=False, ADDR=ADDR)
    xz_errors = sum(
        1 for sig in ("uo_out", "uio_out", "uio_oe")
        if any(ch in str(getattr(dut, sig).value).lower() for ch in ("x", "z"))
    )

    line = uart.encode(uart_in, CPB, idle_bits=6)
    uart_start_clk = offset_clk
    spi = SPIController(half=spi_half, gap=1000 + offset_clk, tcss=max(spi_half, 100))
    spi.transfer(spi_in)
    i2c = I2CController(clocks_per_bit=500)
    i2c.idle(i2c_wait)
    for blk in i2c_blocks:
        i2c.write(ADDR, blk)
        i2c.idle(200)

    t = 0
    prev_sck, prev_cs, spi_bit_cnt = 0, 1, 0
    spi_offered_ts: list[int] = []
    uart_offered_ts = [uart_start_clk + round((6 + (i + 1) * 10) * CPB) for i in range(len(uart_in))]
    prev_scl, prev_sda = 1, 1
    i2c_in_frame = i2c_addr_done = False
    i2c_bit_cnt = 0
    i2c_offered_ts: list[int] = []
    i2c_ack_fall_t: int | None = None
    i2c_ack_lat_samples: list[int] = []

    def env(uo, uout, uoe, bus):
        nonlocal t, prev_sck, prev_cs, spi_bit_cnt, prev_scl, prev_sda
        nonlocal i2c_in_frame, i2c_addr_done, i2c_bit_cnt, i2c_ack_fall_t
        rx = line[t - uart_start_clk] if uart_start_clk <= t < uart_start_clk + len(line) else 1
        sck, mosi, cs = spi.step((bus >> 2) & 1)
        scl_bus, sda_bus = (bus >> 1) & 1, bus & 1
        scl, sda = i2c.step(scl_bus, sda_bus)
        if cs == 0 and prev_cs == 1:
            spi_bit_cnt = 0
        if cs == 0 and sck == 1 and prev_sck == 0:
            spi_bit_cnt += 1
            if spi_bit_cnt == 8:
                spi_bit_cnt = 0
                if len(spi_offered_ts) < len(spi_in):
                    spi_offered_ts.append(t)
        prev_sck, prev_cs = sck, cs
        if prev_scl == 1 and scl_bus == 1 and prev_sda == 1 and sda_bus == 0:
            i2c_in_frame, i2c_addr_done, i2c_bit_cnt, i2c_ack_fall_t = True, False, 0, None
        elif prev_scl == 1 and scl_bus == 1 and prev_sda == 0 and sda_bus == 1:
            i2c_in_frame, i2c_addr_done, i2c_bit_cnt, i2c_ack_fall_t = False, False, 0, None
        elif i2c_in_frame:
            if scl_bus == 1 and prev_scl == 0:
                i2c_bit_cnt += 1
                if i2c_bit_cnt == 8 and i2c_addr_done and len(i2c_offered_ts) < len(i2c_in):
                    i2c_offered_ts.append(t)
                elif i2c_bit_cnt == 9:
                    i2c_bit_cnt = 0
                    i2c_addr_done = True
                    i2c_ack_fall_t = None
            elif scl_bus == 0 and prev_scl == 1 and i2c_bit_cnt == 8:
                i2c_ack_fall_t = t
            if i2c_ack_fall_t is not None and sda_bus == 0 and prev_sda == 1:
                i2c_ack_lat_samples.append(t - i2c_ack_fall_t)
                i2c_ack_fall_t = None
        prev_scl, prev_sda = scl_bus, sda_bus
        t += 1
        return {0: rx, 1: sck, 2: cs, 3: mosi}, {0: sda, 1: scl}

    await p.write(HM["irq_en"], [1 << 8])   # hout_avail on uo_out[6]
    await p.write(HM["run"], [3])
    await p.push(0x6B, EVENT)
    await p.push(0x5A, DATA)
    await p.write(HM["unit_flags"], [3, 3, 3, 3])
    wire = Wire(p, env, {})

    got_spi, ts_spi = [], []
    got_uart, ts_uart = [], []
    got_i2c, ts_i2c = [], []
    got_cs, got_bad = [], []
    host_reads = idle_wait_clks = 0
    read_durs: list[int] = []
    out_direct, parse_direct = frame_read(HM["host_out"], 1)
    out_poll, parse_poll = frame_read(HM["host_status"], 2)
    stim_done_t: int | None = None
    max_t = spi_clks_total + 120_000

    while True:
        if mode in ("d1", "d3", "d4_tight"):
            irq_hi = (int(dut.uo_out.value) >> IRQ_BIT) & 1
            if not irq_hi:
                await ClockCycles(dut.clk, 1)
                idle_wait_clks += 1
            else:
                t0 = t
                if mode == "d1":
                    [d] = parse_direct(await p.xfer(out_direct))
                    read_durs.append(t - t0)
                    host_reads += 1
                    kind = d >> 13
                    if kind == 0:
                        got_spi.append(d & 0xFF)
                        ts_spi.append(t)
                    elif kind == 1:
                        got_uart.append(d & 0xFF)
                        ts_uart.append(t)
                    elif kind == 2:
                        got_cs.append((t, d & 1))
                    elif kind == 3:
                        got_bad.append(d & 0x3FF)
                    else:
                        got_i2c.append(d & 0xFF)
                        ts_i2c.append(t)
                else:
                    st, d = parse_poll(await _xfer_tight(p, out_poll, t_hold=1, t_high=4))
                    read_durs.append(t - t0)
                    host_reads += 1
                    if st >> 15:
                        tag = st & 3
                        if tag == DATA:
                            got_spi.extend((d & 0xFF, (d >> 8) & 0xFF))
                            ts_spi.extend((t, t))
                        elif tag == CTRL:
                            hi = d >> 14
                            if hi == 0:
                                got_uart.append(d & 0xFF)
                                ts_uart.append(t)
                            elif hi == 1:
                                got_spi.append(d & 0xFF)
                                ts_spi.append(t)
                            elif hi == 2:
                                got_i2c.append(d & 0xFF)
                                ts_i2c.append(t)
                        elif tag == EVENT:
                            got_cs.append((t, d >> 15))
                        else:
                            got_bad.append(d)
        else:
            # d2: unmodified stock chiplib poll() (529 clks)
            t0 = t
            await p.poll()
            read_durs.append(t - t0)
            host_reads += 1
            while p.outq:
                tag, d = p.outq.pop(0)
                if tag == DATA:
                    got_spi.extend((d & 0xFF, (d >> 8) & 0xFF))
                    ts_spi.extend((t, t))
                elif tag == CTRL:
                    hi = d >> 14
                    if hi == 0:
                        got_uart.append(d & 0xFF)
                        ts_uart.append(t)
                    elif hi == 1:
                        got_spi.append(d & 0xFF)
                        ts_spi.append(t)
                    elif hi == 2:
                        got_i2c.append(d & 0xFF)
                        ts_i2c.append(t)
                elif tag == EVENT:
                    got_cs.append((t, d >> 15))
                else:
                    got_bad.append(d)

        if spi.done() and i2c.done() and (t >= uart_start_clk + len(line)):
            if stim_done_t is None:
                stim_done_t = t
            elif t - stim_done_t >= 25_000:
                break
        if t > max_t:
            break

    flags = await p.read(HM["unit_flags"], 4)
    dropped_regs = await p.read(HM["dropped"], 9)
    ring_ovf = (await p.read(HM["sram"] + 104 + 7, 1))[0] if mode in ("d4", "d4_tight") else 0
    wire.stop()

    return {
        "key": f"{mode}_{rname}_off{offset_clk}" + ("_odd" if odd_tail else ""),
        "mode": mode,
        "program": prog,
        "rate": rname,
        "spi_half": spi_half,
        "offset_clk": offset_clk,
        "odd_tail": odd_tail,
        "total_clks": t,
        "xz_errors_post_reset": xz_errors,
        "host_reads": host_reads,
        "idle_wait_clks": idle_wait_clks,
        "read_dur_clk": M.percentiles(read_durs),
        "unit_flags_final": flags,
        "dropped_regs_final": dropped_regs,
        "ring_overflow_count": ring_ovf,
        "bad_tokens": len(got_bad),
        "cs_events": len(got_cs),
        "i2c_ack_latency_clk": M.percentiles(i2c_ack_lat_samples),
        "spi": _proto_summary(spi_in[: len(spi_offered_ts)], got_spi, spi_offered_ts, ts_spi),
        "uart": _proto_summary(uart_in[: len(uart_offered_ts)], got_uart, uart_offered_ts, ts_uart),
        "i2c": _proto_summary(i2c_in[: len(i2c_offered_ts)], got_i2c, i2c_offered_ts, ts_i2c),
    }


@cocotb.test()
async def run_i29_load(dut):
    mode = os.environ.get("I29_MODE", "d2").strip()
    sim_name = os.environ.get("LOAD_SIM", "unknown")
    spi_n = int(os.environ.get("LOAD_SPI_BYTES", "1000"))
    include_odd = os.environ.get("I29_ODD_TEST", "0") == "1"
    out_path = Path(os.environ.get("LOAD_OUT", str(ROOT / "build" / "issue29" / f"{mode}_{sim_name}.json")))
    rates = _parse_rates(mode)
    offsets = _parse_offsets()

    runs = []
    first = True
    for rname, half in rates:
        for off in offsets:
            row = await _run_one(dut, mode, rname, half, off, spi_n, False, is_first=first)
            first = False
            runs.append(row)
            dut._log.info(
                f"[{mode.upper()}] {row['key']}: spi={row['spi']['rx']}/{row['spi']['offered']}(d={row['spi']['dropped_count']}) "
                f"uart={row['uart']['rx']}/{row['uart']['offered']}(d={row['uart']['dropped_count']}) "
                f"i2c={row['i2c']['rx']}/{row['i2c']['offered']}(d={row['i2c']['dropped_count']}) "
                f"rd={row['read_dur_clk']['p50']} flags={row['unit_flags_final']}"
            )
            assert row["xz_errors_post_reset"] == 0, f"X/Z on {row['key']}"

    if include_odd and mode in ("d2", "d3", "d4", "d4_tight"):
        row = await _run_one(dut, mode, "781k", 32, 0, min(spi_n, 200), True, is_first=first)
        runs.append(row)
        dut._log.info(f"[{mode.upper()} ODD] {row['key']}: spi={row['spi']['rx']}/{row['spi']['offered']} cs={row['cs_events']} ovf={row['ring_overflow_count']} flags={row['unit_flags_final']}")
        if mode in ("d4", "d4_tight"):
            assert (
                all(
                    row[p]["rx"] == row[p]["offered"]
                    and row[p]["dropped_count"] == 0
                    and row[p]["tail_unmatched_count"] == 0
                    and row[p]["in_order_ok"] is True
                    for p in ("spi", "uart", "i2c")
                )
                and row["ring_overflow_count"] == 0
                and row["cs_events"] == 2
                and row["unit_flags_final"] == [0, 0, 0, 0]
                and all(v == 0 for v in row["dropped_regs_final"])
            )

    payload = {
        "schema": "tripwire.issue29.load.v1",
        "source_sha": _git_sha(),
        "mode": mode,
        "sim": sim_name,
        "spi_bytes_per_run": spi_n,
        "offsets_clk": offsets,
        "rates": [{"name": n, "spi_half": h} for n, h in rates],
        "runs": runs,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    dut._log.info(f"Wrote {out_path} ({len(runs)} runs)")
