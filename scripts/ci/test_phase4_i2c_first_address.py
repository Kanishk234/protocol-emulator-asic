"""Reject stale premises before launching the native first-address proof."""
import copy
import json
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import formal_i2c_first_address as proof


@pytest.fixture(scope='module')
def compiled():
    return proof.compile_file(ROOT / 'programs/i2c_target_eeprom_guard.trw')


@pytest.fixture
def memory_receipt():
    return json.loads((ROOT / 'docs/reports/phase4_i2c_prefix_composition.json').read_text())


@pytest.mark.parametrize('defect,diagnostic', [
    ('owner', 'ownership'),
    ('select_pin', 'receiver configuration'),
    ('select_polarity', 'receiver configuration'),
    ('word_length', 'receiver configuration'),
    ('ack_length', 'receiver configuration'),
    ('echo', 'receiver configuration'),
    ('guard_subscription', 'topology'),
    ('tap', 'topology'),
    ('guard_period', 'guard configuration'),
    ('initial_state', 'initial state'),
])
def test_changed_compiled_premises_fail_before_solver(tmp_path, monkeypatch, compiled,
                                                    defect, diagnostic):
    image, report = copy.deepcopy(compiled)
    if defect == 'owner':
        image['own'][1][1] = 0
    elif defect == 'select_pin':
        image['pins']['U0']['pin_c'] = 31
    elif defect == 'select_polarity':
        image['pins']['U0']['c_active'] = 0
    elif defect == 'word_length':
        image['pins']['U0']['rx_nbits'] = 7
    elif defect == 'ack_length':
        image['pins']['U0']['rx_nbits2'] = 0
    elif defect == 'echo':
        image['pins']['U0']['rx_echo'] = True
    elif defect in {'guard_subscription', 'tap'}:
        row = list(image['connect'][0])
        row[3 if defect == 'guard_subscription' else 2] = 0 if defect == 'guard_subscription' else 'tap'
        image['connect'][0] = row
    elif defect == 'guard_period':
        image['pins']['U1']['period'] = 3
    elif defect == 'initial_state':
        image['lanes']['L0']['states']['IDLE'] = 1
    monkeypatch.setattr(proof, 'compile_file', lambda _: (image, report))
    with pytest.raises(ValueError, match=diagnostic):
        proof.prepare(tmp_path / 'changed')


@pytest.mark.parametrize('field,diagnostic', [
    ('FABRIC_PRODUCERS', 'producer indices'),
    ('FABRIC_CONSUMERS', 'consumer indices'),
])
def test_numeric_bus_slices_reject_reordered_fabric(tmp_path, monkeypatch, field, diagnostic):
    order = list(getattr(proof.S, field))
    order[0], order[1] = order[1], order[0]
    monkeypatch.setattr(proof.S, field, order)
    with pytest.raises(ValueError, match=diagnostic):
        proof.prepare(tmp_path / 'changed')


def test_current_native_memory_dependency_is_bound(compiled, memory_receipt):
    result = proof.memory_dependency(compiled[0], memory_receipt)
    assert result['compiled_image_sha256'] == proof.compiled_image_hash(compiled[0])
    assert result['memory']['safety']['engine'] == 'abc pdr'
    assert set(result['controls']) == {'no_dequeue', 'memory_emits'}


@pytest.mark.parametrize('defect', ['empty', 'missing_rtl', 'missing_delimiter', 'extra'])
def test_memory_dependency_requires_complete_exact_source_inventory(compiled, memory_receipt, defect):
    inventory = memory_receipt['source_sha256']
    if defect == 'empty':
        inventory.clear()
    elif defect == 'missing_rtl':
        del inventory['src/trw_lane.v']
    elif defect == 'missing_delimiter':
        del inventory['scripts/formal_i2c_delimiter_service.py']
    else:
        inventory['unreviewed-native-input.v'] = '0' * 64
    with pytest.raises(ValueError, match='source inventory'):
        proof.memory_dependency(compiled[0], memory_receipt)


