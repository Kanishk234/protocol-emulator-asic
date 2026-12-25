#!/usr/bin/env python3
"""Draw protocols for docs/reports/RANDOM_DRAW.md. The pool and the drand round were committed before the round existed."""
import hashlib
import json
import urllib.request

CHAIN = "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce"     # drand, League of Entropy
ROUND = 6758002                                                                  # published 2026-12-25 03:58:00 UTC
DRAWN = 8
POOL = """ac97 aud avr_pdi cec dcf77 dsi em4100 em4305 flexray gpib iec lpc maple_bus mcs48 miller parallel qi
rc_encode sda2506 sdcard_sd spdif st7735 swim t55xx tdm_audio tlc5620 usb_power_delivery wiegand""".split()


def order(randomness):
    return sorted(POOL, key=lambda name: hashlib.sha256(f"{randomness}:{name}".encode()).hexdigest())


if __name__ == "__main__":
    with urllib.request.urlopen(f"https://api.drand.sh/{CHAIN}/public/{ROUND}", timeout=20) as reply:
        value = json.load(reply)["randomness"]
    print(f"drand round {ROUND}: {value}")
    for i, name in enumerate(order(value)[:DRAWN], 1):
        print(i, name)
