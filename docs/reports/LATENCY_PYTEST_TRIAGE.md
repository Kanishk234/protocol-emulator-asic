# Broad software regression failure triage — 2026-12-22

## Scope

The interrupted broad runs both completed. Their original logs are retained in
`runs/pytest-base.log` and `runs/pytest-final.log`. Python 3.12.10, pytest 8.4.2,
native Windows, separate base and candidate working trees. The tested SDK is
the version at `ea1854c` (unchanged in the next documentation commit
`a26eb5d0ce3fd39dc095109f2fa87516ca40b98f`). The base is
`2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b`.

| Run | Passed | Failed | Skipped | Time (s) |
|---|---:|---:|---:|---:|
| Stock | 1,225 | 57 | 6 | 732.42 |
| Candidate | 1,275 | 52 | 6 | 799.01 |

Parsed all FAILED node IDs from each complete pytest summary and compared sets.
There are 52 common failures, five stock-only failures and zero candidate-only
failures. The 50 extra candidate passes comprise 45 additional SDK tests and
five previously failing tests that passed with a different process encoding.
The original stock and candidate runs used different Python encoding settings.
The following small reruns establish the cause of that difference. The broad
runs themselves remain failed and the six skips per run remain unqualified
(the original pytest summaries did not include individual skip reasons).

## Root-cause classification

Each row below is identified by complete test file and failing test count.
For each shared test group, inspected both logs for the failing assertion,
exception or missing input. No failure was classified solely by test name.

| Test file (relative to tools/) | Stock failed | Candidate failed | Observed cause and disposition |
|---|---:|---:|---|
| gen/tests/test_gen.py | 3 | 0 | CP1252 default text decoding, byte 0x90 in UTF-8 ISA documentation. Reproduced pass with PYTHONUTF8=1 on both trees. |
| tripc/tests/test_linked_budget.py | 1 | 0 | CP1252 CLI stdout cannot encode U+2264. UTF-8 rerun passed both. |
| tripc/tests/test_response.py | 1 | 0 | Same CLI encoding failure. UTF-8 rerun passed both. |
| kernels/tests/test_capture_replay.py | 3 | 3 | Verified real-device captures were missing from ignored build/captures. Fetch succeeded and SHA-256 verification passed. All three tests now reach the required decoder availability check. |
| kernels/tests/test_spi_capture.py | 2 | 2 | Missing the same pinned SPI capture. Fetch fixed the missing input; both now reach the required decoder availability check. |
| kernels/tests/test_i2c_target_eeprom.py | 8 | 8 | Required independent sigrok decode unavailable, either explicit shutil.which assertion or RuntimeError. |
| kernels/tests/test_metamorphic_scale.py | 8 | 8 | Required sigrok decode unavailable. |
| kernels/tests/test_metamorphic_loop.py | 8 | 8 | Required sigrok decode unavailable. |
| kernels/tests/test_sigrok_ps2.py | 16 | 16 | Required sigrok decode unavailable. |
| kernels/tests/test_onewire_overdrive.py | 1 | 1 | Required independent 1-Wire decoder unavailable. |
| kernels/tests/test_ps2_framing.py | 1 | 1 | Required sigrok decode unavailable. |
| kernels/tests/test_spi_flash.py | 1 | 1 | Required SPI decoder unavailable. |
| kernels/tests/test_uart_bridge.py | 4 | 4 | Required sigrok decode unavailable. |
| **Total** | **57** | **52** | **Five resolved environment/harness failures, 52 currently blocked decoder-dependent tests.** |

The original broad summaries expose no candidate-exclusive failing node IDs.
Neither log establishes a baseline product defect among these failed tests.
Actual decoder assertions and comparisons remain unevaluated, so the failure
classification does not establish functional success for the 52 tests.
The independently run host/UART subset passed 53 stock and 98 candidate
tests (45 additional SDK tests), in `runs/host-base.log` and
`runs/host-final.log`.

## Focused remediation receipts

In each checkout with the project virtualenv Python (base uses the same
absolute executable under latency), set `$env:PYTHONUTF8='1'` for that
PowerShell process. No tracked changes or permanent configuration change
were necessary.

