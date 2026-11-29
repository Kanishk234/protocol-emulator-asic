"""Real SE0 parser regression; documented labels are not a held-out autonomy test."""
import argparse
from collections import Counter
import json
from pathlib import Path
import uuid
import zipfile
from pdforge.core.evidence import ROOT,sha
from pdforge.core.diagnostics import parse_sta,diagnose
from pdforge.adapters.metrics import ingest_metrics
from pdforge.core.reasoning import triage


def replay(archive,expected_sha256):
    if sha(archive)!=expected_sha256:raise ValueError('Archive provenance mismatch')
    dest=ROOT/'pdforge/.local'/('se0-replay-'+str(uuid.uuid4()));dest.mkdir(parents=True)
    names={'setup.rpt':'runs/wokwi/58-openroad-stapostpnr/nom_slow_1p08V_125C/max.rpt',
           'hold.rpt':'runs/wokwi/58-openroad-stapostpnr/nom_fast_1p32V_m40C/min.rpt',
           'metrics.json':'runs/wokwi/final/metrics.json'}
    with zipfile.ZipFile(archive) as z:
        for output,name in names.items():
            info=z.getinfo(name)
            if info.file_size>50_000_000:raise ValueError('Selected report exceeds replay budget')
            (dest/output).write_bytes(z.read(info))
    setup=parse_sta(dest/'setup.rpt','extracted','nom_slow_1p08V_125C','ns')
    hold=parse_sta(dest/'hold.rpt','extracted','nom_fast_1p32V_m40C','ns')
    failing=[p for p in setup['paths'] if p['slack_ns']<0]
    endpoints={p['end']:min(q['slack_ns'] for q in failing if q['end']==p['end']) for p in failing}
    observed={'failing_endpoints':len(endpoints),'worst_setup_ns':setup['worst_reported_slack_ns'],
              'observed_negative_endpoint_sum_ns':sum(endpoints.values()),
              'worst_path_transitions':len(setup['paths'][0]['transitions']),
              'unique_failing_launches':len({p['start'] for p in failing}),
              'worst_reported_hold_ns':hold['worst_reported_slack_ns']}
    expected={'failing_endpoints':52,'worst_setup_ns':-1.437336,'observed_negative_endpoint_sum_ns':-19.197251,
              'worst_path_transitions':152,'unique_failing_launches':1}
    if any(abs(observed[k]-v)>1e-6 for k,v in expected.items()):raise ValueError('SE0 parser regression differs from archive labels')
    metrics=ingest_metrics(dest/'metrics.json','extracted')
    return {'case':'SE0 official 45926954285','kind':'known-label parser replay; not held-out closure benchmark',
            'archive_sha256':expected_sha256,'source_revision':'bd023fc8b12024238193f3baae18bc97beb0da0d',
            'observed':observed,'evidence':{k:sha(dest/k) for k in names},'reported_setup_paths':len(setup['paths']),
            'diagnosis':diagnose(setup),'triage':triage(metrics),'parser_regression_passed':True,
            'limitations':['Negative endpoint sum matches documented TNS but report completeness is not assumed',
                           'Launch-to-RTL mapping not independently reconstructed','No stage-to-stage causal attribution from this archive alone'],
            'physical_qualified':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('--sha256',required=True)
    a=p.parse_args();print(json.dumps(replay(a.archive,a.sha256),indent=2))
