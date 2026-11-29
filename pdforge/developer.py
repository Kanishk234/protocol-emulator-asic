"""Project-local developer discovery; no user-global configuration changes."""
from pathlib import Path
from .core.evidence import ROOT,PACKAGE_ROOT,inside,sha,workspace


def install_skill():
    workspace()
    target=inside(ROOT,'.agents/skills/pdforge/SKILL.md')
    body='''---
name: pdforge
description: Diagnose physical design failures and operate budgeted PDForge experiments using measured EDA evidence and persistent campaigns.
---

Use the installed PDForge CLI from the project Python venv. Start with `pdforge doctor`
and `pdforge --help`. Offline analysis and controller operation need no local EDA
executables. For a bounded offline demonstration use `pdforge run-mock SCENARIO`
and inspect/resume its SQLite campaign. Fixture success is not physical closure.

Read [operation instructions](README_PATH) for the requested operation. Physical
jobs must enter the campaign ledger before dispatch; uncertain submissions are
reconciled by token rather than retried. Respect the user's execution authorization
and existing campaign caps. Physical execution success and objective feasibility
are separate. Native checkpoint reuse requires matching qualified dependencies.
Cumulative state metrics can be stale: use fresh stage/corner audits for closure.

Use the relevant specialized skill, rather than loading every stage:
SKILL_LINKS

Preserve production inputs and official qualification requirements. Report exact
receipts and unknowns. When asked for a comparison, require identical models,
starting conditions, tools, budgets and feedback access; do not substitute a
single-shot comparison for an unrestricted Codex evaluation.
'''
    body=body.replace('README_PATH',str(PACKAGE_ROOT/'README.md'))
    links=[]
    for path in sorted((PACKAGE_ROOT/'skills').glob('*/SKILL.md')):
        links.append('- ['+path.parent.name+']('+str(path)+')')
    body=body.replace('SKILL_LINKS','\n'.join(links))
    if target.exists() and target.read_text()!=body:
        raise ValueError('Project PDForge skill already differs; preserve and review before replacing')
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(body)
    return {'installed':str(target),'sha256':sha(target),'scope':'project only',
            'discovery_status':'awaiting fresh Codex session evidence','global_config_changed':False}
