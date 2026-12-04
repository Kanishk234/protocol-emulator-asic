"""Per-run native toggle-direction review, preserving hierarchy/parameter keys."""
import json
from pathlib import Path

from phase4_coverage import ROOT, sha


def summarize(text, root=ROOT):
    points={}
    bits={}
    files={}
    for row in text.splitlines():
        if not row.startswith("C '"):continue
        key,value=row[3:].rsplit("' ",1)
        meta=dict(part.split('\x02',1) for part in key.split('\x01') if part)
        if meta.get('t')!='toggle':continue
        path=Path(meta['f']).resolve()
        if not path.is_relative_to(root/'src'):continue
        name=str(path.relative_to(root))
        hits=int(value)
        if hits<0:raise ValueError('Negative toggle count')
        bit,direction=meta['o'].rsplit(':',1)
        if direction not in ('0->1','1->0'):raise ValueError('Unknown toggle direction')
        identity=tuple(sorted(meta.items()))
        if identity in points:raise ValueError('Duplicate native toggle point')
        points[identity]=hits
        bit_key=tuple(sorted((k,v) for k,v in meta.items() if k!='o'))+(('bit',bit),)
        bits.setdefault(bit_key,{})[direction]=hits
        entry=files.setdefault(name,dict(total=0,hit=0,zero_examples=[]))
        entry['total']+=1;entry['hit']+=hits>0
        if not hits and len(entry['zero_examples'])<8:
            entry['zero_examples'].append(dict(line=int(meta['l']),signal=meta['o'],
                hierarchy=meta.get('h'),page=meta.get('page')))
    if not points:raise ValueError('No native project toggle points')
    if any(set(v)!={'0->1','1->0'} for v in bits.values()):
        raise ValueError('Incomplete native direction pair')
    return dict(direction_points=len(points),direction_hits=sum(h>0 for h in points.values()),
        bit_pairs=len(bits),bidirectional_bits=sum(all(h>0 for h in v.values()) for v in bits.values()),
        per_file=files)


def main():
    folder=ROOT/'build/phase4-coverage'
    coverage=json.loads((folder/'combined-report.json').read_text())
    for name,digest in coverage['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Coverage source changed: '+name)
    results={}
    for name in coverage['test_runs']:
        path=folder/(name+'.dat')
        if sha(path)!=coverage['artifact_sha256'][name+'.dat']:
            raise ValueError('Raw coverage differs: '+name)
        results[name]=summarize(path.read_text())
    result=dict(scope='Native toggle points per simulation run; hierarchy/parameter '
        'identity preserved. No cross-run bit pooling; initialization transitions '
        'are included. Quantitative review, not functional or toggle closure.',
        coverage_receipt_sha256=sha(folder/'combined-report.json'),runs=results,
        collector_sha256=sha(__file__),phase4_gate_complete=False)
    (folder/'toggle-review.json').write_text(json.dumps(result,indent=2)+'\n')
    for name,row in results.items():
        print(name,row['direction_hits'],'/',row['direction_points'],'directions;',
              row['bidirectional_bits'],'/',row['bit_pairs'],'bits exercised both ways')


if __name__=='__main__':main()
