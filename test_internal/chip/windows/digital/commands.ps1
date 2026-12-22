# Run from latency. Copy these driver .py files to a fresh runs/digital directory first.
# Prior failed fixture is kept separately under boundary-initial with initial.py.
 .\.venv\Scripts\python.exe runs/digital/run.py lockstep host transactions rotation masks extremes cursor *> runs/digital/driver.log; Get-Content runs/digital/driver.log
 .\.venv\Scripts\python.exe runs/digital/run.py seeded *> runs/digital/seeded.log; Get-Content runs/digital/seeded.log
 .\.venv\Scripts\python.exe runs/digital/run.py boundary *> runs/digital/boundary.log; Get-Content runs/digital/boundary.log
.\.venv\Scripts\python.exe runs/digital/verify.py
