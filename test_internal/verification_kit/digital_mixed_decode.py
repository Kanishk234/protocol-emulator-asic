"""Review external pad traces with the actual sigrok decoder, not DUT/test code."""
import json,re,subprocess,sys
from pathlib import Path
from xml.etree import ElementTree as ET
decoder=sys.argv[1]
plan={
 "overlap-control":([0x31],0x96,[[0,0x31],[2,0x96]],[],0),
 "held-output":([0x61,0x72,0x83,0x94,0xA5,0xB6],0x69,[[0,0x61],[0,0x72],[2,0x69]],[0x83,0x94,0xA5,0xB6],1),
 "recovery":([0xC7],0x5A,[[0,0xC7],[2,0x5A]],[],0),
}
obs=json.load(open('mixed-ledger.json'))
assert [r['id'] for r in obs]==list(plan)
root=ET.parse('results.xml')
row,=root.iter('testcase')
assert (row.get('classname'),row.get('name'))==('test_digital_mixed','simultaneous_uart_spi_rx_held_host_out')
assert not len(row) and [p.get('value') for p in root.iter('property') if p.get('name')=='random_seed']==['4194304']
for r in obs:
 name=r['id'];u,s,host,lost,ovr=plan[name]
 assert r['host_tokens']==host and r['uart_not_delivered']==lost and r['uart_overrun']==ovr
 vals=json.loads(Path(name+'.json').read_text())
 assert r['pad_trace']==name+'.json' and all(type(k) is int and 0<=k<256 for k in vals)
 cols=[('uart_rx',7),('mosi',0),('sclk',1),('cs',2)]
 lines=['$timescale 1 ns $end','$scope module captured_ui $end']+[f'$var wire 1 {chr(33+j)} {n} $end' for j,(n,b) in enumerate(cols)]+['$upscope $end','$enddefinitions $end']
 for t,v in enumerate(vals):
  prev=vals[t-1] if t else None
  changes=[str((v>>bit)&1)+chr(33+j) for j,(n,bit) in enumerate(cols) if prev is None or (prev^v)&(1<<bit)]
  if changes:lines.extend([f'#{t*20}',*changes])
 lines.append(f'#{len(vals)*20}')
 path=Path(name+'.vcd');path.write_text('\n'.join(lines)+'\n')
 for proto,val,flags in [('uart',u,['-P','uart:rx=uart_rx:baudrate=2083333:format=hex','-A','uart=rx-data']),('spi',[s],['-P','spi:clk=sclk:mosi=mosi:cs=cs','-A','spi=mosi-data'])]:
  p=subprocess.run([decoder,'-i',str(path),'-I','vcd',*flags],capture_output=True,text=True,check=True,timeout=10)
  assert not p.stderr,p.stderr
  got=re.findall(r'^'+proto+r'-\d+: ([\dA-Fa-f]{2})\s*$',p.stdout,re.M)
  assert [int(x,16) for x in got]==val,(name,proto,p.stdout)
  Path(name+'.'+proto+'.decode').write_text(p.stdout)
 start=next(i for i,x in enumerate(vals) if not x&128)
 cs=next(i for i,x in enumerate(vals) if not x&4)
 end=next(i for i in range(cs,len(vals)) if vals[i]&4)
 assert min(start+240,end)-max(start,cs)==r['overlap_clocks']==192
print("3/3 epochs, six decoder checks, ordered host token ledger, 9 negative controls, exact 192 clocks overlap per epoch")