@pytest.mark.parametrize('defect,diagnostic', [
    ('image_hash', 'memory-lemma image'),
    ('unproved', 'unbounded memory lemma'),
    ('bounded_engine', 'unbounded memory lemma'),
    ('cover_status', 'memory covers'),
    ('cover_step', 'memory covers'),
    ('cover_witness', 'memory covers'),
    ('dequeue_pass', 'memory fault witness'),
    ('dequeue_witness', 'memory fault witness'),
    ('emits_pass', 'memory fault witness'),
    ('emits_witness', 'memory fault witness'),
])
def test_incomplete_native_memory_evidence_is_rejected(compiled, memory_receipt,
                                                      defect, diagnostic):
    row = memory_receipt['results']['memory']
    if defect == 'image_hash':
        memory_receipt['compiled_image_sha256'] = '0' * 64
    elif defect == 'unproved':
        row['safety']['status'] = 'UNKNOWN'
    elif defect == 'bounded_engine':
        row['safety']['engine'] = 'smtbmc z3'
    elif defect == 'cover_status':
        row['reachable']['status'] = 'UNKNOWN'
    elif defect == 'cover_step':
        row['reachable']['cover_steps'].pop()
    elif defect == 'cover_witness':
        row['reachable']['witnesses_sha256'].popitem()
    else:
        control = memory_receipt['results']['no_dequeue' if defect.startswith('dequeue') else 'memory_emits']
        if defect.endswith('pass'):
            control['status'] = 'PASS'
        else:
            control['witnesses_sha256'] = {}
    with pytest.raises(ValueError, match=diagnostic):
        proof.memory_dependency(compiled[0], memory_receipt)


@pytest.mark.parametrize('control', ['no_dequeue', 'memory_emits'])
def test_missing_memory_control_cannot_be_used(compiled, memory_receipt, control):
    del memory_receipt['results'][control]
    with pytest.raises((ValueError, KeyError)):
        proof.memory_dependency(compiled[0], memory_receipt)


@pytest.mark.parametrize('task', ['safety', 'reachable'])
def test_missing_native_memory_proof_or_cover_cannot_be_used(compiled, memory_receipt, task):
    del memory_receipt['results']['memory'][task]
    with pytest.raises((ValueError, KeyError)):
        proof.memory_dependency(compiled[0], memory_receipt)


def test_changed_memory_dependency_source_is_rejected(tmp_path, monkeypatch, compiled, memory_receipt):
    for name in memory_receipt['source_sha256']:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    monkeypatch.setattr(proof, 'ROOT', tmp_path)
    # A complete matching receipt is accepted before changing the same file.
    proof.memory_dependency(compiled[0], memory_receipt)
    source = tmp_path / 'src/trw_lane.v'
    source.write_text(source.read_text() + '\n// changed native dependency\n')
    with pytest.raises(ValueError, match='memory-lemma source: src/trw_lane.v'):
        proof.memory_dependency(compiled[0], memory_receipt)


def test_generated_safety_is_symbolic_and_native_boundary_is_asserted(tmp_path):
    folder = tmp_path / 'native'
    proof.prepare(folder)
    config = (folder / 'proof.sby').read_text()
    reads = [line for line in config.splitlines() if ': read -formal' in line]
    assert len(reads) == 2
    safety, cover = reads
    assert safety.startswith('proof: ') and '-DTRW_FIRST_ADDRESS_WITNESS' not in safety
    assert cover.startswith('cover: ') and '-DTRW_FIRST_ADDRESS_WITNESS' in cover
    text = (folder / 'service.sv').read_text()
    fixed = re.search(r'`ifdef TRW_FIRST_ADDRESS_WITNESS(.*?)`endif', text, re.S)
    assert fixed and 'assume(advance);' in fixed[1]
    assert 'assume(' not in text.replace(fixed[0], '')
    # The substituted lane consumes only the separately proved CTRL boundary;
    # assertions establish that boundary instead of assuming desired inputs.
    assert 'wire memory_take=running && available[3] && heads[71:70]==`TRW_TAG_CTRL;' in text
    assert 'assert(!available[2] && !memory);' in text
    assert 'if(available[3]) assert(heads[71:70]==`TRW_TAG_CTRL);' in text
    assert '.all_taken(released[0]),.free(rx_free)' in text
    assert ".all_taken(1'b1)" not in text
    assert '.tx_avail(1\'b0)' in text
    assert 'assert(guard_level && guard_oe && guard_went_low);' in text


