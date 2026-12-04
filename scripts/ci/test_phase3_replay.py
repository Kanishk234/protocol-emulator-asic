import json
import re
import shlex
import xml.etree.ElementTree as ET

import pytest

from phase3_replay import GROUPS, RTL_ONLY, aggregate, cases, check_xml, shell_filter


def xml_file(root, group):
    xml=ET.Element('testsuite')
    for module,name in sorted(cases(group)):
        ET.SubElement(xml,'testcase',classname=module,name=name,sim_time_ns='100')
    if group=='memory':
        case=ET.SubElement(xml,'testcase',classname='test_ack_path',name='test_ack_entry_path')
        ET.SubElement(case,'skipped')
    path=root/('results_'+group+'.xml');ET.ElementTree(xml).write(path)
    return path


@pytest.mark.parametrize('group',GROUPS)
def test_only_declared_port_checks_are_selected(tmp_path,group):
    pattern=shlex.split(shell_filter(group).replace('$$','$'))[0]
    all_cases=set().union(*(cases(g) for g in GROUPS))|RTL_ONLY
    assert {p for p in all_cases if re.search(pattern,'.'.join(p))}==cases(group)
    row=check_xml(xml_file(tmp_path,group),group)
    assert row['count']==len(cases(group))
    assert row==json.loads(json.dumps(row)), 'Receipts must survive serialization'


@pytest.mark.parametrize('fault',['missing','skip','failure','error','duplicate','unknown','zero','nan'])
def test_bad_selected_case_rejected(tmp_path,fault):
    path=xml_file(tmp_path,'captures');tree=ET.parse(path);root=tree.getroot();case=root[0]
    if fault=='missing':root.remove(case)
    elif fault in ('skip','failure','error'):ET.SubElement(case,'skipped' if fault=='skip' else fault)
    elif fault=='duplicate':root.append(case)
    elif fault=='unknown':case.set('name','not_a_reviewed_case')
    else:case.set('sim_time_ns','0' if fault=='zero' else 'nan')
    tree.write(path)
    with pytest.raises(ValueError):check_xml(path,'captures')


def test_aggregate_checks_receipts_and_exact_software_identity(tmp_path):
    for group in GROUPS:
        path=xml_file(tmp_path,group)
        (tmp_path/('receipt_'+group+'.json')).write_text(json.dumps(
            dict(identity=dict(source_sha='a'*40,sigrok_required=True,
                               simulator='Tiny Tapeout Icarus 13',model_hashes=dict.fromkeys('abcd','hash'),
                               selected_cases=28,software_inputs_sha256={'fixture.py':'hash'}),
                 results=check_xml(path,group))))
    assert aggregate(tmp_path,tmp_path/'combined')['passed']==28
    path=tmp_path/'receipt_peer.json';row=json.loads(path.read_text())
    row['identity']['source_sha']='b'*40;path.write_text(json.dumps(row))
    with pytest.raises(ValueError,match='identities differ'):aggregate(tmp_path,tmp_path/'rejected')
