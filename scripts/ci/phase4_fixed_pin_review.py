"""Review fixed-source pin counters; retain every observation and denominator."""
import json
from collections import Counter
from pathlib import Path
import re
from phase4_coverage import ROOT,sha,validate_xml,case_inventory,BLOCKS
from phase4_host_coverage_delta import counters,compare
import phase4_full_pin_constant_review as full
import phase4_lean_constant_review as lean
from phase4_lean_state_review import validate_proof,classify as disabled_state

COMPLETION_CASES={f'fraction-{order}-{period}' for order in [0,1] for period in [1025,1537]}|{
    'future-word','future-rx-setn','sample-rise','sample-fall','alternate-lengths','horizon'}
COMPLETION_INPUTS={'test_internal/pin/test_pin_cursor_completion.py','test_internal/pin/pinlib.py',
    'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
    'spec/tripwire.yaml','tools/tripwire_spec.py'}|{'src/'+name for name in [
    'trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
    'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']}


def validate_collectors(collectors,full_flag,simulator,source_check):
    if len(collectors)!=len(COMPLETION_CASES):raise ValueError('Missing completion collectors')
    seen=set()
    for data in collectors:
        case=data.get('case')
        if case not in COMPLETION_CASES or case in seen:raise ValueError('Wrong or repeated completion case')
        seen.add(case)
        if type(data.get('full')) is not bool or data['full']!=bool(full_flag):
            raise ValueError('Wrong completion unit')
        if data.get('simulator')!={'icarus':'Icarus Verilog','verilator':'Verilator'}[simulator]:
            raise ValueError('Wrong completion simulator')
        if not data.get('source_sha256'):raise ValueError('Missing completion source binding')
        source_check(data['source_sha256'])


def check_texts(texts):
    anchors={
        'rx':["assign rx_load = live && want && rx_free;",
              'assign rx_tag  = ev ? `TRW_TAG_EVENT : `TRW_TAG_DATA;'],
        'unit':['assign a_out = od ? 1\'b0 : lvl;',
                'assign a_oe  = od ? (en && !lvl) : en;',
                'wire od_drives_high = od && a_oe && a_out;',
                'wire load_not_free  = rx_load && !rx_free;',
                'assign rx_load = load_h || load_b;',
                'assign rx_tag  = load_h ? tag_h : tag_b;',
                '.rx_free (rx_free), .rx_load (load_h), .rx_tag (tag_h)',
                '.rx_free (rx_free && !load_h), .rx_load (load_b)',
                '.carrier_active (carrier_active)'],
        'bs':['wire        ld_fr    = fr_want && rx_free;',
              'wire        ld_sth   = !fr_want && st_v && rx_free;',
              'wire        ld_stn   = !fr_want && !st_v && st_new && rx_free;',
              'assign rx_load = ld_fr || ld_sth || ld_stn;',
              "input  wire [23:0] period,", "input  wire [23:0] sampleofs,", "input  wire [23:0] sjw,",
              "wire [24:0] per  = {1'b0, period};", "wire [24:0] sof  = {1'b0, sampleofs};",
              "wire [24:0] sj   = {1'b0, sjw};"],
        'tx':["wire [11:0] h_d =", "wire [16:0] q_sub_m1 = 17'h1ffff - {5'd0, h_d};",
              "carrier_active_q <= 1'b0;",'carrier_active_q <= carrier_active;',
              "wire        pl_zero = (pt == 12'd0) && (ps == 8'd0);"],
    }
    for key,items in anchors.items():full.require(texts[key],items,key)
    if re.sub(r'\s+','',texts['tx']).count('carrier_active_q<=')!=2:
        raise ValueError('Review changed cached-carrier state updates')
    # h_d is unsigned twelve-bit. Exhaust this entire arithmetic domain.
    if not all(((0x1ffff-value)>>12)==31 for value in range(4096)):
        raise ValueError('Cursor high-bit identity failed')


def extra_reason(meta,kind):
    if kind not in {'pin-full','pin-lean'}:raise ValueError('Unknown pin profile')
    identity=(meta['f'],meta.get('h'),meta.get('page'))
    match=re.fullmatch(r'(\w+)(?:\[(\d+)\])?',meta['o'].rsplit(':',1)[0])
    if not match:return None
    signal,index=match[1],int(match[2]) if match[2] else None
    if identity==full.SCOPES['rx']:
        if (signal,index) in {('fw',15),('fw_b',15),('fc',4),('fc_b',4)}:
            return 'proved_rx_storage_bound'
        if (signal,index)==('rx_tag',0):return 'ordinary_rx_tag_lsb'
    if kind=='pin-full' and identity==full.SCOPES['bs'] and index==24 and signal in {'per','sof','sj'}:
        return 'explicit_unsigned_extension'
    unit=full.SCOPES['unit'] if kind=='pin-full' else lean.SCOPES['unit']
    if identity==unit:
        if (signal,index)==('tag_h',0):return 'ordinary_rx_tag_lsb'
        if signal in {'od_drives_high','load_not_free'} and index is None:
            return 'boolean_output_invariant'
        if kind=='pin-lean' and (signal,index)==('rx_tag',0):return 'lean_merged_tag_lsb'
    tx=('src/trw_pin_tx.v','tb_pin.u_unit.u_tx',
        'v_toggle/trw_pin_tx__F1_U1' if kind=='pin-full' else 'v_toggle/trw_pin_tx__U1')
    if identity==tx:
        if signal=='q_sub_m1' and index is not None and 12<=index<=16:
            return 'unsigned_cursor_high_ones'
        if kind=='pin-lean' and signal=='carrier_active_q' and index is None:
            return 'masked_cached_carrier_after_reset'
        if kind=='pin-lean' and signal=='pl_zero' and index is None:
            return 'proved_idle_pulse_state'
    return None


