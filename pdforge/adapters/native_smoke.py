"""Optional fixed toy synthesis; no production inputs, PDK or signoff claims."""
from pathlib import Path
import json
import re
import shutil
from pdforge.core.evidence import ROOT,digest,sha
from pdforge.core.executor import supervise
import subprocess

DESIGN='''module pdforge_smoke(input clk,input rst_n,output reg [3:0] count);
always @(posedge clk) begin
 if (!rst_n) count <= 4'b0;
 else count <= count+1'b1;
end
endmodule
'''

def smoke(ledger,authorized=False):
    if not authorized:raise PermissionError('Local smoke execution opt-in required')
    yosys=shutil.which('yosys') or str(Path.home()/'oss-cad-suite/bin/yosys')
    if not Path(yosys).is_file():raise ValueError('Optional Yosys unavailable')
    if not shutil.which('unshare'):raise ValueError('No network isolation utility')
    version=subprocess.check_output([yosys,'-V'],text=True,timeout=10).strip()
    p=dict(family='native-infrastructure',mechanism='fixed toy synthesis validation',expected_effect='Validate generic synthesis plumbing',
           falsifier='Yosys fails or emits no cell statistic',baseline=digest(DESIGN),patch_hash=digest(DESIGN),
           config_hash=digest({'top':'pdforge_smoke','network':False}),tool_hash=digest({'binary':sha(yosys),'version':version}),
           stage='synthesis',checks=['Yosys check -assert'],rollback='Discard scratch',evidence=[digest(DESIGN)],seed=0,
           cost=dict(wall_s=15,cpu_s=15,disk_bytes=1000000,remote_minutes=0,spend_usd=0,agent_tokens=0,full_flows=0))
    eid=ledger.reserve(p,'native');ledger.transition(eid,'submitting')
    scratch=ROOT/'pdforge/.local'/('native-'+eid);scratch.mkdir()
    (scratch/'design.v').write_text(DESIGN)
    ledger.transition(eid,'running',remote_id='native-'+eid)
    args=['unshare','--user','--map-root-user','--net',yosys,'-Q','-T','-p',
          'read_verilog design.v; hierarchy -check -top pdforge_smoke; synth -top pdforge_smoke; check -assert; stat -json']
    result=supervise(args,scratch,15,15)
    ledger.record_usage(eid,{'wall_s':result['wall_s'],'cpu_s':result['cpu_s']})
    (scratch/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    if result['status']!='completed' or '"num_cells"' not in result['log']:
        ledger.transition(eid,'failed',result={'status':'fail','reason':result['status'],'evidence':str(scratch/'result.json')})
        raise ValueError('Toy synthesis failed; inspect scratch evidence')
    cells=re.findall(r'"num_cells":\s*(\d+)',result['log'])
    report={'status':'pass','evidence':digest(result),'scope':'Fixed toy generic synthesis, no PDK, no timing/physical qualification',
            'tool_version':version,'tool_identity':p['tool_hash'],'num_cells_reported':list(map(int,cells)),'wall_s':result['wall_s'],'cpu_s':result['cpu_s'],'physical_qualified':False}
    ledger.transition(eid,'completed',result=report)
    return report
