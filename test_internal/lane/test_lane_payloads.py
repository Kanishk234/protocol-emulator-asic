"""Check wide payloads through every reflex slot, input/output and constant path."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from test_lane import Lane, slot, OP, DST, ASRC, BSEL

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ['src/trw_lane.v', 'src/trw_alu.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
    'test_internal/lane/test_lane_payloads.py', 'test_internal/lane/test_lane.py',
    'test_internal/lane/tb_lane.v', 'test_internal/lane/Makefile',
    'spec/tripwire.yaml', 'tools/tripwire_spec.py']
WORDS = [0xffff, 0, 0xa55a, 0x5aa5, 0x8001]


def stamp():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
async def test_all_slot_wide_payloads(dut):
    before = stamp(); h = await Lane.start(dut)
    host_checks = forwards = constants = 0
    for word in WORDS:
        for register in range(4):
            await h.tick(host=(register, word))
            record = await h.tick()
            assert record['regs'][register] == word
            host_checks += 1
    for index in range(12):
        for source in range(2):
            for sink in range(2):
                for tag in range(4):
                    for word in WORDS:
                        words = [0] * 12
                        words[index] = slot(OP=OP['MOV'], ASRC=ASRC[f'I{source}'],
                            DST=DST[f'O{sink}'], DQ=1, OT=tag)
                        h.set_slots(words)
                        record = await h.tick(step=1, in_avail=1 << source,
                            in_head=((tag << 16) | word) << (18*source), out_all_taken=3)
                        assert record['in_take'] == 1 << source
                        executing = await h.tick(in_avail=0)
                        assert executing['out_load'] == 1 << sink
                        record = await h.tick()
                        assert ((record['out_tok'] >> (18*sink)) & 0x3ffff) == (tag << 16) | word
                        forwards += 1
        for constant in range(4):
            for destination in range(6):
                for word in WORDS:
                    values = [word ^ salt for salt in [0, 0xffff, 0xaaaa, 0x5555]]
                    h.set_k(values)
                    words = [0] * 12
                    words[index] = slot(OP=OP['MOVB'], BSEL=BSEL['k'], IMM=constant,
                        DST=destination, OT=(constant + index) & 3)
                    h.set_slots(words)
                    record = await h.tick(step=1, in_avail=0, out_all_taken=3)
                    assert not record['in_take']
                    executing = await h.tick()
                    record = await h.tick()
                    if destination < 4:
                        assert not executing['out_load']
                        assert record['regs'][destination] == values[constant]
                    else:
                        sink = destination - 4
                        assert executing['out_load'] == 1 << sink
                        expected = (((constant + index) & 3) << 16) | values[constant]
                        assert ((record['out_tok'] >> (18*sink)) & 0x3ffff) == expected
                    constants += 1
    assert (host_checks, forwards, constants) == (20, 960, 1440)
    assert stamp() == before, 'Lane payload inputs changed during run'
    result = dict(host_checks=host_checks, forwards=forwards, constants=constants,
        source_sha256=before, simulator=cocotb.SIM_NAME, simulator_version=cocotb.SIM_VERSION,
        scope='Finite native lane STEP cases, every reflex index, both inputs/outputs, all tags and constant/register destinations. Free outputs; no chip or arbitrary backpressure claim.')
    destination = os.environ.get('TRIPWIRE_LANE_PAYLOAD_RESULT')
    if destination: Path(destination).write_text(json.dumps(result, indent=2) + '\n')
