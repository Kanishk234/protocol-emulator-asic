"""Require integration inputs to match the routed, extracted and replayed candidate."""
import hashlib
import json
import math
import re
from pathlib import Path
import yaml
ARCHIVED_QUALIFICATION = 'docs/archive/qualification'
MANIFEST = f'{ARCHIVED_QUALIFICATION}/integration_manifest.json'
LEGACY_QUALIFICATION = 'spikes/phase2_stock_flow/cache_final_antenna'
LEGACY_MANIFEST = f'{LEGACY_QUALIFICATION}/integration_manifest.json'
CURRENT_MANIFEST = 'docs/reports/phase3_integrated_physical_manifest.json'
DERIVED_LEF_SHA = '0095c96a61577d15f8ad3cdde3389978c3f3f45f40e194435b9659e69bcdee7d'
SRAM_SIGNOFF_CHANGES = {
    'RUN_MAGIC_DRC': False,
    'ERROR_ON_ILLEGAL_OVERLAPS': False,
    'RUN_KLAYOUT_DRC': True,
    'ERROR_ON_KLAYOUT_DRC': True,
    'KLAYOUT_DRC_RUNSET': 'pdk_dir::libs.tech/klayout/tech/drc/ihp-sg13cmos5l.drc',
}

# The author line of info.yaml when the qualified chip was built.
QUALIFIED_AUTHOR_LINE = b'  author: Kanishk, Krithik'


def with_qualified_author(data):
    """Return info.yaml with its author line as it was in the qualified build.

    Credits may be corrected after the build. The caller compares the result
    with the recorded hash, so every other byte must still match.
    """
    restored, count = re.subn(rb'(?m)^  author: [^\r\n]+$', lambda _: QUALIFIED_AUTHOR_LINE, data)
    if count != 1:
        return data
    try:
        current, qualified = (yaml.safe_load(text)['project'] for text in (data, restored))
        author = current.pop('author')
        qualified.pop('author')
    except (yaml.YAMLError, KeyError, TypeError, AttributeError):
        return data
    # The new line must not change how the rest of the file is read.
    if not isinstance(author, str) or not author.strip() or current != qualified:
        return data
    return restored


def manifest_path(root):
    root = Path(root)
    for name in (CURRENT_MANIFEST, MANIFEST):
        if (root / name).is_file():
            return name
    return LEGACY_MANIFEST


def verify_signoff_config(root, manifest):
    policy = manifest['signoff_policy']
    reference = (root / policy['reference_config']).resolve()
    if not reference.is_relative_to(root) or not reference.is_file():
        raise ValueError('Missing/unsafe signoff reference')
    reference_sha = policy.get('reference_config_sha256') or manifest['physical_inputs']['src/config.json']
    if hashlib.sha256(reference.read_bytes()).hexdigest() != reference_sha:
        raise ValueError('Changed qualified reference config')
    current = root / 'src/config.json'
    if hashlib.sha256(current.read_bytes()).hexdigest() != policy['approved_config_sha256']:
        raise ValueError('Changed approved SRAM signoff config')
    if policy['changes'] != SRAM_SIGNOFF_CHANGES:
        raise ValueError('Unreviewed signoff-policy change')
    expected = {**json.loads(reference.read_text()), **SRAM_SIGNOFF_CHANGES}
    apertures = policy.get('sram_pdn_apertures')
    if apertures:
        if apertures != {'decision': 'D-196', 'derived_lef': 'src/sram_pdn.lef', 'sha256': DERIVED_LEF_SHA}:
            raise ValueError('Unreviewed SRAM abstract policy')
        if hashlib.sha256((root / 'src/sram_pdn.lef').read_bytes()).hexdigest() != DERIVED_LEF_SHA:
            raise ValueError('Changed qualified derived SRAM abstract')
        expected['MACROS']['RM_IHPSG13_1P_512x16_c2_bm_bist']['lef'] = ['dir::sram_pdn.lef']
    if json.loads(current.read_text()) != expected:
        raise ValueError('Physical recipe differs beyond approved signoff settings')


