"""Accept native wide BITSYNC frame words/counters on exact full-unit IDs."""
import json
from collections import Counter
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_pin_config_coverage import COMMON
from phase4_full_pin_constant_review import rules,classify
import tripwire_spec as S

CASES=[(2047,0),(1365,5),(682,10),(31,31)]
INPUTS=COMMON+['scripts/ci/promoted_rtl.vlt','test_internal/pin/test_pin_bs_wide_frames.py']
EXPECTED={('test_pin_bs_wide_frames',f'test_long_frame_setn_words_verdict/case={case}/order={order}') for case in range(4) for order in [0,1]}


def expected(length,encoded,order):
    pattern=[0xa55a,0x5aa5,0,0xffff];bits=[]
    while len(bits)<length:
        word=pattern[(len(bits)//16)%4]
        bits.extend(int(bool(word & (1<<bit))) for bit in range(15,-1,-1))
    bits=bits[:length];bits[0]=0;size=encoded if 1<=encoded<=16 else 16
    publications=[]
    for first in range(0,length,size):
        part=bits[first:first+size];value=0
        for bit in (part if order else reversed(part)):value=value*2+bit
        final=first+len(part)==length
        publications.append([308+8*(first+len(part)-1),S.TAGS['EVENT'] if final else S.TAGS['DATA'],value&4095 if final else value])
    takes=[[10,S.TAGS['CTRL'],S.PIN_CMD['SETN']<<12|32|encoded],[11,S.TAGS['CTRL'],S.PIN_CMD['FRAME']<<12|2048|length]]
    return dict(length=length,encoded=encoded,order=order,bits=bits,publications=publications,takes=takes)


def validate_collector(data,length,encoded,order,stamp):
    for key,value in expected(length,encoded,order).items():
        if json.dumps(data.get(key))!=json.dumps(value):raise ValueError('Wrong/incomplete native wide frame: '+key)
    if data.get('source_sha256')!=stamp:raise ValueError('Changed native sources')


def review(old,previous,new,source_rule):
    compare(old,previous);result=compare(old,new);classes=Counter()
    for key,value in old.items():
        if value:continue
        reason='observed_prior' if previous[key] else 'observed_wide_frames_additional' if new[key] else 'source_explanation' if source_rule(dict(key))!='unresolved' else 'unresolved'
        if new[key] and not previous[key] and source_rule(dict(key))!='unresolved':raise ValueError('New hit contradicts exact source explanation')
        classes[reason]+=1
    return dict(**result,classifications=dict(sorted(classes.items())),observed_union=classes['observed_prior']+classes['observed_wide_frames_additional'],remaining_unresolved=classes['unresolved'])


def main():
    output=ROOT/'build/phase4-bs-wide-review.json';output.unlink(missing_ok=True)
    prior_path=ROOT/'docs/reports/phase4_long_period_coverage.json';prior=json.loads(prior_path.read_text())
    if prior['reviewer_sha256']!=sha(ROOT/'scripts/ci/phase4_long_period_coverage.py'):raise ValueError('Changed prior reviewer')
    for group in ['source_sha256','artifact_sha256']:
        for name,digest in prior[group].items():
            if sha(ROOT/name)!=digest:raise ValueError('Changed prior evidence: '+name)
    stamp={name:sha(ROOT/name) for name in INPUTS};folder=ROOT/'build/phase4-bs-wide';artifacts={}
    for sim in ['icarus','verilator']:
        xml=folder/(sim+'.xml');validate_xml(xml,EXPECTED);artifacts[str(xml.relative_to(ROOT))]=sha(xml)
        for length,encoded in CASES:
            for order in [0,1]:
                path=folder/f'{sim}-n{length}-setn{encoded}-order{order}.json';data=json.loads(path.read_text());validate_collector(data,length,encoded,order,stamp)
                native=('Verilator','5.053 devel') if sim=='verilator' else ('Icarus Verilog','12.0 (stable)')
                if (data['simulator'],data['simulator_version'])!=native:raise ValueError('Wrong native simulator')
                artifacts[str(path.relative_to(ROOT))]=sha(path)
        log=folder/(sim+'.log');artifacts[str(log.relative_to(ROOT))]=sha(log)
    provenance=folder/'compiled-bench-provenance.json';record=json.loads(provenance.read_text());bench=record['bench']
    if record['prior_review_sha256']!=sha(prior_path) or bench!=prior['compiled_bench_provenance']['full']:raise ValueError('Changed native compilation provenance')
    binary=ROOT/bench['binary'];manifest=binary.parent/'Vtop__verFiles.dat'
    if sha(binary)!=bench['binary_sha256'] or sha(manifest)!=bench['compile_manifest_sha256']:raise ValueError('Changed native bench')
    if any(stamp[name]!=digest for name,digest in bench['checked_compile_inputs_sha256'].items()):raise ValueError('Changed compile inputs')
    for path in [binary,manifest,provenance]:artifacts[str(path.relative_to(ROOT))]=sha(path)
    paths=[ROOT/'build/phase4-coverage/pin-full.dat']+[ROOT/f'build/{name}/full.dat' for name in ['phase4-pin-config','phase4-rx-words','phase4-pad-inputs','phase4-rx-lengths','phase4-full-timers','phase4-long-periods']]
    old,*runs=[counters(path.read_text()) for path in paths];previous={key:max(run[key] for run in runs) for key in old};new=folder/'full.dat'
    for path in paths+[new]:artifacts[str(path.relative_to(ROOT))]=sha(path)
    rule=rules();result=review(old,previous,counters(new.read_text()),lambda m:classify(m,rule))
    if stamp!={name:sha(ROOT/name) for name in INPUTS}:raise ValueError('Changed acceptance sources')
    result.update(source_sha256=stamp,artifact_sha256=artifacts,prior_review_sha256=sha(prior_path),reviewer_sha256=sha(__file__),compiled_bench_provenance=record,
        scope='Exact native full-unit group union. Finite external NRZ/no-stuffing/no-CRC wide frames with exact word/verdict payload and clock checks. No expanded CAN, chip transfer, physical timing or whole coverage gate claim.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({name:result[name] for name in ['classifications','observed_union','remaining_unresolved']},indent=2))


if __name__=='__main__':main()
