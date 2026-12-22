# Run from latency in a fresh worktree with runs/proof/win.py in place.
# Venv and OSS CAD exist as supplied. Session-local variables only.
$cad=(Resolve-Path ../cad/oss-cad-suite).Path; $env:PATH="$(Resolve-Path .venv/Scripts);$cad/bin;$cad/lib;$env:PATH"; $env:PYTHONUTF8='1'; $proof=(Resolve-Path runs).Path+'\proof'; $env:PYTHONPATH="$cad/lib/python3.11/site-packages"; $env:PYTHONPATH="$cad/bin;$env:PYTHONPATH";
python --version
python -m sby-script --version
yosys -V
z3 --version
python scripts/ci/repo_audit.py *> "$proof/audit.log"
$LASTEXITCODE | Set-Content "$proof/audit.rc"
Push-Location ../base
python scripts/ci/repo_audit.py *> "$proof/base-audit.log"
$LASTEXITCODE | Set-Content "$proof/base-audit.rc"
Pop-Location
@'
import pathlib, hashlib, json, subprocess
p=pathlib.Path
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
summary = {}
for name in ['phase3_integrated_physical_manifest','phase3_main_formal_acceptance']:
    path=p('docs/reports')/(name+'.json')
    manifest=json.loads(path.read_bytes())
    diffs={}
    for entry, expected in manifest['physical_inputs'].items():
        h=sha(p(entry))
        assert h == sha(p('../base')/entry)
        if h != expected:
            diffs[entry]=dict(current=h,pin=expected)
    summary[name]=dict(compared=len(manifest['physical_inputs']),mismatches=diffs)
summary['current_head']=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
summary['base_head']=subprocess.check_output(['git','-C','../base','rev-parse','HEAD'],text=True).strip()
summary['formal_diff_from_base']=subprocess.check_output(['git','diff','--name-only',summary["base_head"],'--','src','formal','scripts/formal_channels.py','scripts/formal_sram_rotation.py'],text=True)
print(json.dumps(summary,indent=2))
'@ | python - > "$proof/mismatch.json"
python runs/proof/win.py channels *> "$proof/ch.log"
$LASTEXITCODE | Set-Content "$proof/ch.rc"
Get-Content "$proof/ch.log" -Tail 25
python runs/proof/win.py rotation *> "$proof/rotation.log"
$LASTEXITCODE | Set-Content "$proof/rotation.rc"
Get-Content "$proof/rotation.log" -Tail 25
Set-Location formal
python "$cad/bin/sby-script.py" --prefix ../runs/proof/live --smtbmc "python -m yosys-smtbmc-script" channel.sby blocking blocking_tx filtered_tx ready taps blocking_cover blocking_tx_cover filtered_tx_cover tap_cover *> "$proof/live.log"
$LASTEXITCODE | Set-Content "$proof/live.rc"
Get-Content "$proof/live.log" | Select-String 'DONE|ERROR|failed|not found|process with nonzero'

Set-Location ..
python runs/proof/verify.py