def verify_current_evidence(root, manifest):
    """Bind current inputs to successful official and exact-netlist receipts."""
    historical = json.loads((root / MANIFEST).read_text())
    if hashlib.sha256((root / MANIFEST).read_bytes()).hexdigest() != manifest['historical_manifest_sha256']:
        raise ValueError('Changed historical qualification manifest')
    if manifest['signoff_policy']['reference_config_sha256'] != historical['physical_inputs']['src/config.json']:
        raise ValueError('Changed qualified reference config binding')
    evidence = {}
    for kind, row in manifest['evidence'].items():
        path = (root / row['path']).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Missing/unsafe qualification evidence: ' + kind)
        if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Changed qualification evidence: ' + kind)
        evidence[kind] = json.loads(path.read_text())
    if set(evidence) != {'official', 'timing', 'protocols', 'showcases'}:
        raise ValueError('Incomplete current qualification evidence')
    official = evidence['official']
    if official['physical_inputs'] != manifest['physical_inputs']:
        raise ValueError('Current inputs differ from official artifact inventory')
    if (
        set(official['jobs']) != {'gds', 'precheck', 'gl_test', 'viewer'}
        or set(official['jobs'].values()) != {'success'}
    ):
        raise ValueError('Official workflow did not fully pass')
    metrics = official['metrics']
    required = [
        'route__drc_errors',
        'klayout__drc_error__count',
        'route__antenna_violation__count',
        'design__lvs_error__count',
        'design__power_grid_violation__count',
        'timing__setup_vio__count',
        'timing__hold_vio__count',
        'design__max_slew_violation__count',
        'design__max_cap_violation__count',
        'design__max_fanout_violation__count',
    ]
    if any((type(metrics.get(key)) not in (int, float) or metrics[key] != 0 for key in required)):
        raise ValueError('Official acceptance gate failed or is missing')
    timing = evidence['timing']
    if timing.get('passed') is not True or timing.get('read_only') is not True or timing.get('failures'):
        raise ValueError('Extracted timing audit failed')
    if timing['official_run'] != official['official_run'] or timing['source_sha'] != official['source_sha']:
        raise ValueError('Timing audit source differs')
    corners = {'nom_fast_1p32V_m40C', 'nom_typ_1p20V_25C', 'nom_slow_1p08V_125C'}
    if set(timing['functional_setup']) != corners or set(official['hold_ws_ns']) != corners:
        raise ValueError('Missing qualification timing corner')
    for corner in corners:
        slack = timing['functional_setup'][corner]['worst_reported_setup_slack_ns']
        hold = official['hold_ws_ns'][corner]
        if (
            type(slack) not in (int, float)
            or type(hold) not in (int, float)
            or not math.isfinite(slack)
            or slack <= 0
            or not math.isfinite(hold)
            or hold < (0.05 if 'fast' in corner else 0)
        ):
            raise ValueError('Insufficient setup/hold reserve')
    netlist = official['artifact_hashes']['final/nl/tt_um_tripwire.nl.v']
    if not set(timing['input_sha256'].values()).issubset(set(official['artifact_hashes'].values())):
        raise ValueError('Timing input bytes differ from official extracted artifacts')
    for kind, count in [('protocols', 22), ('showcases', 28)]:
        row = evidence[kind]
        identity = row['identity']
        if row['passed'] != count or row['failed'] != 0 or row.get('selected_skips', row.get('skipped')) != 0:
            raise ValueError('Incomplete routed replay: ' + kind)
        if (
            identity['official_run'] != official['official_run']
            or identity['source_sha'] != official['source_sha']
            or identity['netlist_sha256'] != netlist
            or identity.get('sigrok_required') is not True
        ):
            raise ValueError('Routed replay identity differs: ' + kind)


def verify(root):
    root = Path(root).resolve()
    selected = manifest_path(root)
    manifest = json.loads((root / selected).read_text())
    policy = manifest.get('signoff_policy')
    if policy:
        verify_signoff_config(root, manifest)
    if selected == CURRENT_MANIFEST:
        verify_current_evidence(root, manifest)
    for name, expected in manifest['physical_inputs'].items():
        if policy and name == 'src/config.json' and (selected in (MANIFEST, LEGACY_MANIFEST)):
            continue
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Missing/unsafe physical input: ' + name)
        data = path.read_bytes()
        if name == 'info.yaml':
            data = with_qualified_author(data)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Changed qualified physical input: ' + name)
    for name, key in [
        ('tools/tripwire_spec.py', 'python_tables_sha256'),
        ('.github/workflows/gds.yaml', 'official_workflow_sha256'),
    ]:
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != manifest[key]:
            raise ValueError('Changed replay/official input: ' + name)
    spec = yaml.safe_load((root / 'spec/tripwire.yaml').read_text())
    if (
        spec['fabric']['lanes'] != 2
        or spec['fabric']['units'] != 4
        or spec['pin_config']['units'] != [['pulse', 'carrier', 'bitsync'], [], [], []]
    ):
        raise ValueError('Integrated resource shape differs from qualified replay')
    return dict(
        physical_inputs_match=True,
        replay_encodings_match=True,
        official_workflow_unchanged=True,
        signoff_policy_changed=bool(policy),
        raw_magic_zero_claimed=False,
        screen_run=manifest['screen_run'],
        route_extraction_run=manifest['route_extraction_run'],
        full_protocol_run=manifest['full_protocol_run'],
        official_gds_signoff=False,
    )
if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', nargs='?', default='.')
    print(json.dumps(verify(p.parse_args().root), indent=2))
