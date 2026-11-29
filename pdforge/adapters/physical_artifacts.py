"""Bounded resumable native artifacts, retaining authenticated compressed evidence.

Physical flow archives legitimately expand to several GB. Compaction keeps the
verified ZIP as authoritative evidence and retains useful local views/metadata;
missing extracted members are verified by streaming, never silently ignored.
"""
import hashlib,json,zipfile
from pathlib import Path
from pdforge.core.evidence import ROOT,inside,sha,load

MAX_EXPANDED=4_000_000_000


def inspect(archive,max_bytes=MAX_EXPANDED):
    with zipfile.ZipFile(archive) as z:
        items=z.infolist();names=[i.filename for i in items]
        if len(names)!=len(set(names)) or sum(i.file_size for i in items)>max_bytes:
            raise ValueError('Duplicate/oversized native artifact archive')
        for item in items:
            inside(ROOT/'pdforge/.local/zip-boundary',item.filename.rstrip('/'))
            if ((item.external_attr>>16)&0o170000)==0o120000:raise ValueError('Native archive symlink')
        if names.count('physical_result.json')!=1 or z.getinfo('physical_result.json').file_size>4_000_000:
            raise ValueError('Missing/oversized native result')
        raw=z.read('physical_result.json');result=json.loads(raw)
        expected=set(result.get('files',{}))|{'physical_result.json'}
        if expected!={i.filename for i in items if not i.is_dir()}:
            raise ValueError('Native archive members differ from result manifest')
        return result,hashlib.sha256(raw).hexdigest(),sum(i.file_size for i in items)


def ingest(archive,destination):
    result,identity,expanded=inspect(archive)
    expected={**result['files'],'physical_result.json':identity}
    dest=Path(destination)
    if not dest.resolve().is_relative_to(ROOT/'pdforge/.local'):
        raise ValueError('Native extraction outside owned scratch')
    inside(ROOT,str(dest.absolute().relative_to(ROOT)))
    dest.mkdir(parents=True,exist_ok=True)
    count=0
    with zipfile.ZipFile(archive) as z:
        for name,digest in expected.items():
            target=inside(dest,name)
            if target.exists():
                if sha(target)!=digest:raise ValueError('Existing native member changed: '+name)
                continue
            target.parent.mkdir(parents=True,exist_ok=True)
            item=z.getinfo(name);written=0;hasher=hashlib.sha256()
            temporary=inside(dest,str(Path(name).parent/('.'+Path(name).name+'.'+digest+'.pdforge-partial')))
            if temporary.exists():temporary.unlink()  # Owned incomplete extraction; ZIP remains authoritative.
            with z.open(item) as source,temporary.open('xb') as output:
                while chunk:=source.read(1048576):
                    written+=len(chunk)
                    if written>item.file_size:raise ValueError('Native decompression size bound')
                    hasher.update(chunk);output.write(chunk)
            if written!=item.file_size or hasher.hexdigest()!=digest:
                raise ValueError('Native archive content mismatch: '+name)
            temporary.rename(target)
            count+=1
    return {'directory':str(dest),'archive_sha256':sha(archive),'expanded_bytes':expanded,
            'file_count':len(expected),'newly_extracted_files':count}


def authenticated_archive(ledger,eid,directory):
    root=Path(directory).resolve();archive=Path(str(root)+'.zip')
    event=ledger.db.execute("SELECT data FROM events WHERE experiment=? AND kind='physical-artifact-download' ORDER BY seq DESC LIMIT 1",(eid,)).fetchone()
    if not event:raise ValueError('Native artifact has no authenticated download receipt')
    receipt=json.loads(event[0]);metadata=receipt.get('metadata',{})
    if Path(receipt.get('path','')).resolve()!=archive or sha(archive)!=receipt.get('sha256') or metadata.get('digest')!='sha256:'+receipt['sha256']:
        raise ValueError('Native compressed evidence differs from authenticated receipt')
    return archive


def verify_files(ledger,eid,directory,result):
    root=Path(directory).resolve()
    missing=[]
    for name,expected in result.get('files',{}).items():
        path=inside(root,name)
        if not path.is_file():missing.append(name)
        elif sha(path)!=expected:raise ValueError('Native extracted evidence changed: '+name)
    if not missing:return {'verified_members':len(result.get('files',{})),'compressed_fallback':False}
    archive=authenticated_archive(ledger,eid,root)
    compressed,result_sha,_=inspect(archive)
    if result_sha!=sha(root/'physical_result.json') or compressed!=result:
        raise ValueError('Compressed/extracted native result differs')
    with zipfile.ZipFile(archive) as z:
        for name in missing:
            h=hashlib.sha256();count=0;item=z.getinfo(name)
            with z.open(item) as stream:
                while chunk:=stream.read(1048576):
                    count+=len(chunk)
                    if count>item.file_size:raise ValueError('Native verification size bound')
                    h.update(chunk)
            if count!=item.file_size or h.hexdigest()!=result['files'][name]:
                raise ValueError('Compressed native evidence changed: '+name)
    return {'verified_members':len(result['files']),'compressed_fallback':True}


def compact(ledger,eid,directory):
    row=next(r for r in ledger.rows() if r['id']==eid)
    if row['state'] not in ('completed','failed'):raise ValueError('Only accepted terminal native results may be compacted')
    root=Path(directory).resolve()
    if root!=ROOT/'pdforge/.local'/('physical-artifact-'+str(row['remote_id'])):
        raise ValueError('Compaction requires this experiment owned artifact directory')
    result=load(root/'physical_result.json');terminal=(json.loads(row['result']) if row['result'] else None) or {}
    accepted=terminal.get('evidence')
    if accepted!=sha(root/'physical_result.json'):
        event=ledger.db.execute("SELECT data FROM events WHERE experiment=? AND kind='physical-failure-evidence' ORDER BY seq DESC LIMIT 1",(eid,)).fetchone()
        accepted=json.loads(event[0]).get('evidence') if event else None
    if accepted!=sha(root/'physical_result.json'):raise ValueError('Native result was not accepted before compaction')
    archive=authenticated_archive(ledger,eid,root)
    compressed,identity,_=inspect(archive)
    if identity!=accepted or compressed!=result:raise ValueError('Native compressed result mismatch')
    verify_files(ledger,eid,root,result)
    removed=[]
    for name in result['files']:
        keep=('/' not in name or name.endswith('.json') or
              (name.startswith('clean/final/') and Path(name).suffix in ('.odb','.def','.v','.sdc')))
        path=inside(root,name)
        if not keep and path.is_file():path.unlink();removed.append(name)
    ledger.event(eid,'physical-artifact-compacted',{'result_sha256':accepted,'archive_sha256':sha(archive),
                    'removed_extracted_members':removed,'scope':'All original members retained in authenticated compressed evidence'})
    known=terminal.get('evidence') or terminal.get('remote',{}).get('evidence')
    release=ledger.release_executor(eid,known,[root,archive])
    return {'directory':str(root),'removed_extracted_members':len(removed),'archive_preserved':True,**release}
