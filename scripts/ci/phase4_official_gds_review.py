"""Review failed official run48120028489 without transferring diagnostic closure."""
import json
import re
from pathlib import Path

from phase4_coverage import ROOT,sha


def normalize(value,config):
    if isinstance(value,dict):
        return {k:normalize(v,config) for k,v in value.items() if k not in {'librelane_version','step'}}
    if isinstance(value,list):return [normalize(v,config) for v in value]
    if isinstance(value,str):
        value=value.replace(config['DESIGN_DIR'].removesuffix('/src'),'$DESIGN')
        value=value.replace(config['PDK_ROOT'],'$PDK')
        value=re.sub(r'/nix/store/[^/]+/lib/python[^/]+/site-packages/librelane','$ENGINE',value)
    return value


def paths(text):
    result=[]
    for block in text.split('Startpoint: ')[1:]:
        endpoint=re.search(r'^Endpoint: (\S+)',block,re.M)
        slack=re.search(r'^\s*(-?\d+\.\d+)\s+slack \((VIOLATED|MET)\)',block,re.M)
        if not endpoint or not slack:raise ValueError('Incomplete setup path report')
        if float(slack[1])<0:
            result.append(dict(start=block.split()[0],end=endpoint[1],slack_ns=float(slack[1])))
    if not result:raise ValueError('Missing failed setup paths')
    return result


def review():
    base=ROOT/'build/official-gds-48120028489'
    root=base/'selected/runs/wokwi';diagnostic=ROOT/'build/combined-physical-47986426763/rx-cap-margin-trial'
    current=json.loads((root/'resolved.json').read_text())
    prior=json.loads((diagnostic/'config.json').read_text())
    old=normalize(prior,prior);new=normalize(current,current)
    differences={key:dict(diagnostic=old.get(key),official=new.get(key))
        for key in sorted(old.keys()|new.keys()) if old.get(key)!=new.get(key)}
    if json.loads((base/'selected/src/config.json').read_text())!=json.loads((ROOT/'src/config.json').read_text()):
        raise ValueError('Project configuration changed since official run')
    metrics=json.loads((root/'final/metrics.json').read_text())
    report=root/'58-openroad-stapostpnr/nom_slow_1p08V_125C/max.rpt'
    violations=paths(report.read_text())
    netlist=root/'final/nl/tt_um_tripwire.nl.v'
    q={cell:pin.strip().removeprefix('\\') for cell,body in re.findall(
        r'\bsg13cmos5l_\w+\s+(_\d+_)\s+\((.*?)\);',netlist.read_text(),re.S)
        if (pin:=next(iter(re.findall(r'\.Q\(([^)]+)\)',body)),None)) is not None}
    for row in violations:
        row.update(start_signal=q[row['start']],end_signal=q[row['end']])
    key='timing__setup_vio__count__corner:nom_slow_1p08V_125C'
    if len(violations)!=metrics[key] or len(violations)!=8:
        raise ValueError('Setup report/count differs from official metrics')
    inputs=json.loads((diagnostic/'inputs.json').read_text())
    official_tools='1ab70c74e39f9212ceaacd655900aeb3f696b928'
    if official_tools not in (base/'job.log').read_text():raise ValueError('Missing official tools provenance')
    if current['PDK_ROOT'].split('/')[-1]!=inputs['pdk']:
        raise ValueError('PDK differs; version-only comparison is insufficient')
    artifacts=[root/'resolved.json',root/'final/metrics.json',report,netlist,
               diagnostic/'config.json',diagnostic/'inputs.json',base/'job.log']
    return dict(run_id=48120028489,source_revision='f4d7aba31e24595519e9a364fcf554b47f7b4309',
        official_gds_pass=False,phase4_complete=False,setup_violations=violations,
        slow_setup_wns_ns=metrics['timing__setup__wns__corner:nom_slow_1p08V_125C'],
        fast_hold_ws_ns=metrics['timing__hold__ws__corner:nom_fast_1p32V_m40C'],
        diagnostic_engine=inputs['engine'],official_engine=current['meta']['librelane_version'],
        diagnostic_tools=inputs['tools'],official_tools=official_tools,
        same_pdk=inputs['pdk'],normalized_physical_config_differences=differences,
        required_counts={k:v for k,v in metrics.items() if 'count' in k and any(
            word in k for word in ['antenna','drc','lvs','hold_vio','slew_vio','cap_vio'])},
        artifact_sha256={str(p.relative_to(ROOT)):sha(p) for p in artifacts},
        project_config_sha256=sha(ROOT/'src/config.json'),reviewer_sha256=sha(__file__),
        scope='Failed official run analysis. Normalization removes filesystem locations and engine metadata only. '
              'Matching normalized configuration is not binary/tool/SDC equivalence. Older native closure '
              'does not qualify this official run; extracted setup remains a hard failure.')


if __name__=='__main__':
    result=review()
    (ROOT/'build/phase4-official-gds-review.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Official setup WNS:',result['slow_setup_wns_ns'],'ns;',len(result['setup_violations']),'failed paths')
