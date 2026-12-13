"""State proof instrumentation must preserve every native functional byte."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_bs_retained_state import prepare,PROPERTIES,HARNESS,ROOT


def test_native_function_unchanged_and_no_assumed_state_bounds(tmp_path):
    prepare(tmp_path)
    assert (tmp_path/'trw_pin_bs.v').read_text().replace(PROPERTIES+'\n','',1)==(ROOT/'src/trw_pin_bs.v').read_text()
    assert 'assume(' not in HARNESS+PROPERTIES
    assert '.USE_SAMPLE_DELTA(1),.USE_LEVEL_CACHE(1)' in HARNESS
    for name in ['rx_nbits','nbits','stuff_n','order']:
        assert any('anyconst' in line and name in line for line in HARNESS.splitlines())
    assert '(* anyseq *) reg [15:0] tx_data;' in HARNESS