def test_generated_reset_flushes_edge_history_before_register_load_and_run(tmp_path):
    folder = tmp_path / 'native'
    proof.prepare(folder)
    text = (folder / 'service.sv').read_text()
    reset = int(re.search(r'wire rst_n=boot>=(\d+);', text)[1])
    first, last = map(int, re.search(r'\.host_we\(boot>=(\d+) && boot<=(\d+)\)', text).groups())
    active = int(re.search(r'wire active=boot>=(\d+);', text)[1])
    # Synchronizers and unreset previous-sample registers need quiet clocks
    # under reset. All four compiled registers load only after reset releases.
    assert reset == 4
    assert first >= reset and last - first == 3 and active > last
    assert f".host_sel(boot-4'd{first})" in text
    assert f".host_wdata(regs[(boot-4'd{first})&3])" in text
    assert 'if(!active) begin phase<=0; age<=0; bit_index<=0; byte_finished<=0; end' in text


def test_frame_refinement_is_read_only_and_asserted_not_assumed(tmp_path):
    folder = tmp_path / 'native'
    proof.prepare(folder)
    text = (folder / 'service.sv').read_text()
    assert "frame1<={ack_phase,1'b0,count,8'd0,assembled};" in text
    assert 'frame2<=frame1;' in text
    assert 'assert(!observed_frame[22]);' in text
    assert 'assert(observed_frame[21:0]==frame2);' in text
    assert 'assert(count<=7 && (assembled>>count)==0);' in text
    assert 'assume(observed_frame' not in text
    # The native state export is observational. Its assignment never feeds
    # back into native framing, selection, command or output logic.
    native = (ROOT / 'src/trw_pin_rx.v').read_text()
    observed = (folder / 'trw_pin_rx.v').read_text()
    exports = [
        ('    output wire        ovr_set,\n    output wire [22:0] formal_frame\n',
         '    output wire        ovr_set\n'),
        ('    assign formal_frame = {ftaint,fph,fc,fw};\n', ''),
    ]
    for old, new in exports:
        assert observed.count(old) == 1
        observed = observed.replace(old, new)
    assert observed == native


