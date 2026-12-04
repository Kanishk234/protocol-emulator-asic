"""Prove production merged-output transformation and native mode correspondence.

No whole-chip property is claimed. Configuration proof uses the actual native
latch-mode cache block (TRW_PIN_CFG_FLOPS is not defined). All RTL is copied;
verification includes and fault controls affect ignored copies only.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from formal_channels import ROOT, run, sha

FILES = ['trw_pin_unit.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
         'trw_pin_io.v','trw_pin_cfg.v','trw_chip.v','trw_defs.vh','trw_assert.vh']
PROP = ROOT/'formal/props/merged_pin_output.vh'


def main(rtl, output):
    rtl, output = Path(rtl).resolve(), Path(output).resolve()
    native = output/'native';native.mkdir(parents=True,exist_ok=True)
    before = {name:sha(rtl/name) for name in FILES}
    for name in FILES: shutil.copyfile(rtl/name,native/name)
    shutil.copyfile(PROP,native/PROP.name)
    unit=(native/'trw_pin_unit.v').read_text()
    if unit.count('endmodule')!=1 or 'parameter USE_MERGED_LEVEL' not in unit:
        raise ValueError('Expected production merged-output unit')
    chip=(rtl/'trw_chip.v').read_text()
    first=chip.index('            wire bitsync_next =')
    last=chip.index(';',first)+1
    prediction=chip[first:last].replace('pcfg_we[u]','we').replace('pcfg_waddr','waddr').replace('hwd','wdata')
    if '.USE_MERGED_LEVEL(1)' not in chip: raise ValueError('Merged output is not enabled in chip')
    cfg=(rtl/'trw_pin_cfg.v').read_text()
    first=cfg.index('    generate if (FULL != 0) begin : g_bitsync_active')
    last=cfg.index('    end endgenerate',first)+len('    end endgenerate')
    mode='''`include "trw_defs.vh"
module mode_check(input clk,rst_n,we,input [4:0] waddr,input [15:0] wdata);
parameter FULL=1;
wire bitsync_active;
'''+cfg[first:last]+'\n'+prediction+'''
reg seen=0;
reg expected;
always @(posedge clk) begin seen<=1; expected<=bitsync_next; end
always @* if(seen) assert(bitsync_active==expected);
endmodule
'''
    (native/'mode_check.v').write_text(mode)
    (native/'mode_bad.v').write_text(mode.replace(prediction,'wire bitsync_next = bitsync_active;'))
    variants={'unit_check.v':unit}
    old='bitsync_next ? lvl_b_next : lvl_t_next'
    if unit.count(old)!=2: raise ValueError('Unexpected A/N selection expressions')
    variants['unit_bad_level.v']=unit.replace(old,'bitsync_next ? lvl_t_next : lvl_b_next',1)
    old='!(bitsync_next && se0_b_next)'
    if unit.count(old)!=1: raise ValueError('Unexpected SE0 expression')
    variants['unit_bad_se0.v']=unit.replace(old,"!(bitsync_next && 1'b0)")
    for name,text in variants.items():
        (native/name).write_text(text.replace('endmodule','`include "merged_pin_output.vh"\nendmodule'))
    tasks=[('full','unit_check.v',1,'PASS'),('lean','unit_check.v',0,'PASS'),
           ('mode_full','mode_check.v',1,'PASS'),('mode_lean','mode_check.v',0,'PASS'),
           ('wrong_level','unit_bad_level.v',1,'FAIL'),('missing_se0','unit_bad_se0.v',1,'FAIL'),
           ('missing_mode_write','mode_bad.v',1,'FAIL')]
    report=dict(scope='Full/lean output transformation under next-mode correspondence plus separate source-extracted native latch-mode/cache correspondence; not whole chip',
                source_sha256=before,runner_sha256=sha(__file__),property_sha256=sha(PROP),
                tool_versions={name:subprocess.check_output(command,text=True).strip()
                               for name,command in {'yosys':['yosys','-V'],'sby':['sby','--version']}.items()},
                source_unchanged=False,proofs={},fault_controls={})
    for name,file,full,expect in tasks:
        top='mode_check' if name.startswith('mode_') or name=='missing_mode_write' else 'trw_pin_unit'
        files=[file,'trw_defs.vh','trw_assert.vh']
        read=[file]
        flags=''
        if top=='trw_pin_unit':
            read+=['trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v']
            files+=read[1:]+[PROP.name]
            flags=' -set USE_LEVEL_CACHE 1 -set USE_SAMPLE_DELTA 1 -set USE_BITSYNC_ACTIVE 1 -set USE_MERGED_LEVEL 1'
        config=native/(name+'.sby')
        config.write_text('[tasks]\ncheck\n[options]\nmode prove\ntimeout 120\n[engines]\nabc pdr\n[script]\n'
                          +'read -formal -sv -I. '+' '.join(read)+'\n'
                          +f'chparam -set FULL {full}{flags} {top}\n'
                          +f'prep -top {top} -flatten\ntechmap\nopt -fast\nsetundef -anyseq\n[files]\n'
                          +'\n'.join(files)+'\n')
        result=run(config.name,native,'check',output/name,expect,'abc pdr')
        report['proofs' if expect=='PASS' else 'fault_controls'][name]=result
    if before!={name:sha(rtl/name) for name in FILES}: raise ValueError('Native inputs changed during proof')
    report['source_unchanged']=True
    report['generated_inputs_sha256']={p.name:sha(p) for p in native.iterdir() if p.is_file()}
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Merged outputs/mode full+lean proofs and three rejected faults PASS')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rtl-dir',type=Path,required=True)
    p.add_argument('--output',type=Path,default=ROOT/'build/formal_merged_pin_output')
    a=p.parse_args();main(a.rtl_dir,a.output)
