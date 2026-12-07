"""Accept fresh native all-port saturation traffic and exact chip toggle union."""
import json
from pathlib import Path
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_chip_lane_config_coverage import inputs
import phase4_chip_lean_constant_review as prior

PORTS=['L0.I0','L0.I1','L1.I0','L1.I1','U0.tx','U1.tx','U2.tx','U3.tx','HOST_OUT']
EXPECTED=dict(batches=257,ports=PORTS,host_tokens=1028,steps=257,
    saturated=[255]*9,cleared=[0]*9,refilled=[3]+[4]*7+[1],
    reference_refilled=[3]+[4]*7+[1],drop_events=[774,1031,1031,1031,1029,1029,1029,1029,257],
    clear_events=[1]*9,producer_loads=[0,0,0,0,258,0,0,0,1032])


def required():return [name.replace('test_chip_lane_config.py','test_chip_tap_saturation.py') for name in inputs()]


def validate_collector(data,stamp):
    # Exact JSON values/types prevent boolean counters or truncated port arrays.
    for name,value in EXPECTED.items():
        if json.dumps(data.get(name),sort_keys=True)!=json.dumps(value,sort_keys=True):
            raise ValueError('Incomplete native tap observations: '+name)
    if data.get('source_sha256')!=stamp:raise ValueError('Changed native tap source inventory')


def review(old,pin,lane,tap,source_keys,proof_keys):
    for run in [pin,lane,tap]:compare(old,run)
    if source_keys & proof_keys:raise ValueError('Overlapping source/proof explanations')
    for key in source_keys|proof_keys:
        if key not in old or old[key] or any(run[key] for run in [pin,lane,tap]):
            raise ValueError('Observed point contradicts source/proof explanation')
    additional=sum(not value and not pin[key] and not lane[key] and bool(tap[key]) for key,value in old.items())
    union=sum(not value and any(run[key] for run in [pin,lane,tap]) for key,value in old.items())
    return dict(**compare(old,tap),observed_tap_additional=additional,observed_union=union,
        aggregate_constant_explanations=len(source_keys),aggregate_proof_explanations=len(proof_keys),
        remaining_unreviewed_zeros=sum(not v for v in old.values())-union-len(source_keys)-len(proof_keys))


def main():
    output=ROOT/'build/phase4-chip-tap-review.json';output.unlink(missing_ok=True)
    # Reproduce the complete previous source/proof review before extending it.
    prior.main()
    previous=ROOT/'docs/reports/phase4_chip_lean_constant_review.json'
    if (ROOT/'build/phase4-chip-lean-constant-review.json').read_bytes()!=previous.read_bytes():raise ValueError('Changed prior acceptance')
    folder=ROOT/'build/phase4-chip-tap-saturation';stamp={name:sha(ROOT/name) for name in required()};artifacts={}
    for sim in ['icarus','verilator']:
        xml=folder/(sim+'.xml');validate_xml(xml,{('test_chip_tap_saturation','test_all_tap_counters_saturate_clear_refill')})
        path=folder/(sim+'.json');data=json.loads(path.read_text());validate_collector(data,stamp)
        expected=('Verilator','5.053 devel') if sim=='verilator' else ('Icarus Verilog','12.0 (stable)')
        if (data['simulator'],data['simulator_version'])!=expected:raise ValueError('Wrong native simulator')
        for p in [xml,path,folder/(sim+'.log')]:artifacts[str(p.relative_to(ROOT))]=sha(p)
    provenance=folder/'compiled-bench-provenance.json';compiled=json.loads(provenance.read_text())
    binary=ROOT/compiled['binary'];manifest=binary.parent/'Vtop__verFiles.dat'
    lane_receipt=ROOT/'docs/reports/phase4_chip_lane_config_coverage.json';lane_record=json.loads(lane_receipt.read_text())
    if sha(binary)!=compiled['binary_sha256'] or sha(manifest)!=compiled['compile_manifest_sha256']:raise ValueError('Changed retained compiled bench')
    if sha(lane_receipt)!=compiled['prior_review_sha256'] or compiled['compiler_version']!=lane_record['verilator_version']:raise ValueError('Wrong compiled tool provenance')
    bound=compiled['checked_compile_inputs_sha256']
    expected_inputs={name for name in stamp if name.startswith(('src/','macro/')) and name not in {'src/RM_IHPSG13_1P_512x16_c2_bm_bist.v','src/tt_um_tripwire.v'}}|{'test_internal/chip/tb_chip.v'}
    # Header files are also bound by the run inventory; the compiler lists its
    # consumed RTL/includes explicitly in this retained manifest.
    if set(bound)!=expected_inputs:raise ValueError('Incomplete compiled RTL inventory')
    for name,digest in bound.items():
        if sha(ROOT/name)!=digest or digest!=stamp[name]:raise ValueError('Changed compiled source')
    for p in [provenance,binary,manifest]:artifacts[str(p.relative_to(ROOT))]=sha(p)
    paths=[ROOT/f'build/{name}/chip.dat' for name in ['phase4-coverage','phase4-chip-config','phase4-chip-lane-config','phase4-chip-tap-saturation']]
    old,pin,lane,tap=[counters(path.read_text()) for path in paths]
    for path in paths:artifacts[str(path.relative_to(ROOT))]=sha(path)
    lean=prior.lean;rules=prior.context();native=counters((ROOT/'build/phase4-coverage/pin-lean.dat').read_text())
    known={key:lean.classify(dict(key),rules) for key,value in native.items() if not value and lean.classify(dict(key),rules)!='unresolved'}
    states={prior.normalized(key) for key,value in native.items() if not value and prior.state_classify(dict(key))}
    source_keys={key for key,value in old.items() if not value and prior.lookup(key,known)}
    proof_keys={key for key,value in old.items() if not value and dict(key).get('h')=='tb_chip.u_chip.g_unit[*].u_unit.u_tx' and prior.normalized(key) in states}
    if (len(source_keys),len(proof_keys))!=(695,94):raise ValueError('Changed explanation inventory')
    for filename in ['trw_chip','trw_fabric','trw_host']:
        points=[key for key in old if dict(key)['f']==f'src/{filename}.v' and dict(key)['o'].startswith('dropped[')]
        if len(points)!=144 or any(not tap[key] for key in points):raise ValueError('Incomplete 72-bit drop bus directions')
    result=review(old,pin,lane,tap,source_keys,proof_keys)
    if stamp!={name:sha(ROOT/name) for name in required()}:raise ValueError('Changed acceptance sources')
    result.update(source_sha256=stamp,artifact_sha256=artifacts,prior_review_sha256=sha(previous),reviewer_sha256=sha(__file__),
        compiled_bench_provenance=compiled,
        scope='Fresh all-nine-port native SPI/multicast/STEP traffic on both simulators; exact aggregate chip identities counted once. Independent F4 event-history saturation/clear/refill reference. Retained original-matching Verilator binary with source-bound compilation provenance. No inferred per-instance coverage, protocol proof, or gate closure.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({name:result[name] for name in ['observed_tap_additional','observed_union','remaining_unreviewed_zeros']},indent=2))


if __name__=='__main__':main()