@pytest.fixture
def projection_receipt():
    return json.loads((ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text())


def test_current_projection_evidence_preserves_its_release_premise(compiled, projection_receipt):
    row = proof.projection_dependency(compiled[0], projection_receipt)
    assert row['compiled_image_sha256'] == projection_receipt['compiled_image_sha256']
    assert 'Monotone until sequence changes' in row['release_premise']
    assert 'asserted on actual native fabric' in row['release_premise']


@pytest.mark.parametrize('defect', ['empty', 'missing_rtl', 'missing_harness', 'extra'])
def test_projection_dependency_requires_the_complete_exact_source_inventory(compiled,
                                                                         projection_receipt, defect):
    sources = projection_receipt['source_sha256']
    if defect == 'empty':
        sources.clear()
    elif defect == 'missing_rtl':
        del sources['src/trw_lane.v']
    elif defect == 'missing_harness':
        del sources['formal/props/i2c_event_projection.sv']
    else:
        sources['unreviewed_file'] = '0'*64
    with pytest.raises(ValueError, match='projection source inventory'):
        proof.projection_dependency(compiled[0], projection_receipt)


def test_projection_image_and_source_mismatch_are_rejected(compiled, projection_receipt):
    changed = copy.deepcopy(projection_receipt)
    changed['compiled_image_sha256'] = '0'*64
    with pytest.raises(ValueError, match='projection image'):
        proof.projection_dependency(compiled[0], changed)
    projection_receipt['source_sha256']['src/trw_lane.v'] = '0'*64
    with pytest.raises(ValueError, match='projection source: src/trw_lane.v'):
        proof.projection_dependency(compiled[0], projection_receipt)


@pytest.mark.parametrize('defect,diagnostic', [
    ('unproved', 'unbounded'), ('bounded_engine', 'unbounded'),
    ('cover_status', 'polarity covers'), ('cover_step', 'polarity covers'),
    ('cover_witness', 'polarity covers'),
    ('polarity_pass', 'fault witness'), ('polarity_no_trace', 'fault witness'),
    ('data_pass', 'fault witness'), ('data_no_trace', 'fault witness'),
])
def test_projection_dependency_rejects_missing_unbounded_or_semantic_evidence(compiled,
                                                                            projection_receipt,
                                                                            defect, diagnostic):
    if defect == 'unproved':
        projection_receipt['proofs']['safety']['status'] = 'UNKNOWN'
    elif defect == 'bounded_engine':
        projection_receipt['proofs']['safety']['engine'] = 'smtbmc z3'
    elif defect == 'cover_status':
        projection_receipt['proofs']['reachable']['status'] = 'UNKNOWN'
    elif defect == 'cover_step':
        projection_receipt['proofs']['reachable']['cover_steps'].pop()
    elif defect == 'cover_witness':
        projection_receipt['proofs']['reachable']['witnesses_sha256'].popitem()
    else:
        control = projection_receipt['mutation_controls'][
            'lose_polarity' if defect.startswith('polarity') else 'erase_data']
        if defect.endswith('pass'):
            control['status'] = 'PASS'
        else:
            control['witnesses_sha256'] = {}
    with pytest.raises(ValueError, match=diagnostic):
        proof.projection_dependency(compiled[0], projection_receipt)


@pytest.mark.parametrize('group,task', [('proofs', 'safety'), ('proofs', 'reachable'),
    ('mutation_controls', 'lose_polarity'), ('mutation_controls', 'erase_data')])
def test_projection_missing_task_or_control_cannot_be_used(compiled, projection_receipt, group, task):
    del projection_receipt[group][task]
    with pytest.raises((ValueError, KeyError)):
        proof.projection_dependency(compiled[0], projection_receipt)


def test_standalone_projection_keeps_polarity_and_other_tags_and_has_no_equality_assumptions():
    text = (ROOT/'formal/props/i2c_event_projection.sv').read_text()
    compact = re.sub(r'\s+', '', text)
    # The only projected payload bits are I0 EVENT[14:0]; I1, EVENT polarity
    # and the complete non-EVENT token are copied directly, not constrained.
    assert 'wireevent0=original_heads[17:16]==`TRW_TAG_EVENT;' in compact
    assert ('projected_heads={original_heads[35:18],event0?'
            "{`TRW_TAG_EVENT,original_heads[15],15'd0}:original_heads[17:0]};") in compact
    for declaration in ['(*anyseq*)regenable;', '(*anyseq*)reg[1:0]available,released;',
                        '(*anyseq*)reg[35:0]original_heads;',
                        '(*anyseq*)reg[15:0]time_now,mem_rdata;']:
        assert declaration in compact
    assert '.run(active&&enable)' in compact
    # Legal producer release is monotone only until its sequence changes.
    # Equivalence of progress/tokens/state is proved, never supplied as an
    # assumption to make the corresponding environments agree.
    for index in [0, 1]:
        assert (f'if(seq[0][{index}]==prior_seq[{index}])'
                f'assume(!prior_release[{index}]||released[{index}]);') in compact
    assumptions = re.findall(r'assume\((.*?)\);', compact)
    assert len(assumptions) == 2
    assert all(expression.startswith('!prior_release[') for expression in assumptions)
    for observation in ['takes[0]==takes[1]', 'tokens[0]==tokens[1]',
                        'flags[0]==flags[1]&&pending[0]==pending[1]',
                        'memory[0]==memory[1]&&we[0]==we[1]']:
        assert f'assert({observation});' in compact


@pytest.mark.parametrize('defect', ['image', 'inventory', 'source', 'proof', 'engine', 'cover', 'polarity_control', 'data_control'])
def test_stale_or_incomplete_event_projection_is_rejected(compiled, defect):
    receipt = json.loads((ROOT / 'docs/reports/phase4_i2c_event_projection.json').read_text())
    if defect == 'image':
        receipt['compiled_image_sha256'] = '0' * 64
    elif defect == 'inventory':
        receipt['source_sha256'].pop('src/trw_lane.v')
    elif defect == 'source':
        receipt['source_sha256']['src/trw_lane.v'] = '0' * 64
    elif defect == 'proof':
        receipt['proofs']['safety']['status'] = 'FAIL'
    elif defect == 'engine':
        receipt['proofs']['safety']['engine'] = 'smtbmc z3'
    elif defect == 'cover':
        receipt['proofs']['reachable']['witnesses_sha256'] = {}
    elif defect == 'polarity_control':
        receipt['mutation_controls']['lose_polarity']['witnesses_sha256'] = {}
    else:
        receipt['mutation_controls']['erase_data']['status'] = 'PASS'
    with pytest.raises(ValueError):
        proof.projection_dependency(compiled[0], receipt)


def test_matching_event_projection_retains_release_premise(compiled):
    receipt = json.loads((ROOT / 'docs/reports/phase4_i2c_event_projection.json').read_text())
    result = proof.projection_dependency(compiled[0], receipt)
    assert result['compiled_image_sha256'] == receipt['compiled_image_sha256']
    assert 'asserted on actual native fabric' in result['release_premise']


def test_payload_sensitive_transport_rejects_projection_placement(tmp_path, monkeypatch, compiled):
    for name in ['trw_chan_prod.v', 'trw_chan_port.v']:
        target = tmp_path / 'src' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / 'src' / name).read_bytes())
    target = tmp_path / 'src/trw_chan_port.v'
    target.write_text(target.read_text().replace('accept[s_tok[17:16]]', 'accept[s_tok[1:0]]'))
    monkeypatch.setattr(proof, 'ROOT', tmp_path)
    monkeypatch.setattr(proof, 'compile_file', lambda _: copy.deepcopy(compiled))
    with pytest.raises(ValueError, match='payload-independent transport'):
        proof.prepare(tmp_path / 'output')


