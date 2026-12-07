"""Accept all-slot action/condition and routine SRAM native lane coverage."""
import json
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_lane_constant_review import classify,rules
from phase4_lane_payload_coverage import INPUTS as PAYLOAD_INPUTS
from collections import Counter

INPUTS=[name.replace('test_lane_payloads.py','test_lane_slot_fields.py') for name in PAYLOAD_INPUTS]
EXPECTED={('test_lane_slot_fields','test_all_slot_fields_and_conditions'),('test_lane_slot_fields','test_wide_sram_routines_and_busy_calls')}


def validate_collectors(action,routine,stamp):
    for name,value in dict(actions=1536,conditions=768,fired=192,blocked=576).items():
        if type(action.get(name)) is not int or action[name]!=value:raise ValueError('Incomplete lane action/condition checks')
    cases=[dict(word=word,address=address,returned=True,stores=1,outputs=1,getk=word,ldih=65535,preemptions=1)
        for word,address in zip([65535,0,43690,21845],[320,448,256,384])]
    shifts=[dict(operation=op,encoded=encoded,result=result) for op,encoded,result in [('EXT',0,0),('EXT',255,1),('SHOR',0,42330),('SHOR',255,65535)]]
    if routine.get('reset_checked') is not True:raise ValueError('Missing checked native reset')
    if json.dumps(routine.get('cases'),sort_keys=True)!=json.dumps(cases,sort_keys=True):raise ValueError('Wrong native SRAM/routine outcomes')
    if json.dumps(routine.get('shifts'),sort_keys=True)!=json.dumps(shifts,sort_keys=True):raise ValueError('Wrong F-selected ALU outcomes')
    for row in [action,routine]:
        if row.get('source_sha256')!=stamp:raise ValueError('Changed lane source inventory')


def review(old,payload,fields):
    compare(old,payload);result=compare(old,fields);classes=Counter()
    for key,value in old.items():
        if value:continue
        reason='observed_payloads' if payload[key] else 'observed_slot_fields_additional' if fields[key] else 'source_explanation' if classify(dict(key))!='unresolved' else 'unresolved'
        classes[reason]+=1
    return dict(**result,classifications=dict(sorted(classes.items())),observed_union=classes['observed_payloads']+classes['observed_slot_fields_additional'],remaining_unresolved=classes['unresolved'])


def main():
    output=ROOT/'build/phase4-lane-slot-review.json';output.unlink(missing_ok=True)
    previous=ROOT/'docs/reports/phase4_lane_payload_coverage.json';prior=json.loads(previous.read_text())
    if prior['reviewer_sha256']!=sha(ROOT/'scripts/ci/phase4_lane_payload_coverage.py'):raise ValueError('Changed prior reviewer')
    for group in ['source_sha256','artifact_sha256']:
        for name,digest in prior[group].items():
            if sha(ROOT/name)!=digest:raise ValueError('Changed prior lane evidence: '+name)
    stamp={name:sha(ROOT/name) for name in INPUTS};folder=ROOT/'build/phase4-lane-slot-fields';artifacts={}
    for sim in ['icarus','verilator']:
        xml=folder/(sim+'.xml');validate_xml(xml,EXPECTED)
        action=folder/(sim+'.json');routine=folder/(sim+'.json-routines.json')
        rows=[json.loads(p.read_text()) for p in [action,routine]];validate_collectors(*rows,stamp)
        version=('Verilator','5.053 devel') if sim=='verilator' else ('Icarus Verilog','12.0 (stable)')
        if any((row['simulator'],row['simulator_version'])!=version for row in rows):raise ValueError('Wrong native simulator')
        for path in [xml,action,routine,folder/(sim+'.log')]:artifacts[str(path.relative_to(ROOT))]=sha(path)
    provenance=folder/'compiled-bench-provenance.json';bench=json.loads(provenance.read_text())
    binary=ROOT/bench['binary'];manifest=binary.parent/'Vtop__verFiles.dat'
    if sha(binary)!=bench['binary_sha256'] or sha(manifest)!=bench['compile_manifest_sha256']:raise ValueError('Changed native compiled bench')
    if sha(previous)!=bench['prior_review_sha256'] or bench['compiler_version']!=prior['verilator_version']:raise ValueError('Wrong native compile provenance')
    expected={'src/trw_alu.v','src/trw_lane.v','src/trw_defs.vh','src/trw_assert.vh','test_internal/lane/tb_lane.v'}
    if set(bench['checked_compile_inputs_sha256'])!=expected:raise ValueError('Incomplete compiled RTL inputs')
    if any(sha(ROOT/name)!=digest or stamp[name]!=digest for name,digest in bench['checked_compile_inputs_sha256'].items()):raise ValueError('Changed compiled RTL')
    for path in [provenance,binary,manifest]:artifacts[str(path.relative_to(ROOT))]=sha(path)
    paths=[ROOT/f'build/{name}/lane.dat' for name in ['phase4-coverage','phase4-lane-payloads','phase4-lane-slot-fields']]
    for path in paths:artifacts[str(path.relative_to(ROOT))]=sha(path)
    rules();result=review(*(counters(path.read_text()) for path in paths))
    if stamp!={name:sha(ROOT/name) for name in INPUTS}:raise ValueError('Changed acceptance sources')
    result.update(source_sha256=stamp,artifact_sha256=artifacts,prior_review_sha256=sha(previous),reviewer_sha256=sha(__file__),compiled_bench_provenance=bench,
        scope='Exact native lane component identities; all-slot action/condition checks, actual routine/SRAM/GETK/LDIH and busy CALL traffic. Free outputs, retained original matching Verilator bench; no chip/per-instance transfer or whole functional coverage/matrix gate claim.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({name:result[name] for name in ['native_direction_points','baseline_zero_directions','classifications','observed_union','remaining_unresolved']},indent=2))


if __name__=='__main__':main()