def review(baseline,datasets,kind,source_rule):
    if not datasets or any(data.keys()!=baseline.keys() for data in datasets):
        raise ValueError('Counter inventories differ or no directed data')
    classes=Counter();remaining=[]
    for key,hits in baseline.items():
        if hits:continue
        meta=dict(key)
        if '*' in meta.get('h',''):raise ValueError('No wildcard component transfer')
        reason=source_rule(meta)
        if reason=='unresolved':
            reason=('proved_disabled_state' if kind=='pin-lean' and disabled_state(meta)
                    else extra_reason(meta,kind) or 'unresolved')
        seen=any(data[key]>0 for data in datasets)
        if seen and reason!='unresolved':
            raise ValueError('Observed counter contradicts constant/proof explanation')
        if seen:reason='observed_directed'
        classes[reason]+=1
        if reason=='unresolved':remaining.append(meta)
    zeros=sum(value==0 for value in baseline.values())
    assert sum(classes.values())==zeros
    return dict(native_direction_points=len(baseline),baseline_zero_directions=zeros,
                classifications=dict(sorted(classes.items())),remaining_unresolved=classes['unresolved'],
                unresolved_points=remaining,component_review_complete=classes['unresolved']==0)


def main():
    folder=ROOT/'build/phase4-fixed-coverage';output=ROOT/'build/phase4-fixed-pin-review.json'
    output.unlink(missing_ok=True)
    manifest=json.loads((folder/'inputs.json').read_text())
    for name,digest in manifest['input_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Simulation input changed: '+name)
    reference=json.loads((ROOT/'docs/reports/phase4_rx_event_phase_reset_review.json').read_text())
    bounds=reference['framing_bound_proof']
    for name,digest in bounds['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('RX bound input changed: '+name)
    if bounds['proofs']['safety']['status']!='PASS' or bounds['proofs']['safety']['engine']!='abc pdr':
        raise ValueError('Missing unbounded RX bounds')
    if bounds['proofs']['reachable']['status']!='PASS' or len(bounds['proofs']['reachable']['cover_steps'])!=2:
        raise ValueError('Missing full-width RX covers')
    for key in ['wrong_reset','length17']:
        row=bounds['mutation_controls'][key]
        if row['status']!='FAIL' or not row['witnesses_sha256']:raise ValueError('Missing RX bound fault')
    disabled=json.loads((ROOT/'docs/reports/phase4_lean_disabled_state.json').read_text());validate_proof(disabled)
    check_texts({key:(ROOT/'src'/('trw_pin_'+key+'.v')).read_text() for key in ['rx','unit','bs','tx']})
    if (lean.S.TAGS['DATA'],lean.S.TAGS['EVENT'])!=(0,2):raise ValueError('Review changed ordinary RX tags')
    rows={};artifacts={}
    for kind,rule in [('pin-full',full),('pin-lean',lean)]:
        expected=case_inventory(ROOT/'test_internal/pin',BLOCKS[kind][1])
        validate_xml(folder/(kind+'.xml'),expected)
        completion=case_inventory(ROOT/'test_internal/pin',['test_pin_cursor_completion'])
        full_flag=1 if kind=='pin-full' else 0
        for simulator in ['icarus','verilator']:
            validate_xml(folder/f'cursor-{simulator}{full_flag}.xml',completion)
        # The directed module names are explicit; tuple-based cases are checked
        # by their reviewed ordinal labels, matching the simulator's XML.
        from phase4_pin_config_coverage import EXPECTED as config_cases
        from phase4_rx_word_coverage import EXPECTED as word_cases
        from phase4_pad_input_coverage import EXPECTED as pad_cases
        from phase4_rx_length_coverage import EXPECTED as length_cases
        from phase4_long_period_coverage import EXPECTED as period_cases
        from phase4_wide_cursor_coverage import EXPECTED as cursor_cases
        directed=config_cases|word_cases|pad_cases|length_cases|period_cases|cursor_cases
        directed|={('test_pin_clock_boundaries',f'test_fractional_clock_extension_capacity/period={n}') for n in [1025,1283,1537]}
        directed|={('test_pin_event_phase_reset','test_event_sample_restarts_two_phase_position')}|{('test_pin_event_phase_reset',f'test_reset_sample_starts_full_first_phase/order={o}/lengths={n}/event_edge={e}/sample_edge={s}') for o in [0,1] for n in range(4) for e in ['rise','fall'] for s in ['rise','fall']}
        if full_flag:
            from phase4_full_timer_coverage import EXPECTED as timer_cases
            from phase4_bs_wide_coverage import EXPECTED as bs_cases
            directed|=timer_cases|bs_cases
        validate_xml(folder/(kind+'-directed.xml'),directed)
        paths=[folder/(kind+suffix+'.dat') for suffix in ['', '-directed','-completion']]
        if full_flag:
            paths.append(folder/'pin-full-bs-queue.dat')
            expected_queue=case_inventory(ROOT/'test_internal/pin',['test_pin_bs_queue_boundaries'])
            expected_names={f'jam-{n}-{level}' for n in [3,11,16] for level in [0,1]}|{f'se0-{n}' for n in [4,9,16]}|{f'readback-{bit}-{blocked}' for bit in [511,1023,1535,2043] for blocked in [0,1]}|{'refusal-overflow'}
            required=(COMPLETION_INPUTS-{'test_internal/pin/test_pin_cursor_completion.py'})|{'test_internal/pin/test_pin_bs_queue_boundaries.py'}
            for simulator in ['icarus','verilator']:
                prefix=f'bs-queue-{simulator}'
                validate_xml(folder/(prefix+'.xml'),expected_queue)
                collectors=sorted(folder.glob(prefix+'-*.json'))
                data=[json.loads(path.read_text()) for path in collectors]
                if len(data)!=len(expected_names) or {row.get('case') for row in data}!=expected_names:
                    raise ValueError('Missing/duplicate BITSYNC queue collectors')
                for row in data:
                    if row.get('simulator')!={'icarus':'Icarus Verilog','verilator':'Verilator'}[simulator]:
                        raise ValueError('Wrong BITSYNC queue simulator')
                    if set(row.get('source_sha256',{}))!=required:raise ValueError('Incomplete BITSYNC queue inputs')
                    for name,digest in row['source_sha256'].items():
                        if sha(ROOT/name)!=digest:raise ValueError('Changed BITSYNC queue source: '+name)
                for path in collectors+[folder/(prefix+ext) for ext in ['.xml','.log']]:
                    artifacts[str(path.relative_to(ROOT))]=sha(path)
        baseline,*datasets=[counters(path.read_text()) for path in paths]
        rules=rule.rules()
        rows[kind]=review(baseline,datasets,kind,lambda meta:rule.classify(meta,rules))
        for path in paths+[folder/(kind+suffix+ext) for suffix in ['', '-directed'] for ext in ['.xml','.log']]:
            artifacts[str(path.relative_to(ROOT))]=sha(path)
        for simulator in ['icarus','verilator']:
            prefix=f'completion-{simulator}{full_flag}-'
            collectors=sorted(folder.glob(prefix+'*.json'))
            def source_check(bindings):
                if set(bindings)!=COMPLETION_INPUTS:raise ValueError('Incomplete completion source binding')
                for name,digest in bindings.items():
                    if sha(ROOT/name)!=digest:raise ValueError('Completion source changed: '+name)
            validate_collectors([json.loads(path.read_text()) for path in collectors],full_flag,simulator,source_check)
            for path in collectors:
                artifacts[str(path.relative_to(ROOT))]=sha(path)
            for suffix in ['.xml','.log']:
                path=folder/f'cursor-{simulator}{full_flag}{suffix}';artifacts[str(path.relative_to(ROOT))]=sha(path)
    reviewers=['scripts/ci/'+name+'.py' for name in [
        'phase4_fixed_pin_review','phase4_coverage','phase4_host_coverage_delta',
        'phase4_full_pin_constant_review','phase4_lean_constant_review','phase4_lean_state_review',
        'phase4_pin_config_coverage','phase4_rx_word_coverage','phase4_pad_input_coverage',
        'phase4_rx_length_coverage','phase4_long_period_coverage','phase4_wide_cursor_coverage',
        'phase4_full_timer_coverage','phase4_bs_wide_coverage']]
    rows.update(source_sha256=manifest['input_sha256'],artifact_sha256=artifacts,
                review_inputs_sha256={name:sha(ROOT/name) for name in reviewers},
                reviewer_sha256=sha(__file__),proof_reference_sha256=sha(ROOT/'docs/reports/phase4_rx_event_phase_reset_review.json'),
                disabled_proof_sha256=sha(ROOT/'docs/reports/phase4_lean_disabled_state.json'),
                scope='Fixed-source native pin components only. All counters retained. Observed directions, source identities and reset-qualified proof explanations are separate. Initialization counts remain; no chip/per-instance transfer or whole coverage-gate claim.',phase4_gate_complete=False)
    output.write_text(json.dumps(rows,indent=2)+'\n')
    print({kind:rows[kind]['remaining_unresolved'] for kind in ['pin-full','pin-lean']})


if __name__=='__main__':main()
