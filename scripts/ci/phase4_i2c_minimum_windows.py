"""Measure actual native warm ACK/data command delivery at named bus rates."""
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

BENCH='''`timescale 1ns/1ps
module tb;
reg clk=0;always #10 clk=~clk;
i2c_first_ack u(.clk(clk));
integer n=0,commands=0,ack_edges=0,data_edges=0,low_age=0;
integer takes[0:3];integer index;integer lead;
always @(posedge clk) begin
    n=n+1;
    if(u.warm_started && !u.warm_done) begin
        if(u.command_take) begin
            if(commands>=4)$fatal(1,"EXTRA_COMMAND");
            takes[commands]=n;commands=commands+1;
        end
        if(!u.raw_scl && u.warm_prev_scl) begin
            index=-1;
            if(u.warm_phase==17)index=0;
            if(u.warm_phase==35)index=1;
            if(u.warm_phase==56)index=2;
            if(u.warm_phase==58)index=3;
            if(index>=0) begin
                if(commands<=index)$fatal(1,"COMMAND_NOT_READY_AT_RAW_FALL");
                lead=n-takes[index];
                if(lead<0)$fatal(1,"COMMAND_FROM_FUTURE");
                $display("WINDOW index=%0d take=%0d fall=%0d lead=%0d",index,takes[index],n,lead);
                data_edges=data_edges+1;
            end
        end
        if(u.warm_phase==18 || u.warm_phase==36 || u.warm_phase==57) begin
            if(u.raw_scl)begin
                if(!u.target_low || !u.target_oe || u.raw_sda)$fatal(1,"ACK_HIGH_HOLD");
                if(!u.warm_prev_scl)begin
                    if(low_age<@SETUP@)$fatal(1,"ACK_SETUP");
                    $display("ACK_SETUP index=%0d clocks=%0d",ack_edges,low_age);
                    ack_edges=ack_edges+1;
                end
            end
        end
    end
    if(u.target_low && u.target_oe)low_age=low_age+1;else low_age=0;
end
integer checks=0;reg last_scl=1;time last_rise=0;
always @(negedge clk)begin
    if(u.warm_started && u.raw_scl && !last_scl)begin
        if((u.warm_phase>=4 && u.warm_phase<=36 && !u.warm_phase[0]) ||
           (u.warm_phase>=43 && u.warm_phase<=75 && u.warm_phase[0]))begin
            if($time-last_rise!=@PERIOD@)$fatal(1,"WRONG_RATE");checks=checks+1;
        end
        last_rise=$time;
    end
    last_scl=u.raw_scl;
    if(n==@COUNT@)begin
        if(!u.warm_done || commands!=4 || ack_edges!=3 || data_edges!=4 || checks!=34)$fatal(1,"INCOMPLETE");
        $display("COMPLETE");$finish;
    end
end
endmodule
'''


def observations(log,required_setup):
    windows=[dict(zip(['index','take','fall','lead'],map(int,m))) for m in re.findall(r'WINDOW index=(\d+) take=(\d+) fall=(\d+) lead=(\d+)',log)]
    setup=[int(n) for n in re.findall(r'ACK_SETUP index=\d+ clocks=(\d+)',log)]
    if ([r['index'] for r in windows]!=list(range(4)) or len(setup)!=3
            or any(r['fall']-r['take']!=r['lead'] for r in windows) or min(setup)<required_setup
            or 'COMPLETE' not in log or 'ERROR:' in log or 'FATAL:' in log):
        raise ValueError('Incomplete or inconsistent native timing observations')
    return windows,setup


