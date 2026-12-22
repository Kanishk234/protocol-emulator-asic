"""Encoded service envelope checked against the independent SRAM/lane model."""
import random

import pytest
import tripc
import tripwire_spec as S
from kernels import PROGRAMS
from tripc.periodic_channel import analyze_compiled_pipeline
from tripc.service import routine_service
from tripsim import Chip, isa


STATES = {'refresh': 'M_REFRESH', 'store_byte': 'M_STORE', 'advance_read': 'M_ADVANCE'}


def service_trace(image, routine, phase, pointer, starve=False):
    chip = Chip(lanes=2)
    tripc.load(chip, image, run=False)
    lane = chip.lanes[1]
    lane.state = image['lanes']['L1']['states'][STATES[routine]]
    lane.regs[0] = pointer
    lane.regs[3] = pointer ^ 0xA5
    chip.cycle = phase
    chip.run([1])
    start = chip.cycle
    chip.step()
    assert lane.rb, 'CALL must actually start the routine'
    if starve:
        # A real always-ready urgent reflex: the excluded environment can
        # starve an issuable routine, even though it makes no output writes.
        hostile, _ = tripc.compile_text('program hostile\nlane L0:\n'
                                      '    slot urgent: do MOV none <- zero\n')
        lane.slots[0] = isa.decode_slot(int(hostile['lanes']['L0']['slots'][0], 16))
    limit = routine_service(image, routine)['bound_clocks']
    for _ in range(limit + 1):
        chip.step()
        if not lane.rb:
            assert lane.rir is None and lane.mem_req is None
            return chip.cycle - start, lane.stats['routine_steps']
    return None, lane.stats['routine_steps']


@pytest.mark.parametrize('program', ['i2c_target_eeprom', 'i2c_target_eeprom_guard'])
@pytest.mark.parametrize('routine', list(STATES))
@pytest.mark.parametrize('phase', range(4))
def test_memory_service_all_pointer_values_and_rotation_offsets(program, routine, phase):
    image, _ = tripc.compile_file(PROGRAMS / f'{program}.trw')
    result = routine_service(image, routine)
    assert result['status'] == 'conditional_bound'
    assert not result['arrival_invariants_proven']
    assert result['sram_accesses'] == (1 + result['instruction_fetches']
                                       + result['data_reads'] + result['data_writes'])
    for pointer in range(256):
        elapsed, steps = service_trace(image, routine, phase, pointer)
        assert elapsed is not None and elapsed <= result['bound_clocks']
        assert steps == image['routines'][routine]['max_steps']


def tiny(body):
    return tripc.compile_text('program service\nlane L0:\n'
                             '    states A B\n'
                             '    slot: when A do CALL worker then B\n'
                             'routine worker:\n' + body)[0]


@pytest.mark.parametrize('body', [
    '    out O0, r0\n    ret\n',
    '    loop:\n    br loop\n    ret\n',
    '    load16 r0, 2\n    loop:\n    djnz r0, loop\n    ret\n',
    '    setst A\n    ret\n',
    '    nop\n    ret\n',
])
def test_refuse_unchecked_control_flow_or_progress(body):
    result = routine_service(tiny(body), 'worker')
    assert result['status'] == 'unsupported' and result['bound_clocks'] is None


def test_stores_receive_separate_rotation_accesses_and_metadata_is_not_trusted():
    image = tiny('    st r0, r1\n    ld r2, r1\n    ret\n')
    image['routines']['worker']['max_steps'] = 0
    result = routine_service(image, 'worker')
    assert result['instruction_fetches'] == 3
    assert result['data_reads'] == result['data_writes'] == 1
    assert result['sram_accesses'] == 6 and result['bound_clocks'] == 27
    assert not result['data_write_nonalias_proven']
    assert any('alias' in premise for premise in result['assumptions'])


