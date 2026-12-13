"""Do not summarize incomplete/failed actual native timing observations as PASS."""
import pytest
from phase4_i2c_warm_command_window import observations


def log():
    return ''.join(f'WINDOW index={n} take=100 fall=118 lead=18\n' for n in range(4))+''.join(f'ACK_SETUP index={n} clocks=22\n' for n in range(3))+'COMPLETE\n'


def test_native_window_summary_and_guards():
    text=log();windows,setup=observations(text,3)
    assert len(windows)==4 and setup==[22]*3
    for bad in [text.replace('index=3 take','index=2 take'),text.replace('lead=18','lead=17'),
                text.replace('clocks=22','clocks=2'),text.replace('COMPLETE',''),text+'ERROR: native assertion\n']:
        with pytest.raises(ValueError,match='native timing observations'):observations(bad,3)
