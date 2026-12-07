"""Old-source controls must fail exactly the two maximum-run cases."""
import xml.etree.ElementTree as ET
import pytest
from phase4_bs_flag_candidate_review import check_negative,validate_resolution


def fixture(path):
    root=ET.Element('testsuite');expected=set()
    for stuff in [7,14,15]:
        for order in [0,1]:
            name=f'test_boundary/stuff={stuff}/order={order}'
            expected.add(('module',name))
            case=ET.SubElement(root,'testcase',classname='module',name=name)
            if stuff==15:ET.SubElement(case,'failure',message='Exact payload assertion')
    ET.ElementTree(root).write(path)
    return root,expected


def test_actual_maximum_controls_are_required(tmp_path):
    path=tmp_path/'results.xml';_,expected=fixture(path);check_negative(path,expected)


@pytest.mark.parametrize('fault',['missing','duplicate','unexpected_failure','missing_failure','skip','error'])
def test_incomplete_or_wrong_controls_rejected(tmp_path,fault):
    path=tmp_path/'results.xml';root,expected=fixture(path);cases=list(root)
    if fault=='missing':root.remove(cases[-1])
    if fault=='duplicate':root.append(ET.Element('testcase',cases[0].attrib))
    if fault=='unexpected_failure':ET.SubElement(cases[0],'failure')
    if fault=='missing_failure':cases[-1].remove(cases[-1].find('failure'))
    if fault in ['skip','error']:ET.SubElement(cases[0],'skipped' if fault=='skip' else 'error')
    ET.ElementTree(root).write(path)
    with pytest.raises(ValueError):check_negative(path,expected)


def resolution():
    return dict(proofs=dict(safety=dict(status='PASS',engine='abc pdr'),reachable=dict(status='PASS',cover_steps=[40,41],witnesses_sha256={'flag':'a','abort':'b'})),
        mutation_controls={name:dict(status='FAIL',witnesses_sha256={'trace':'c'}) for name in ['original_due','bad_word_reset']})


def test_unbounded_safety_covers_and_actual_controls_required():
    validate_resolution(resolution())


@pytest.mark.parametrize('fault',['bounded','no_proof','missing_cover','missing_control','missing_witness'])
def test_partial_flag_evidence_rejected(fault):
    row=resolution()
    if fault=='bounded':row['proofs']['safety']['engine']='smtbmc z3'
    if fault=='no_proof':row['proofs']['safety']['status']='TIMEOUT'
    if fault=='missing_cover':row['proofs']['reachable']['cover_steps']=[]
    if fault=='missing_control':del row['mutation_controls']['original_due']
    if fault=='missing_witness':row['mutation_controls']['bad_word_reset']['witnesses_sha256']={}
    with pytest.raises(ValueError):validate_resolution(row)
