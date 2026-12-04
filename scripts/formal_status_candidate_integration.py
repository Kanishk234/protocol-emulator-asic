#!/usr/bin/env python3
"""Check the status-queue pin-unit candidate or an exact staged follow-up."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from formal_channels import ROOT, run, sha
from formal_pin_unit import prepare, proof_inputs
from formal_status_queue import BASELINE, PATCH, verified_sources


def configure_merged_outputs(cwd, source):
    """Select the production output implementation when the RTL provides it.

    This unit proof has static configuration/cache premises. Dynamic mode-write
    correspondence is a separate property, not assumed to have been proved here.
    """
    if 'parameter USE_MERGED_LEVEL' not in source:
        return False
    config=cwd/'pin_unit.sby';text=config.read_text()
    old='-set USE_BITSYNC_ACTIVE 1 trw_pin_unit'
    if text.count(old)!=4:
        raise ValueError('Unexpected qualified pin-unit task inventory')
    config.write_text(text.replace(old,'-set USE_BITSYNC_ACTIVE 1 -set USE_MERGED_LEVEL 1 trw_pin_unit'))
    prop=cwd/'props/pin_unit_flags.vh'
    with prop.open('a') as stream:
        stream.write('\n// Static post-write mode premise for production merged outputs.\n'
                     'always @* if (formal_past && USE_MERGED_LEVEL)\n'
                     '    assume(bitsync_next == bitsync_active);\n')
    return True


def main(output, rtl_dir=None):
    scratch=output/'native'
    baseline, historical_candidate = verified_sources(BASELINE)
    if rtl_dir is None and (ROOT/'src/trw_pin_bs.v').read_bytes() != baseline:
        rtl_dir = ROOT/'src'
    inputs=proof_inputs(rtl_dir)
    before={p:sha(path) for p,path in inputs.items()}
    candidate = historical_candidate if rtl_dir is None else None
    cwd = prepare(scratch, bitsync_source=candidate, rtl_dir=rtl_dir)
    merged_outputs = configure_merged_outputs(cwd, (scratch/'src/trw_pin_unit.v').read_text())
    # The candidate can enqueue the second new status after directly loading the
    # first. Update the historical transition check; the independent list oracle
    # separately checks which token should remain, exact loss, and full priority.
    prop=cwd/'props/pin_bs_overrun.vh';text=prop.read_text();assert text.count('$past(st_nd)')==1
    prop.write_text(text.replace('$past(st_nd)','$past(st_wait_data)'))
    ref=ROOT/'formal/props/status_queue_reference.vh';shutil.copyfile(ref,cwd/'props'/ref.name)
    source=scratch/'src/trw_pin_bs.v';text=source.read_text();assert text.count('endmodule')==1
    source.write_text(text.replace('endmodule','`include "status_queue_reference.vh"\nendmodule'))
    config=cwd/'pin_unit.sby';text=config.read_text();text+='props/status_queue_reference.vh\n';config.write_text(text)
    report={'scope':'Actual candidate full pin unit with qualified cache parameters and explicit static interface premises; all native assertions and independent queue oracle enabled',
            'runner_sha256':sha(__file__),'source_sha256':before,'helper_sha256':{p:sha(ROOT/p) for p in ['scripts/formal_pin_unit.py','scripts/formal_channels.py','scripts/formal_status_queue.py']},'tool_versions':{t:subprocess.check_output(args,text=True).strip() for t,args in {'yosys':['yosys','-V'],'sby':['sby','--version'],'z3':['z3','--version']}.items()},'patch_sha256':sha(PATCH) if rtl_dir is None else None,'queue_oracle_sha256':sha(ref),
            'artifact_source_sha256':{str(p.relative_to(scratch)):sha(p) for p in sorted(scratch.rglob('*')) if p.is_file()},
            'production_merged_outputs_enabled':merged_outputs,
            'merged_mode_premise':'bitsync_next equals bitsync_active after initial reset under static configuration' if merged_outputs else None,
            'proofs':{},'adopted':False}
    tasks = [('qualified','abc pdr'),('qualified_cover','smtbmc z3')]
    if rtl_dir is not None:
        tasks += [('lean_qualified','abc pdr'),('lean_qualified_cover','smtbmc z3')]
    for task,engine in tasks:
        try:report['proofs'][task]=run('pin_unit.sby',cwd,task,output/task,'PASS',engine)
        except RuntimeError as error:
            status=output/task/'status';report['proofs'][task]={'status':status.read_text().split()[0] if status.exists() else 'ERROR','error':str(error),'counts_as_pass':False}
            break
    report['all_pass']=len(report['proofs'])==len(tasks) and all(r['status']=='PASS' for r in report['proofs'].values())
    assert before=={p:sha(path) for p,path in inputs.items()},'Native sources changed during candidate proof'
    report['native_sources_unchanged']=True
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Candidate full-unit result:',report['all_pass'],flush=True)
    if not report['all_pass']:raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'build/formal_status_candidate_integration')
    parser.add_argument('--rtl-dir', type=Path, help='Directory containing a staged status-queue candidate')
    args=parser.parse_args()
    main(args.output.resolve(), args.rtl_dir)
