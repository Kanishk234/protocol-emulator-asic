"""Fresh read-only native STA at every pinned corner, with collateral checks.

Cumulative LibreLane state metrics are not proof of a current stage/corner.
Only metrics emitted by each fresh STA command are used here. This is a stage
screen, never DRC/LVS, extracted timing or official qualification.
"""
import json
from pathlib import Path
import re
from pdforge.core.evidence import pins,sha,inside


def audit(runner,config,config_file,state_path,state):
    from .physical_runner import native_state
    root=runner.results/'audit';root.mkdir()
    # Freeze native views across all diagnostic invocations.
    def host(value):
        if not isinstance(value,str) or not value.startswith('/work/'):
            raise ValueError('Audit input outside native mount')
        return inside(runner.root,value[6:])
    frozen={key:sha(host(state[key])) for key in ('odb','def','nl','sdc') if state.get(key)}
    if set(frozen)!={'odb','def','nl','sdc'}:raise ValueError('Audit requires exact physical views')
    observations={};unknowns=[];evidence=[]
    for corner in pins()['CORNERS']:
        repeated=[]
        for iteration in range(2):
            name=corner+'-'+str(iteration)
            c={**config,'meta':{'version':1,'flow':['OpenROAD.STAMidPNR']},'PNR_CORNERS':[corner]}
            if runner.job['kind']=='archive_flow':
                c['STA_EXTRA_CORNER_TCL_FILE']='/work/design/audit_helpers/status_merge_screen_audit.tcl'
            path=config_file.parent/('config_pdforge_audit_'+name+'.json')
            path.write_text(json.dumps(c,indent=2)+'\n')
            output=root/name;output.mkdir()
            runner.docker(['python3','-m','librelane','--manual-pdk','--pdk-root',runner.pdk_root,
                '--pdk','ihp-sg13cmos5l','--hide-progress-bar','--with-initial-state',
                '/work/'+str(state_path.relative_to(runner.root)),'--force-run-dir',
                '/work/'+str(output.relative_to(runner.root)),
                '/work/'+str(path.relative_to(runner.root))],'fresh-sta-'+name,pdk=True)
            steps=list(output.glob('*-openroad-stamidpnr'))
            if len(steps)!=1:raise ValueError('Fresh native STA step missing')
            metric_file=steps[0]/'or_metrics_out.json'
            raw,missing=native_state_metrics(metric_file)
            unknowns.extend({'corner':corner,'iteration':iteration,**v} for v in missing)
            selected={k:v for k,v in raw.items() if k.endswith('corner:'+corner) and k.startswith(('timing__','design__max_'))}
            if runner.job['kind']=='archive_flow':
                # Preserve the existing profile's unclamped functional frontier
                # requirement; zero worst-slack metrics are not positive margin.
                import importlib.util
                from pdforge.core.evidence import ROOT
                parser=ROOT/'scripts/ci/functional_setup_frontier.py'
                provenance=json.loads((runner.root/'design/trial_inputs.json').read_text())
                if sha(parser)!=provenance['report_parser_sha256']:
                    raise ValueError('Existing functional parser differs from reviewed archive')
                spec=importlib.util.spec_from_file_location('pdforge_profile_frontier',parser)
                module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
                frontier=module.parse_report((steps[0]/'functional_setup_frontier.rpt').read_text(),corner)
                selected['functional__setup__ws__corner:'+corner]=frontier['worst_reported_setup_slack_ns']
            for kind in ('max.rpt','min.rpt'):
                report=steps[0]/kind
                values=re.findall(r'([-+]?[0-9]+\.[0-9]+)\s+[-+0-9.]+\s+clock uncertainty',report.read_text())
                if not values or any(abs(abs(float(v))-.25)>1e-9 for v in values):
                    raise ValueError('Fresh report does not confirm unchanged clock uncertainty')
            repeated.append(selected)
            evidence.append({'corner':corner,'iteration':iteration,'path':str(metric_file.relative_to(runner.results)),
                             'sha256':sha(metric_file),'unknowns':missing})
        if repeated[0]!=repeated[1]:raise ValueError('Fresh repeated STA values differ')
        required=[f'timing__{kind}__ws__corner:{corner}' for kind in ('setup','hold')]
        required += [f'timing__{kind}_vio__count__corner:{corner}' for kind in ('setup','hold')]
        required += [f'design__max_{kind}_violation__count__corner:{corner}' for kind in ('slew','cap','fanout')]
        if runner.job['kind']=='archive_flow':required.append('functional__setup__ws__corner:'+corner)
        for key in required:
            value=repeated[0].get(key)
            if value is None:observations[key]={'value':None,'status':'unknown'}
            else:
                limit=.05 if key.startswith('timing__hold__ws') and corner==pins()['CORNERS'][0] else 0
                passed=value>0 if key.startswith('functional__') else value>=limit if '__ws__' in key else value==0
                observations[key]={'value':value,'limit':limit,'status':'pass' if passed else 'fail'}
    if frozen!={key:sha(host(state[key])) for key in frozen}:raise ValueError('Read-only audit changed physical views')
    result={'stage':runner.job['stage'],'corners':list(pins()['CORNERS']),'observations':observations,
            'timing_electrical_feasible':all(v['status']=='pass' for v in observations.values()),
            'unknown_metrics':unknowns,'fresh_evidence':evidence,'unchanged_views':frozen,
            'scope':'Fresh repeated all-corner stage timing/electrical checks only; routing/antenna/power/DRC/LVS/area remain independent',
            'official_signoff':False,'physical_qualified':False}
    (runner.results/'stage_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def native_state_metrics(path):
    # Native state decoder intentionally admits sentinels only under metrics.
    from .physical_runner import native_state
    data=json.loads(Path(path).read_text(),parse_constant=lambda value:float(value))
    import math
    unknown=[]
    for key,value in data.items():
        if isinstance(value,(int,float)) and (not math.isfinite(value) or (key.startswith('timing__') and abs(value)>=1e29)):
            unknown.append({'key':key,'native_literal':str(value)})
            data[key]=None
    return data,unknown