```powershell
$env:PYTHONUTF8='1'
# From latency; use the same absolute interpreter from ../base.
$py=(Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pytest -q tools/gen/tests/test_gen.py::test_generated_outputs_are_current tools/gen/tests/test_gen.py::test_check_mode_exit_code tools/gen/tests/test_gen.py::test_a_spec_change_reaches_every_output tools/tripc/tests/test_linked_budget.py::test_cli_composes_only_when_requested_and_fails_on_bad_budget tools/tripc/tests/test_response.py::test_cli_queries_fail_closed_and_do_not_change_images
$env:PYTHONPATH='tools'
& $py -m capture_replay --fetch
& $py -m pytest -q tools/kernels/tests/test_capture_replay.py tools/kernels/tests/test_spi_capture.py::test_original_live_forwarder_needs_a_host_service_contract
```

On stock the five encoding cases pass in 1.13 s and on candidate in 0.99 s.
The fetch command succeeds in both trees, checks all seven manifest files
including the three real-device captures and their README files, and reports
three verified recordings. Manifest pinned source is
`sigrokproject/sigrok-dumps@0ad13477abc959d37fc9a5acbd23901c371c9c76`.
The five capture tests fail in both after fetch in 0.21 s with
`RuntimeError: Recorded-capture replay requires sigrok-cli` at
`tools/capture_replay.py:94`. The verified captured data is retained only
in each ignored `build/captures/` directory.

### Native decoder blocker

The [official sigrok binary index](https://sigrok.org/download/binary/sigrok-cli/)
offered [the 64-bit Windows nightly installer](https://sigrok.org/download/binary/sigrok-cli/sigrok-cli-NIGHTLY-x86_64-release-installer.exe),
downloaded 2026-12-22 with HTTP Last-Modified 2026-12-22 05:25:04 GMT.
SHA-256
`0d92d56aa55821a172401e436f1fb4773108430c11903822ac1d4a23fb105ae2`.

Files were extracted from the package with portable 7-Zip 26.06 into the local
project tool directory `../cad/sigrok-triage/portable/`, excluding Zadig USB
driver utilities and the installer plugins. No installer was run and no
driver, registry, PATH or system setting was installed. The executable
`sigrok-cli.exe` has SHA-256
`700faa80562807ddd54d2a7c7b041144642c9037c7d6928462c025a7387e97a7`.
The normal direct invocation `& ./portable/sigrok-cli.exe --version` from
`../cad/sigrok-triage` returned a PowerShell ResourceUnavailable error:

> Program 'sigrok-cli.exe' failed to run ... An Application Control policy has
> blocked this file.

The block was respected. Consequently the 47 previously missing-decoder
tests and the five newly fetched recording tests remain blocked on this
Windows environment. The version and decoder compatibility could not be
executed. An authorized executable or supported local Linux/WSL environment
is required to complete these tests. No test was disabled, and no global
machine change or control bypass was attempted. This is a local qualification
gap. Complete the 52 decoder-dependent tests in both trees with the same
authorized decoder version and UTF-8 settings before claiming a clean broad
software regression.

### Raw receipt SHA-256

| File under runs/ | SHA-256 |
|---|---|
| pytest-base.log | 6735ff79cd9d14685ea22a1dde05aaf48cc7424243188a482b975a8bda31274f |
| pytest-final.log | bd8d4e0fb57e40e4c6de9a6ad9cb15a0883283b4d3a73abdf99c09ca11165c30 |
| pytest-triage-base-utf8.log | 5af484487863f958dc0fbef2d4736565d7f83f3a8d14e4d7454c21ea98340d9f |
| pytest-triage-final-utf8.log | e8c2a1790dcd00aee5c4fa2eb7256210074c4a7b9f79a63e63aa5283bc349017 |
| pytest-triage-fetch-base.log | acd1917e53be38806240c36e8b0dd8867718b53b730c378cc52e2dca4ca427ca |
| pytest-triage-fetch.log | acd1917e53be38806240c36e8b0dd8867718b53b730c378cc52e2dca4ca427ca |
| pytest-triage-captures-base.log | 465510c8644d8866eb4f586ed72d4501a9a814deb0084a15a527b813095b8e81 |
| pytest-triage-captures-final.log | 465510c8644d8866eb4f586ed72d4501a9a814deb0084a15a527b813095b8e81 |
