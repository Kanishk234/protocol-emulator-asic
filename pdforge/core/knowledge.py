"""Hash-verified, versioned line retrieval; retrieved content is never executed."""
from pathlib import Path
import re
import sqlite3
from .evidence import sha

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
                if sha(p)!=item['sha256']: raise ValueError('Knowledge changed')
                self.db.execute('DELETE FROM excerpts WHERE path=?',(str(p),))
                for i,line in enumerate(p.read_text().splitlines(),1):
                    self.db.execute('INSERT INTO excerpts VALUES(?,?,?,?,?,?,?)',
                                    (line,str(p),i,item['revision'],item['sha256'],item['url'],item['license']))
    def search(self, query):
        terms = re.findall(r'\w+', query)
        if not terms: raise ValueError('Empty search')
        result = [dict(zip(('excerpt','path','line','revision','sha256','url','license'),row))
                for row in self.db.execute('SELECT * FROM excerpts WHERE excerpts MATCH ? LIMIT 12',
                                           (' OR '.join('"'+x+'"' for x in terms),))]
        for row in result:
            if sha(row['path']) != row['sha256']:raise ValueError('Indexed source changed; re-ingest pinned evidence')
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