@pytest.mark.parametrize('mutation', ['entry', 'count', 'word', 'ret', 'call'])
def test_refuse_invalid_or_nonterminal_words(mutation):
    image = tiny('    ret\n')
    start = image['sram'][0]
    if mutation == 'entry': image['sram'][0] = len(image['sram'])
    elif mutation == 'count': image['routines']['worker']['words'] = 0
    elif mutation == 'word': image['sram'][start] = 1 << S.ROUTINE_BITS
    elif mutation == 'ret': image['sram'][start] = 0
    elif mutation == 'call': image['sram'][start] = S.OPS['CALL'] << 11
    assert routine_service(image, 'worker')['status'] == 'unsupported'


def test_unlimited_urgent_traffic_is_not_a_finite_service_guarantee():
    image, _ = tripc.compile_file(PROGRAMS / 'i2c_target_eeprom_guard.trw')
    elapsed, _ = service_trace(image, 'store_byte', 0, 0, starve=True)
    assert elapsed is None


def test_unknown_routine_has_no_bound():
    image = tiny('    ret\n')
    assert routine_service(image, 'absent')['bound_clocks'] is None


def branch_trace(image, phase, value, limit):
    chip = Chip()
    tripc.load(chip, image)
    chip.lanes[0].regs[1] = value
    chip.lanes[0].regs[3] = 500
    chip.cycle = phase
    chip.step()
    assert chip.lanes[0].rb
    while chip.lanes[0].rb and chip.cycle - phase <= limit:
        chip.step()
    assert not chip.lanes[0].rb
    return chip.cycle - phase


@pytest.mark.parametrize('phase', range(4))
def test_forward_branch_service_bounds_both_paths(phase):
    image = tiny('    add r0, r1, 0\n    br done if rz\n    ld r2, r3\n    done:\n    ret\n')
    result = routine_service(image, 'worker')
    assert result['status'] == 'conditional_bound'
    limit = result['bound_clocks']
    assert branch_trace(image, phase, 0, limit) < branch_trace(image, phase, 1, limit) <= limit


def test_early_return_uses_longest_access_path_and_preserves_store_premise():
    image = tiny('    add r0, r1, 0\n    br store if rz\n'
                 '    ld r2, r3\n    ld r2, r3\n    ret\n'
                 '    store:\n    st r2, r3\n    ret\n')
    result = routine_service(image, 'worker')
    assert result['status'] == 'conditional_bound'
    assert result['instruction_fetches'] == 5
    assert result['data_reads'] == 2 and result['data_writes'] == 0
    assert result['bound_clocks'] == 35
    assert not result['data_write_nonalias_proven']
    for phase in range(4):
        assert branch_trace(image, phase, 0, 35) < branch_trace(image, phase, 1, 35) <= 35


def test_unconditional_branch_excludes_skipped_sram_accesses():
    image = tiny('    br done\n    ld r2, r3\n    ld r2, r3\n    done:\n    ret\n')
    result = routine_service(image, 'worker')
    assert result['status'] == 'conditional_bound'
    assert result['instruction_fetches'] == 2
    assert result['data_reads'] == 0
    assert result['bound_clocks'] == 15
    for phase in range(4):
        assert branch_trace(image, phase, 0, 15) <= 15


def test_randomized_simultaneous_routine_bounds():
    rng = random.Random(0x154A)
    for case in range(128):
        source = [f'program contention_{case}']
        for lane in range(2):
            source.extend([
                f'lane L{lane}:', '    states A B',
                f'    slot: when A do CALL worker{lane} then B',
            ])
        for lane in range(2):
            source.append(f'routine worker{lane}:')
            for _ in range(rng.randint(1, 8)):
                source.append(rng.choice(('    ld r2, r3', '    add r1, r1, 1')))
            source.extend(['    ld r2, r3', '    ret'])
        image, _ = tripc.compile_text('\n'.join(source) + '\n')
        results = [routine_service(image, f'worker{lane}') for lane in range(2)]
        assert all(result['status'] == 'conditional_bound' for result in results)
        limits = [result['bound_clocks'] for result in results]
        for phase in range(4):
            chip = Chip()
            tripc.load(chip, image)
            chip.cycle = phase
            for index, lane in enumerate(chip.lanes):
                lane.regs[3] = 500 + index
                chip.sram.mem[500 + index] = 0x1234 + index
            chip.step()
            assert all(lane.rb for lane in chip.lanes)
            for elapsed in range(1, max(limits) + 1):
                for index, lane in enumerate(chip.lanes):
                    if elapsed >= limits[index]:
                        assert not lane.rb, (case, phase, index, limits[index])
                if all(not lane.rb for lane in chip.lanes):
                    break
                chip.step()
            assert [lane.regs[2] for lane in chip.lanes] == [0x1234, 0x1235]


