import copy
import json

import pytest

import phase4_lane_constant_review as reviewer
from phase4_lane_constant_review import SCOPES, classify, review, rules
from phase4_coverage import sha


def point(scope, signal, direction='0->1'):
    source, hierarchy, page = SCOPES[scope]
    return tuple(sorted(dict(f=source, h=hierarchy, page=page, t='toggle',
                             o=signal+':'+direction, l='1', n='1').items()))


def test_only_the_exact_mask_bit_and_failure_predicates_are_explained():
    for direction in ['0->1', '1->0']:
        assert classify(dict(point('alu', 'emask[0]', direction))) == 'constant_mask_lsb'
        for name in ['take_unavail', 'load_full']:
            assert classify(dict(point('lane', name, direction))) == 'enabled_assertion_failure_diagnostic'
    assert classify(dict(point('alu', 'emask[1]'))) == 'unresolved'
    assert classify(dict(point('alu', 'emask[16]'))) == 'unresolved'
    assert classify(dict(point('lane', 'load_full[1]'))) == 'unresolved'


@pytest.mark.parametrize('field,value', [('f', 'src/vendor/trw_lane.v'),
    ('h', 'chip.u_lane'), ('h', 'tb_lane.*'), ('page', 'v_toggle/trw_lane__AW10')])
def test_no_scope_transfer_to_chip_vendor_other_parameters_or_wildcards(field, value):
    metadata = dict(point('lane', 'take_unavail'))
    metadata[field] = value
    assert classify(metadata) == 'unresolved'


def test_unobserved_dynamic_bits_are_not_constants():
    for signal in ['regs[15]', 'rpc[7]', 'acc_wd[15]', 's_kt', 's_imm[7]',
                   'g_cond[0].s[40]', 'rt_ldih', 'w_getk']:
        assert classify(dict(point('lane', signal))) == 'unresolved'
    for signal in ['use_f', 'b[15]', 'rf[14]', 'v[15]']:
        assert classify(dict(point('alu', signal))) == 'unresolved'


def test_partition_preserves_every_hit_and_unresolved_direction():
    raw = {point('alu', 'emask[0]', '1->0'): 0,
           point('lane', 'take_unavail'): 0,
           point('lane', 'g_cond[0].s[40]'): 0,
           point('lane', 'g_cond[1].s[40]'): 0,
           point('lane', 'already_observed'): 7}
    original = copy.deepcopy(raw)
    row = review(raw)
    assert raw == original
    assert row['native_direction_points'] == 5
    assert row['baseline_zero_directions'] == sum(row['classifications'].values()) == 4
    assert row['classifications'] == dict(constant_mask_lsb=1,
        enabled_assertion_failure_diagnostic=1, unresolved=2)
    assert [p['signal'] for p in row['unresolved_by_signal']] == ['g_cond[0].s', 'g_cond[1].s']
    assert not row['baseline_zero_review_complete']


def test_invalid_or_collapsed_inventory_is_rejected():
    with pytest.raises(ValueError, match='Empty'):
        review({})
    with pytest.raises(ValueError, match='Negative'):
        review({point('lane', 'load_full'): -1})
    meta = dict(point('lane', 'load_full'))
    meta['h'] = 'tb_lane.*'
    with pytest.raises(ValueError, match='Collapsed'):
        review({tuple(sorted(meta.items())): 0})


def test_reviewed_rule_scope_names_all_diagnostics_and_its_nonformal_limit():
    row = rules()
    assert set(row['diagnostics']) == {'take_unavail', 'load_full'}
    assert 'not general hardware constants' in row['diagnostic_scope']


RULE_FILES = ['src/trw_alu.v', 'src/trw_lane.v', 'src/trw_assert.vh',
              'test_internal/lane/Makefile', 'test_internal/lane/tb_lane.v']


