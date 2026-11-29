"""Materialize reviewed historical designs without tracking experimental RTL.

Only immutable registry entries are admitted; archived Tcl/config are trusted
operator-reviewed inputs, never arbitrary model-generated execution commands.
"""
import hashlib
import json
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler
import zipfile
from pdforge.core.evidence import ROOT, inside, load, sha
from pdforge.adapters.github import GitHubValidation, REPOSITORY, download_artifact


def unpack_inputs(archive, entry, destination):
    destination=Path(destination)
    if destination.exists():raise ValueError('Archive destination must be fresh')
    if sha(archive)!=entry['sha256']:raise ValueError('Historical archive identity mismatch')
    selected={**entry['baseline_inputs'],**entry['audit_helpers'],'trial_inputs.json':entry['input_manifest_sha256'],
              'src/config_merged.json':entry['merged_config_sha256']}
    with zipfile.ZipFile(archive) as z:
        members=z.infolist()
        for name,expected in selected.items():
            if sum(i.filename==name for i in members)!=1:raise ValueError('Missing/duplicate historical input: '+name)
            item=z.getinfo(name)
            if item.file_size>100_000_000 or ((item.external_attr>>16)&0o170000)==0o120000:
                raise ValueError('Unsupported historical input size/type')
            target=inside(destination,name);target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(item) as stream,target.open('xb') as output:
                written=0
                while data:=stream.read(1048576):
                    written+=len(data)
                    if written>100_000_000:raise ValueError('Historical decompression bound')
                    output.write(data)
            if sha(target)!=expected:raise ValueError('Historical input differs from reviewed registry: '+name)
    receipt=load(destination/'trial_inputs.json')
    if receipt['candidate_inputs']!=entry['baseline_inputs'] or receipt['source_revision']!=entry['source_revision']:
        raise ValueError('Historical source receipt disagrees with registry')
    return selected


def prepare(runner):
    entry=runner.job['archive'];bridge=GitHubValidation()
    meta=bridge.transport('GET',f'repos/{REPOSITORY}/actions/artifacts/{entry["artifact_id"]}')
    if meta.get('workflow_run',{}).get('id')!=entry['source_run'] or meta.get('digest')!='sha256:'+entry['sha256']:
        raise ValueError('Historical source archive ownership/identity mismatch')
    archive=runner.root/'historical.zip'
    download_artifact(meta,archive,500_000_000)
    design=runner.root/'design'
    unpack_inputs(archive,entry,design)
    before={name:sha(inside(design,name)) for name in entry['baseline_inputs']}
    for name,item in runner.job['files'].items():
        source=inside(ROOT,item['source'])
        if sha(source)!=item['sha256']:raise ValueError('Published RTL replacement changed')
        inside(design,name).write_bytes(source.read_bytes())
    template=entry['template']
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):raise ValueError('Template redirect forbidden')
    with build_opener(NoRedirect).open(template['url'],timeout=20) as response:
        data=response.read(1_000_001)
    if len(data)>1_000_000 or hashlib.sha256(data).hexdigest()!=template['sha256']:
        raise ValueError('Pinned stock template differs')
    target=inside(design,template['path']);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    after={name:sha(inside(design,name)) for name in entry['baseline_inputs']}
    changed=[name for name in before if before[name]!=after[name]]
    if set(changed)!=set(runner.job['files']):raise ValueError('One-change archive contract violated')
    provenance={'source_run':entry['source_run'],'archive_sha256':entry['sha256'],
        'baseline_inputs':before,'candidate_inputs':after,'changed_paths':changed,
        'constraints':'Identical archived qualified config, source order, macro, tile template, PDN and corners',
        'seed_control':'Tool defaults; no sampling seed override supported',
        'config_sha256':sha(design/'src/config_merged.json'),'template_sha256':sha(target)}
    (runner.results/'input_provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    return design,provenance