def test_no_dequeue_control_binds_mutant_rom_without_changing_service_oracle(tmp_path,compiled):
    proof.prepare(tmp_path)
    original=(tmp_path/'service.sv').read_text()
    old=[int(w,16) for w in (tmp_path/'slots.hex').read_text().split()]
    proof.inject_fault(tmp_path,'no_dequeue')
    new=[int(w,16) for w in (tmp_path/'slots.hex').read_text().split()]
    bit,_=proof.S.SLOT_FIELDS['DQ']
    assert old[0]^new[0]==1<<bit and old[1:]==new[1:]
    mutant=(tmp_path/'service.sv').read_text()
    assert mutant.replace(f"assert(image[0]==`TRW_SLOT_BITS'h{new[0]:014x});",
        f"assert(image[0]==`TRW_SLOT_BITS'h{old[0]:014x});")==original


def test_guard_control_interrupts_delivery_with_configuration_and_oracle_intact(tmp_path,compiled):
    proof.prepare(tmp_path)
    original=(tmp_path/'service.sv').read_text()
    proof.inject_fault(tmp_path,'missing_guard')
    mutant=(tmp_path/'service.sv').read_text()
    assert mutant==original.replace('.tx_avail(available[5])',".tx_avail(1'b0)")


def test_default_transport_is_scoped_to_depth_one():
    text = (ROOT / 'src/trw_chan_prod.v').read_text()
    body = proof.default_producer_transport(text)
    assert body.count('seq   <= !seq;') == 1
    assert body.count('tok   <= tok_in;') == 1
    if 'g_depth2' in text:
        assert 'tail_tok' not in body
        with pytest.raises(ValueError, match='producer default'):
            proof.default_producer_transport(text.replace('EXTRA_SLOT = 0', 'EXTRA_SLOT = 1'))
        with pytest.raises(ValueError, match='producer default'):
            proof.default_producer_transport(text.replace('EXTRA_SLOT == 0', 'EXTRA_SLOT == 1'))


@pytest.mark.parametrize('old,new', [
    ('tok   <= tok_in;', "tok   <= tok_in ^ 18'd1;"),
    ('seq   <= !seq;', 'seq   <= seq;'),
])
def test_default_depth_one_mutation_is_not_hidden_by_staged_branch(tmp_path, monkeypatch, compiled, old,new):
    for name in ['trw_chan_prod.v', 'trw_chan_port.v']:
        target = tmp_path / 'src' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / 'src' / name).read_bytes())
    target = tmp_path / 'src/trw_chan_prod.v'
    target.write_text(target.read_text().replace(old, new, 1))
    monkeypatch.setattr(proof, 'ROOT', tmp_path)
    monkeypatch.setattr(proof, 'compile_file', lambda _: copy.deepcopy(compiled))
    with pytest.raises(ValueError, match='payload-independent transport'):
        proof.prepare(tmp_path / 'output')


def test_first_address_proof_cannot_opt_into_extra_slot(tmp_path, monkeypatch, compiled):
    for name in ['trw_chan_prod.v', 'trw_chan_port.v']:
        target = tmp_path / 'src' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / 'src' / name).read_bytes())
    rel = 'formal/props/i2c_first_address.sv'
    target = tmp_path / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text((ROOT / rel).read_text().replace('trw_chan_prod source(', 'trw_chan_prod #(.EXTRA_SLOT(1)) source('))
    monkeypatch.setattr(proof, 'ROOT', tmp_path)
    monkeypatch.setattr(proof, 'compile_file', lambda _: copy.deepcopy(compiled))
    with pytest.raises(ValueError, match='payload-independent transport: proof instance'):
        proof.prepare(tmp_path / 'output')