@pytest.mark.parametrize('name,old,new', [
    ('src/trw_alu.v', "16'hFFFF >> (4'd15 - f[7:4])", "16'hFFFE >> (4'd15 - f[7:4])"),
    ('src/trw_lane.v', '`TRW_ASSERT(!take_unavail,', '`TRW_ASSERT(1\'b1,'),
    ('src/trw_lane.v', '`TRW_ASSERT(!load_full,', '`TRW_ASSERT(1\'b1,'),
    ('src/trw_assert.vh', '$fatal(1); end', '$display("ignored"); end'),
    ('test_internal/lane/Makefile', '-DSIM_ASSERT', '-DOTHER_DEFINE'),
])
def test_source_changes_that_invalidate_an_explanation_fail_closed(tmp_path, monkeypatch, name, old, new):
    for source in RULE_FILES:
        target = tmp_path/source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((reviewer.ROOT/source).read_text())
    target = tmp_path/name
    assert target.read_text().count(old) == 1
    target.write_text(target.read_text().replace(old, new))
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match='classification source'):
        rules()


def fixture(tmp_path, monkeypatch):
    for name in RULE_FILES + ['scripts/ci/phase4_lane_constant_review.py',
            'scripts/ci/test_phase4_lane_constant_review.py',
            'scripts/ci/phase4_component_coverage_review.py',
            'scripts/ci/phase4_host_coverage_delta.py', 'scripts/ci/phase4_coverage.py']:
        target = tmp_path/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((reviewer.ROOT/name).read_text())
    directory = tmp_path/'test_internal/lane'
    (directory/'test_lane.py').write_text('\n'.join(
        f'@cocotb.test()\nasync def test_{i}(dut): pass' for i in range(8)))
    (directory/'test_response_contracts.py').write_text('@cocotb.test()\nasync def test_last(dut): pass')
    folder = tmp_path/'build/phase4-coverage'
    folder.mkdir(parents=True)
    metadata = dict(point('lane', 'load_full'))
    metadata['f'] = str(tmp_path/metadata['f'])
    raw = '# SystemC::Coverage-3\nC \'' + ''.join('\x01'+k+'\x02'+v for k,v in metadata.items()) + "' 0\n"
    (folder/'lane.dat').write_text(raw)
    cases = ''.join(f'<testcase classname="test_lane" name="test_{i}"/>' for i in range(8))
    (folder/'lane.xml').write_text('<testsuite>'+cases+
        '<testcase classname="test_response_contracts" name="test_last"/></testsuite>')
    manifest = dict(source_sha256={name: sha(tmp_path/name) for name in RULE_FILES},
                    artifact_sha256={name: sha(folder/name) for name in ['lane.dat', 'lane.xml']})
    def save():
        text = json.dumps(manifest)
        (folder/'combined-report.json').write_text(text)
        target = tmp_path/'docs/reports/phase4_combined_coverage.json'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(dict(manifest,
            evidence_kind='local Verilator run, 2026-12-04; not CI')))
    save()
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    monkeypatch.setattr(reviewer, 'dependencies', lambda: RULE_FILES)
    return folder, manifest, save


def test_hash_bound_complete_xml_is_required_for_diagnostic_review(tmp_path, monkeypatch):
    folder, manifest, save = fixture(tmp_path, monkeypatch)
    reviewer.main(tmp_path)
    row = json.loads((tmp_path/'build/phase4-lane-constant-review.json').read_text())
    assert row['passing_baseline_cases'] == 9
    assert row['classifications'] == {'enabled_assertion_failure_diagnostic': 1}
    assert row['phase4_gate_complete'] is False
    (folder/'lane.dat').write_text((folder/'lane.dat').read_text()+'\n')
    with pytest.raises(ValueError, match='Raw lane evidence'):
        reviewer.main(tmp_path)
    assert not (tmp_path/'build/phase4-lane-constant-review.json').exists()


def test_changed_baseline_dependency_is_rejected(tmp_path, monkeypatch):
    fixture(tmp_path, monkeypatch)
    target = tmp_path/'src/trw_lane.v'
    target.write_text(target.read_text()+'\n')
    with pytest.raises(ValueError, match='dependency changed'):
        reviewer.main(tmp_path)


@pytest.mark.parametrize('outcome', ['<failure/>', '<error/>', '<skipped/>'])
def test_xml_failure_error_or_skip_cannot_explain_assertion_predicates(tmp_path, monkeypatch, outcome):
    folder, manifest, save = fixture(tmp_path, monkeypatch)
    target = folder/'lane.xml'
    target.write_text(target.read_text().replace('name="test_last"/>', 'name="test_last">'+outcome+'</testcase>'))
    manifest['artifact_sha256']['lane.xml'] = sha(target)
    save()
    with pytest.raises(ValueError, match='failures/errors/skips'):
        reviewer.main(tmp_path)
