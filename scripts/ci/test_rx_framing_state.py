"""The framing check may add obligations, never change native framing logic."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_rx_framing_state import prepare,PROPERTIES,HARNESS,ROOT


def test_framing_instrumentation_keeps_native_functional_text(tmp_path):
    prepare(tmp_path)
    assert (tmp_path/'trw_pin_rx.v').read_text().replace(PROPERTIES+'\n','',1)==(ROOT/'src/trw_pin_rx.v').read_text()
    assert (tmp_path/'trw_defs.vh').read_bytes()==(ROOT/'src/trw_defs.vh').read_bytes()
    assert 'assume(' not in HARNESS+PROPERTIES
    for field in ['mode','order','nbits','rx_nbits','rx_nbits2']:
        assert any('anyconst' in line and field in line for line in HARNESS.splitlines())
    assert '(* anyseq *) reg [4:0] rxset_n;' in HARNESS
