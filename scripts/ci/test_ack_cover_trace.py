import pytest
from ack_cover_trace import check_minimum_edges


def trace(low, high):
    header=('$var integer 32 t smt_step $end\n$scope module i2c_ack_hold $end\n'
            '$var wire 1 s scl $end\n$upscope $end\n$enddefinitions $end\n')
    return header+''.join(f'#{10*n}\nb{n:08b} t\nb{v} s\n'
        for n,v in [(0,1),(4,0),(4+low,1),(4+low+high,0)])


def test_accepts_exact_minimum_intervals():
    assert check_minimum_edges(trace(25,13),low=25,high=13)['low_clocks']==25


@pytest.mark.parametrize('low,high',[(26,13),(25,14),(24,13)])
def test_rejects_shortened_or_off_by_one_profiles(low,high):
    with pytest.raises(ValueError,match='exact declared'):
        check_minimum_edges(trace(low,high),low=25,high=13)
