"""Check the actual generated proof problem before launching any solver."""
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import formal_spi_program as spi


class Prepared(Exception):
    pass


class OutputRoot:
    """Keep repository reads intact while redirecting generated output to tmp."""
    def __init__(self, target):
        self.target=target

    def __fspath__(self):
        return str(ROOT)

    def __truediv__(self, name):
        return self.target/name if str(name).startswith('build/') else ROOT/name


@pytest.mark.parametrize('words,depth,samples',[(1,64,8),(2,100,16)])
def test_selected_word_count_reaches_generated_problem(tmp_path,monkeypatch,words,depth,samples):
    captured=[]
    def stop_before_solver(config,cwd,*args):
        captured.append(Path(cwd))
        raise Prepared()
    monkeypatch.setattr(spi,'ROOT',OutputRoot(tmp_path))
    monkeypatch.setattr(spi,'run',stop_before_solver)
    with pytest.raises(Prepared):
        spi.main(words)
    assert len(captured)==1
    folder=captured[0]
    assert f'cover: depth {depth}\n' in (folder/'proof.sby').read_text()
    problem=(folder/'program.sv').read_text()
    assert f'assert(samples<{samples});' in problem
    assert f'samples=={samples}' in problem
    if words==2:
        assert 'clock==12' in problem and 'reg [15:0] value;' in problem
    else:
        assert 'clock==12' not in problem and 'reg [7:0] value;' in problem
    assert not (folder.parent/'result.json').exists()
