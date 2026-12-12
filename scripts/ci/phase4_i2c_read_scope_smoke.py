"""Replay legal read/write/nonmatching addresses and reject the old count oracle."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from phase4_coverage import ROOT, sha
sys.path.insert(0,str(ROOT/'scripts'))
from formal_i2c_second_read_wire import prepare
from formal_i2c_prefix_composition import replace_once

GOOD='if(done && is_read && !controller_done) assert(total_reads==7);'
BAD='if(done && !controller_done) assert(total_reads==7);'
TB='''module tb;
reg clk=0;always #5 clk=~clk;i2c_first_ack u(.clk(clk));
integer n=0;integer tail=0;
always @(negedge clk) begin
 n=n+1;
 if(u.transaction_done || (u.done && !u.is_read)) tail=tail+1;
 if(tail==8) begin $display("DONE n=%0d addr=%0d reads=%0d",n,u.address,u.total_reads);$finish;end
 if(n==460) begin $display("TIMEOUT");$finish;end
end
endmodule
'''


def main(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    (output/'result.json').unlink(missing_ok=True)
    native=output/'native';prepare(native)
    sources={p.name:sha(p) for p in native.iterdir() if p.is_file()}
    cases={}
    for address in [161,160,162]:
        for fault in ([False] if address==161 else [False,True]):
            name=str(address)+('-old-oracle' if fault else '-current')
            folder=output/name;shutil.copytree(native,folder,dirs_exist_ok=True)
            p=folder/'service.sv';s=replace_once(p.read_text(),'(* anyseq *) reg advance;',"wire advance=1'b1;")
            s=replace_once(s,'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{address};")
            if fault:s=replace_once(s,GOOD,BAD)
            elif s.count(GOOD)!=1:raise ValueError('Missing read-only count scope')
            p.write_text(s);(folder/'tb.sv').write_text(TB)
            files=sorted(p.name for p in folder.glob('*.v'))+['service.sv','tb.sv']
            with (folder/'compile.log').open('w') as f:
                subprocess.run(['iverilog','-g2012','-DFORMAL','-s','tb','-o','debug.vvp',*files],cwd=folder,stdout=f,stderr=f,check=True,timeout=30)
            with (folder/'debug.log').open('w') as f:
                subprocess.run(['vvp','debug.vvp'],cwd=folder,stdout=f,stderr=f,check=True,timeout=30)
            log=(folder/'debug.log').read_text();errors=[l for l in log.splitlines() if l.startswith('ERROR:')]
            if 'DONE' not in log or 'TIMEOUT' in log or bool(errors)!=fault:
                raise ValueError('Native legal-address replay did not meet oracle expectation: '+name)
            if fault:
                line=s[:s.index(BAD)].count('\n')+1
                if any(not l.startswith(f'ERROR: service.sv:{line}:') for l in errors):
                    raise ValueError('Old-oracle control failed on another assertion')
            cases[name]=dict(address=address,old_oracle=fault,assertion_errors=len(errors),
                terminal=[l for l in log.splitlines() if l.startswith('DONE')],
                source_sha256=sha(folder/'service.sv'),log_sha256=sha(folder/'debug.log'))
    if sources!={p.name:sha(p) for p in native.iterdir() if p.is_file()}:
        raise ValueError('Scope replay changed native generator inputs')
    result=dict(generated_inputs_sha256=sources,cases=cases,
        source_sha256={n:sha(ROOT/n) for n in ['scripts/formal_i2c_second_read_wire.py','scripts/ci/phase4_i2c_read_scope_smoke.py']},
        scope='Finite native legal-address regression, including eight terminal clocks and negative controls for the invalid global count oracle. Not formal acceptance or an RTL/physical qualification claim.')
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print('All three legal address branches pass; both original-oracle controls fail at the intended assertion')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/formal_i2c_read_scope_smoke')
    main(p.parse_args().output)
