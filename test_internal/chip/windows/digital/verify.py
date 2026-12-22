from pathlib import Path
import json,re,hashlib,xml.etree.ElementTree as ET
out=Path(__file__).resolve().parent
root=out.parents[1]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
summary={}
for case in ['host','transactions','extremes','rotation','masks','lockstep','seeded','cursor','boundary']:
    d=out/case
    meta=json.loads((d/'meta.json').read_text())
    ok=json.loads((d/'ok.json').read_text())
    xml=d/'sim/results.xml'
    assert sha(xml)==ok['xml_sha256']
    tree=ET.parse(xml)
    tests=list(tree.iter('testcase'))
    assert not any(list(tree.iter(tag)) for tag in ['error','failure','skipped'])
    assert len(tests)==ok["count"] and meta['seed']==4194304
    assert tree.find(".//property[@name='random_seed']").get("value")=="4194304"
    assert all(sha(root/name)==h for name,h in meta['inputs'].items())
    text=(d/'run.log').read_text()
    detail=dict(ok,testcases=[row.get('name') for row in tests],revision=meta['rev'],log_sha256=sha(d/'run.log'),inputs_file_sha256=sha(d/'meta.json'))
    if meta['suite']=='l2':
        detail['compared_clocks']=int(re.search(r'compared (\d+) clocks, zero divergences',text)[1])
    if case=='boundary':
        assert sha(out/'test_boundary.py')==meta['boundary_file']
        assert sha(root/'tools/host/rolling_core.py')==meta['sdk']
        detail['scenarios']=re.findall(r'HOST_BOUNDARY (.*) checked',text)
        assert len(detail['scenarios'])==10
    if case=='masks':
        data=json.loads((d/'rotation.json').read_text())
        detail['slot_samples']=data['slot_samples']
        detail['masks']=data['masks_observed']
    summary[case]=detail
(out/'verified.json').write_text(json.dumps(summary,indent=2))
print('XML tests passed',sum(item['count'] for item in summary.values()),'lockstep clocks',sum(item.get('compared_clocks',0) for item in summary.values()))
