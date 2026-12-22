# Phase 5 datasheet render

Tiny Tapeout's documentation checker passed on the Phase 5 working tree.
The same local support-tools checkout produced a two-page PDF with the
pinout from `info.yaml` and the UART walkthrough from `docs/info.md`.
The development-guide link uses a GitHub URL so it resolves when the
PDF is downloaded.

| Input or output | Identifier |
| --- | --- |
| Base project revision | `27383895455252bff8059c1384006709cd15fd6e` |
| Local Tiny Tapeout support tools | `d66cf179e7bc4d296362ab7e2e3b344dc3c4f665` |
| Render tools | Pandoc 3.9 and Typst 0.13.1 |
| `docs/info.md` SHA-256 | `92a943d202277aa7e0ddc46f8c6760af7bc7f2e992111a140fd184ff34b190c0` |
| `info.yaml` SHA-256 | `e205d5e16f7e2c4ec48804f4aa589539f0996c7f3c1e9364e3d50f7f051bda7a` |
| Local PDF SHA-256 | `c233ae8661f3561a848558c4491de702ad3321afdf297145707c8e5ae2e8d7d1` |

From the project venv, with Pandoc and Typst on PATH and support tools
at `./tt`, the workflow's local commands are:

```sh
python tt/tt_tool.py --check-docs
python tt/tt_tool.py --create-pdf
```


## Official branch build

The [official docs run 50964988660](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50964988660)
passed on `5ace1610f98d43b888f5bb31517bbfb2b240fce3`. The downloaded
`PDF` artifact contains a two-page `datasheet.pdf` with SHA-256
`56cd78b1d70d3fb68f77ca5897e2619d12d54d202f06150679e7584aebe949a9`.
The run covers the same datasheet source hashes above. The main CI gate
tracks final integration separately.