def test_corrupt_rx_targets_only_default_producer(tmp_path):
    original=(ROOT/'src/trw_chan_prod.v').read_text()
    target=tmp_path/'trw_chan_prod.v'
    target.write_text(original)
    proof.inject_fault(tmp_path,'corrupt_rx')
    mutant=target.read_text()
    assert mutant.count("tok   <= tok_in ^ 18'd1;")==1
    assert mutant.replace("tok   <= tok_in ^ 18'd1;",'tok   <= tok_in;')==original
    assert "tok   <= tok_in ^ 18'd1;" in proof.default_producer_transport(mutant)
    if 'g_depth2' in original:
        assert mutant.split('end else begin : g_depth2')[1]==original.split('end else begin : g_depth2')[1]



def test_wire_rx_corrupt_publication_targets_only_default_producer(tmp_path):
    import formal_i2c_wire_rx as wire_rx
    original=(ROOT/'src/trw_chan_prod.v').read_text()
    target=tmp_path/'trw_chan_prod.v'
    target.write_text(original)
    wire_rx.inject_publication_fault(target)
    mutant=target.read_text()
    assert mutant.count("tok   <= tok_in ^ 18'd1;")==1
    assert mutant.replace("tok   <= tok_in ^ 18'd1;",'tok   <= tok_in;')==original
    assert "tok   <= tok_in ^ 18'd1;" in proof.default_producer_transport(mutant)
    if 'g_depth2' in original:
        assert mutant.split('end else begin : g_depth2')[1]==original.split('end else begin : g_depth2')[1]



def test_wire_rx_uses_larger_wall_budget_only_for_unbounded_safety(tmp_path, monkeypatch):
    import formal_i2c_wire_rx as wire_rx
    import formal_task_runtime as runtime
    folder=tmp_path/'native'
    wire_rx.prepare(folder)
    config=(folder/'proof.sby').read_bytes()
    calls=[]
    def fake_safety(*args, **kwargs):
        calls.append(('bounded_wall',args,kwargs))
        return {'status':'PASS','engine':'abc pdr'}
    def fake_run(*args, **kwargs):
        calls.append(('original',args,kwargs))
        return {'status':'PASS','engine':'smtbmc z3'}
    monkeypatch.setattr(runtime,'run_task',fake_safety)
    monkeypatch.setattr(wire_rx,'run',fake_run)
    out=tmp_path/'out'
    assert wire_rx.prove_wire_rx(folder,out)=={
        'safety':{'status':'PASS','engine':'abc pdr'},
        'reachable':{'status':'PASS','engine':'smtbmc z3'}}
    assert calls==[
        ('bounded_wall',('proof.sby',folder,'safety',out/'safety','PASS','abc pdr'),{'timeout_seconds':1200}),
        ('original',('proof.sby',folder,'reachable',out/'reachable','PASS','smtbmc z3'),{})]
    assert (folder/'proof.sby').read_bytes()==config


def test_wire_rx_timeout_propagates_without_acceptance_or_coverage(tmp_path, monkeypatch):
    import formal_i2c_wire_rx as wire_rx
    import formal_task_runtime as runtime
    def fail_closed(*args, **kwargs):
        raise RuntimeError('safety: TIMEOUT; no acceptance')
    monkeypatch.setattr(runtime,'run_task',fail_closed)
    monkeypatch.setattr(wire_rx,'run',lambda *args,**kwargs:pytest.fail('Cover ran after timeout'))
    with pytest.raises(RuntimeError,match='TIMEOUT; no acceptance'):
        wire_rx.prove_wire_rx(tmp_path/'native',tmp_path/'out')
    assert not (tmp_path/'out'/'result.json').exists()


def test_wire_rx_timeout_cannot_retain_stale_receipt(tmp_path, monkeypatch):
    import formal_i2c_wire_rx as wire_rx
    output=tmp_path/'build/formal_i2c_wire_rx/result.json'
    output.parent.mkdir(parents=True)
    output.write_text('{"proofs":{"safety":{"status":"PASS"}}}')
    monkeypatch.setattr(wire_rx,'ROOT',tmp_path)
    monkeypatch.setattr(wire_rx,'sha',lambda path:'a'*64)
    monkeypatch.setattr(wire_rx,'prepare',lambda folder:[])
    def fail_closed(*args, **kwargs):
        raise RuntimeError('safety: TIMEOUT; no acceptance')
    monkeypatch.setattr(wire_rx,'prove_wire_rx',fail_closed)
    with pytest.raises(RuntimeError,match='TIMEOUT; no acceptance'):
        wire_rx.main()
    assert not output.exists()
