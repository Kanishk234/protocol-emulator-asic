"""Check maintained repository navigation, source lists, baseline inputs and official workflows."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import yaml
from verify_integrated_candidate import verify
ROOT = Path(__file__).resolve().parents[2]


def verify_vendor_sources(root):
    """Keep external verification sources and their license bound to a pinned revision."""
    count = 0
    for metadata in (Path(root) / 'test_internal/vendor').glob('*/PROVENANCE.json'):
        row = json.loads(metadata.read_text())
        if not re.fullmatch('[0-9a-f]{40}', row['revision']):
            raise ValueError('Unpinned verification dependency: ' + str(metadata))
        if row['license_file'] not in row['files']:
            raise ValueError('Verification dependency license is not hash-bound')
        for name, item in row['files'].items():
            source = metadata.parent / name
            if not source.is_file():
                raise ValueError('Missing vendor source/license: ' + name)
            if hashlib.sha256(source.read_bytes()).hexdigest() != item['sha256']:
                raise ValueError('Changed pinned vendor source/license: ' + name)
        count += 1
    return count


def audit(root=ROOT):
    root = Path(root).resolve()
    verify(root)
    vendor_packages = verify_vendor_sources(root)
    frozen = json.loads((root / 'scripts/ci/official_workflows.json').read_text())
    for name, expected in frozen.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Official workflow changed: ' + name)
    expected = yaml.safe_load((root / 'info.yaml').read_text())['project']['source_files']
    actual = re.search('^PROJECT_SOURCES\\s*=\\s*(.+)$', (root / 'test/Makefile').read_text(), re.M)[1].split()
    if actual != expected:
        raise ValueError('Source lists differ')
    for name in expected:
        if not (root / 'src' / name).is_file():
            raise ValueError('Missing synthesis source: ' + name)
    broken = []
    for path in [root / 'README.md', *(root / 'docs').rglob('*.md')]:
        for target in re.findall('(?<!!)\\[[^\\]]*\\]\\(([^\\s)]+)\\)', path.read_text()):
            if '://' in target or target.startswith(('#', 'mailto:')):
                continue
            target = target.split('#')[0]
            if target and (not (path.parent / target).exists()):
                broken.append(f'{path.relative_to(root)}: {target}')
    if broken:
        raise ValueError('Broken documentation links:\n' + '\n'.join(broken))
    subprocess.run(['python', 'tools/gen/gen.py', '--check'], cwd=root, check=True)
    return dict(
        qualified_inputs_match=True,
        official_workflows_unchanged=True,
        source_lists_match=True,
        documentation_links_ok=True,
        generated_files_match=True,
        verified_vendor_packages=vendor_packages,
    )
if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
