from phase4_toggle import summarize


def record(root, hierarchy, direction, hits):
    return f"C '\x01f\x02{root}/src/core.v\x01l\x021\x01t\x02toggle\x01o\x02pin:{direction}\x01h\x02{hierarchy}' {hits}\n"


def test_one_direction_does_not_count_as_bidirectional(tmp_path):
    result=summarize(record(tmp_path,'a','0->1',3)+record(tmp_path,'a','1->0',0),tmp_path)
    assert result['direction_hits']==1
    assert result['native_bidirectional_groups']==0


def test_distinct_native_hierarchy_groups_are_not_pooled(tmp_path):
    text=(record(tmp_path,'a','0->1',3)+record(tmp_path,'a','1->0',0)+
          record(tmp_path,'b','0->1',0)+record(tmp_path,'b','1->0',5))
    result=summarize(text,tmp_path)
    assert result['native_bit_groups']==2
    assert result['native_bidirectional_groups']==0


def test_upstream_collapsed_hierarchy_is_reported(tmp_path):
    text=(record(tmp_path,'unit[*]','0->1',1)+record(tmp_path,'unit[*]','1->0',1))
    result=summarize(text,tmp_path)
    assert result['native_bidirectional_groups']==1
    assert result['collapsed_hierarchy_direction_points']==2
