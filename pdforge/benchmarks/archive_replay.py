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


def paired_replay(screen_archive,extracted_archive,screen_sha256,extracted_sha256):
    from pdforge.adapters.backends import verify_bundle
    from pdforge.core.evidence import inside
    from pdforge.core.diagnostics import compare
    import importlib.util
    if sha(screen_archive)!=screen_sha256 or sha(extracted_archive)!=extracted_sha256:
        raise ValueError('Paired archive provenance mismatch')
    root=ROOT/'pdforge/.local'/('paired-replay-'+str(uuid.uuid4()));root.mkdir(parents=True)
    with zipfile.ZipFile(screen_archive) as z:
        trial=json.loads(z.read('trial_inputs.json'))
        total=0
        for name in ['trial_inputs.json','engine.json',*trial['candidate_inputs']]:
            info=z.getinfo(name);total+=info.file_size
            if total>200_000_000:raise ValueError('Selected input copy budget exceeded')
            target=inside(root,name);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(name))
        frontier=root/'frontier.rpt'
        frontier.write_bytes(z.read('runs/audit/pnr-nom_slow_1p08V_125C-0/1-openroad-stamidpnr/functional_setup_frontier.rpt'))
        screen=json.loads(z.read('runs/audit/screen_result.json'))
    provenance=verify_bundle(root,trial['candidate_inputs'])
    if screen['trial_inputs_sha256']!=sha(root/'trial_inputs.json') or screen['engine_sha256']!=sha(root/'engine.json'):
        raise ValueError('Screen result manifest mismatch')
    expected=screen['reports']['pnr']['nom_slow_1p08V_125C']['repeated_evidence_sha256'][0]['functional_setup_frontier.rpt']
    if sha(frontier)!=expected:raise ValueError('Frontier differs from audited screen evidence')
    spec=importlib.util.spec_from_file_location('pdforge_frontier',ROOT/'scripts/ci/functional_setup_frontier.py')
    parser=importlib.util.module_from_spec(spec);spec.loader.exec_module(parser)
    restricted=parser.parse_report(frontier.read_text(),'nom_slow_1p08V_125C')
    with zipfile.ZipFile(extracted_archive) as z:
        setup=root/'extracted.rpt';setup.write_bytes(z.read('runs/wokwi/58-openroad-stapostpnr/nom_slow_1p08V_125C/max.rpt'))
    early=parse_sta(frontier,'global_route','nom_slow_1p08V_125C','ns')
    late=parse_sta(setup,'extracted','nom_slow_1p08V_125C','ns')
    target=[r for r in compare(early,late)['paths'] if r['status']=='matched' and r['start']=='_47918_' and r['end']=='_49360_']
    if len(target)!=1 or abs(target[0]['slack_delta_ns']+4.072649)>1e-6:
        raise ValueError('Known matched-path regression differs')
    return {'kind':'Known-label matched-path parser regression; not held-out autonomy evaluation',
        'screen_run':45921497134,'extracted_run':45926954285,'screen_archive_sha256':screen_sha256,
        'extracted_archive_sha256':extracted_sha256,'screen_provenance':provenance,'candidate_inputs_verified':len(trial['candidate_inputs']),
        'restricted_frontier':restricted,'matched_path':target[0],'parser_regression_passed':True,
        'baseline_compatibility':'Screen candidate verified; full official input-map equivalence not independently reconstructed',
        'physical_qualified':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('--sha256',required=True)
    p.add_argument('--screen');p.add_argument('--screen-sha256')
    a=p.parse_args()
    if a.screen and not a.screen_sha256:p.error('--screen-sha256 required')
    result=paired_replay(a.screen,a.archive,a.screen_sha256,a.sha256) if a.screen else replay(a.archive,a.sha256)
    print(json.dumps(result,indent=2))
