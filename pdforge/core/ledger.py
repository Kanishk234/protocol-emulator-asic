"""Transactional admission and recovery; reservations remain charged after failure."""
import contextlib
import json
import sqlite3
import time
import uuid
from .evidence import digest, finite

STAGES = ('static', 'functional', 'formal', 'synthesis', 'placement', 'cts', 'global_route', 'detailed_route', 'extracted')
REQUIRED = {'family', 'mechanism', 'expected_effect', 'falsifier', 'baseline', 'patch_hash',
            'checks', 'cost', 'stage', 'rollback', 'evidence', 'seed', 'config_hash', 'tool_hash'}

def validate(p):
    if set(p) != REQUIRED:
        raise ValueError('Proposal fields mismatch: ' + str(set(p) ^ REQUIRED))
    for key in REQUIRED - {'cost', 'checks', 'evidence', 'seed'}:
        if not isinstance(p[key], str) or not p[key].strip() or len(p[key]) > 4096:
            raise ValueError('Invalid proposal field: ' + key)
    for key in ('baseline','patch_hash','config_hash','tool_hash'):
        if len(p[key]) != 64 or any(c not in '0123456789abcdef' for c in p[key]):
            raise ValueError('Invalid content hash: ' + key)
    if p['stage'] not in STAGES or type(p['seed']) is not int:
        raise ValueError('Invalid stage or seed')
    if not isinstance(p['checks'], list) or not p['checks'] or not all(isinstance(x,str) and x for x in p['checks']):
        raise ValueError('Required checks missing')
    if not isinstance(p['evidence'], list) or not p['evidence'] or not all(isinstance(x,str) and x for x in p['evidence']):
        raise ValueError('Evidence IDs missing')
    if set(p['cost']) != {'wall_s', 'cpu_s', 'disk_bytes', 'remote_minutes', 'agent_tokens', 'full_flows', 'spend_usd'}:
        raise ValueError('Incomplete cost reservation')
    for v in p['cost'].values():
        if finite(v) < 0: raise ValueError('Negative budget')
    if any(type(p['cost'][k]) is not int for k in ('disk_bytes','agent_tokens','full_flows')):raise ValueError('Integer resource counts required')
    if p['stage'] in ('detailed_route','extracted') and p['cost']['full_flows']<1:raise ValueError('Full-flow reservation required')
    if p['cost']['wall_s'] <= 0 or p['cost']['cpu_s'] <= 0:
        raise ValueError('Positive time reservation required')
    return digest({k: p[k] for k in ('baseline','patch_hash','config_hash','tool_hash','seed','stage')})

