"""CLI operations for provenance-bound native physical jobs."""
import json
from pathlib import Path
from pdforge.core.evidence import ROOT, load, sha, workspace
from pdforge.core.ledger import Ledger
from pdforge.adapters.backends import extract_zip
from pdforge.adapters.github import download_artifact, resume
from pdforge.adapters.physical import GitHubPhysical, archive_probe_job, validate_job, proposal, dispatch, accept_result, validate_sources


def physical_action(args):
    if args.action == 'prepare-probe':
        return archive_probe_job()
    if not args.target:
        raise ValueError('A job manifest or experiment UUID is required')
    if args.action == 'prepare':
        return proposal(load(args.target), args.seed)
    workspace()
    ledger = Ledger(args.db)
    try:
        if args.action == 'reserve':
            if not ledger.db.execute('SELECT id FROM policy').fetchone():
                ledger.configure()
            job = load(args.target)
            validate_job(job)
            validate_sources(job)
            eid = ledger.reserve(proposal(job, args.seed), 'github', expensive=args.allow_expensive)
            return {'experiment_id': eid, 'submitted': False, 'job_identity': validate_job(job)}
        if args.action == 'dispatch':
            if not args.manifest or not args.revision:
                raise ValueError('--manifest and --revision required')
            return dispatch(ledger, args.target, args.branch, args.revision, args.manifest,
                            authorized=args.authorize_remote)
        if args.action == 'poll':
            return resume(ledger, args.target, GitHubPhysical())
        if args.action == 'validate':
            if not args.artifact_dir:
                raise ValueError('--artifact-dir required')
            return accept_result(ledger, args.target, args.artifact_dir)
        if args.action=='compact':
            from .adapters.physical_artifacts import compact
            if not args.artifact_dir:raise ValueError('--artifact-dir required')
            return compact(ledger,args.target,args.artifact_dir)
        row = next(r for r in ledger.rows() if r['id'] == args.target)
        event = ledger.db.execute("SELECT data FROM events WHERE experiment=? AND kind='dispatch-plan' ORDER BY seq DESC LIMIT 1",
                                  (args.target,)).fetchone()
        if not event or not row['remote_id']:
            raise ValueError('No owned native remote run to download')
        plan = json.loads(event[0])
        bridge = GitHubPhysical()
        receipt = bridge.poll(row['remote_id'], plan)
        if receipt['status'] != 'completed':
            raise ValueError('Wait for the native run before downloading results')
        items = [a for a in bridge.artifacts(row['remote_id'])
                 if a['name'] == 'pdforge-physical-' + row['remote_id']]
        if len(items) != 1:
            raise ValueError('Native result artifact missing or ambiguous')
        destination = ROOT / 'pdforge/.local' / ('physical-artifact-' + row['remote_id'])
        archive = Path(str(destination) + '.zip')
        if archive.exists():
            if sha(archive) != items[0]['digest'].split(':', 1)[1]:
                raise ValueError('Existing native download differs; preserve and investigate')
            downloaded = {'path': str(archive), 'sha256': sha(archive), 'metadata': items[0]}
        else:
            downloaded = download_artifact(items[0], archive, 500_000_000)
        ledger.event(args.target, 'physical-artifact-download', downloaded)
        from .adapters.physical_artifacts import ingest,verify_files
        compacted=ledger.db.execute("SELECT 1 FROM events WHERE experiment=? AND kind='physical-artifact-compacted'",(args.target,)).fetchone()
        if compacted:
            result=verify_files(ledger,args.target,destination,load(destination/'physical_result.json'))
            result['resumed_compacted_archive']=True
        else:result=ingest(archive,destination)
        result['directory'] = str(destination)
        return result
    finally:
        ledger.db.close()
