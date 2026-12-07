"""Review fresh host/pins/lane counters and a separate exact chip frontier."""
import json
from collections import Counter
from phase4_coverage import ROOT,sha,validate_xml,case_inventory
from phase4_host_coverage_delta import counters,compare
from phase4_component_coverage_review import review,check_anchors
from phase4_lane_payload_coverage import rules as lane_rules,classify as lane_classify
from phase4_lean_state_review import validate_proof,classify as lean_state
import phase4_chip_lean_constant_review as chip


def main():
    folder=ROOT/'build/phase4-fixed-coverage';accepted=ROOT/'build/phase4-fixed-coverage-accepted'
    output=ROOT/'build/phase4-fixed-components.json';output.unlink(missing_ok=True)
    baseline=json.loads((accepted/'combined-report.json').read_text());inputs=baseline['source_sha256']
    for name,digest in inputs.items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed simulation input: '+name)
    check_anchors();lane_rules();rows={};artifacts={}
    for kind,modules,directory in [('host',['test_readback_extremes','test_transactions'],'host'),
        ('pins',['test_reset_recovery'],'pins'),('lane',['test_lane_payloads','test_lane_slot_fields'],'lane')]:
        for module in modules:
            if f'test_internal/{directory}/{module}.py' not in inputs:raise ValueError('Unbound directed test')
        validate_xml(folder/(kind+'-directed.xml'),case_inventory(ROOT/'test_internal'/directory,modules))
        paths=[folder/(kind+suffix+'.dat') for suffix in ['', '-directed']]
        old,new=[counters(path.read_text()) for path in paths];compare(old,new)
        if kind!='lane':rows[kind]=review(kind,old,{'directed':new})
        else:
            classes=Counter('observed_directed' if new[key] else lane_classify(dict(key)) for key,value in old.items() if not value)
            rows[kind]=dict(native_direction_points=len(old),baseline_zero_directions=sum(not value for value in old.values()),
                classifications=dict(classes),remaining_unresolved=classes['unresolved'],baseline_zero_review_complete=classes['unresolved']==0)
        for path in paths+[folder/(kind+suffix+ext) for suffix in ['', '-directed'] for ext in ['.xml','.log']]:
            artifacts[str(path.relative_to(ROOT))]=sha(path)
    # Only chip-native counter observations enter this frontier. Source/proof
    # explanations use the already checked exact parameter-page mapping.
    chip_modules=['test_chip_config_boundaries','test_chip_lane_config','test_chip_tap_saturation']
    expected=case_inventory(ROOT/'test_internal/chip',chip_modules)
    from phase4_chip_config_coverage import validate_collector as validate_config, inputs as config_inputs
    from phase4_chip_lane_config_coverage import validate_collector as validate_lane, inputs as lane_inputs
    from phase4_chip_tap_coverage import validate_collector as validate_tap, required as tap_inputs
    for simulator,suffix in [('verilator',''),('icarus','-icarus')]:
        xml=folder/('chip-directed'+suffix+'.xml');validate_xml(xml,expected)
        for label,validator,required in [('config',validate_config,config_inputs),('lane-config',validate_lane,lane_inputs),('tap',validate_tap,tap_inputs)]:
            path=folder/('chip-'+label+suffix+'.json');row=json.loads(path.read_text());names=required()
            if label=='tap':validator(row,{name:sha(ROOT/name) for name in names})
            else:validator(row,names)
            if row['source_sha256']!={name:sha(ROOT/name) for name in names}:raise ValueError('Changed chip collector source')
            if row['simulator']!={'verilator':'Verilator','icarus':'Icarus Verilog'}[simulator]:raise ValueError('Wrong chip simulator')
            artifacts[str(path.relative_to(ROOT))]=sha(path)
        for path in [xml,folder/('chip-directed'+suffix+'.log')]:artifacts[str(path.relative_to(ROOT))]=sha(path)
    lean_raw=counters((folder/'pin-lean.dat').read_text());rules=chip.context()
    validate_proof(json.loads((ROOT/'docs/reports/phase4_lean_disabled_state.json').read_text()))
    known={key:chip.lean.classify(dict(key),rules) for key,value in lean_raw.items() if not value and chip.lean.classify(dict(key),rules)!='unresolved'}
    states={chip.normalized(key) for key,value in lean_raw.items() if not value and lean_state(dict(key))}
    old=counters((accepted/'chip.dat').read_text());new=counters((folder/'chip-directed.dat').read_text());compare(old,new)
    classes=Counter();remaining=[]
    for key,value in old.items():
        if value:continue
        reason=chip.lookup(key,known)
        if dict(key).get('h')=='tb_chip.u_chip.g_unit[*].u_unit.u_tx' and chip.normalized(key) in states:
            if reason:raise ValueError('Overlapping chip explanation')
            reason='proved_lean_state'
        if reason and new[key]:raise ValueError('Observed chip counter contradicts explanation')
        if new[key]:reason='observed_chip_directed'
        reason=reason or 'unresolved';classes[reason]+=1
        if reason=='unresolved':remaining.append(dict(key))
    details=ROOT/'build/phase4-fixed-chip-unresolved.json'
    details.write_text(json.dumps(remaining,indent=2)+'\n')
    artifacts[str(details.relative_to(ROOT))]=sha(details)
    groups=Counter('|'.join([point['f'],point['h'],point['page'],point['o'].rsplit(':',1)[0].split('[',1)[0]]) for point in remaining)
    assert sum(groups.values())==len(remaining)
    rows['chip']=dict(native_direction_points=len(old),baseline_zero_directions=sum(not value for value in old.values()),
        classifications=dict(classes),remaining_unresolved=len(remaining),
        unresolved_by_signal_scope=dict(sorted(groups.items())),
        unresolved_detail_artifact=str(details.relative_to(ROOT)))
    for path in [accepted/'chip.dat',folder/'chip-directed.dat',folder/'pin-lean.dat',accepted/'combined-report.json']:
        artifacts[str(path.relative_to(ROOT))]=sha(path)
    rows.update(source_sha256=inputs,artifact_sha256=artifacts,reviewer_sha256=sha(__file__),
        scope='Fresh exact native component reviews and separate chip aggregate frontier; no component hit transfer or per-instance expansion. Original counters retained. Chip/functional gate remains open.',phase4_gate_complete=False)
    output.write_text(json.dumps(rows,indent=2)+'\n')
    print({name:rows[name].get('remaining_unresolved',rows[name].get('baseline_zero_review_complete')) for name in ['host','pins','lane','chip']})


if __name__=='__main__':main()
