from pathlib import Path
import hashlib,json,re
out=Path("runs/proof")
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
rot=out/"build/trw-rotation"
files = [p for p in Path('src').glob('*') if p.suffix in {".v",".vh"}] + [Path('formal/props/sram_rotation.vh')]
for p in files:
    assert sha(p)==sha(out/p)==sha(Path('../base')/p),p
native = Path('src/trw_chip.v').read_text()
expected = native.replace('endmodule', Path('formal/props/sram_rotation.vh').read_text()+'endmodule')
assert expected == (rot/'trw_chip.v').read_text()
channels=json.loads((out/'ch/result.json').read_text())
assert all(sha(Path(name)) == digest for name,digest in channels['source_sha256'].items())
assert all(row['status']=='PASS' for row in channels['proofs'].values())
assert all(row['status']=='FAIL' and row['witnesses_sha256'] for row in channels['mutation_controls'].values())
safety=(rot/'safety.log').read_text()
cover=(rot/'reachable.log').read_text()
assert 'Property proved.' in safety and 'DONE (PASS, rc=0)' in safety
steps=list(map(int,re.findall(r'reached cover statement .* step (\d+)',cover)))
assert len(steps)==4 and 'DONE (PASS, rc=0)' in cover
report=dict(sha256={str(p):sha(p) for p in [*files,rot/'trw_chip.v',rot/'windows.sby',rot/'safety.log',rot/'reachable.log',out/'ch/result.json',out/'mismatch.json',out/'win.py',out/'commands.ps1']},rotation=dict(safety='abc pdr PASS',cover='smtbmc z3 depth 8 PASS',steps=steps),channels=dict(proofs_and_covers=len(channels["proofs"]),mutations_rejected=len(channels['mutation_controls'])))
(out/'verified.json').write_text(json.dumps(report,indent=2))
print(report['rotation'],report['channels'])
