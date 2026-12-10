"""Read-only extracted STA on an exact successful official candidate artifact."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from functional_setup_frontier import parse_report
from status_merge_screen import CORNERS, invoke, qualify_corner
from protocol_replay import validate_metadata


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_engine_version(config, pdk, installed_version):
    """Require the audit engine to match the exact official artifact."""
    expected = pdk.get('FLOW_VERSION')
    if not isinstance(expected, str) or not expected:
        raise ValueError('Official artifact is missing its flow version')
    if config.get('meta', {}).get('librelane_version') != expected:
        raise ValueError('Extracted STA config differs from official flow version')
    if installed_version != expected:
        raise ValueError('Audit LibreLane version differs from official flow version')
    return expected


def main(candidate, pdk_root, output):
    candidate, pdk_root, output = map(lambda p: Path(p).resolve(), (candidate, pdk_root, output))
    root = Path(__file__).resolve().parents[2]
    run = json.loads((root/'build/timing-source.json').read_text())
    if run['status'] != 'completed' or run['conclusion'] != 'success' or run['path'] != '.github/workflows/gds.yaml':
        raise ValueError('Not a successful official GDS workflow')
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=candidate,text=True).strip() != run['head_sha']:
        raise ValueError('Wrong candidate revision')
    physical = candidate/'runs/wokwi'
    validate_metadata(run, json.loads((physical/'final/commit_id.json').read_text()),
                      expected_branch=run['head_branch'])
    steps = list(physical.glob('*-openroad-stapostpnr'))
    if len(steps) != 1:
        raise ValueError('Expected one official extracted STA step')
    step = steps[0]
    config = json.loads((step/'config.json').read_text())
    state = json.loads((step/'state_in.json').read_text())
    old_root = '/home/runner/work/protocol-emulator-asic/protocol-emulator-asic'
    old_pdk = config['PDK_ROOT']
    pdk = json.loads((root/'submission/tt_submission/pdk.json').read_text())
    if pdk['PDK'] != 'ihp-sg13cmos5l' or Path(old_pdk).name != pdk['PDK_VERSION']:
        raise ValueError('Different official PDK identity')

    def rebase(item):
        if isinstance(item, dict): return {k: rebase(v) for k,v in item.items()}
        if isinstance(item, list): return [rebase(v) for v in item]
        if isinstance(item, str): return item.replace(old_root,str(candidate)).replace(old_pdk,str(pdk_root))
        return item

    config, state = rebase(config), rebase(state)
    if config['CLOCK_PERIOD'] != 20 or config['PNR_SDC_FILE'] is not None or config['SIGNOFF_SDC_FILE'] is not None:
        raise ValueError('Unexpected official timing constraints')
    import importlib.metadata
    validate_engine_version(config, pdk, importlib.metadata.version('librelane'))
    paths = [Path(state['odb']), Path(state['nl']), *map(Path,state['spef'].values())]
    if not paths or any(not p.is_file() for p in paths):
        raise ValueError('Missing exact extracted input')
    before = {str(p):sha(p) for p in paths}
    output.mkdir(parents=True,exist_ok=False)
    bound = output/'state.json'; bound.write_text(json.dumps(state))
    config['meta'] = {'version':1,'flow':['OpenROAD.STAPostPNR']}
    config['STA_EXTRA_CORNER_TCL_FILE'] = str(root/'scripts/ci/functional_setup_frontier.tcl')
    cfg = output/'config.json';cfg.write_text(json.dumps(config,indent=2)+'\n')
    # Reuse the qualified invocation wrapper: eager Docker options (including
    # no-TTY) must precede --dockerized in LibreLane's CLI.
    invoke(root, cfg, output/'sta', pdk_root, source=bound)
    sta, = (output/'sta').glob('*-openroad-stapostpnr')
    metrics = json.loads((sta/'state_out.json').read_text())['metrics']
    official = json.loads((physical/'final/metrics.json').read_text())
    reports, failures = {}, []
    for corner in CORNERS:
        for kind in ('setup', 'hold'):
            key = f'timing__{kind}__ws__corner:{corner}'
            if abs(metrics[key] - official[key]) > 1e-6:
                raise ValueError('Fresh STA differs from official corner slack: '+key)
        report = sta/corner/'functional_setup_frontier.rpt'
        parsed = parse_report(report.read_text(),corner)
        failures.extend(qualify_corner(metrics,parsed,corner))
        reports[corner] = parsed | {'report_sha256':sha(report)}
    if before != {str(p):sha(p) for p in paths}:
        raise ValueError('Extracted inputs changed during read-only STA')
    row = dict(official_run=run['id'], source_sha=run['head_sha'],
               input_sha256=before, functional_setup=reports, failures=failures,
               passed=not failures, read_only=True, official_workflow_changed=False)
    (output/'summary.json').write_text(json.dumps(row,indent=2)+'\n')
    if failures: raise ValueError('Functional setup or unchanged corner gates failed')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',default='candidate')
    p.add_argument('--pdk-root',default='/home/runner/pdk')
    p.add_argument('--output',default='build/official-timing-audit')
    a=p.parse_args();main(a.candidate,a.pdk_root,a.output)
