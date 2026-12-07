"""Accept exact native long SHIFT prefix/restart coverage with original counters."""
import json
from collections import Counter
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_pin_config_coverage import COMMON
from phase4_rx_length_coverage import classify_union
from phase4_full_timer_coverage import review as timer_review
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full
from phase4_lean_state_review import validate_proof

PERIODS=[0xffffff,0xffff00,0xaaaaaa,0x555555]
INPUTS=COMMON+['scripts/ci/promoted_rtl.vlt','test_internal/pin/test_pin_long_periods.py']
EXPECTED={('test_pin_long_periods',f'test_wide_shift_prefix_restart/period={period}') for period in PERIODS}


def validate_collector(data,is_full,period,stamp):
    if type(data.get('full')) is not bool or data['full']!=is_full:raise ValueError('Wrong native FULL parameter')
    if type(data.get('period')) is not int or data['period']!=period:raise ValueError('Wrong native period')
    if type(data.get('checks')) is not int or data['checks']!=270:raise ValueError('Incomplete native pad checks')
    if json.dumps(data.get('takes'))!=json.dumps([[10,0,3]]):raise ValueError('Wrong native SHIFT command')
    if data.get('source_sha256')!=stamp:raise ValueError('Changed native source inventory')


def extend(old,previous,new):
    compare(old,previous);delta=compare(old,new)
    return dict(**delta,additional_observations=sum(not v and not previous[k] and bool(new[k]) for k,v in old.items()),
        observed_union=sum(not v and bool(previous[k] or new[k]) for k,v in old.items()))


def main():
    output=ROOT/'build/phase4-long-period-review.json';output.unlink(missing_ok=True)
    prior_paths=[ROOT/'docs/reports'/name for name in ['phase4_rx_length_coverage.json','phase4_full_timer_coverage.json']]
    priors=[json.loads(p.read_text()) for p in prior_paths]
    for prior,helper in zip(priors,['phase4_rx_length_coverage.py','phase4_full_timer_coverage.py']):
        if prior['reviewer_sha256']!=sha(ROOT/'scripts/ci'/helper):raise ValueError('Changed previous reviewer')
        for group in ['source_sha256','artifact_sha256']:
            for name,digest in prior[group].items():
                if sha(ROOT/name)!=digest:raise ValueError('Changed prior evidence: '+name)
    validate_proof(json.loads((ROOT/'docs/reports/phase4_lean_disabled_state.json').read_text()))
    stamp={name:sha(ROOT/name) for name in INPUTS};folder=ROOT/'build/phase4-long-periods';artifacts={};provenance=folder/'compiled-bench-provenance.json';benches=json.loads(provenance.read_text());results={}
    if set(benches)!={'full','lean'}:raise ValueError('Missing native bench provenance')
    for kind in ['full','lean']:
        bench=benches[kind];binary=ROOT/bench['binary'];manifest=binary.parent/'Vtop__verFiles.dat'
        if sha(binary)!=bench['binary_sha256'] or sha(manifest)!=bench['compile_manifest_sha256']:raise ValueError('Changed compiled native bench')
        if sha(prior_paths[0])!=bench['prior_review_sha256'] or bench['compiler_version']!=priors[0]['verilator_version']:raise ValueError('Wrong native compiler provenance')
        bound=bench['checked_compile_inputs_sha256'];expected={name for name in stamp if name.startswith('src/')}|{'test_internal/pin/tb_pin.v','scripts/ci/promoted_rtl.vlt'}
        if set(bound)!=expected or any(stamp[name]!=digest for name,digest in bound.items()):raise ValueError('Changed/incomplete native compile sources')
        for p in [binary,manifest]:artifacts[str(p.relative_to(ROOT))]=sha(p)
        for sim in ['icarus','verilator']:
            xml=folder/f'{kind}-{sim}.xml';validate_xml(xml,EXPECTED);artifacts[str(xml.relative_to(ROOT))]=sha(xml)
            for period in PERIODS:
                path=folder/f'{kind}-{sim}-{period}.json';data=json.loads(path.read_text());validate_collector(data,kind=='full',period,stamp)
                expected_sim=('Verilator','5.053 devel') if sim=='verilator' else ('Icarus Verilog','12.0 (stable)')
                if (data['simulator'],data['simulator_version'])!=expected_sim:raise ValueError('Wrong native simulator')
                artifacts[str(path.relative_to(ROOT))]=sha(path)
            log=folder/f'{kind}-{sim}.log';artifacts[str(log.relative_to(ROOT))]=sha(log)
        paths=[ROOT/f'build/phase4-coverage/pin-{kind}.dat']+[ROOT/f'build/{name}/{kind}.dat' for name in ['phase4-pin-config','phase4-rx-words','phase4-pad-inputs','phase4-rx-lengths']]
        if kind=='full':paths+=[ROOT/'build/phase4-full-timers/full.dat']
        paths+=[folder/(kind+'.dat')]
        for path in paths:artifacts[str(path.relative_to(ROOT))]=sha(path)
        old,*runs=[counters(path.read_text()) for path in paths];new=runs.pop();rule_set=(full if kind=='full' else lean).rules()
        rule=(lambda m:full.classify(m,rule_set)) if kind=='full' else (lambda m:lean.classify(m,rule_set))
        prior=timer_review(old,*runs,rule) if kind=='full' else classify_union(old,*runs,rule,True)
        classes=Counter(prior['classifications']);additional=0
        previous={k:max(r[k] for r in runs) for k in old};delta=extend(old,previous,new)
        for key,value in old.items():
            if value or previous[key] or not new[key]:continue
            if rule(dict(key))!='unresolved':raise ValueError('Native observation contradicts source explanation')
            if kind=='lean':
                from phase4_lean_state_review import classify as state
                if state(dict(key)):raise ValueError('Native observation contradicts disabled-state proof')
            classes['unresolved']-=1;classes['observed_long_period_additional']+=1;additional+=1
        if sum(classes.values())!=delta['baseline_zero_directions'] or classes['unresolved']<0:raise ValueError('Invalid exact accounting')
        results[kind]=dict(**delta,classifications=dict(sorted(classes.items())),remaining_unresolved=classes['unresolved'])
    if stamp!={name:sha(ROOT/name) for name in INPUTS}:raise ValueError('Changed acceptance sources')
    artifacts[str(provenance.relative_to(ROOT))]=sha(provenance)
    results.update(source_sha256=stamp,artifact_sha256=artifacts,prior_receipts_sha256={str(p.relative_to(ROOT)):sha(p) for p in prior_paths},reviewer_sha256=sha(__file__),compiled_bench_provenance=benches,
        scope='Exact native full/lean component unions; checked wide timed SHIFT prefix and restart only, no complete long-burst duration, chip transfer, physical timing or coverage gate closure. Original counters retained.',phase4_gate_complete=False)
    output.write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps({kind:{name:results[kind][name] for name in ['additional_observations','observed_union','remaining_unresolved']} for kind in ['full','lean']},indent=2))


if __name__=='__main__':main()
