"""Named finite four-state pin-I/O miter; complements two-state formal proof."""
import json
from pathlib import Path
import re
import subprocess
from pdforge.adapters.native_verify import isolated_run, tools
from pdforge.core.evidence import ROOT, digest, sha
from pdforge.core.executor import supervise
from pdforge.core.ledger import validate

PORTS = ['a_in','a_prev','b_in','b_prev','c_in','c_prev','sel','sel_q','sel_fall']


def testbench():
    instances=[]
    for module,bus in [('trw_pin_io_gold','gold'),('trw_pin_io_gate','gate')]:
        connections=['.clk(clk)','.pads(pads)','.pin_a(pin_a)','.pin_s(pin_s)',
                     '.pin_b(pin_b)','.pin_c(pin_c)','.idle(idle)','.c_active(c_active)']
        connections += ['.'+name+'('+bus+'['+str(i)+'])' for i,name in enumerate(PORTS)]
        instances.append(module+' u_'+bus+'('+','.join(connections)+');')
    return '''`timescale 1ns/1ps
module tb;
reg clk; reg [23:0] pads;
reg [4:0] pin_a,pin_s,pin_b,pin_c;
reg idle,c_active;
wire [8:0] gold,gate;
'''+ '\n'.join(instances)+'''
integer a,s,j,k,v,base,target,bit_index,unknown_kind,pad_kind;
integer cases=0; integer observations=0;
task check;
 begin
  observations=observations+1;
  if (gold !== gate) begin
   $display("PDFORGE_MISMATCH case=%0d obs=%0d a=%b s=%b b=%b c=%b pads=%h idle=%b gold=%b gate=%b",cases,observations,pin_a,pin_s,pin_b,pin_c,pads,idle,gold,gate);
   $finish_and_return(1);
  end
 end
endtask
task sample;
 begin clk=0; #1; check; clk=1; #1; check; clk=0; #1; cases=cases+1; end
endtask
initial begin
 clk=0;pads=0;pin_a=31;pin_s=31;pin_b=31;pin_c=31;idle=0;c_active=0;
 for(a=0;a<32;a=a+1) for(s=0;s<32;s=s+1) for(v=0;v<2;v=v+1) begin
  pin_a=a;pin_s=s;idle=v;
  for(j=0;j<24;j=j+1) for(k=0;k<4;k=k+1) begin
   pin_b=(a+s+j)%32;pin_c=(a+3*s+j)%32;c_active=k%2;
   case(k)
    0:begin pads=0;pads[j]=1'b1;end
    1:begin pads=24'hffffff;pads[j]=1'b0;end
    2:begin pads=24'haaaaaa;pads[j]=1'bx;end
    3:begin pads=24'h555555;pads[j]=1'bz;end
   endcase
   sample;
  end
  pads=0;sample;pads=24'hffffff;sample;
 end
 for(base=0;base<32;base=base+1) for(target=0;target<4;target=target+1)
 for(bit_index=0;bit_index<5;bit_index=bit_index+1) for(unknown_kind=0;unknown_kind<2;unknown_kind=unknown_kind+1)
 for(pad_kind=0;pad_kind<4;pad_kind=pad_kind+1) for(v=0;v<4;v=v+1) begin
  pin_a=base;pin_s=(base+7)%32;pin_b=(base+13)%32;pin_c=(base+21)%32;
  case(target)
   0:pin_a[bit_index]=unknown_kind?1'bz:1'bx;
   1:pin_s[bit_index]=unknown_kind?1'bz:1'bx;
   2:pin_b[bit_index]=unknown_kind?1'bz:1'bx;
   3:pin_c[bit_index]=unknown_kind?1'bz:1'bx;
  endcase
  case(pad_kind) 0:pads=0;1:pads=24'hffffff;2:pads=24'hxxxxxx;3:pads=24'hzzzzzz;endcase
  case(v) 0:idle=0;1:idle=1;2:idle=1'bx;3:idle=1'bz;endcase
  case((v+base)%4) 0:c_active=0;1:c_active=1;2:c_active=1'bx;3:c_active=1'bz;endcase
  sample;
 end
 $display("PDFORGE_FOURSTATE_PASS cases=%0d observations=%0d",cases,observations);
 $finish;
end
endmodule
'''