class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=20, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS policy(id INTEGER PRIMARY KEY CHECK(id=1), data TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS experiments(id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE,
          proposal TEXT, state TEXT, backend TEXT, remote_id TEXT, result TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, experiment TEXT, kind TEXT, data TEXT, at REAL);
        CREATE TABLE IF NOT EXISTS resource_policy(id INTEGER PRIMARY KEY CHECK(id=1), disk_mode TEXT);
        CREATE TABLE IF NOT EXISTS resets(family TEXT PRIMARY KEY, evidence TEXT, reviewer TEXT, at REAL);
        ''')
    @contextlib.contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
    def configure(self, caps=None, *, disk_mode=None):
        caps = caps or dict(wall_s=43200, cpu_s=43200, disk_bytes=10_000_000_000,
                            remote_minutes=720, agent_tokens=100000, full_flows=2, spend_usd=5, concurrency=1, experiments=20)
        expected = {'wall_s','cpu_s','disk_bytes','remote_minutes','agent_tokens','full_flows','spend_usd','concurrency','experiments'}
        if set(caps) != expected or any(finite(v) < 0 for v in caps.values()) or caps['wall_s']<=0 or type(caps['concurrency']) is not int or caps['concurrency']<1 or any(type(caps[k]) is not int for k in ('experiments','agent_tokens','full_flows','disk_bytes')):
            raise ValueError('Invalid caps')
        if disk_mode not in (None,'cumulative','concurrent-retained'):raise ValueError('Unknown disk accounting policy')
        with self.transaction():
            existing=self.db.execute('SELECT disk_mode FROM resource_policy WHERE id=1').fetchone()
            prior=self.db.execute('SELECT id FROM policy WHERE id=1').fetchone()
            if existing and disk_mode is not None and existing[0]!=disk_mode:raise ValueError('Campaign resource policy immutable')
            if prior and not existing and disk_mode not in (None,'cumulative'):raise ValueError('Legacy campaign policy immutable; use a new explicit campaign')
            self.db.execute('INSERT OR IGNORE INTO resource_policy VALUES(1,?)',(disk_mode or 'cumulative',))
            self.db.execute('INSERT OR IGNORE INTO policy VALUES(1,?,?)', (json.dumps(caps),time.time()))
            if json.loads(self.db.execute('SELECT data FROM policy').fetchone()[0]) != caps:
                raise ValueError('Campaign budget immutable; create a new campaign')
    def event(self, eid, kind, data):
        self.db.execute('INSERT INTO events(experiment,kind,data,at) VALUES(?,?,?,?)',
                        (eid, kind, json.dumps(data), time.time()))
    def rows(self):
        return [dict(r) for r in self.db.execute('SELECT * FROM experiments ORDER BY created')]
    def reserve(self, proposal, backend='mock', expensive=False):
        fingerprint = validate(proposal)
        if backend not in ('mock','github','cloud','native'):
            raise ValueError('Unknown backend')
        with self.transaction():
            policy = self.db.execute('SELECT * FROM policy').fetchone()
            if policy is None: raise ValueError('Configure campaign first')
            caps = json.loads(policy['data'])
            if self.db.execute("SELECT 1 FROM events WHERE kind='budget-overrun' LIMIT 1").fetchone():
                raise ValueError('Campaign stopped after measured budget overrun')
            if time.time()-policy['created'] > caps['wall_s']:
                raise ValueError('Campaign elapsed budget exhausted')
            rows = self.rows()
            if any(r['fingerprint']==fingerprint for r in rows): raise ValueError('Duplicate fingerprint')
            if len(rows)>=caps.get('experiments',20):raise ValueError('Experiment count budget exhausted')
            releases=self._releases() if self.disk_mode()=='concurrent-retained' else {}
            intents={r[0] for r in self.db.execute("SELECT DISTINCT experiment FROM events WHERE kind IN ('dispatch-plan','submitting','running')")}
            active=sum(bool(r['state'] in ('queued','submitting','running') or (self.disk_mode()=='concurrent-retained' and r['id'] in intents and r['id'] not in releases)) for r in rows)
            if active >= caps['concurrency']:
                raise ValueError('Concurrency exhausted')
            failures = []
            reset = self.db.execute('SELECT at FROM resets WHERE family=?',(proposal['family'],)).fetchone()
            for r in rows:
                p = json.loads(r['proposal'])
                if r['state'] in ('failed','abandoned') and p['family']==proposal['family'] and (not reset or r['created']>reset[0]):
                    failures.append(p)
            if len(failures)>=3: raise ValueError('Family blocked; independent review and explicit reset required')
            if sum(p['mechanism']==proposal['mechanism'] for p in failures)>=2:
                raise ValueError('Mechanism stagnated; re-diagnose with a different mechanism')
            if proposal['cost']['full_flows'] and not expensive:
                raise ValueError('Expensive experiment opt-in required')
            for k, v in proposal['cost'].items():
                if k=='disk_bytes' and self.disk_mode()=='concurrent-retained':
                    used=sum(self._retained_bytes(releases[r['id']]['paths']) if r['id'] in releases else json.loads(r['proposal'])['cost'][k] for r in rows)
                else:used = sum(json.loads(r['proposal'])['cost'][k] for r in rows)
                if used + v > caps[k]: raise ValueError('Budget exhausted: '+k)
            eid = str(uuid.uuid4())
            self.db.execute('INSERT INTO experiments VALUES(?,?,?,?,?,?,?,?)',
                            (eid,fingerprint,json.dumps(proposal),'queued',backend,None,None,time.time()))
            self.event(eid,'reserved',proposal['cost'])
            return eid
    def transition(self, eid, target, remote_id=None, result=None):
        allowed = {'queued': {'submitting','abandoned'}, 'submitting': {'running','failed','abandoned'},
                   'running': {'completed','failed','abandoned'}, 'completed':set(), 'failed':set(), 'abandoned':set()}
        with self.transaction():
            row = self.db.execute('SELECT * FROM experiments WHERE id=?',(eid,)).fetchone()
            if row is None or target not in allowed[row['state']]: raise ValueError('Illegal state transition')
            if target=='completed' and (not result or result.get('status')!='pass' or not result.get('evidence')):
                raise ValueError('Missing validated result')
            if remote_id and row['remote_id'] and remote_id != row['remote_id']:
                raise ValueError('Remote identity is immutable')
            self.db.execute('UPDATE experiments SET state=?,remote_id=COALESCE(?,remote_id),result=? WHERE id=?',
                            (target,remote_id,json.dumps(result),eid))
            self.event(eid,target,{'remote_id':remote_id,'result':result})
    def reset_family(self, family, evidence, reviewer):
        if not evidence or not reviewer: raise ValueError('Independent review required')
        with self.transaction():
            self.db.execute('INSERT OR REPLACE INTO resets VALUES(?,?,?,?)',(family,json.dumps(evidence),reviewer,time.time()))
            self.event(None,'family-reset',{'family':family,'evidence':evidence,'reviewer':reviewer})
    def record_usage(self,eid,actual):
        with self.transaction():
            row=self.db.execute('SELECT proposal FROM experiments WHERE id=?',(eid,)).fetchone()
            if not row:raise ValueError('Unknown experiment')
            reserved=json.loads(row[0])['cost']
            if not actual or any(k not in reserved or finite(v)<0 for k,v in actual.items()):
                raise ValueError('Invalid measured usage')
            self.event(eid,'measured-usage',actual)
            exceeded={k:{'actual':v,'reserved':reserved[k]} for k,v in actual.items() if v>reserved[k]}
            if exceeded:self.event(eid,'budget-overrun',exceeded)
            return {'within_reservation':not exceeded,'overruns':exceeded}
    def disk_mode(self):
        row=self.db.execute('SELECT disk_mode FROM resource_policy WHERE id=1').fetchone()
        return row[0] if row else 'cumulative'
    def _releases(self):
        return {r['experiment']:json.loads(r['data']) for r in self.db.execute("SELECT experiment,data FROM events WHERE kind='executor-released' ORDER BY seq")}
    @staticmethod
    def _retained_bytes(paths):
        from pathlib import Path
        from .evidence import ROOT,inside
        files={}
        for value in paths:
            path=Path(value)
            if not path.is_absolute():raise ValueError('Retention paths must be absolute')
            try:relative=path.relative_to(ROOT)
            except ValueError:raise ValueError('Retention outside workspace')
            path=inside(ROOT,str(relative))
            if not path.is_relative_to(ROOT/'pdforge/.local'):raise ValueError('Retention outside campaign scratch')
            entries=path.rglob('*') if path.is_dir() else [path]
            for entry in entries:
                checked=inside(ROOT,str(entry.relative_to(ROOT)))
                if checked.is_file():files[str(checked)]=checked.stat().st_size
        return sum(files.values())
    def release_executor(self,eid,evidence,paths=()):
        """Release ephemeral disk only after a terminal, independently verified receipt.
        Compute/time/spend reservations remain charged, including failed attempts.
        Retained local artifact bytes are remeasured at every later admission.
        """
        with self.transaction():
            row=self.db.execute('SELECT * FROM experiments WHERE id=?',(eid,)).fetchone()
            if not row or row['state'] not in ('completed','failed','abandoned'):raise ValueError('Executor not terminal')
            result=(json.loads(row['result']) if row['result'] else None) or {}
            known={result.get('evidence'),result.get('remote',{}).get('evidence')}
            if not isinstance(evidence,str) or len(evidence)!=64 or evidence not in known:raise ValueError('Verified terminal evidence required')
            paths=[str(path) for path in paths]
            retained=self._retained_bytes(paths)
            prior=self._releases().get(eid)
            if prior and prior['evidence']!=evidence:raise ValueError('Termination receipt is immutable')
            self.event(eid,'executor-released',{'evidence':evidence,'paths':paths,'retained_bytes':retained,'disk_mode':self.disk_mode()})
            return {'retained_bytes':retained,'compute_reservation_refunded':False}
    def prepare_dispatch(self, eid, plan):
        with self.transaction():
            row=self.db.execute('SELECT state FROM experiments WHERE id=?',(eid,)).fetchone()
            if not row or row[0]!='queued':raise ValueError('Dispatch intent already recorded')
            self.db.execute("UPDATE experiments SET state='submitting' WHERE id=?",(eid,))
            self.event(eid,'dispatch-plan',plan)
    def recovery(self):
        # A crash between remote submission and receipt is deliberately NOT retried.
        return [{'id':r['id'],'action': 'reconcile_by_token_do_not_resubmit' if r['state']=='submitting'
                 else 'poll' if r['state']=='running' else 'dispatch', 'remote_id':r['remote_id']}
                for r in self.rows() if r['state'] in ('queued','submitting','running')]
