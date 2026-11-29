"""Independent two-state structural equivalence for buffer/antenna-only ECOs.

Every original cell, pin and port is checked. Only Liberty-proven identity buffers
and non-driving CORE_ANTENNACELL loads are admitted as additions. This is not an
arbitrary logic equivalence engine, four-state/delay proof or physical signoff.
"""
import csv,re
from pathlib import Path
from .evidence import sha,digest


def snapshot(path):
    cells={};pins={};ports={}
    with Path(path).open(newline='') as f:
        for row in csv.reader(f,delimiter='\t'):
            if not row:continue
            if row[0]=='C' and len(row)==4:
                if row[1] in cells:raise ValueError('Duplicate cell')
                cells[row[1]]={'master':row[2],'class':row[3]}
            elif row[0]=='P' and len(row)==6:
                key=(row[1],row[2])
                if key in pins or row[1] not in cells:raise ValueError('Duplicate/orphan pin')
                pins[key]={'direction':row[3],'sig_type':row[4],'net':None if row[5]=='NULL' else row[5]}
            elif row[0]=='B' and len(row)==5:
                if row[1] in ports:raise ValueError('Duplicate port')
                ports[row[1]]={'direction':row[2],'sig_type':row[3],'net':None if row[4]=='NULL' else row[4]}
            else:raise ValueError('Malformed topology snapshot')
    if not cells or not ports:raise ValueError('Empty cell/port topology')
    return {'cells':cells,'pins':pins,'ports':ports,'path':str(Path(path).resolve()),'sha256':sha(path)}


def _clean(text):
    # Preserve quoted Liberty functions while discarding comments, including
    # braces in comments that would otherwise confuse balanced block parsing.
    result=[];i=0;quoted=False
    while i<len(text):
        c=text[i]
        if c=='"' and (i==0 or text[i-1]!='\\'):quoted=not quoted
        if not quoted and text[i:i+2]=='/*':
            end=text.find('*/',i+2)
            if end<0:raise ValueError('Unterminated Liberty comment')
            result.append(' ');i=end+2;continue
        if not quoted and text[i:i+2]=='//':
            end=text.find('\n',i+2);i=len(text) if end<0 else end;continue
        result.append(c);i+=1
    if quoted:raise ValueError('Unterminated Liberty string')
    return ''.join(result)


def _block(text,start):
    depth=1;quoted=False;i=start
    while i<len(text):
        c=text[i]
        if c=='"' and (i==0 or text[i-1]!='\\'):quoted=not quoted
        if not quoted:
            if c=='{':depth+=1
            if c=='}':
                depth-=1
                if not depth:return text[start:i]
        i+=1
    raise ValueError('Unterminated Liberty block')


def cell_function(master,libraries):
    found=[]
    for path in libraries:
        text=_clean(Path(path).read_text())
        matches=list(re.finditer(r'\bcell\s*\(\s*"?'+re.escape(master)+r'"?\s*\)\s*\{',text))
        if not matches:continue
        if len(matches)!=1:raise ValueError('Ambiguous Liberty cell')
        body=_block(text,matches[0].end())
        if re.search(r'\b(?:ff|ff_bank|latch|latch_bank|statetable)\s*\(',body):
            raise ValueError('New sequential cell is not a buffer refinement')
        signals={}
        for match in re.finditer(r'\bpin\s*\(\s*"?([A-Za-z_][\w]*)"?\s*\)\s*\{',body):
            pin=_block(body,match.end());direction=re.findall(r'\bdirection\s*:\s*"?(input|output|inout)"?\s*;',pin)
            if len(direction)!=1:raise ValueError('Missing/ambiguous Liberty pin direction')
            if re.search(r'\b(?:three_state|state_function)\s*:',pin):raise ValueError('Tristate/stateful refinement unsupported')
            functions=re.findall(r'\bfunction\s*:\s*"([^"]*)"\s*;',pin)
            signals[match[1]]=(direction[0].upper(),functions)
        ins=[k for k,v in signals.items() if v[0]=='INPUT'];outs=[k for k,v in signals.items() if v[0]=='OUTPUT']
        if len(ins)==1 and len(outs)==1 and signals[outs[0]][1]==[ins[0]]:
            value={'kind':'identity_buffer','input':ins[0],'output':outs[0]}
        elif len(ins)==1 and not outs and all(v[0]=='INPUT' for v in signals.values()):
            value={'kind':'passive_input','input':ins[0]}
        else:raise ValueError('New cell is not a proven identity buffer/passive antenna load')
        found.append(value)
    if not found or any(v!=found[0] for v in found):raise ValueError('Missing or inconsistent Liberty refinement across supplied corners')
    return found[0]


