"""Immutable positive fixtures for verifier unit tests, never live acceptance."""
import os
from pathlib import Path
import subprocess

REVISION='5f61c59e7eb225abf0c637795000d8c8a79e72cc'


def qualified_test_root():
    selected=os.environ.get('TRIPWIRE_QUALIFIED_ROOT')
    if not selected:return Path(__file__).resolve().parents[2]
    root=Path(selected).resolve()
    actual=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if actual!=REVISION:raise ValueError('Wrong immutable qualification test fixture')
    return root
