"""Incremental coverage cannot import hits or overwrite an accepted invariant."""
from copy import deepcopy
import pytest
from phase4_bs_remaining_review import delta,witness


def point(name):return dict(f='src/trw_pin_bs.v',h='tb_pin.u_unit.g_bs.u_bs',page='native',o=name+':0->1')


def key(name):return tuple(sorted(point(name).items()))


def test_exact_delta_keeps_original_inventory_and_only_unresolved_credit():
    old={key('a'):0,key('b'):0,key('c'):1};now=dict(old);now[key('a')]=2
    assert delta(old,now,[old],[point('a')])==([point('a')],[])
    bad=dict(now);bad[key('b')]=1
    with pytest.raises(ValueError,match='contradicts accepted'):delta(old,bad,[old],[point('a')])
    with pytest.raises(ValueError,match='inventory differs'):delta(old,{key('a'):1},[old],[point('a')])
    with pytest.raises(ValueError,match='Invalid original'):delta(old,now,[old],[point('a'),point('a')])
    with pytest.raises(ValueError,match='already exercised'):delta(old,now,[now],[point('a')])


def test_faulty_retained_status_is_rejected():
    row=dict(takes=[],publications=[[300+i,2,0xa000|(i<<1)] for i in range(8)]+
        [[701,2,0xa00e]]+[[708+(i-50)*8,2,0xa000|(i<<1)] for i in range(50,64)],
        blocked_clocks=[360,700],retained_status=0xa00e)
    # The retained bit7 event is already included among the first eight;
    # put its actual delayed publication at701 rather than invent a duplicate.
    row['publications'].pop(7)
    witness('blocked-status',row)
    bad=deepcopy(row);bad['publications'][7][2]^=2
    with pytest.raises(ValueError,match='blocked native status'):witness('blocked-status',bad)


@pytest.mark.parametrize('name,row,field,bad',[
    ('response-jam',dict(takes=[[310,1,0xbfe0]],publications=[],drive_interval=[343,471],length_bits=16,delay_samples=4),'delay_samples',3),
    ('armed-jam',dict(takes=[[290,1,0xbf30]],publications=[[348,3,0x1005]],drive_interval=[351,479],length_bits=16,stuff_error_line_bit=5),'publications',[[348,3,0x1004]]),
    ('wide-se0',dict(takes=[[20,1,0xaf10]],publications=[],drive_interval=[23,159],se0_bits=16,j_bits=1),'drive_interval',[23,158])])
def test_corrupted_command_timing_or_error_witness_rejected(name,row,field,bad):
    witness(name,row);row=deepcopy(row);row[field]=bad
    with pytest.raises(ValueError):witness(name,row)