def main():
    receipt=ROOT/'docs/reports/phase4_minimum_warm_windows.json';receipt.unlink(missing_ok=True)
    output=ROOT/'build/i2c-minimum-warm-windows';fresh_output(output)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    names=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/ci/phase4_i2c_minimum_windows.py','scripts/ci/phase4_pin_remaining_campaign.py',
        'scripts/formal_i2c_warm_readback.py','scripts/formal_i2c_generic_write.py',
        'scripts/formal_i2c_write_transaction.py','scripts/formal_i2c_native_controller.py'}
    before={n:sha(ROOT/n) for n in sorted(names)};rows=[]
    (output/'inputs.json').write_text(json.dumps(dict(source_sha256=before,source_context=context),indent=2)+'\n')
    version=subprocess.check_output(['iverilog','-V'],stderr=subprocess.STDOUT,text=True).splitlines()[0]
    for profile,hold in [('fastplus',13),('fast',30)]:
        timing=dict(PROFILES[profile]);timing.update(high=13 if profile=='fastplus' else 30,low=37 if profile=='fastplus' else 95)
        for pointer,data in [(0,0),(7,165),(130,4),(255,255)]:
            folder=output/profile/(str(pointer)+'-'+str(data));prepare(folder,pointer,data,profile)
            p=folder/'service.sv';text=replace_once(p.read_text(),
                "(warm_phase==0 || warm_phase==39) ? 7'd39 :",f"(warm_phase==0 || warm_phase==39) ? 7'd{hold-1} :")
            previous=PROFILES[profile]
            old="(warm_phase==16 || warm_phase==34 || warm_phase==55) ? 7'd"+str(max(13,previous['high'])-1)+" : warm_scl ? 7'd"+str(previous['high']-1)+" : 7'd"+str(previous['low']-1)+";"
            new="(warm_phase==16 || warm_phase==34 || warm_phase==55) ? 7'd"+str(timing['high']-1)+" : warm_scl ? 7'd"+str(timing['high']-1)+" : 7'd"+str(timing['low']-1)+";"
            text=replace_once(text,old,new)
            def zero(m):return 'wire '+((m[1]+' ') if m[1] else '')+','.join(n.strip()+'=0' for n in m[2].split(','))+';'
            p.write_text(re.sub(r'\(\* any(?:seq|const) \*\) reg (\[[^]]+\])?\s*([^;]+);',zero,text))
            bench=BENCH.replace('@SETUP@',str(timing['setup'])).replace('@PERIOD@',str((timing['high']+timing['low'])*20)).replace('@COUNT@',str(timing['bound']+5))
            (folder/'tb.sv').write_text(bench)
            sources=[p.name for p in folder.glob('*.v')]+['service.sv','tb.sv']
            with (folder/'compile.log').open('w') as stream:subprocess.run(['iverilog','-g2012','-I.','-s','tb','-o','debug.vvp']+sources,cwd=folder,stdout=stream,stderr=subprocess.STDOUT,check=True)
            with (folder/'run.log').open('w') as stream:subprocess.run(['vvp','debug.vvp'],cwd=folder,stdout=stream,stderr=subprocess.STDOUT,check=True)
            log=(folder/'run.log').read_text()
            windows,setup=observations(log,timing['setup'])
            rows.append(dict(profile=profile,pointer=pointer,data=data,start_hold=hold,windows=windows,
                ack_setup_clocks=setup,high_clocks=timing['high'],low_clocks=timing['low'],source_snapshot_sha256={p.name:sha(p) for p in folder.iterdir() if p.suffix in ['.v','.sv','.vh','.hex']},
                compile_log_sha256=sha(folder/'compile.log'),run_log_sha256=sha(folder/'run.log')))
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Native timing inputs changed')
    receipt.write_text(json.dumps(dict(source_sha256=before,source_context=context,
        simulator=version,cases=rows,accepted_symbolic_composition=False,phase4_gate_complete=False,
        scope='Eight finite native Icarus warm write-pointer/repeated-START/readback cases: actual command takes before four raw response falls, three ACK setup/high-hold checks, minimum declared response-high phases13/30 clocks and actual calibrated warm1MHz/400kHz periods (low37/95). Cold initializer remains accelerated; no supplied commands/takes, native/ROM unchanged. Not all-byte/unbounded/full-profile L5b acceptance.'),indent=2)+'\n')
    print([{k:r[k] for k in ['profile','pointer','data','windows','ack_setup_clocks']} for r in rows])


if __name__=='__main__':main()
