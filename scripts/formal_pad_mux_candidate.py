#!/usr/bin/env python3
"""Scratch combinational pad-owner mux candidate; never edits production RTL."""
import difflib
import json
from pathlib import Path
import subprocess
from formal_channels import ROOT,sha
from formal_i2c_prefix_composition import replace_once

PORTS='''input wire [47:0] own,
    input wire [3:0] a_out,a_oe,n_out,n_oe,
    input wire [19:0] pin_a,pin_n'''


def transform(source):
    result=source
    for pin in ['a_out','a_oe','n_out','n_oe']:
        output='pad_out' if pin.endswith('out') else 'pad_oe'
        old=f'{output}[i]  = {pin}[u];' if output=='pad_oe' else f'{output}[i] = {pin}[u];'
        new=old.replace(f'= {pin}[u]',f'= {output}[i] | {pin}[u]')
        result=replace_once(result,old,new)
    return result


def body(source):
    return source[source.index('    integer i, u;'):source.index('`ifdef TRW_ASSERT_ON')]


def miter(reference,candidate):
    def module(name,logic):
        return f'module {name} #(parameter NU=4) ({PORTS}, output reg [15:0] pad_out,pad_oe);\n'+body(logic)+'\nendmodule\n'
    text=module('reference_mux',reference)+module('candidate_mux',candidate)
    return text+f'''module mux_miter({PORTS}, output wire same);
    wire [15:0] ref_out,ref_oe,cand_out,cand_oe;
    reference_mux ref_mux(own,a_out,a_oe,n_out,n_oe,pin_a,pin_n,ref_out,ref_oe);
    candidate_mux cand_mux(own,a_out,a_oe,n_out,n_oe,pin_a,pin_n,cand_out,cand_oe);
    assign same=ref_out==cand_out && ref_oe==cand_oe;
endmodule
'''


def main():
    out=ROOT/'build/physical-pad-mux-candidate';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    p=ROOT/'src/trw_pins.v';original=p.read_text();candidate=transform(original)
    (out/'trw_pins.v').write_text(candidate)
    patch=''.join(difflib.unified_diff(original.splitlines(True),candidate.splitlines(True),
        fromfile='a/src/trw_pins.v',tofile='b/src/trw_pins.v'))
    (out/'candidate.patch').write_text(patch)
    tool=Path.home()/'oss-cad-suite/bin/yosys';records={}
    for name,text,expected in [('equivalence',candidate,0),
        ('lost_a_priority',replace_once(candidate,'end else if ({27\'d0, pin_n','end if ({27\'d0, pin_n'),1)]:
        path=out/(name+'.v');path.write_text(miter(original,text))
        vcd=out/(name+'.vcd');vcd.unlink(missing_ok=True)
        commands=f'read_verilog {path.name}; prep -top mux_miter -flatten; sat -verify -prove same 1 -show-inputs -show-outputs -dump_vcd {vcd.name}'
        result=subprocess.run([str(tool),'-Q','-T','-p',commands],cwd=out,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
        log=out/(name+'.log');log.write_text(result.stdout)
        if expected==0:
            if result.returncode!=0 or 'SUCCESS!' not in result.stdout:raise ValueError('No mux equivalence proof')
        elif result.returncode==0 or not vcd.exists() or 'proof did fail' not in result.stdout:
            raise ValueError('No actual priority-mutant counterexample')
        records[name]=dict(status='PASS' if expected==0 else 'FAIL',log_sha256=sha(log),
            source_sha256=sha(path),witness_sha256=sha(vcd) if vcd.exists() else None)
    if p.read_text()!=original:raise ValueError('Changed production mux source')
    (out/'result.json').write_text(json.dumps(dict(source_sha256={'src/trw_pins.v':sha(p),
        'scripts/formal_pad_mux_candidate.py':sha(__file__)},candidate_sha256=sha(out/'trw_pins.v'),
        patch_sha256=sha(out/'candidate.patch'),yosys_version=subprocess.check_output([str(tool),'-V'],text=True).strip(),
        checks=records,production_rtl_unchanged=True,
        scope='Combinational mux equivalence for NU=4, all owner bits/pin selectors/levels/enables, including unattached/invalid owners and A/N collisions. Common unchanged owner storage/write/reset logic is outside this combinational cut. Scratch OR-of-qualified-owner contributions instead of priority between mutually exclusive owners. No timing/area/routing improvement measured, no adoption or physical qualification.',phase4_gate_complete=False),indent=2)+'\n')
    print('Scratch mux equivalence PASS; lost-A-priority control actual FAIL/VCD; production unchanged')


if __name__=='__main__':main()
