"""PDForge command line; all output is JSON and live dispatch is explicit."""
import argparse
import json
from pathlib import Path
import sys
import sqlite3
import subprocess
from .core.evidence import inventory, load, ROOT,workspace
from .core.diagnostics import parse_sta, diagnose, compare
from .core.knowledge import Index
from .core.ledger import Ledger, validate
from .adapters.metrics import ingest_metrics
from .adapters.backends import MockBackend, GitHubBackend, CloudBackend, NativeBackend, extract_zip
from .benchmarks.replay import benchmark


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('doctor',help='Read-only workspace and physical-input inventory')
    sub.add_parser('install-skill',help='Install project-local Codex discovery; no global config changes')
    for name in ('ingest','diagnose'):
        p=sub.add_parser(name,help='Parse explicit-stage OpenSTA evidence or LibreLane metrics')
        p.add_argument('path');p.add_argument('--stage',required=True);p.add_argument('--corner',default='unknown')
        p.add_argument('--unit',choices=['ps','ns','us']);p.add_argument('--metrics',action='store_true')
    p=sub.add_parser('compare',help='Compare two ingested timing JSON files');p.add_argument('before');p.add_argument('after')
    p=sub.add_parser('propose',help='Validate manual strict proposal JSON');p.add_argument('proposal')
    p=sub.add_parser('retrieve',help='Index a pinned manifest and return cited excerpts');p.add_argument('manifest');p.add_argument('query')
    p.add_argument('--index',default='pdforge/.local/knowledge.sqlite')
    p=sub.add_parser('campaign',help='Reserve and plan an experiment; dry-run by default')
    p.add_argument('proposal');p.add_argument('--db',default='pdforge/.local/campaign.sqlite')
    p.add_argument('--backend',choices=['mock','github','cloud','native'],default='mock')
    p.add_argument('--repository',default='Kanishk234/protocol-emulator-asic')
    p.add_argument('--dry-run',action='store_true');p.add_argument('--reserve',action='store_true');p.add_argument('--allow-expensive',action='store_true')
    for name in ('status','resume','export'):
        p=sub.add_parser(name,help='Inspect durable state without resubmitting remote jobs')
        p.add_argument('--db',default='pdforge/.local/campaign.sqlite')
    sub.add_parser('benchmark',help='Run bounded synthetic multi-category policy benchmark')
    p=sub.add_parser('unpack',help='Safely unpack a downloaded artifact in local scratch');p.add_argument('archive');p.add_argument('destination')
    p=sub.add_parser('remote',help='Explicitly authorize dispatch or resume an owned validation run')
    p.add_argument('action',choices=['dispatch','poll','download','validate'])
    p.add_argument('experiment_id');p.add_argument('--db',default='pdforge/.local/campaign.sqlite')
    p.add_argument('--branch',default='autonomous-pd');p.add_argument('--revision')
    p.add_argument('--authorize-remote',action='store_true');p.add_argument('--artifact-dir')
    p=sub.add_parser('init',help='Create a campaign with immutable user-configured resource caps')
    p.add_argument('--db',default='pdforge/.local/campaign.sqlite');p.add_argument('--caps');p.add_argument('--disk-accounting',choices=['cumulative','concurrent-retained'])
    p=sub.add_parser('triage',help='Generate evidence-backed hypotheses across all PD categories');p.add_argument('metrics_json');p.add_argument('--limits')
    p=sub.add_parser('stagnation',help='Inspect measured cross-objective failure history');p.add_argument('history_json')
    p=sub.add_parser('predict',help='Fit same-path empirical loss envelopes with candidate-family holdouts');p.add_argument('samples_json')
    p=sub.add_parser('native-smoke',help='Explicitly run fixed optional toy synthesis without chip inputs')
    p.add_argument('--db',default='pdforge/.local/native-smoke.sqlite');p.add_argument('--authorize-local',action='store_true')
    p=sub.add_parser('agent',help='Run one separately budgeted no-shell Codex diagnosis')
    p.add_argument('experiment_id');p.add_argument('evidence_json');p.add_argument('--db',default='pdforge/.local/agent-campaign.sqlite')
    p.add_argument('--authorize-agent',action='store_true')
    p=sub.add_parser('prepare-agent',help='Create an exact-evidence/tool-bound diagnostic proposal')
    p.add_argument('evidence_json');p.add_argument('--seed',type=int,default=0);p.add_argument('--tokens',type=int,default=32000)
    p=sub.add_parser('fetch-references',help='Fetch hash-pinned public knowledge sources; no network without opt-in')
    p.add_argument('--manifest',default='pdforge/knowledge/manifest.json');p.add_argument('--authorize-network',action='store_true')
    p=sub.add_parser('prepare-validation',help='Create a source-tree-bound cloud validation proposal')
    p.add_argument('--seed',type=int,default=0)
    p=sub.add_parser('run-mock',help='Execute a bounded offline controller campaign from explicit synthetic fixtures')
    p.add_argument('scenario');p.add_argument('--db',default='pdforge/.local/mock-campaign.sqlite');p.add_argument('--max-steps',type=int,default=20)
    p=sub.add_parser('roundtable',help='Validate a complete manual five-role hypothesis round, without execution')
    p.add_argument('case_json')
    p=sub.add_parser('physical',help='Prepare, reserve, execute and inspect isolated native physical jobs')
    p.add_argument('action',choices=['prepare-probe','prepare','reserve','dispatch','poll','download','validate','compact'])
    p.add_argument('target',nargs='?');p.add_argument('--manifest');p.add_argument('--revision')
    p.add_argument('--branch',default='autonomous-pd');p.add_argument('--seed',type=int,default=0)
    p.add_argument('--db',default='pdforge/.local/physical-campaign.sqlite')
    p.add_argument('--authorize-remote',action='store_true');p.add_argument('--allow-expensive',action='store_true')
    p.add_argument('--artifact-dir')
    args=parser.parse_args()
    try:
        # Enforce the worktree boundary before any state-directory creation.
        if any(hasattr(args,name) for name in ('db','index')) or args.command in ('unpack','fetch-references','install-skill'):
            workspace()
        for name in ('db','index'):
            if hasattr(args,name):
                path=Path(getattr(args,name)).resolve()
                if not path.is_relative_to(ROOT/'pdforge/.local'):raise ValueError('State must remain under pdforge/.local')
                path.parent.mkdir(parents=True,exist_ok=True)
        if args.command=='install-skill':
            from .developer import install_skill
            result=install_skill()
        elif args.command=='physical':
            from .operations import physical_action
            result=physical_action(args)
        elif args.command=='doctor': result=inventory()
        elif args.command in ('ingest','diagnose'):
            if args.metrics: result=ingest_metrics(args.path,args.stage)
            else:
                result=parse_sta(args.path,args.stage,args.corner,args.unit)
                if args.command=='diagnose': result=diagnose(result)
        elif args.command=='compare': result=compare(load(args.before),load(args.after))
        elif args.command=='propose': result={'valid':True,'fingerprint':validate(load(args.proposal))}
        elif args.command=='retrieve':
            index=Index(args.index);index.ingest(load(args.manifest));result=index.search(args.query)
        elif args.command=='campaign':
            proposal=load(args.proposal);fingerprint=validate(proposal)
            backend={'mock':MockBackend,'github':lambda:GitHubBackend(args.repository),'cloud':CloudBackend,'native':NativeBackend}[args.backend]()
            row={'fingerprint':fingerprint,'proposal':json.dumps(proposal)}
            result={'plan':backend.plan(row),'dry_run':True,'submitted':False}
            if args.reserve:
                if args.dry_run: raise ValueError('--dry-run and --reserve are mutually exclusive')
                ledger=Ledger(args.db)
                if not ledger.db.execute('SELECT id FROM policy').fetchone():ledger.configure()
                result['experiment_id']=ledger.reserve(proposal,args.backend,expensive=args.allow_expensive)
        elif args.command in ('status','resume','export'):
            if not Path(args.db).is_file(): raise ValueError('Campaign does not exist')
            ledger=Ledger(args.db)
            result={'experiments':ledger.rows(),'recovery':ledger.recovery()}
            if args.command=='export':
                result['policy']=[dict(r) for r in ledger.db.execute('SELECT * FROM policy')]
                result['events']=[dict(r) for r in ledger.db.execute('SELECT * FROM events ORDER BY seq')]
        elif args.command=='remote':
            from .adapters.github import dispatch,resume,validate_result,GitHubValidation,download_artifact
            ledger=Ledger(args.db)
            if args.action=='dispatch':
                result=dispatch(ledger,args.experiment_id,args.branch,args.revision,authorized=args.authorize_remote)
            elif args.action=='poll':result=resume(ledger,args.experiment_id)
            elif args.action=='validate':
                if not args.artifact_dir:raise ValueError('--artifact-dir required')
                result=validate_result(ledger,args.experiment_id,args.artifact_dir)
            else:
                row=next(r for r in ledger.rows() if r['id']==args.experiment_id)
                if row['state']!='running' or not row['remote_id']:raise ValueError('No owned run to download')
                bridge=GitHubValidation()
                state=resume(ledger,args.experiment_id,bridge)
                if state.get('receipt',{}).get('conclusion')!='success':raise ValueError('Run has not succeeded')
                items=bridge.artifacts(row['remote_id'])
                matches=[a for a in items if a['name']=='pdforge-validation-'+row['remote_id']]
                if len(matches)!=1:raise ValueError('Missing or ambiguous artifact')
                destination=ROOT/'pdforge/.local'/('artifact-'+row['remote_id'])
                downloaded=download_artifact(matches[0],str(destination)+'.zip',10_000_000)
                result=extract_zip(downloaded['path'],destination,10_000_000)
                ledger.event(args.experiment_id,'artifact-download',downloaded)
                result['directory']=str(destination)
        elif args.command=='init':
            ledger=Ledger(args.db);ledger.configure(load(args.caps) if args.caps else None,disk_mode=args.disk_accounting)
            result={'configured':True,'db':args.db}
        elif args.command=='triage':
            from .core.reasoning import triage
            result=triage(load(args.metrics_json),load(args.limits) if args.limits else None)
        elif args.command=='stagnation':
            from .core.reasoning import stagnation
            result=stagnation(load(args.history_json))
        elif args.command=='predict':
            from .core.reasoning import stage_loss
            result=stage_loss(load(args.samples_json))
        elif args.command=='native-smoke':
            from .adapters.native_smoke import smoke
            ledger=Ledger(args.db)
            if not ledger.db.execute('SELECT id FROM policy').fetchone():ledger.configure()
            result=smoke(ledger,args.authorize_local)
        elif args.command=='run-mock':
            from .benchmarks.mock_campaign import run
            result=run(load(args.scenario),args.db,args.max_steps)
        elif args.command=='roundtable':
            from .core.roles import roundtable
            case=load(args.case_json)
            result=roundtable(case['evidence'],lambda role,ctx:case['responses'][role])
        elif args.command=='prepare-validation':
            from .adapters.github import prepare_validation
            result=prepare_validation(args.seed)
        elif args.command=='fetch-references':
            from .core.knowledge import fetch
            result=fetch(load(args.manifest),args.authorize_network)
        elif args.command=='prepare-agent':
            from .adapters.agents import prepare
            result=prepare(load(args.evidence_json),args.seed,args.tokens)
        elif args.command=='agent':
            from .adapters.agents import diagnose
            result=diagnose(Ledger(args.db),args.experiment_id,load(args.evidence_json),authorized=args.authorize_agent)
        elif args.command=='benchmark': result=benchmark()
        elif args.command=='unpack':
            if not Path(args.destination).resolve().is_relative_to(ROOT/'pdforge/.local'):
                raise ValueError('Artifact destination must be pdforge/.local')
            result=extract_zip(args.archive,args.destination)
        print(json.dumps(result,indent=2,allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError,StopIteration,sqlite3.Error,subprocess.SubprocessError) as e:
        print(json.dumps({'error':str(e)}));return 2
    return 0

if __name__=='__main__': sys.exit(main())