def prove(before_path,after_path,libraries):
    before=snapshot(before_path);after=snapshot(after_path)
    original=set(before['cells']);added=set(after['cells'])-original
    if not original.issubset(after['cells']) or any(before['cells'][c]!=after['cells'][c] for c in original):
        raise ValueError('Original cell removed or master/class changed')
    if set(before['ports'])!=set(after['ports']):raise ValueError('Original port set changed')
    original_pins={k:v for k,v in after['pins'].items() if k[0] in original}
    if set(before['pins'])!=set(original_pins):raise ValueError('Original pin set changed')
    functions={};parent={};power={'POWER':set(),'GROUND':set()}
    for pin in before['pins'].values():
        if pin['sig_type'] in power and pin['net']:power[pin['sig_type']].add(pin['net'])
    def drivers(s):
        result={}
        for key,p in s['pins'].items():
            if p['direction']=='OUTPUT' and p['sig_type'] not in power and p['net']:
                result.setdefault(p['net'],[]).append(('pin',*key))
        for name,p in s['ports'].items():
            if p['direction']=='INPUT' and p['sig_type'] not in power and p['net']:
                result.setdefault(p['net'],[]).append(('port',name))
        return result
    before_drivers=drivers(before);after_drivers=drivers(after)
    for inst in sorted(added):
        cell=after['cells'][inst];fn=cell_function(cell['master'],libraries);functions[inst]={**cell,**fn}
        if fn['kind']=='passive_input' and not cell['class'].endswith('ANTENNACELL'):
            raise ValueError('Non-driving load lacks native antenna-cell classification')
        for key,p in after['pins'].items():
            if key[0]==inst and p['sig_type'] in power and p['net'] not in power[p['sig_type']]:
                raise ValueError('New cell power pin is disconnected or on a different power domain')
        input_pin=after['pins'].get((inst,fn['input']))
        if not input_pin or not input_pin['net']:raise ValueError('New cell signal input missing')
        if fn['kind']=='identity_buffer':
            output_pin=after['pins'].get((inst,fn['output']))
            if not output_pin or not output_pin['net']:raise ValueError('New buffer output missing')
            net=output_pin['net']
            if after_drivers.get(net)!=[('pin',inst,fn['output'])] or net in parent:
                raise ValueError('New buffer output has additional drivers')
            parent[net]=input_pin['net']
    def canonical(net,table,collapse=False):
        seen=set()
        while collapse and net in parent:
            if net in seen:raise ValueError('Buffer cycle')
            seen.add(net);net=parent[net]
        ds=table.get(net,[])
        if len(ds)>1:raise ValueError('Multiple-driver refinement unsupported')
        return tuple(ds[0]) if ds else ('unconnected',) if net is None else ('floating',net)
    for inst,fn in functions.items():
        net=after['pins'][(inst,fn['input'])]['net']
        if canonical(net,after_drivers,True)[0] in ('floating','unconnected'):
            raise ValueError('New cell input is not driven by original logic')
    compared=0
    for key,a in before['pins'].items():
        b=original_pins[key]
        if (a['direction'],a['sig_type'])!=(b['direction'],b['sig_type']):raise ValueError('Original pin type changed')
        same=(a['net']==b['net']) if a['sig_type'] in power else canonical(a['net'],before_drivers)==canonical(b['net'],after_drivers,True)
        if not same:raise ValueError('Original pin connectivity differs: '+str(key))
        compared+=1
    for key,a in before['ports'].items():
        b=after['ports'][key]
        if (a['direction'],a['sig_type'])!=(b['direction'],b['sig_type']) or canonical(a['net'],before_drivers)!=canonical(b['net'],after_drivers,True):
            raise ValueError('Original boundary-port connectivity changed')
    result={'status':'pass','property':'All original cell/pin/port topology preserved modulo Liberty-proven identity buffers and passive antenna loads',
            'original_cells':len(original),'original_pins_checked':compared,'ports_checked':len(before['ports']),
            'added_cells':functions,'before_sha256':before['sha256'],'after_sha256':after['sha256'],
            'libraries':{str(Path(p).resolve()):sha(p) for p in libraries},'physical_qualified':False,
            'limitations':['Two-state zero-delay structural equivalence only','No arbitrary logic/retiming/tristate equivalence','Timing, electrical, physical and signoff remain independent']}
    result['evidence']=digest(result);return result

SNAPSHOT_TCL='''read_db /work/input.odb
set block [ord::get_db_block]
set output [open /work/topology.tsv w]
foreach inst [$block getInsts] {
 set master [$inst getMaster]
 puts $output "C\t[$inst getName]\t[$master getName]\t[$master getType]"
 foreach term [$inst getITerms] {
  set pin [$term getMTerm]
  set net [$term getNet]
  set name NULL
  if {$net ne "NULL"} {set name [$net getName]}
  puts $output "P\t[$inst getName]\t[$pin getName]\t[$pin getIoType]\t[$pin getSigType]\t$name"
 }
}
foreach port [$block getBTerms] {
 set net [$port getNet]
 set name NULL
 if {$net ne "NULL"} {set name [$net getName]}
 puts $output "B\t[$port getName]\t[$port getIoType]\t[$port getSigType]\t$name"
}
close $output
puts "PDFORGE_TOPOLOGY_COMPLETE [llength [$block getInsts]]"
'''
