"""Finite native warm readback stress with shorter normal/repeated START holds."""
import json
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_warm_readback import prepare,PROFILES
from formal_i2c_native_inputs import context_inputs
from formal_i2c_prefix_composition import replace_once
from phase4_pin_remaining_campaign import fresh_output


def main():
    output=ROOT/'build/i2c-short-start-probe';fresh_output(output)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    names=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/ci/phase4_i2c_short_start_probe.py','scripts/ci/phase4_pin_remaining_campaign.py',
        'scripts/formal_i2c_warm_readback.py','scripts/formal_i2c_generic_write.py',
        'scripts/formal_i2c_write_transaction.py','scripts/formal_i2c_native_controller.py'}
    before={n:sha(ROOT/n) for n in sorted(names)}
    (output/'inputs.json').write_text(json.dumps(dict(source_sha256=before,source_context=context),indent=2)+'\n')
    version=subprocess.check_output(['iverilog','-V'],stderr=subprocess.STDOUT,text=True).splitlines()[0]
    rows=[]
    for profile,hold in [('fastplus',13),('fast',30)]:
        for pointer,data in [(0,0),(7,165),(130,4),(255,255)]:
            folder=output/profile/(str(pointer)+'-'+str(data));prepare(folder,pointer,data,profile)
            p=folder/'service.sv';text=replace_once(p.read_text(),
                "(warm_phase==0 || warm_phase==39) ? 7'd39 :",
                f"(warm_phase==0 || warm_phase==39) ? 7'd{hold-1} :")
            # Choose one legal valuation for unrelated symbolic peers only;
            # the actual program, response, memory and expected values remain.
            def zero(m):return 'wire '+((m[1]+' ') if m[1] else '')+','.join(n.strip()+'=0' for n in m[2].split(','))+';'
            p.write_text(re.sub(r'\(\* any(?:seq|const) \*\) reg (\[[^]]+\])?\s*([^;]+);',zero,text))
            count=PROFILES[profile]['bound']+5;period=(PROFILES[profile]['high']+PROFILES[profile]['low'])*20
            rate='if(u.warm_started && u.raw_scl && !last_scl)begin if((u.warm_phase>=4 && u.warm_phase<=36 && !u.warm_phase[0]) || (u.warm_phase>=43 && u.warm_phase<=75 && u.warm_phase[0]))begin if($time-last_rise!='+str(period)+')$fatal(1,"WRONG_RATE");checks=checks+1;end last_rise=$time;end'
            (folder/'tb.sv').write_text('`timescale 1ns/1ps\nmodule tb;reg clk=0;always #10 clk=~clk;i2c_first_ack u(.clk(clk));integer n=0;integer checks=0;reg last_scl=1;time last_rise=0;always @(negedge clk)begin n=n+1;'+rate+' last_scl=u.raw_scl;if(n=='+str(count)+')begin if(!u.warm_done || checks!=34)$fatal(1,"INCOMPLETE");$display("COMPLETE byte=%h pointer=%d",u.warm_value,u.warm_read_pointer);$finish;end end endmodule\n')
            with (folder/'compile.log').open('w') as log:
                subprocess.run(['iverilog','-g2012','-I.','-s','tb','-o','debug.vvp']+[p.name for p in folder.glob('*.v')]+['service.sv','tb.sv'],cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
            run=subprocess.run(['vvp','debug.vvp'],cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,check=True)
            (folder/'debug.log').write_text(run.stdout)
            if 'COMPLETE' not in run.stdout or 'ERROR' in run.stdout:raise ValueError('Native short START failed: '+run.stdout[:1000])
            snapshots={p.name:sha(p) for p in folder.iterdir() if p.suffix in ['.v','.sv','.vh','.hex']}
            rows.append(dict(profile=profile,start_hold_clocks=hold,pointer=pointer,data=data,clocks=count,
                scl_period_ns=period,rate_intervals_checked=34,snapshot_sha256=snapshots,
                log_sha256=sha(folder/'debug.log'),status='PASS'))
        print(profile,'four native shorter-START warm readbacks PASS; hold',hold,'clocks')
    if before!={n:sha(ROOT/n) for n in names}:raise ValueError('Probe inputs changed')
    (output/'result.json').write_text(json.dumps(dict(source_sha256=before,source_context=context,
        simulator=version,clock_period_ns=20,cases=rows,phase4_gate_complete=False,
        scope='Eight finite native warm pointer/repeated-START/stored-data readbacks at exact1MHz/400kHz with shorter13/30-clock START holds. Existing SDA setup/high-transition/native-memory/endpoint assertions retained; only START stimulus shortened. No formal acceptance or general legal-peer/minimum-timing theorem.'),indent=2)+'\n')


if __name__=='__main__':main()
