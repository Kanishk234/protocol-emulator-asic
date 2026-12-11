"""Successful research must retain the directory the invoked runner writes."""
import ast
from pathlib import Path
import re
import pytest
import yaml

ROOT=Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('workflow',['i2c-composition-research','i2c-read-followup',
    'i2c-cache-deadline','i2c-wire-memory-window','i2c-write-byte','i2c-memory-refinement','i2c-cold-interface','i2c-controller-response','i2c-read-ready'])
def test_research_upload_matches_actual_runner_output(workflow):
    data=yaml.safe_load((ROOT/f'.github/workflows/{workflow}.yaml').read_text())
    for job in data['jobs'].values():
        scripts=[path for step in job['steps'] for path in re.findall(
            r'\bpython\s+(scripts/[^\s]+\.py)',step.get('run',''))]
        assert len(scripts)==1
        tree=ast.parse((ROOT/scripts[0]).read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        outputs=[node.value.right.value for node in ast.walk(main)
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='out' for t in node.targets)
            and isinstance(node.value,ast.BinOp) and isinstance(node.value.op,ast.Div)
            and isinstance(node.value.left,ast.Name) and node.value.left.id=='ROOT'
            and isinstance(node.value.right,ast.Constant)]
        assert len(outputs)==1
        uploads=[step for step in job['steps'] if step.get('uses','').startswith('actions/upload-artifact@')]
        assert any(outputs[0] in [p.rstrip('/') for p in step['with']['path'].splitlines()] for step in uploads)
