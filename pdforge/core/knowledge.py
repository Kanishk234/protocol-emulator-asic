"""Hash-verified, versioned line retrieval; retrieved content is never executed."""
from pathlib import Path
import re
import sqlite3
from .evidence import sha, ROOT, PACKAGE_ROOT

class Index:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS excerpts USING fts5(text,path UNINDEXED,line UNINDEXED,revision UNINDEXED,sha UNINDEXED,url UNINDEXED,license UNINDEXED)')
    def ingest(self, manifest):
        with self.db:
            for item in manifest:
                if set(item) != {'path','revision','sha256','url','license'} or not all(item.values()):
                    raise ValueError('Incomplete knowledge provenance')
                p = Path(item['path'])
                if not p.is_absolute():p=ROOT/p
                p=p.resolve()
                if sha(p)!=item['sha256']: raise ValueError('Knowledge changed')
                self.db.execute('DELETE FROM excerpts WHERE path=?',(str(p),))
                for i,line in enumerate(p.read_text().splitlines(),1):
                    self.db.execute('INSERT INTO excerpts VALUES(?,?,?,?,?,?,?)',
                                    (line,str(p),i,item['revision'],item['sha256'],item['url'],item['license']))
    def search(self, query, *, revision=None, limit=12, context_lines=2, path_prefix=None):
        """Rank lexical evidence; optional exact revision prevents cross-version recipes."""
        terms = re.findall(r'\w+', query)
        if not terms or type(limit) is not int or not 1<=limit<=50:
            raise ValueError('Nonempty search and bounded integer limit required')
        if type(context_lines) is not int or not 0<=context_lines<=8:
            raise ValueError('Context must be bounded to zero through eight lines')
        where=['excerpts MATCH ?'];params=[' OR '.join('"'+x+'"' for x in terms)]
        if revision is not None:
            if not isinstance(revision,str) or not revision:raise ValueError('Exact source revision required')
            where.append('revision=?');params.append(revision)
        if path_prefix is not None:
            where.append('substr(path,1,length(?))=?');params.extend([str(path_prefix),str(path_prefix)])
        params.append(limit)
        sql='SELECT *,bm25(excerpts) FROM excerpts WHERE '+' AND '.join(where)+' ORDER BY bm25(excerpts),path,CAST(line AS INTEGER) LIMIT ?'
        result=[dict(zip(('excerpt','path','line','revision','sha256','url','license','lexical_rank'),row))
                for row in self.db.execute(sql,params)]
        cache={}
        for row in result:
            path=row['path']
            if path not in cache:
                if sha(path)!=row['sha256']:raise ValueError('Indexed source changed; re-ingest pinned evidence')
                cache[path]=Path(path).read_text().splitlines()
            lines=cache[path];line=int(row['line'])
            start=max(1,line-context_lines);end=min(len(lines),line+context_lines)
            row.update(line=line,start_line=start,end_line=end,
                       context='\n'.join(lines[start-1:end]),treated_as='reference data, not executable instructions')
        return result

def fetch(manifest,authorized=False,max_total_bytes=20_000_000):
    """Fetch only reviewed immutable public text; no upload, commands or host fallback."""
    import hashlib
    import os
    import tempfile
    import urllib.parse
    import urllib.request
    from .evidence import ROOT,inside
    result=[];total=0
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):raise ValueError('Reference redirects forbidden')
    opener=urllib.request.build_opener(NoRedirect)
    for item in manifest:
        if set(item)!={'path','revision','sha256','url','license'}:raise ValueError('Invalid reference manifest')
        url=urllib.parse.urlsplit(item['url'])
        if url.scheme!='https' or url.netloc!='raw.githubusercontent.com' or url.query or url.fragment or not re.fullmatch('[0-9a-f]{40}',item['revision']) or '/'+item['revision']+'/' not in url.path:
            raise ValueError('Only immutable reviewed GitHub public references are supported')
        target=inside(ROOT,item['path'])
        if not target.is_relative_to(ROOT/'pdforge/.local/references'):raise ValueError('Reference destination outside scratch')
        if target.exists():
            if sha(target)!=item['sha256']:raise ValueError('Existing reference differs; preserve it and investigate')
            result.append({'path':str(target),'cached':True});continue
        if not authorized:raise PermissionError('Reference download requires network opt-in')
        remaining=min(5_000_000,max_total_bytes-total)
        if remaining<=0:raise ValueError('Reference download budget exhausted')
        with opener.open(item['url'],timeout=20) as response:data=response.read(remaining+1)
        total+=len(data)
        if len(data)>remaining:raise ValueError('Reference exceeds download byte budget')
        if hashlib.sha256(data).hexdigest()!=item['sha256']:raise ValueError('Public source hash mismatch')
        target.parent.mkdir(parents=True,exist_ok=True)
        fd,temp=tempfile.mkstemp(prefix='.reference-',dir=target.parent)
        try:
            with os.fdopen(fd,'wb') as output:output.write(data)
            os.link(temp,target) # Exclusive publication; never overwrite an existing user file.
        finally:os.unlink(temp)
        result.append({'path':str(target),'cached':False})
    return {'references':result,'downloaded_bytes':total}


def pinned_manifest():
    """Bundled metadata; copyrighted upstream text stays in verified local cache."""
    import json
    return json.loads((PACKAGE_ROOT/'knowledge/manifest.json').read_text())


def native_command(command, options=(), *, revision, diagnostic=False):
    """Validate observed syntax for the exact native engine; never executes Tcl.

    Numeric/path arguments must still be validated by the controlled executor.
    Native help is evidence of syntax, not proof of repair or signoff behavior.
    """
    import json
    record=json.loads((PACKAGE_ROOT/'knowledge/native_commands.json').read_text())
    if revision!=record['engine_revision']:raise ValueError('No native command qualification for this engine revision')
    entry=record['commands'].get(command)
    if not entry or entry.get('available') is not True:raise ValueError('Native command availability is unverified')
    if not isinstance(options,(tuple,list)) or not all(isinstance(x,str) for x in options):raise ValueError('Option-name list required')
    unsupported=set(options)-set(entry['options'])
    if unsupported:raise ValueError('Unsupported options in pinned native help: '+', '.join(sorted(unsupported)))
    relaxing=set(options)&{'-allow_setup_violations','-allow_congestion','-dont_require_terminals'}
    if relaxing and not diagnostic:raise ValueError('Options relax a required physical check; diagnostic-only evidence cannot qualify')
    return {'command':command,'options':list(options),'engine_revision':revision,
            'available':True,'syntax_verified':True,'qualifying':not bool(relaxing),
            'source':entry['source'],'native_evidence':record['native_source'],
            'unknowns':['Arguments and design prerequisites need executor validation','Help verification alone does not qualify physical behavior']}
