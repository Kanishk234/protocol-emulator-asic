# Additional negative control · 2026-12-22 UTC

Frozen after observing stress23, before testing +25. IRQ-only and both
returned 208 words without a reject at +23. Preserve the failed +23
expectation, including its XML. For diagnosis add +25 to all four
fixed-48 paths, same seed, image, pins, pause origin, cadence and 208
frames. Both +23 failures remain vetoes under the initial plan. At
+25 require first rejection index 129, sticky loss and a stopped
reader. No timing score. A 401-clock saving can shift a 240-clock
boundary by one or two frames. No change to supported service deadlines.

Replay age after accounting for observations during release probes.
Replay active with a continuous low assertion from first response change
through the sampling rise. Retain earlier receipts outside the scored set.