def test_report_uses_access_envelope_not_old_step_only_estimate():
    image, report = tripc.compile_file(PROGRAMS / 'i2c_target_eeprom_guard.trw')
    assert '| store_byte | 9 | 10 | ≤ 51 clocks |' in report
    assert 'no selected reflex actions' in report
    assert '≤ 48 clocks' not in report
    assert routine_service(image, 'store_byte')['bound_clocks'] == 51


@pytest.mark.parametrize('period', [1, 16])
@pytest.mark.parametrize('cadence', [1, 2])
def test_filtered_host_backpressure_during_sram_service(period, cadence):
    image, _ = tripc.compile_text("""program mixed
connect L1.I0 <- HOST_IN accept=DATA
connect HOST_OUT <- L1.O0
lane L0:
    states A B
    slot: when A do CALL worker then B
lane L1:
    slot urgent: do MOV O0 <- I0, deq
routine worker:
    ld r2, r3
    ld r2, r3
    ld r2, r3
    ret
""")
    schedule = {'lane': 'L1', 'arrival_period': period, 'service_period': 7,
                'service_phase': 6, 'fire_period': cadence}
    with pytest.raises(ValueError, match='explicit arrival_tags'):
        analyze_compiled_pipeline(image, schedule)
    bound = routine_service(image, 'worker')
    assert bound['status'] == 'conditional_bound'
    result = analyze_compiled_pipeline(image, {
        **schedule, 'arrival_tags': [S.TAGS['DATA'], S.TAGS['EVENT']],
    })
    for phase in range(4):
        chip = Chip(fire_period=cadence)
        tripc.load(chip, image)
        chip.cycle = phase
        lane = chip.lanes[0]
        lane.regs[3] = 500
        chip.sram.mem[500] = 0x1234
        producer = chip.fabric.producers['HOST_IN']
        accepted = []
        delivered = []
        overrun = None
        started = None
        deadline = None
        for clock in range(160):
            if clock < 128 and clock % period == 0 and overrun is None:
                index = clock // period
                tag = S.TAGS['DATA'] if index % 2 == 0 else S.TAGS['EVENT']
                if producer.free():
                    producer.load(tag, index)
                    if tag == S.TAGS['DATA']:
                        accepted.append((tag, index))
                else:
                    overrun = clock
            chip.host_fifo_depth = 1 if clock % 7 == 6 else 0
            before = chip.cycle
            chip.step()
            delivered.extend(chip.host_out)
            chip.host_out.clear()
            if started is None and lane.rb:
                started = before
                deadline = started + bound['bound_clocks']
            # The compiler's SRAM service envelope uses native EVAL cadence.
            if cadence == 1 and deadline is not None and chip.cycle >= deadline:
                assert not lane.rb, (period, cadence, phase)
        assert started is not None and lane.regs[2] == 0x1234
        assert overrun == (1 if period == 1 else None)
        assert result['status'] == ('overrun' if period == 1 else 'no_overrun')
        assert result.get('clock') == overrun
        assert not lane.rb
        assert delivered == accepted


def test_report_does_not_turn_an_output_step_bound_into_a_service_bound():
    _, report = tripc.compile_text('program waits\nroutine worker:\n'
                                   '    out O0, r0\n    ret\n'
                                   'lane L0:\n    slot: do CALL worker\n')
    assert '| worker | 2 | 2 | unknown:' in report
