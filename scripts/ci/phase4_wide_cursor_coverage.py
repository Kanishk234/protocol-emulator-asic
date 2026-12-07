"""Accept native prescaled cursor traffic without changing original counters."""
import json
from collections import Counter
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_pin_config_coverage import COMMON
from phase4_lean_state_review import classify as state_classify
import phase4_full_pin_constant_review as full
import phase4_lean_constant_review as lean
import tripwire_spec as S

INPUTS=COMMON+['scripts/ci/promoted_rtl.vlt','test_internal/pin/test_pin_wide_cursor.py']
EXPECTED={('test_pin_wide_cursor',f'test_prescaled_cursor_and_restart/kind={kind}/pattern={pattern}') for kind in ['level','gap'] for pattern in range(4)}


def expected(kind,pattern):
    delay=([2047,1365,682,1] if kind=='level' else [4095,2730,1365,1])[pattern]
    first=S.PIN_CMD['LEVEL']<<12|2048;last=S.PIN_CMD['LEVEL']<<12
    tokens=[first,last|delay] if kind=='level' else [first,S.PIN_CMD['GAP']<<12|delay,last]
    return delay,[[10+i,S.TAGS['CTRL'],word] for i,word in enumerate(tokens)]


def validate_collector(data,is_full,kind,pattern,stamp):
    delay,takes=expected(kind,pattern)
    expected_data=dict(full=is_full,kind=kind,pattern=pattern,delay=delay,checks=300,takes=takes,source_sha256=stamp)
    for key,value in expected_data.items():
        if json.dumps(data.get(key),sort_keys=True)!=json.dumps(value,sort_keys=True):raise ValueError('Wrong/incomplete native cursor observation: '+key)


def review(old,previous,new,source_rule,proof_rule):
    compare(old,previous);delta=compare(old,new);classes=Counter()
    for key,value in old.items():
        if value:continue
        source=source_rule(dict(key))!='unresolved';proof=bool(proof_rule(dict(key)))
        if source and proof:raise ValueError('Overlapping exact source/proof classification')
        if new[key] and not previous[key] and (source or proof):raise ValueError('New hit contradicts source/proof explanation')
        reason='observed_prior' if previous[key] else 'observed_cursor_additional' if new[key] else 'source_explanation' if source else 'proved_disabled_state' if proof else 'unresolved'
        classes[reason]+=1
    return dict(**delta,classifications=dict(sorted(classes.items())),observed_union=classes['observed_prior']+classes['observed_cursor_additional'],remaining_unresolved=classes['unresolved'])


def main():
    output=ROOT/'build/phase4-wide-cursor-review.json';output.unlink(missing_ok=True)
    prior_paths=[ROOT/'docs/reports'/name for name in ['phase4_long_period_coverage.json','phase4_bs_wide_coverage.json']];priors=[json.loads(p.read_text()) for p in prior_paths]
    for prior,helper in zip(priors,['phase4_long_period_coverage.py','phase4_bs_wide_coverage.py']):
        if prior['reviewer_sha256']!=sha(ROOT/'scripts/ci'/helper):raise ValueError('Changed previous reviewer')
        for group in ['source_sha256','artifact_sha256']:
            for name,digest in prior[group].items():
                if sha(ROOT/name)!=digest:raise ValueError('Changed previous evidence: '+name)
    folder=ROOT/'build/phase4-wide-cursor';stamp={name:sha(ROOT/name) for name in INPUTS};artifacts={};result={}
    provenance=folder/'compiled-bench-provenance.json';compiled=json.loads(provenance.read_text())
    if compiled['prior_review_sha256']!=sha(prior_paths[0]) or compiled['benches']!=priors[0]['compiled_bench_provenance']:raise ValueError('Changed native compiler provenance')
    for kind in ['full','lean']:
        bench=compiled['benches'][kind];binary=ROOT/bench['binary'];manifest=binary.parent/'Vtop__verFiles.dat'
        if sha(binary)!=bench['binary_sha256'] or sha(manifest)!=bench['compile_manifest_sha256']:raise ValueError('Changed compiled native bench')
        if any(stamp[name]!=digest for name,digest in bench['checked_compile_inputs_sha256'].items()):raise ValueError('Changed native compilation input')
        for p in [binary,manifest]:artifacts[str(p.relative_to(ROOT))]=sha(p)
        for sim in ['icarus','verilator']:
            xml=folder/f'{kind}-{sim}.xml';validate_xml(xml,EXPECTED);artifacts[str(xml.relative_to(ROOT))]=sha(xml)
            for command in ['level','gap']:
                for pattern in range(4):
                    path=folder/f'{kind}-{sim}-{command}{pattern}.json';data=json.loads(path.read_text());validate_collector(data,kind=='full',command,pattern,stamp)
                    native=('Verilator','5.053 devel') if sim=='verilator' else ('Icarus Verilog','12.0 (stable)')
                    if (data['simulator'],data['simulator_version'])!=native:raise ValueError('Wrong native simulator')
                    artifacts[str(path.relative_to(ROOT))]=sha(path)
            log=folder/f'{kind}-{sim}.log';artifacts[str(log.relative_to(ROOT))]=sha(log)
        paths=[ROOT/f'build/phase4-coverage/pin-{kind}.dat']+[ROOT/f'build/{name}/{kind}.dat' for name in ['phase4-pin-config','phase4-rx-words','phase4-pad-inputs','phase4-rx-lengths']]
        if kind=='full':paths+=[ROOT/'build/phase4-full-timers/full.dat']
        paths+=[ROOT/f'build/phase4-long-periods/{kind}.dat']
        if kind=='full':paths+=[ROOT/'build/phase4-bs-wide/full.dat']
        old,*runs=[counters(p.read_text()) for p in paths];previous={key:max(run[key] for run in runs) for key in old};new=folder/(kind+'.dat')
        for p in paths+[new]:artifacts[str(p.relative_to(ROOT))]=sha(p)
        rule=(full if kind=='full' else lean).rules();classify=(lambda m:full.classify(m,rule)) if kind=='full' else (lambda m:lean.classify(m,rule))
        result[kind]=review(old,previous,counters(new.read_text()),classify,(lambda m:False) if kind=='full' else state_classify)
    if stamp!={name:sha(ROOT/name) for name in stamp}:raise ValueError('Changed acceptance inputs')
    artifacts[str(provenance.relative_to(ROOT))]=sha(provenance)
    result.update(source_sha256=stamp,artifact_sha256=artifacts,prior_receipts_sha256={str(p.relative_to(ROOT)):sha(p) for p in prior_paths},compiled_bench_provenance=compiled,reviewer_sha256=sha(__file__),
        scope='Exact native full/lean unions with checked prescaled LEVEL/GAP waveform/restart. Delay1 completes; wider delays are finite prefixes. No chip, physical timing, long-duration or whole coverage gate claim.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({kind:{name:result[kind][name] for name in ['classifications','observed_union','remaining_unresolved']} for kind in ['full','lean']},indent=2))


if __name__=='__main__':main()
