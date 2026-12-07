"""Accept checked full-unit timer traffic against unchanged native identities."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_pin_config_coverage import COMMON
from phase4_rx_length_coverage import classify_union as prior_union
import phase4_full_pin_constant_review as full
import tripwire_spec as S

INPUTS=COMMON+['scripts/ci/promoted_rtl.vlt','test_internal/pin/test_pin_timer_boundaries.py']
CASES=[('carrier',value) for value in [0xffffff,0xaaaaaa,0x555555,512]]+[('pulse',value) for value in [4095,4094,2730]]
EXPECTED={('test_pin_timer_boundaries',f'test_wide_carrier_prefix/carrier={value}') for kind,value in CASES if kind=='carrier'}|{('test_pin_timer_boundaries',f'test_wide_pulse_prefix_and_restart/ticks={value}') for kind,value in CASES if kind=='pulse'}


def validate_collector(data,kind,value):
    if data.get('kind')!=('carrier' if kind=='carrier' else 'pulse_prefix_restart'):raise ValueError('Wrong timer observation kind')
    name='carrier' if kind=='carrier' else 'ticks'
    if type(data.get(name)) is not int or data[name]!=value:raise ValueError('Wrong timer setting')
    checks=56 if kind=='carrier' else 50
    if type(data.get('checks')) is not int or data['checks']!=checks:raise ValueError('Incomplete timer checks')
    level=S.PIN_CMD['LEVEL']<<12
    expected=[[10,S.TAGS['CTRL'],level|2048],[11,S.TAGS['CTRL'],level|32]] if kind=='carrier' else [[10,S.TAGS['DATA'],0]]
    if data.get('takes')!=expected or any(type(v) is not int for row in data['takes'] for v in row):raise ValueError('Wrong native timer commands')
    if set(data.get('source_sha256',{}))!=set(INPUTS):raise ValueError('Incomplete timer source inventory')


def review(old,config,rx,pads,lengths,timers,source_rule):
    prior=prior_union(old,config,rx,pads,lengths,source_rule,False);delta=compare(old,timers)
    classes=Counter(prior['classifications']);additional=0
    for key,value in old.items():
        if value or not timers[key] or any(run[key] for run in [config,rx,pads,lengths]):continue
        reason='source_explanation' if source_rule(dict(key))!='unresolved' else 'unresolved'
        classes[reason]-=1;classes['observed_timers_additional']+=1;additional+=1
    assert sum(classes.values())==delta['baseline_zero_directions']
    return dict(**delta,classifications=dict(sorted(classes.items())),observed_union=prior['observed_union']+additional,remaining_unresolved=classes['unresolved'])


def main(verilator):
    output=ROOT/'build/phase4-full-timer-review.json';output.unlink(missing_ok=True)
    prior_path=ROOT/'docs/reports/phase4_rx_length_coverage.json';prior=json.loads(prior_path.read_text())
    if prior['reviewer_sha256']!=sha(ROOT/'scripts/ci/phase4_rx_length_coverage.py'):raise ValueError('Changed prior reviewer')
    for group in ['source_sha256','artifact_sha256']:
        for name,digest in prior[group].items():
            if sha(ROOT/name)!=digest:raise ValueError('Changed prior input: '+name)
    stamp={name:sha(ROOT/name) for name in INPUTS}
    if any(stamp[name]!=prior['source_sha256'][name] for name in COMMON):raise ValueError('Changed shared native source')
    version=subprocess.check_output([str(verilator),'--version'],text=True).strip()
    if version!=prior['verilator_version']:raise ValueError('Wrong native coverage tool')
    folder=ROOT/'build/phase4-full-timers';artifacts={}
    for simulator in ['icarus','verilator']:
        xml=folder/(simulator+'.xml');validate_xml(xml,EXPECTED);artifacts[str(xml.relative_to(ROOT))]=sha(xml)
        for kind,value in CASES:
            path=folder/f'{simulator}-{kind}{value}.json';data=json.loads(path.read_text());validate_collector(data,kind,value)
            if data['source_sha256']!=stamp:raise ValueError('Changed run input')
            if simulator=='verilator' and (data['simulator'],data['simulator_version'])!=('Verilator','5.053 devel'):raise ValueError('Wrong coverage simulator')
            if simulator=='icarus' and data['simulator']!='Icarus Verilog':raise ValueError('Wrong cross-check simulator')
            artifacts[str(path.relative_to(ROOT))]=sha(path)
    paths=[ROOT/'build/phase4-coverage/pin-full.dat']+[ROOT/f'build/{folder}/full.dat' for folder in ['phase4-pin-config','phase4-rx-words','phase4-pad-inputs','phase4-rx-lengths','phase4-full-timers']]
    for path in paths:artifacts[str(path.relative_to(ROOT))]=sha(path)
    rules=full.rules();result=review(*(counters(path.read_text()) for path in paths),lambda meta:full.classify(meta,rules))
    if stamp!={name:sha(ROOT/name) for name in INPUTS}:raise ValueError('Changed acceptance inputs')
    result.update(source_sha256=stamp,artifact_sha256=artifacts,reviewer_sha256=sha(__file__),prior_review_sha256=sha(prior_path),verilator_version=version,
        scope='Exact FULL=1 component counter union. Four checked carrier waveforms and three long pulse-prefix/restart checks per simulator. No complete long-pulse duration, chip transfer, physical timing or Phase4 closure claim; original counters retained.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({name:result[name] for name in ['native_direction_points','baseline_zero_directions','classifications','observed_union','remaining_unresolved']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verilator',type=Path,required=True)
    main(parser.parse_args().verilator)
