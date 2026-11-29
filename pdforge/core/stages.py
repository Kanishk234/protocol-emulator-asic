"""Stage admission, isolated single-change experiments and dependency-bound checkpoints."""
from pathlib import Path
from .evidence import digest,inside,materialize,sha,snapshot
from .ledger import STAGES


def admit(stage, receipts, input_identity, required_corners=()):
    if stage not in STAGES:raise ValueError('Unsupported stage')
    # Bounded general ladder; profiles can add stricter independent checks.
    dependencies={'static':(), 'functional':('static',),'formal':('static',),
                  'synthesis':('static','functional','formal'),
                  'placement':('synthesis',),'cts':('placement',),'global_route':('cts',),
                  'detailed_route':('global_route',),'extracted':('detailed_route',)}
    for previous in dependencies[stage]:
        r=receipts.get(previous)
        if not r or r.get('status')!='pass' or r.get('input_identity')!=input_identity or not r.get('evidence'):
            raise ValueError('Missing exact-input passing predecessor: '+previous)
        if previous in ('cts','global_route','detailed_route'):
            for corner in required_corners:
                gates=r.get('corners',{}).get(corner,{})
                if not gates or any(x!='pass' for x in gates.values()):
                    raise ValueError('Missing or failing corner checks: '+corner)
    return {'admitted':True,'stage':stage,'input_identity':input_identity,'official_signoff':False}


def single_change(root,baseline,destination,change):
    """Generic isolated patch artifact. Never applies a patch to the source tree."""
    if set(change)!={'path','before_sha256','content','mechanism'} or not change['mechanism']:
        raise ValueError('Malformed single-change patch')
    if change['path'] not in baseline or baseline[change['path']]!=change['before_sha256']:
        raise ValueError('Patch baseline mismatch')
    if not isinstance(change['content'],str) or len(change['content'].encode())>1_000_000:
        raise ValueError('Patch exceeds size cap')
    materialize(root,baseline,destination)
    target=inside(destination,change['path']);target.write_text(change['content'])
    after=snapshot(destination,baseline)
    changes=[p for p in baseline if baseline[p]!=after[p]]
    if changes!=[change['path']]:raise ValueError('Experiment must contain exactly one physical change')
    if snapshot(root,baseline)!=baseline:raise ValueError('Source mutation after experiment preparation')
    return {'baseline_inputs':baseline,'candidate_inputs':after,'patch_hash':digest(change),
            'mechanism':change['mechanism'],'changed_paths':changes,'physical_qualified':False}


def checkpoint_manifest(root,files,dependencies,kind='native'):
    required={'input_hash','config_hash','tool_hash','pdk_hash','sdc_hash','corners','seed','state_hash','stage'}
    if set(dependencies)!=required or not all(v is not None for v in dependencies.values()):
        raise ValueError('Checkpoint dependencies incomplete')
    if kind not in ('native','mock'):raise ValueError('Unknown checkpoint origin')
    return {'key':digest(dependencies),'dependencies':dependencies,'files':snapshot(root,files),
            'kind':kind,'root':str(Path(root).resolve())}


def validate_checkpoint(clean,resumed):
    if clean['key']!=resumed['key'] or clean['dependencies']!=resumed['dependencies']:
        raise ValueError('Checkpoint dependency mismatch')
    if clean['kind']!=resumed['kind'] or clean['files']!=resumed['files'] or not clean['files']:
        raise ValueError('Clean/resumed artifacts differ or missing')
    for m in (clean,resumed):
        if snapshot(m['root'],m['files'])!=m['files']:raise ValueError('Checkpoint artifact changed')
    return {'key':clean['key'],'reusable':True,'scope':clean['kind'],
            'validation':'Byte-identical listed clean/resumed artifacts; no semantic equivalence inferred',
            'official_signoff':False}
