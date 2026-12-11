"""Immutable positive fixtures for verifier unit tests, never live acceptance."""
import os
from pathlib import Path
import subprocess

REVISION='8d2a95c3ae624690077c06562ee2ba42d78a7b0b'


def qualified_test_root():
    selected=os.environ.get('TRIPWIRE_QUALIFIED_ROOT')
    if not selected:return Path(__file__).resolve().parents[2]
    root=Path(selected).resolve()
    actual=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if actual!=REVISION:raise ValueError('Wrong immutable qualification test fixture')
    return root
