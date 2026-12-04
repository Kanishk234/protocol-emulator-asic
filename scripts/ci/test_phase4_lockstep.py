"""Campaign counterexamples use synthetic receipts, never simulation evidence."""

import importlib.util
import json
from pathlib import Path

import pytest

from phase4_lockstep import CLOCKS, SEED_BASE, SHARDS, aggregate, sha

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('l2_stimulus', ROOT / 'test_internal/l2/stimulus.py')
stimulus = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stimulus)


def test_default_stimulus_preserves_every_legacy_bit():
    for clock in range(6400):
        bit = (clock // 8) % 10
        byte = (0xA6, 0x5A, 0x00, 0xFF)[(clock // 80) & 3]
        expected = 0 if bit == 0 else 1 if bit == 9 else (byte >> (bit - 1)) & 1
        assert stimulus.rx_bit(clock) == expected


def test_seed_changes_payload_without_changing_framing():
    sequences = []
    for seed in [SEED_BASE, SEED_BASE + 1]:
        sequence = [stimulus.frame_byte(frame, seed) for frame in range(4096)]
        assert len(set(sequence)) > 250
        assert sequence == [stimulus.frame_byte(frame, seed) for frame in range(4096)]
        for frame in range(16):
            levels = [stimulus.rx_bit(frame * 80 + tick, seed) for tick in range(80)]
            assert levels[:8] == [0] * 8 and levels[-8:] == [1] * 8
            decoded = sum(levels[(bit + 1) * 8] << bit for bit in range(8))
            assert decoded == sequence[frame]
        sequences.append(sequence)
    assert sequences[0] != sequences[1]
    assert sequences[0][1:] != sequences[1][:-1], 'Seeds must not merely shift one common stream'


@pytest.fixture
def campaign(tmp_path):
    identity = dict(revision='a' * 40, inputs_sha256={'src/trw_chip.v': 'b' * 64},
                    verilator='synthetic-unit-test-tool',
                    python='synthetic-python', cocotb='synthetic-cocotb')
    for shard in range(SHARDS):
        folder = tmp_path / str(shard)
        folder.mkdir()
        (folder / 'results.xml').write_text(
            '<testsuite><testcase name="test_l2_lockstep" sim_time_ns="100000000"/></testsuite>')
        (folder / 'run.log').write_text(
            f'L2 stimulus seed={SEED_BASE + shard}\n'
            f'L2 candidate test: compared {CLOCKS} clocks, zero divergences\n')
        row = dict(shard=shard, seed=SEED_BASE + shard, clocks_compared=CLOCKS,
                   divergences=0, inputs_match_commit=True, identity=identity,
                   xml_sha256=sha(folder / 'results.xml'), log_sha256=sha(folder / 'run.log'))
        (folder / 'receipt.json').write_text(json.dumps(row))
    return tmp_path


def test_complete_synthetic_campaign_is_counted_once(campaign):
    result = aggregate(campaign, campaign / 'summary.json')
    assert result['clocks_compared'] == 100_000_000 and result['shards'] == SHARDS


@pytest.mark.parametrize('fault', ['short', 'seed', 'divergence', 'boolean', 'dirty',
                                  'duplicate', 'identity', 'missing', 'skipped', 'nan', 'log'])
def test_incomplete_or_invalid_campaign_cannot_pass(campaign, fault):
    folder = campaign / '0'
    path = folder / 'receipt.json'
    row = json.loads(path.read_text())
    if fault == 'missing':
        path.unlink()
    elif fault in ['skipped', 'nan']:
        text = (folder / 'results.xml').read_text()
        text = text.replace('/>', '><skipped/></testcase>') if fault == 'skipped' else text.replace('100000000', 'nan')
        (folder / 'results.xml').write_text(text)
        row['xml_sha256'] = sha(folder / 'results.xml')
    elif fault == 'log':
        (folder / 'run.log').write_text('No clocks compared\n')
        row['log_sha256'] = sha(folder / 'run.log')
    else:
        if fault == 'short': row['clocks_compared'] -= 1
        if fault == 'seed': row['seed'] += 1
        if fault == 'divergence': row['divergences'] = 1
        if fault == 'boolean': row['divergences'] = False
        if fault == 'dirty': row['inputs_match_commit'] = False
        if fault == 'duplicate': row['shard'] = 1; row['seed'] = SEED_BASE + 1
        if fault == 'identity': row['identity']['revision'] = 'c' * 40
    if fault != 'missing': path.write_text(json.dumps(row))
    with pytest.raises(ValueError):
        aggregate(campaign, campaign / 'summary.json')
