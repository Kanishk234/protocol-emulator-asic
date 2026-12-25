#!/usr/bin/env python3
"""Draw protocols for docs/reports/RANDOM_DRAW.md: `random_draw.py` for the first draw, `random_draw.py 2` for the second.

Each pool and its drand round were committed before the round existed."""
import hashlib
import json
import sys
import urllib.request

CHAIN = "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce"     # drand, League of Entropy
DRAWN = 8
SIGROK = """ac97 aud avr_pdi cec dcf77 dsi em4100 em4305 flexray gpib iec lpc maple_bus mcs48 miller parallel qi
rc_encode sda2506 sdcard_sd spdif st7735 swim t55xx tdm_audio tlc5620 usb_power_delivery wiegand""".split()
MODERN = """camera_dvp can_fd cjtag dynamixel_2 espi ethernet_10base_t1s hub75 hyperbus i3c_sdr io_link iso7816 knx_tp
opentherm profibus_dp qspi_flash rffe rmii sbus soundwire spmi swo updi""".split()
DRAWS = {"1": (6758002, SIGROK),                                                   # published 2026-12-25 03:58:00 UTC
         "2": (6758042, MODERN)}                                                   # published 2026-12-25 04:18:00 UTC


def order(randomness, pool):
    return sorted(pool, key=lambda name: hashlib.sha256(f"{randomness}:{name}".encode()).hexdigest())


if __name__ == "__main__":
    number, pool = DRAWS[sys.argv[1] if len(sys.argv) > 1 else "1"]
    with urllib.request.urlopen(f"https://api.drand.sh/{CHAIN}/public/{number}", timeout=20) as reply:
        value = json.load(reply)["randomness"]
    print(f"drand round {number}: {value}")
    for i, name in enumerate(order(value, pool)[:DRAWN], 1):
        print(i, name)
