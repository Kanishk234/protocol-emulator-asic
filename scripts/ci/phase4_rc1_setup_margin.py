"""Prepare one rc1 experiment: request setup repair margin; keep signoff fixed.

The source tree stays unchanged unless --apply is explicitly used on a clean
GitHub Actions checkout of the reviewed base. This is a trial, not adoption.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

from functional_setup_frontier import parse_report

BASE='f4d7aba31e24595519e9a364fcf554b47f7b4309'
CONFIG_SHA='c12106d8906fdf7cf77078702ef18b365fae659e81a3c9fdeebae2fcf0046d23'
TOOLS='1ab70c74e39f9212ceaacd655900aeb3f696b928'
KEY='GRT_RESIZER_SETUP_SLACK_MARGIN'
PLACEMENT_KEY='PL_RESIZER_SETUP_SLACK_MARGIN'
CORNERS=['nom_fast_1p32V_m40C','nom_slow_1p08V_125C','nom_typ_1p20V_25C']


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def candidate(original, margin=2.0, stage="global-route"):
    key = {"global-route": KEY, "placement": PLACEMENT_KEY}[stage]
    if margin not in (0.5, 1.0, 2.0):
        raise ValueError('Unreviewed setup repair target')
    if (original.get('CLOCK_PERIOD')!=20 or original.get(KEY)!=0 or original.get(key)!=0 or
        original.get('GRT_ALLOW_CONGESTION') is not False or
        original.get('PL_RESIZER_HOLD_SLACK_MARGIN')!=0.175 or
        original.get('GRT_RESIZER_HOLD_SLACK_MARGIN')!=0.125):
        raise ValueError('Unexpected baseline physical policy')
    updated=dict(original,**{key:margin})
    if {k for k in original.keys()|updated.keys() if original.get(k)!=updated.get(k)}!={key}:
        raise ValueError('Trial changed more than one physical repair target')
    return updated


def failures(metrics):
    failed=[]
    for corner in CORNERS:
        for field in ['timing__setup_vio__count','timing__hold_vio__count',
                      'design__max_cap_violation__count','design__max_slew_violation__count',
                      'design__max_fanout_violation__count']:
            key=field+'__corner:'+corner
            if type(metrics[key]) is not int:raise ValueError('Invalid violation count')
            if metrics[key]!=0:failed.append(key)
        for kind,minimum in [('setup',0),('hold',0.05)]:
            value=metrics[f'timing__{kind}__ws__corner:'+corner]
            if type(value) not in [int,float] or not math.isfinite(value):raise ValueError('Invalid corner slack')
            if value<minimum:failed.append(corner+' '+kind+' reserve')
    for key in ['route__antenna_violation__count','route__drc_errors',
                'klayout__drc_error__count','design__lvs_error__count']:
        if metrics[key]!=0:failed.append(key)
    return failed


def sta_config(resolved):
    return dict(resolved,meta={'version':1,'flow':['OpenROAD.STAPostPNR']},
        STA_EXTRA_CORNER_TCL_FILE=str(Path(__file__).parent/'functional_setup_frontier.tcl'))


def functional_audit(design,output,resolved,original):
    import importlib.metadata
    if importlib.metadata.version('librelane')!='3.1.0rc1':raise ValueError('Different read-only STA engine')
    steps=list((design/'runs/wokwi').glob('*-openroad-stapostpnr'))
    if len(steps)!=1:raise ValueError('Missing/ambiguous extracted STA state')
    state=steps[0]/'state_out.json';data=json.loads(state.read_text())
    paths=[Path(data[name]) for name in ['odb','nl','sdc']]+list(map(Path,data['spef'].values()))
    before={str(p):sha(p) for p in paths}
    config=output/'functional-audit-config.json';config.write_text(json.dumps(sta_config(resolved),indent=2)+'\n')
    destination=output/'functional-audit';destination.mkdir(exist_ok=False)
    subprocess.run([sys.executable,'-m','librelane','--docker-no-tty','--dockerized',
        '--pdk-root',resolved['PDK_ROOT'],'--pdk','ihp-sg13cmos5l','--manual-pdk',
        '--run-tag','functional-audit','--force-run-dir',str(destination),'--hide-progress-bar',
        '--with-initial-state',str(state),str(config)],cwd=design,check=True)
    audit_steps=list(destination.glob('*-openroad-stapostpnr'))
    if len(audit_steps)!=1:raise ValueError('Missing fresh functional STA')
    audit=audit_steps[0];fresh=json.loads((audit/'state_out.json').read_text())['metrics'];reports={}
    for corner in CORNERS:
        for kind in ['setup','hold']:
            key=f'timing__{kind}__ws__corner:'+corner
            if abs(fresh[key]-original[key])>1e-6:raise ValueError('Read-only STA differs from hardening')
        report=audit/corner/'functional_setup_frontier.rpt'
        row=parse_report(report.read_text(),corner)
        if row['worst_reported_setup_slack_ns']<=0:raise ValueError('Functional setup is not positive')
        reports[corner]=row|{'report_sha256':sha(report)}
    if before!={str(p):sha(p) for p in paths}:raise ValueError('Read-only audit changed physical inputs')
    return dict(input_sha256=before,functional_setup=reports)


def main(design,output,apply,check,margin=2.0,stage="global-route"):
    design=Path(design).resolve();output=Path(output).resolve()
    if check:
        root=design/'runs/wokwi'
        actual_tools=subprocess.check_output(['git','rev-parse','HEAD'],cwd=design/'tt',text=True).strip()
        if actual_tools!=TOOLS:raise ValueError('Different trial support-tools revision')
        resolved=json.loads((root/'resolved.json').read_text())
        if resolved['meta']['librelane_version']!='3.1.0rc1':raise ValueError('Different trial engine')
        if Path(resolved['PDK_ROOT']).name!='e73adb4045731ddec21634146d536380057f6a26':
            raise ValueError('Different trial PDK')
        expected=json.loads((output/'config.json').read_text())
        if json.loads((design/'src/config.json').read_text())!=expected:
            raise ValueError('Trial configuration changed during hardening')
        manifest=json.loads((output/'inputs.json').read_text())
        if any(sha(design/name)!=digest for name,digest in manifest['unchanged_inputs_sha256'].items()):
            raise ValueError('Hardware or official workflow changed during trial')
        metrics=json.loads((root/'final/metrics.json').read_text());failed=failures(metrics)
        audit=None
        if not failed:audit=functional_audit(design,output,resolved,metrics)
        (output/'result.json').write_text(json.dumps(dict(passed=not failed,failures=failed,
            official_qualification=False,phase4_complete=False,source=BASE,
            metrics_sha256=sha(root/'final/metrics.json'),read_only_audit=audit),indent=2)+'\n')
        if failed:raise ValueError('Trial fails unchanged strict acceptance gates: '+', '.join(failed))
        return
    source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=design,text=True).strip()
    path=design/'src/config.json'
    if source!=BASE or sha(path)!=CONFIG_SHA:raise ValueError('Different reviewed source/configuration')
    original=json.loads(path.read_text());updated=candidate(original,margin,stage)
    names={'info.yaml'}
    names|={str(p.relative_to(design)) for folder in ['src','macro']
            for p in (design/folder).rglob('*') if p.is_file()}
    names|={'.github/workflows/'+name+'.yaml' for name in ['gds','test','docs','fpga']}
    names.remove('src/config.json')
    before={name:sha(design/name) for name in sorted(names)}
    output.mkdir(parents=True,exist_ok=False)
    (output/'original-config.json').write_bytes(path.read_bytes())
    text=json.dumps(updated,indent=2)+'\n';(output/'config.json').write_text(text)
    (output/'inputs.json').write_text(json.dumps(dict(source=source,change={(KEY if stage=="global-route" else PLACEMENT_KEY):[0,margin]},
        official_workflows_changed=False,unchanged_inputs_sha256=before,
        original_config_sha256=sha(path),trial_config_sha256=sha(output/'config.json')),
        indent=2)+'\n')
    if apply:
        if os.environ.get('GITHUB_ACTIONS')!='true':raise ValueError('Apply is limited to isolated CI checkouts')
        path.write_text(text)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--design',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--apply',action='store_true');parser.add_argument('--check',action='store_true')
    parser.add_argument('--margin',type=float,choices=[0.5,1.0,2.0],default=2.0)
    parser.add_argument("--stage", choices=["global-route", "placement"], default="global-route")
    args=parser.parse_args();main(args.design,args.output,args.apply,args.check,args.margin,args.stage)
