"""Issue #28 Workload A: open-loop multi-offset 3-protocol load test on frozen uart_spi_i2c.trw.

Zero RTL or firmware modifications. Measures per-protocol offered/rx/dropped/in-flight
conservation, exact nearest-rank latency percentiles (min/p50/p95/p99/max), RFC 3393
consecutive-offered-index IPDV, cold-start (0..31) vs steady-state (32..N-1), passive
I2C SCL->SDA ACK & SPI byte-to-HOST_OUT timing, hardware overrun/drop flags, and
post-reset X/Z cleanliness (Icarus).

Env vars:
  LOAD_OUT           Output JSON path (default: build/load_test/wla.json)
  LOAD_SIM           Simulator label (verilator | icarus)
  LOAD_SPI_BYTES     SPI bytes per run (default: 1000)
  LOAD_RATES         Comma list of name:half pairs (default: 417k:60,556k:45,625k:40,781k:32)
  LOAD_OFFSETS       Comma list of clock offsets (default: metrics.DEFAULT_OFFSETS_CLK)
  LOAD_DUPLEX        rx (continuous RX + initial preload, matches THREE_AT_ONCE) | full
  LOAD_I2C_CPB       I2C clocks per bit (default: 500 = 100 kHz @ 50 MHz)
  LOAD_SEED          Deterministic metadata seed label (default: 28001)
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "test_internal" / "chip"))

import metrics as M  # noqa: E402
from chiplib import HM, TAGS, Wire, load, start  # noqa: E402
from protomodels import uart  # noqa: E402
from protomodels.i2c import I2CController  # noqa: E402
from protomodels.spi import SPIController  # noqa: E402

DATA, CTRL, EVENT, ERR = (TAGS[n] for n in ("DATA", "CTRL", "EVENT", "ERR"))
CPB = 50_000_000 / 115_200
ADDR = 0x50
COLD_CUTOFF = 32


def _parse_rates() -> list[tuple[str, int]]:
    raw = os.environ.get("LOAD_RATES", "").strip()
    if not raw:
        return list(M.DEFAULT_RATES)
    out = []
    for item in raw.split(","):
        nm, h = item.split(":")
        out.append((nm.strip(), int(h.strip())))
    return out


def _parse_offsets() -> list[int]:
    raw = os.environ.get("LOAD_OFFSETS", "").strip()
    if not raw:
        return list(M.DEFAULT_OFFSETS_CLK)
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _proto_summary(
    offered: list[int],
    rx: list[int],
    offered_ts: list[int],
    rx_ts: list[int],
    cold_n: int = COLD_CUTOFF,
) -> dict:
    m = M.match_forward_scan(offered, rx, offered_ts, rx_ts)
    lats_all = list(m["latencies_by_offered_idx"].values())
    lats_cold = [v for k, v in m["latencies_by_offered_idx"].items() if k < cold_n]
    lats_steady = [v for k, v in m["latencies_by_offered_idx"].items() if k >= cold_n]
    cons = M.conservation_check(
        len(offered), len(rx), m["dropped_count"], m["tail_unmatched_count"]
    )
    # Also handle any unmatched_rx gracefully in JSON without crashing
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
        "latency_all": M.percentiles(lats_all),
        "latency_cold": M.percentiles(lats_cold),
        "latency_steady": M.percentiles(lats_steady),
        "ipdv_adjacent_offered": M.ipdv_adjacent_offered(m["latencies_by_offered_idx"]),
    }


async def _run_one(
    dut,
    rate_name: str,
    spi_half: int,
    offset_clk: int,
    spi_n: int,
    i2c_cpb: int,
    duplex: str,
    *,
    is_first: bool,
) -> dict:
    # Deterministic non-repeating byte streams (distinct salts per protocol!)
    spi_in = [M.non_repeating_byte(i, salt=17) for i in range(spi_n)]
    spi_clks_total = spi_n * 16 * spi_half + offset_clk + 6000
    uart_n = max(8, math.ceil(spi_clks_total / (10.0 * CPB)))
    uart_in = [M.non_repeating_byte(i, salt=73) for i in range(uart_n)]
    i2c_chunk = 8
    i2c_txns = max(4, math.ceil(spi_clks_total / (i2c_cpb * 9 * (i2c_chunk + 1) + 1200)))
    i2c_blocks = [
        [M.non_repeating_byte(k * i2c_chunk + b, salt=149) for b in range(i2c_chunk)]
        for k in range(i2c_txns)
    ]
    i2c_in = [b for blk in i2c_blocks for b in blk]

    # Shift UART & I2C start phases deterministically relative to SPI using offset_clk
    uart_delay_bits = 6 + (offset_clk / CPB)
    i2c_wait = 1000 + ((offset_clk * 3) % 1000)

    p = await start(dut, ui=(1 << 2) | 1, uio=0xFF, clock=is_first)
    await load(p, "uart_spi_i2c", run=False, ADDR=ADDR)
    # Verify X/Z-free outputs post-reset (catches uninitialized state on 4-state Icarus)
    xz_errors = 0
    for sig_name in ("uo_out", "uio_out", "uio_oe"):
        s = str(getattr(dut, sig_name).value).lower()
        if "x" in s or "z" in s:
            xz_errors += 1

    # Open-loop reference stimulus generators
    line = uart.encode(uart_in, CPB, idle_bits=6)
    uart_start_clk = offset_clk
    spi_gap = 1000 + offset_clk
    spi = SPIController(half=spi_half, gap=spi_gap, tcss=max(spi_half, 100))
    spi.transfer(spi_in)
    i2c = I2CController(clocks_per_bit=i2c_cpb)
    i2c.idle(i2c_wait)
    for blk in i2c_blocks:
        i2c.write(ADDR, blk)
        i2c.idle(200)

    t = 0
    # Passive edge trackers for exact wire completion timestamps
    prev_sck, prev_cs = 0, 1
    spi_bit_cnt = 0
    spi_offered_ts: list[int] = []
    uart_offered_ts: list[int] = [
        uart_start_clk + round((6 + (i + 1) * 10) * CPB) for i in range(len(uart_in))
    ]
    prev_scl, prev_sda = 1, 1
    i2c_in_frame = False
    i2c_addr_done = False
    i2c_bit_cnt = 0
    i2c_offered_ts: list[int] = []
    i2c_ack_fall_t: int | None = None
    i2c_ack_lat_samples: list[int] = []

    def env(uo, uout, uoe, bus):
        nonlocal t, prev_sck, prev_cs, spi_bit_cnt, prev_scl, prev_sda
        nonlocal i2c_in_frame, i2c_addr_done, i2c_bit_cnt, i2c_ack_fall_t
        if uart_start_clk <= t < uart_start_clk + len(line):
            rx = line[t - uart_start_clk]
        else:
            rx = 1
        sck, mosi, cs = spi.step((bus >> 2) & 1)
        scl_bus, sda_bus = (bus >> 1) & 1, bus & 1
        scl, sda = i2c.step(scl_bus, sda_bus)

        # Passive SPI byte completion timestamp (8th rising SCK edge while CS low)
        if cs == 0 and prev_cs == 1:
            spi_bit_cnt = 0
        if cs == 0 and sck == 1 and prev_sck == 0:
            spi_bit_cnt += 1
            if spi_bit_cnt == 8:
                spi_bit_cnt = 0
                if len(spi_offered_ts) < len(spi_in):
                    spi_offered_ts.append(t)
        prev_sck, prev_cs = sck, cs

        # Passive I2C write-byte completion + SCL->SDA ACK latency (open-drain bus!)
        if prev_scl == 1 and scl_bus == 1 and prev_sda == 1 and sda_bus == 0:
            i2c_in_frame = True
            i2c_addr_done = False
            i2c_bit_cnt = 0
            i2c_ack_fall_t = None
        elif prev_scl == 1 and scl_bus == 1 and prev_sda == 0 and sda_bus == 1:
            i2c_in_frame = False
            i2c_addr_done = False
            i2c_bit_cnt = 0
            i2c_ack_fall_t = None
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

    await p.write(HM["run"], [3])
    await p.push(0x6B, EVENT)
    await p.push(0x5A, DATA)
    # Clear sticky flags right before measurement begins (keep initial preload clean)
    await p.write(HM["unit_flags"], [3, 3, 3, 3])

    wire = Wire(p, env, {})

    got_spi, ts_spi = [], []
    got_uart, ts_uart = [], []
    got_i2c, ts_i2c = [], []
    got_cs, got_bad = [], []
    host_polls = empty_polls = nonempty_polls = host_writes = 0
    spi_miso_writes = uart_tx_writes = 0
    uart_tx_free = 0
    max_t = spi_clks_total + 120_000
    stim_done_t: int | None = None
    full_tx_spi_sent = 1
    full_tx_uart_sent = 0

    def _drain_outq(pop_t: int) -> None:
        while p.outq:
            tag, d = p.outq.pop(0)
            if tag == CTRL:
                got_uart.append(d)
                ts_uart.append(pop_t)
            elif tag == EVENT:
                got_cs.append((pop_t, d >> 15))
            elif tag == DATA:
                if d >> 15:
                    got_i2c.append(d & 0xFF)
                    ts_i2c.append(pop_t)
                else:
                    got_spi.append(d & 0xFF)
                    ts_spi.append(pop_t)
            else:
                got_bad.append(d)

    # Open-loop run: stimulus advances independently; host polls continuously at clk/8!
    while True:
        before_q = len(p.outq)
        st = await p.poll()
        host_polls += 1
        if len(p.outq) > before_q:
            nonempty_polls += 1
        else:
            empty_polls += 1
        _drain_outq(t)
        if duplex == "full" and (st >> 14 & 1):
            if full_tx_spi_sent < spi_n and got_cs and full_tx_spi_sent <= len(got_spi) + 1:
                await p.write(HM["host_in"] + DATA, [M.non_repeating_byte(full_tx_spi_sent, 211)])
                full_tx_spi_sent += 1
                host_writes += 1
                spi_miso_writes += 1
            elif full_tx_uart_sent < uart_n and t >= uart_tx_free:
                uart_tx_free = t + round(10 * CPB)
                await p.write(HM["host_in"] + CTRL, [M.non_repeating_byte(full_tx_uart_sent, 233)])
                full_tx_uart_sent += 1
                host_writes += 1
                uart_tx_writes += 1

        stim_done = spi.done() and i2c.done() and (t >= uart_start_clk + len(line))
        if stim_done:
            if stim_done_t is None:
                stim_done_t = t
            if t - stim_done_t >= 25_000:
                break
        if t > max_t:
            break

    # Final drain polls & hardware flag snapshots
    flags = await p.read(HM["unit_flags"], 4)
    dropped_regs = await p.read(HM["dropped"], 9)
    wire.stop()

    # Align offered_ts lengths conservatively if stimulus hit max_t early
    spi_off_ts = spi_offered_ts[: len(spi_in)]
    uart_off_ts = uart_offered_ts[: len(uart_in)]
    i2c_off_ts = i2c_offered_ts[: len(i2c_in)]

    spi_s = _proto_summary(spi_in[: len(spi_off_ts)], got_spi, spi_off_ts, ts_spi)
    uart_s = _proto_summary(uart_in[: len(uart_off_ts)], got_uart, uart_off_ts, ts_uart)
    i2c_s = _proto_summary(i2c_in[: len(i2c_off_ts)], got_i2c, i2c_off_ts, ts_i2c)

    util = M.utilization_budget(
        spi_half, CPB, float(i2c_cpb),
        include_uart_tx_write=(duplex == "full"),
        include_i2c_ev_write=False,
    )
    return {
        "key": f"{rate_name}_off{offset_clk}",
        "rate": rate_name,
        "spi_half": spi_half,
        "offset_clk": offset_clk,
        "duplex": duplex,
        "total_clks": t,
        "xz_errors_post_reset": xz_errors,
        "host_polls": host_polls,
        "empty_polls": empty_polls,
        "nonempty_polls": nonempty_polls,
        "host_writes": host_writes,
        "spi_miso_writes": spi_miso_writes,
        "uart_tx_writes": uart_tx_writes,
        "unit_flags_final": flags,
        "dropped_regs_final": dropped_regs,
        "bad_tokens": len(got_bad),
        "cs_events": len(got_cs),
        "utilization": util,
        "i2c_ack_latency_clk": M.percentiles(i2c_ack_lat_samples),
        "spi": spi_s,
        "uart": uart_s,
        "i2c": i2c_s,
    }


@cocotb.test()
async def run_wla_matrix(dut):
    sim_name = os.environ.get("LOAD_SIM", "unknown")
    spi_n = int(os.environ.get("LOAD_SPI_BYTES", "1000"))
    i2c_cpb = int(os.environ.get("LOAD_I2C_CPB", "500"))
    duplex = os.environ.get("LOAD_DUPLEX", "rx")
    out_path = Path(os.environ.get("LOAD_OUT", str(ROOT / "build" / "load_test" / f"wla_{sim_name}.json")))
    rates = _parse_rates()
    offsets = _parse_offsets()

    runs = []
    first = True
    for rname, half in rates:
        for off in offsets:
            row = await _run_one(dut, rname, half, off, spi_n, i2c_cpb, duplex, is_first=first)
            first = False
            runs.append(row)
            dut._log.info(
                f"[WLA] {row['key']}: spi={row['spi']['rx']}/{row['spi']['offered']} "
                f"(drop={row['spi']['dropped_count']}, tail={row['spi']['tail_unmatched_count']}, "
                f"p99={row['spi']['latency_all']['p99']}) "
                f"uart={row['uart']['rx']}/{row['uart']['offered']}(d={row['uart']['dropped_count']}) "
                f"i2c={row['i2c']['rx']}/{row['i2c']['offered']}(d={row['i2c']['dropped_count']}) "
                f"flags={row['unit_flags_final']}"
            )
            assert row["xz_errors_post_reset"] == 0, f"X/Z detected on {row['key']}"

    payload = {
        "schema": "tripwire.issue28.wla.v1",
        "source_sha": _git_sha(),
        "sim": sim_name,
        "spi_bytes_per_run": spi_n,
        "i2c_cpb": i2c_cpb,
        "duplex": duplex,
        "seed_label": os.environ.get("LOAD_SEED", "28001"),
        "offsets_clk": offsets,
        "rates": [{"name": n, "spi_half": h} for n, h in rates],
        "runs": runs,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    dut._log.info(f"Wrote {out_path} ({len(runs)} runs)")
