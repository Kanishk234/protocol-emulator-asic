"""Accept exact native chip-group observations from checked host writes."""
import argparse
import json
from pathlib import Path
import subprocess

from phase4_coverage import ROOT, sha, validate_xml
from phase4_component_coverage_review import check_baseline_annotation
from phase4_host_coverage_delta import counters, compare

EXPECTED = {('test_chip_config_boundaries', 'test_host_configuration_banks_and_cached_boundaries')}


def inputs():
    names = sorted(str(p.relative_to(ROOT)) for p in (ROOT/'src').glob('*.v*'))
    names += ['test_internal/chip/test_chip_config_boundaries.py', 'test_internal/chip/chiplib.py',
              'test_internal/chip/tb_chip.v', 'test_internal/chip/Makefile',
              'tools/tripwire_spec.py', 'spec/tripwire.yaml']
    names += sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools/host').glob('*.py'))
    names += ['macro/RM_IHPSG13_1P_512x16_c2_bm_bist/'+n for n in [
        'RM_IHPSG13_1P_core_behavioral_bm_bist.v', 'RM_IHPSG13_1P_512x16_c2_bm_bist.v']]
    return names


def validate_collector(data, required):
    for key, value in dict(bursts=28, word_writes=616, checks=464).items():
        if type(data.get(key)) is not int or data[key] != value:
            raise ValueError('Incomplete checked chip writes')
    for key in ['unit_stored_bits', 'unit_rising_bits', 'unit_falling_bits']:
        value = data.get(key)
        if not isinstance(value, list) or value != [307,119,119,119] or any(type(n) is not int for n in value):
            raise ValueError('Incomplete checked chip configuration bits')
    if set(data.get('source_sha256', {})) != set(required):
        raise ValueError('Incomplete chip source inventory')


def main(folder, verilator):
    output = ROOT/'build/phase4-chip-config-review.json'
    output.unlink(missing_ok=True)
    manifest_path = ROOT/'build/phase4-coverage/combined-report.json'
    baseline = json.loads(manifest_path.read_text())
    check_baseline_annotation(baseline, json.loads((ROOT/'docs/reports/phase4_combined_coverage.json').read_text()))
    version = subprocess.check_output([str(verilator), '--version'], text=True).strip()
    if 'v5.052-80-g0bad0faca' not in version:
        raise ValueError('Coverage tool differs from historical baseline')
    required = inputs()
    stamp = {name: sha(ROOT/name) for name in required}
    shared = [n for n in required if n != 'test_internal/chip/test_chip_config_boundaries.py']
    if any(baseline['source_sha256'].get(n) != stamp[n] for n in shared):
        raise ValueError('Shared native chip source changed')
    # The original manifest omitted this lint-only control; check exact bytes at
    # both recorded revisions before accepting comparable native identities.
    lint = ROOT/'scripts/ci/promoted_rtl.vlt'
    for revision in baseline['source_revisions']:
        if subprocess.check_output(['git','show',revision+':scripts/ci/promoted_rtl.vlt'],cwd=ROOT) != lint.read_bytes():
            raise ValueError('Historical lint control changed')
    artifacts = {str(manifest_path.relative_to(ROOT)): sha(manifest_path)}
    collectors = []
    for simulator in ['icarus','verilator']:
        path = folder/(simulator+'.json')
        data = json.loads(path.read_text())
        validate_collector(data, required)
        if data['source_sha256'] != stamp:
            raise ValueError('Changed chip configuration source binding')
        if simulator=='verilator' and (data['simulator']!='Verilator' or data['simulator_version']!='5.053 devel'):
            raise ValueError('Mismatched chip coverage runtime')
        if simulator=='icarus' and data['simulator']!='Icarus Verilog':
            raise ValueError('Mismatched cross-check simulator')
        xml = folder/(simulator+'.xml')
        validate_xml(xml, EXPECTED)
        for p in [path, xml]: artifacts[str(p.relative_to(ROOT))] = sha(p)
        collectors.append(data)
    old = ROOT/'build/phase4-coverage/chip.dat'
    new = folder/'chip.dat'
    if sha(old) != baseline['artifact_sha256']['chip.dat']:
        raise ValueError('Historical chip counters changed')
    result = compare(counters(old.read_text()), counters(new.read_text()))
    for p in [old,new]: artifacts[str(p.relative_to(ROOT))] = sha(p)
    if stamp != {name:sha(ROOT/name) for name in required}:
        raise ValueError('Chip sources changed during acceptance')
    result.update(source_sha256=stamp, lint_control_sha256=sha(lint), artifact_sha256=artifacts,
        collectors=collectors, verifier_sha256=sha(__file__), verilator_version=version,
        verilator_script_sha256=sha(verilator), phase4_gate_complete=False,
        scope='Exact original chip native-group identities only, including wildcard merged hierarchy groups. No per-instance coverage inferred. Inactive-unit configuration/bank/cache observations; no protocol timing, routed simulation, formal proof or whole coverage-gate closure.')
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['collectors','source_sha256','artifact_sha256']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder',type=Path,default=ROOT/'build/phase4-chip-config')
    parser.add_argument('--verilator',type=Path,required=True)
    args=parser.parse_args()
    main(args.folder,args.verilator)
