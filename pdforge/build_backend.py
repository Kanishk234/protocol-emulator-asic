"""Dependency-free PEP 517 wheel builder for isolated/offline installations."""
import ast
import base64
import csv
import hashlib
import io
import os
from pathlib import Path
import zipfile

PACKAGE = Path(__file__).resolve().parent


def _version():
    tree = ast.parse((PACKAGE / '__init__.py').read_text())
    return next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == '__version__'
                        for target in node.targets))


def _metadata():
    version = _version()
    return {
        'METADATA': ('Metadata-Version: 2.1\nName: pdforge\nVersion: ' + version
                     + '\nSummary: Evidence-directed autonomous physical design engineering'
                     + '\nRequires-Python: >=3.11\n\n'),
        'WHEEL': 'Wheel-Version: 1.0\nGenerator: pdforge\nRoot-Is-Purelib: true\nTag: py3-none-any\n',
        'entry_points.txt': '[console_scripts]\npdforge = pdforge.__main__:main\n',
    }


def get_requires_for_build_wheel(config_settings=None):
    return []


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    name = 'pdforge-' + _version() + '.dist-info'
    folder = Path(metadata_directory) / name
    folder.mkdir(parents=True, exist_ok=True)
    for filename, content in _metadata().items():
        (folder / filename).write_text(content)
    return name


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    version = _version()
    name = 'pdforge-' + version + '-py3-none-any.whl'
    dist_info = 'pdforge-' + version + '.dist-info'
    members = {}
    sources=[]
    for base,dirs,names in os.walk(PACKAGE):
        dirs[:]=[d for d in dirs if d not in ('.local','__pycache__','.git','build','dist')]
        sources.extend(Path(base)/name for name in names)
    for source in sorted(sources):
        if not source.is_file() or source.is_symlink():
            continue
        relative = source.relative_to(PACKAGE)
        if any(part in ('.local', '__pycache__', '.git', 'build', 'dist')
               for part in relative.parts):
            continue
        if source.suffix not in ('.py', '.md', '.json', '.toml', '.v'):
            continue
        members['pdforge/' + relative.as_posix()] = source.read_bytes()
    for filename, content in _metadata().items():
        members[dist_info + '/' + filename] = content.encode()
    rows = []
    for filename, content in members.items():
        encoded = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).decode().rstrip('=')
        rows.append((filename, 'sha256=' + encoded, str(len(content))))
    record = dist_info + '/RECORD'
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerows(rows + [(record, '', '')])
    members[record] = stream.getvalue().encode()
    destination = Path(wheel_directory)
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination / name, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for filename, content in sorted(members.items()):
            info = zipfile.ZipInfo(filename, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    return name
