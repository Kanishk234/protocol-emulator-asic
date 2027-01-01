# Pinned independent Issue #61 decoders (`sbus_futaba`, `cjtag`)

Unmodified decoder files from official libsigrokdecode revision
`71f451443029322d57376214c330b518efd84f88`:

- `decoders/sbus_futaba/` (Futaba SBUS stacked on `uart`)
- `decoders/cjtag/` (IEEE 1149.7 Compact JTAG, including OScan1)
- `decoders/common/` (`common/__init__.py`, `common/srdhelper/__init__.py`,
  `common/srdhelper/mod.py` — required because Ubuntu's packaged
  libsigrokdecode 0.5.3 lacks `bitpack_lsb` and `SrdStrEnum`)

Source headers declare GPL-2.0-or-later; the upstream GPL-3.0 `COPYING` text is
retained using the permitted later-version option. Original copyright notices
remain intact. `PROVENANCE.json` binds every file and the license to its exact
SHA-256 hash.

These decoders are invoked through `sigrok-cli`'s `SIGROKDECODE_DIR` search path
for `sbus_futaba` and `cjtag` subprocesses only, via `tools/sigrok_support.py`.
No local edits are made to the upstream decoder code. This package is an
external verification tool only, excluded from ASIC/FPGA sources, and never
imports TRIPWIRE firmware, models, or RTL.
