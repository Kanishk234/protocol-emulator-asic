from pathlib import Path
import os,sys,hashlib,json,subprocess
from cocotb_tools.runner import get_runner
P=Path(os.environ['TRIPWIRE_ROOT'])
C=Path(os.environ['TRIPWIRE_CAD'])
CHIP=P/'test_internal/chip'
src=P/'src';mac=P/'macro/RM_IHPSG13_1P_512x16_c2_bm_bist'
source=[src/x for x in ['trw_chip.v','trw_sync.v','trw_fabric.v','trw_chan_port.v','trw_chan_prod.v','trw_host.v','trw_spi.v','trw_lane.v','trw_alu.v','trw_slots.v','trw_sram.v','trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v','trw_pin_unit.v','trw_pins.v','trw_autonomous_session.sv','autonomous_prefetch.sv','lease_release_observer.sv','leased_spi_query.sv']]+[mac/'RM_IHPSG13_1P_core_behavioral_bm_bist.v',mac/'RM_IHPSG13_1P_512x16_c2_bm_bist.v',CHIP/'tb_chip.v']
os.environ['PATH']=os.pathsep.join([str(C/'oss-cad-suite/bin'),str(C/'oss-cad-suite/lib'),os.environ['PATH']])
sys.path[:0]=[str(CHIP)]
pins=source+list(src.glob('*.vh'))+list(CHIP.glob('*.py'))+list((P/'programs').glob('*.trw'))+list((P/'tools').rglob('*.py'))
def h():return {str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest() for f in pins}
before=h();mode=int(sys.argv[1]);pattern=sys.argv[2];mod=sys.argv[3] if len(sys.argv)>3 else 'test_autonomous_production'
r=get_runner('icarus')
r.build(sources=source,build_args=['-gno-strict-declaration'],includes=[src],defines={'SIM_ASSERT':1,'FUNCTIONAL':1},hdl_toplevel='tb_chip',parameters={'ENABLE_AUTONOMOUS':mode},timescale=('1ns','1ps'),build_dir='sim_chip')
try:r.test(hdl_toplevel='tb_chip',test_module=mod,seed=4194304,test_filter=pattern)
finally:
    assert h()==before
    xml=Path('sim_chip/results.xml')
    Path('receipt.json').write_text(json.dumps(dict(base=subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip(),source_sha256=before,mode=mode,test=pattern,module=mod,xml_sha256=hashlib.sha256(xml.read_bytes()).hexdigest() if xml.exists() else None),indent=2))

import xml.etree.ElementTree as ET
rows=ET.parse(xml).findall(".//testcase")
import re
selected=[r for r in rows if re.search(pattern,r.get("name",""))]
excluded=[r for r in rows if r not in selected]
assert selected and all(not any(r.find(k) is not None for k in ("failure","error","skipped")) for r in selected), "selected test failed or skipped"
assert all(r.find("skipped") is not None for r in excluded), "unexpected test ran"
