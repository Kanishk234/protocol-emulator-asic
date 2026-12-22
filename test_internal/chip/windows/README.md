# Windows RTL replay

Use 64-bit CPython 3.12 with headers and import library, and a fresh directory
for the portable tools. No installer, global PATH change or machine settings
are required. From a PowerShell 7 session at the checkout root, set
`$driver` to the full path of the accompanying `native.py`. Use only trusted
downloads and leave all application control settings intact.

```powershell
$driver = (Resolve-Path test_internal/chip/windows/native.py).Path
$env:TRIPWIRE_ROOT = (Get-Location).Path
$env:TRIPWIRE_CAD = (New-Item -ItemType Directory ../cad).FullName
Set-Location $env:TRIPWIRE_CAD
python -m venv .venv
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install -r "$env:TRIPWIRE_ROOT/test/requirements.txt"

function Get-PortableArchive($url, $name, $sha) {
    curl.exe -fsSL $url -o $name
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash $name).Hash -ne $sha) {
        throw "Download or hash check failed for $name"
    }
}
$oss = "https://github.com/YosysHQ/oss-cad-suite-build/releases/download"
Get-PortableArchive "$oss/2026-12-21/oss-cad-suite-windows-x64-20261221.tgz" cad.tgz 104d1c79d74cc8e5c559873d0e45c7ed93f6117fc7483cedf5f3f71033f8ee8c
tar -xf cad.tgz
Get-PortableArchive "$oss/2026-06-15/oss-cad-suite-windows-x64-20260615.exe" v49.exe 61d7d39d9f660a5fbe90a62f83412b20fe16a2e3ef3dff478574a4bef36b0db5
New-Item -ItemType Directory v49
tar -xf v49.exe -C v49 oss-cad-suite/bin/verilator_bin.exe oss-cad-suite/share/verilator oss-cad-suite/lib
Get-PortableArchive "https://github.com/brechtsanders/winlibs_mingw/releases/download/16.2.0posix-23.1.3-14.0.0-ucrt-r3/winlibs-x86_64-posix-seh-gcc-16.2.0-mingw-w64ucrt-14.0.0-r3.zip" gcc.zip 3c69305081e4a647144339a936244fcf7d3d9e558319e1ad7be2cd2886d4b6a1
tar -xf gcc.zip
Get-PortableArchive "https://files.pythonhosted.org/packages/28/f1/40b6086c1bba60cc7c59ff40815b35a5c364711d1ee86c878a296b0a963b/cocotb-2.0.1.tar.gz" cocotb.tgz 69887748412ff43e98f8579ad6c0da1f6ff19a94d0c3b4d6da472d8e86784e82
tar -xf cocotb.tgz

& $py $driver build
foreach ($sim in 'verilator','icarus') {
    foreach ($module in 'test_chip','test_uart_rolling_capture','test_uart_ring_service') {
        $out = New-Item -ItemType Directory "$sim-$module"
        Push-Location $out
        try {
            & $py $driver $sim $module *> chip.log
            if ($LASTEXITCODE -ne 0) { throw "See $out/chip.log" }
        } finally { Pop-Location }
    }
}
```

For the latency matrix, select its environment and replace the module name.
Always use a fresh output directory. Verilator puts XML there and Icarus puts
it in `sim_chip`. The compiled chip is reusable with a different
`TRIPWIRE_ROOT` only when the RTL and models match. Compare source checksums,
test counts and simulated clocks. PE executable hashes can differ across
builds. This is a replay helper for the stock chip parameters only.

The published Python wheel lacks Verilator VPI for Windows. The local build
uses the cocotb 2.0.1 C++ VPI sources and normal Verilator simulation loop.
`entry.cpp` registers the simulator module as a Python built-in and calls its
embed implementation directly, replacing the dynamic loader. Verilator is
5.049 devel v5.048-266-g5ab2bf1ec (mod), built by OSS CAD Suite. The bundled
5.055 rejects forward references in the unmodified chip. Icarus 14.0 devel
s20260301-1708-geb2f75a2a-dirty needs `-gno-strict-declaration` for those
references. Keep the warnings, FUNCTIONAL, SIM_ASSERT, behavioral SRAM,
1 ns / 1 ps and Verilator timing enabled. Windows Application Control on
this workstation blocked the optional VHDL text I/O VPI library. The
Verilog-only chip tests did not require it. Inspect every XML and log.

For an existing portable CAD directory, use the following from the checkout root
in PowerShell. The project venv must contain the pinned requirements.

```powershell
$driver = (Resolve-Path test_internal/chip/windows/native.py).Path
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$env:TRIPWIRE_ROOT = (Get-Location).Path
$env:TRIPWIRE_CAD = (Resolve-Path ../cad).Path
$env:LATENCY = "p1-stock"
$out = New-Item -ItemType Directory runs/replay-p1-stock -ErrorAction Stop
Push-Location $out
try { & $py $driver verilator test_latency_matrix *> run.log
      if ($LASTEXITCODE -ne 0) { throw "Replay failed" } }
finally { Pop-Location }
```

For Icarus use the same command with `icarus` and a separate output directory.
For the additional model/RTL, host and formal tasks, copy the scripts in
`digital/` and `proof/` into fresh `runs/digital` and `runs/proof`
directories, then execute the corresponding commands.ps1 from the checkout
root. They assume a clean, detached sibling checkout named `base` at the
published revision and the project-local tool paths shown above.