def verify_pin_io(ledger, baseline, candidate):
    receipt=tools()
    receipt['iverilog']=subprocess.check_output(['/usr/bin/iverilog','-V'],text=True,stderr=subprocess.DEVNULL,timeout=10).splitlines()[0]
    receipt['iverilog_sha256']=sha('/usr/bin/iverilog');receipt['vvp_sha256']=sha('/usr/bin/vvp')
    expected={};texts={}
    for label,path in [('golden',baseline),('candidate',candidate)]:
        source=Path(path);text=source.read_text()
        code=re.sub(r'/\*.*?\*/|//[^\n]*','',text,flags=re.S)
        if '$' in code or any(name!='default_nettype' for name in re.findall(r'`(\w+)',code)):
            raise ValueError('Unreviewed simulation task/directive in candidate')
        renamed,count=re.subn(r'(?m)^(\s*module\s+)trw_pin_io(?=\s|\()',r'\1trw_pin_io_'+('gold' if label=='golden' else 'gate'),text,count=1)
        if count!=1:raise ValueError('Expected pin-I/O unit module declaration')
        texts[label]=renamed;expected[label]={'path':str(source.resolve()),'sha256':sha(source)}
    bench=testbench()
    p=dict(family='pin-io-fourstate',mechanism='paired four-state RTL observations before and after each rising edge',
        expected_effect='Preserve X/Z and legal/unattached pad behavior over stated finite matrix',
        falsifier='Any !== output mismatch or missing final observation count',
        baseline=expected['golden']['sha256'],patch_hash=expected['candidate']['sha256'],
        config_hash=digest({'bench':bench,'checker_sha256':sha(__file__)}),tool_hash=digest(receipt),seed=0,stage='functional',
        checks=['finite four-state matrix','clock-edge observations','no source mutation'],
        cost=dict(wall_s=90,cpu_s=90,disk_bytes=100000000,remote_minutes=0,agent_tokens=0,spend_usd=0,full_flows=0),
        rollback='Reject candidate; retain mismatching observation',evidence=[digest(expected)])
    fp=validate(p)
    old=next((r for r in ledger.rows() if r['fingerprint']==fp),None)
    if old:
        if old['state']=='completed':return json.loads(old['result'])
        raise ValueError('Four-state check already failed or unresolved; re-diagnose')
    eid=ledger.reserve(p,'native');work=ROOT/'pdforge/.local'/('fourstate-'+eid);work.mkdir()
    for label,text in texts.items():(work/(label+'.v')).write_text(text)
    (work/'tb.v').write_text(bench)
    ledger.prepare_dispatch(eid,{'fingerprint':fp});ledger.transition(eid,'running',remote_id='fourstate-'+eid)
    results=[]
    for command in [ ['/usr/bin/iverilog','-g2005','-s','tb','-o','test.vvp','golden.v','candidate.v','tb.v'],['/usr/bin/vvp','test.vvp'] ]:
        remaining=max(.001,90-sum(r['wall_s'] for r in results))
        run=isolated_run(work,command,receipt,'phase-'+str(len(results)),remaining,max(.001,90-sum((r['cpu_s'] or 0) for r in results)))
        results.append(run)
        if run['status']!='completed':break
    raw={'phases':results,'inputs':expected,'tools':receipt}
    path=work/'result.json';path.write_text(json.dumps(raw,indent=2)+'\n')
    passed=len(results)==2 and all(r['status']=='completed' for r in results) and 'PDFORGE_FOURSTATE_PASS cases=221184 observations=442368' in results[-1]['log']
    unchanged=all(sha(s['path'])==s['sha256'] for s in expected.values());passed=passed and unchanged
    result=dict(status='pass' if passed else 'fail',evidence=sha(path),log_path=str(path),
                scope='Finite named four-state pin-I/O matrix; not exhaustive all X/Z combinations',
                cases=221184 if passed else None,observations=442368 if passed else None,baseline_unchanged=unchanged,
                wall_s=sum(r['wall_s'] for r in results),cpu_s=sum(r['cpu_s'] for r in results) if all(r['cpu_s'] is not None for r in results) else None,physical_qualified=False)
    ledger.record_usage(eid,{k:result[k] for k in ('wall_s','cpu_s') if result[k] is not None})
    ledger.transition(eid,'completed' if passed else 'failed',result=result)
    if ledger.disk_mode()=='concurrent-retained':ledger.release_executor(eid,result['evidence'],[work])
    return result
