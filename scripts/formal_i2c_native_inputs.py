"""Bind fresh direct native proofs to their actual hardware and abstraction inputs."""
import json
import sys
from formal_channels import ROOT, sha


def context_inputs(parent):
    previous = parent['source_sha256']
    if not previous:
        raise ValueError('Empty native context inventory')
    changed = sorted(n for n, digest in previous.items() if sha(ROOT/n) != digest)
    result = dict(historical_context_differences=changed, fresh_qualified_bs_proof=False,
                  bound_input_paths=['scripts/formal_i2c_native_inputs.py'])
    if not changed:
        return result
    # This is a fresh direct proof, not a transfer of the old cold theorem.
    # Permit only the already-qualified BS delta; every other inherited input
    # and every input of the actual EVENT projection theorem must still match.
    if changed != ['src/trw_pin_bs.v']:
        raise ValueError('Changed native context beyond qualified BS source: '+str(changed))
    projection_path = 'docs/reports/phase4_i2c_event_projection.json'
    projection = json.loads((ROOT/projection_path).read_text())
    for name, digest in projection['source_sha256'].items():
        if sha(ROOT/name) != digest:
            raise ValueError('Changed EVENT abstraction input: '+name)
    if (projection['proofs']['safety']['status'] != 'PASS'
            or projection['proofs']['safety']['engine'] != 'abc pdr'
            or projection['proofs']['reachable']['status'] != 'PASS'
            or set(projection['mutation_controls']) != {'lose_polarity', 'erase_data'}
            or any(r['status'] != 'FAIL' or not r['witnesses_sha256']
                   for r in projection['mutation_controls'].values())):
        raise ValueError('Missing accepted unchanged EVENT projection theorem')
    sys.path.insert(0, str(ROOT/'scripts/ci'))
    from verify_integrated_candidate import verify, CURRENT_MANIFEST, MANIFEST
    qualification = verify(ROOT)
    manifest = json.loads((ROOT/CURRENT_MANIFEST).read_text())
    paths = {projection_path, CURRENT_MANIFEST, MANIFEST,
             'scripts/ci/verify_integrated_candidate.py', *projection['source_sha256'],
             *manifest['physical_inputs'], *(r['path'] for r in manifest['evidence'].values())}
    result.update(fresh_qualified_bs_proof=True, qualification=qualification,
        event_projection_receipt_sha256=sha(ROOT/projection_path),
        qualified_bs_source_sha256=sha(ROOT/'src/trw_pin_bs.v'),
        bound_input_paths=sorted(paths | set(result['bound_input_paths'])),
        scope='Fresh solver run on actual qualified BS source. Historical cold receipt supplies only a generator inventory; its old hardware theorem is not transferred. EVENT abstraction inputs remain exactly unchanged.')
    return result


def check_direct_graph(folder, context):
    if not context['fresh_qualified_bs_proof']:
        return
    text = (folder/'service.sv').read_text()
    for anchor in ['trw_lane memory_lane(', '.in_take(memory_take)',
                   '.USE_BITSYNC_ACTIVE(1)', ".bitsync_active(1'b0)", ".bitsync_next(1'b0)"]:
        if anchor not in text:
            raise ValueError('Missing actual native proof connection: '+anchor)
    if ('memory_boundary(' in text or 'assign memory_take=' in text
            or text.count('assume(') != 1 or 'assume(advance)' not in text):
        raise ValueError('Direct native graph retains a supplied boundary or extra premise')
