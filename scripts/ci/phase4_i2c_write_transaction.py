"""Independently decode a finite native cold write from pads to SRAM and STOP."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from phase4_coverage import ROOT, sha
from phase4_i2c_read_byte_witness import verify_record

FIELDS = set('active write_done raw_scl raw_sda master_sda target_out target_oe target_low '
             'rx_load rx_tag rx_data command_take lane_take memory_take guard_take heads '
             'tnow memory_en memory_we memory_addr memory_wdata memory_data '
             'memory_debug_regs memory_debug_state memory_debug_flags memory_debug_rpc '
             'memory_debug_rir_valid available guard_level guard_oe mux_out mux_oe mux_owners '
             'stored stored_valid write_accesses write_commands'.split())
EXPECTED = [(0,288),(288,0xc420),(39,255),(289,0xf100),(1,290),
            (290,0xdc20),(39,165),(291,0x1c47),(292,0x0d41),(293,0x1d47),
            (294,0x8cf8),(295,0x1803),(296,0x2002),(297,0xc420),(32,255),(298,0xf100)]


def frames(path, scope_path=('i2c_first_ack',)):
    scope, names, values, rows = [], {}, {}, []
    now = None
    def save():
        if now is not None and now % 10 == 0:
            rows.append({n:values.get(c) for n,c in names.items()})
    for line in Path(path).read_text().splitlines():
        words = line.split()
        if not words:
            continue
        if words[0]=='$scope': scope.append(words[2])
        elif words[0]=='$upscope': scope.pop()
        elif words[0]=='$var' and tuple(scope)==tuple(scope_path) and words[4] in FIELDS:
            names[words[4]]=words[3]
        elif line.startswith('#'): save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<={'0','1'} else None
        elif line[0] in '01xz': values[line[1:]]=int(line[0]) if line[0] in '01' else None
    save()
    if set(names)!=FIELDS:
        raise ValueError('Missing native write observations: '+str(sorted(FIELDS-set(names))))
    return rows


def validate(rows):
    rows=[r for r in rows if r.get('active')==1]
    ends=[i for i,r in enumerate(rows) if r.get('write_done')==1]
    if not ends: raise ValueError('Missing completed write')
    rows=rows[:ends[0]+1]
    starts,stops,rises,falls,samples,rx,tx,l0,l1,guard,accesses=[],[],[],[],[],[],[],[],[],[],[]
    scl0=sda0=1
    owners=(((1<<48)-1) & ~(7<<24) & ~(7<<21)) | (1<<21)
    for i,r in enumerate(rows):
        if any(type(r.get(n)) is not int for n in FIELDS-{'memory_data'}):
            raise ValueError('Unknown native write observation')
        for n in ['raw_scl','raw_sda','master_sda','target_out','target_oe','target_low',
                  'rx_load','command_take','guard_take','memory_en','memory_we']:
            if r[n] not in [0,1]: raise ValueError('Invalid binary write observation')
        scl,sda=r['raw_scl'],r['raw_sda']
        if r['target_low']!=int(bool(r['target_oe'] and not r['target_out'])) or sda!=int(bool(r['master_sda'] and not r['target_low'])):
            raise ValueError('Broken native open-drain bus')
        if (r['mux_owners']!=owners or (r['mux_out']>>8)&1!=r['target_out']
                or (r['mux_oe']>>8)&1!=r['target_oe'] or (r['mux_out']>>7)&1!=r['guard_level']
                or (r['mux_oe']>>7)&1!=r['guard_oe']):
            raise ValueError('Wrong actual owner/pad routing')
        if scl and scl0 and sda!=sda0: (stops if sda else starts).append(i)
        if scl and not scl0: rises.append(i);samples.append(sda)
        if scl0 and not scl: falls.append(i)
        head=lambda port:(r['heads']>>(18*port))&0x3ffff
        if r['rx_load']: rx.append((r['rx_tag'],r['rx_data']))
        if r['command_take']: tx.append(head(4))
        if r['lane_take']&1: l0.append(head(0))
        if r['lane_take']&2: raise ValueError('Unexpected supplied/cache reply during write')
        if r['memory_take']&2: l1.append(head(3))
        if r['memory_take']&1: raise ValueError('Unexpected L1 I0 input')
        if r['guard_take']: guard.append(head(5))
        if r['memory_we'] and not r['memory_en']: raise ValueError('Write without native grant')
        if r['memory_en']:
            write=len(accesses)==6
            if r['tnow']%4!=1 or i+1>=len(rows) or r['memory_we']!=int(write):
                raise ValueError('Wrong native SRAM grant/write order')
            accesses.append((r['memory_addr'],r['memory_wdata'] if write else rows[i+1]['memory_data']))
        scl0,sda0=scl,sda
    expected=[int(b) for b in '10100000']+[0]+[int(b) for b in '00000111']+[0]+[int(b) for b in '10100101']+[0,0]
    if len(starts)!=1 or len(stops)!=1 or len(rises)!=28 or len(falls)!=28 or samples!=expected:
        raise ValueError('Wrong write/ACK/STOP wire framing')
    if falls[0]-starts[0]<40 or stops[0]-rises[-1]<8:
        raise ValueError('Short START/STOP setup')
    edges=sorted(rises[9:]+falls[9:])
    if any(b-a<8 for a,b in zip(edges,edges[1:])):
        raise ValueError('Short write-data half-phase')
    if ([t for t,v in rx]!=[2,0,0,0,2] or rx[0][1]&0x8000 or not rx[-1][1]&0x8000
            or [v for t,v in rx[1:4]]!=[160,7,165]):
        raise ValueError('Wrong actual native RX publication sequence')
    if tx!=[0,0,0] or l0!=[0x20000,160,7,165,0x28000] or l1!=[0x13009,0,7,165,0x13002] or guard!=[0x13009,0x13002]:
        raise ValueError('Wrong native producer/consumer/STOP delivery')
    if accesses!=EXPECTED: raise ValueError('Wrong actual native SRAM address/data sequence')
    end=rows[-1]
    wanted=dict(memory_debug_regs=0x00f8000000ff0000,memory_debug_state=0,memory_debug_flags=0,
                memory_debug_rpc=299,memory_debug_rir_valid=0,available=0,memory_en=0,memory_we=0,
                stored_valid=1,stored=165,write_accesses=16,write_commands=3,
                raw_scl=1,raw_sda=1,target_low=0,target_oe=0,guard_level=1,guard_oe=1)
    if any(end[n]!=v for n,v in wanted.items()): raise ValueError('Wrong final write/cache/idle endpoint')
    return dict(address=160,pointer=7,data=165,next_pointer=0,cache=255,
                sram_accesses=accesses,writes=1,rx_publications=rx,tx_commands=tx,
                l0_takes=l0,l1_takes=l1,guard_takes=guard,start_clock=starts[0],
                stop_clock=stops[0],completion_clock=len(rows)-1,drained_idle=True)


def corruption_checks(rows):
    from copy import deepcopy
    results={}
    for fault in ['write_data','write_address','read_return','stop_delivery','wire_data','owner','final_state','counter']:
        bad=deepcopy(rows)
        active=[i for i,r in enumerate(bad) if r.get('active')==1]
        if fault in ['write_data','write_address']:
            i=next(i for i in active if bad[i]['memory_en'] and bad[i]['memory_we'])
            bad[i]['memory_wdata' if fault=='write_data' else 'memory_addr']^=1
        elif fault=='read_return':
            i=next(i for i in active if bad[i]['memory_en'] and not bad[i]['memory_we'])
            bad[i+1]['memory_data']^=1
        elif fault=='stop_delivery':
            i=next(i for i in active if bad[i]['memory_take']&2 and (bad[i]['heads']>>54)&0x3ffff==0x13002)
            bad[i]['memory_take']&=~2
        elif fault=='wire_data':
            i=next(i for i in active if bad[i]['rx_load'] and bad[i]['rx_tag']==0 and bad[i]['rx_data']==165)
            bad[i]['rx_data']^=1
        elif fault=='owner': bad[active[0]]['mux_owners']^=1<<24
        else:
            i=next(i for i in active if bad[i]['write_done'])
            bad[i]['memory_debug_regs' if fault=='final_state' else 'write_accesses']^=1
        try: validate(bad)
        except ValueError: results[fault]='REJECTED'
        else: raise ValueError('Write decoder accepted corrupt evidence: '+fault)
    return results


def main(folder, diagnostic=None, controls=None):
    folder=Path(folder);out=folder/'finite_review.json';out.unlink(missing_ok=True)
    receipt=folder/'stage-witness.json';proof=json.loads(receipt.read_text())
    revision=proof.get('source_revision','')
    run=str(proof.get('ci_run',''))
    if not proof.get('source_sha256') or not run.isdecimal() or proof.get('stage')!='witness':
        raise ValueError('Missing source-bound write witness/run identity')
    if not re.fullmatch('[0-9a-f]{40}',revision): raise ValueError('Missing write source revision')
    for name,digest in proof['source_sha256'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts: raise ValueError('Unsafe recorded source path')
        if hashlib.sha256(subprocess.check_output(['git','show',revision+':'+name],cwd=ROOT)).hexdigest()!=digest:
            raise ValueError('Changed historical write input: '+name)
    record=proof['proofs']['reachable'];verify_record(folder/'reachable',record)
    if record['status']!='PASS' or len(record['witnesses_sha256'])!=1: raise ValueError('Missing whole write cover')
    # The proof adds output-only observation ports to native modules. Rebuild
    # those exact instrumented primitives and compiled images; do not compare
    # instrumented files to uninstrumented RTL or accept arbitrary differences.
    for name,digest in proof['source_sha256'].items():
        if name.startswith('src/') and sha(ROOT/name)!=digest:
            raise ValueError('Changed native hardware for write review: '+name)
    sys.path.insert(0,str(ROOT/'scripts'))
    from formal_i2c_write_transaction import prepare
    rebuilt=ROOT/'build'/('write-transaction-review-'+run)/'native'
    prepare(rebuilt)
    for name,digest in record['generated_inputs_sha256'].items():
        if name!='service.sv' and sha(rebuilt/name)!=digest:
            raise ValueError('Regenerated native/compiled snapshot differs: '+name)
    decoded={}
    for n in record['witnesses_sha256']:
        rows=frames(folder/'reachable'/n)
        decoded[n]=dict(transaction=validate(rows),decoder_corruption_checks=corruption_checks(rows))
    bounded=faults=None
    if diagnostic:
        diagnostic=Path(diagnostic);p=diagnostic/'stage-diagnostic.json';d=json.loads(p.read_text())
        if d['source_sha256']!=proof['source_sha256'] or d['source_revision']!=revision or str(d.get('ci_run'))!=run or d.get('stage')!='diagnostic': raise ValueError('Mixed write diagnostic inputs')
        task=d['proofs']['diagnostic'];verify_record(diagnostic/'diagnostic',task)
        config=(diagnostic/'diagnostic/config.sby').read_text();log=(diagnostic/'diagnostic.log').read_text()
        if (task['status']!='PASS' or 'mode bmc\ndepth 650' not in config or '-DTRW_FIRST_ADDRESS_WITNESS' not in config
                or 'Checking assertions in step 649' not in log or 'Checking assumptions in step 649' not in log
                or 'Status: passed' not in log or 'unsatisfiable' in log.lower()): raise ValueError('Missing nonvacuous650-clock BMC')
        bounded=dict(receipt_sha256=sha(p),proof=task,clocks=650)
    if controls:
        if not diagnostic: raise ValueError('Write controls need matching diagnostic')
        controls=Path(controls);p=controls/'stage-controls.json';d=json.loads(p.read_text())
        if d['source_sha256']!=proof['source_sha256'] or d['source_revision']!=revision or str(d.get('ci_run'))!=run or d.get('stage')!='controls': raise ValueError('Mixed write control inputs')
        changes={
            'wrong_native_write':('trw_lane.v','assign mem_wdata = acc_wd;',"assign mem_wdata = acc_wd ^ 16'd1;"),
            'wrong_ack_command':('service.sv','.tx_data(heads[87:72])',".tx_data(write_started ? (heads[87:72] ^ 16'd1) : heads[87:72])"),
            'blocked_stop_delivery':('service.sv','.in_avail(available[3:2])',".in_avail({available[3] && heads[71:54]!={`TRW_TAG_CTRL,16'h3002},available[2]})")}
        if set(d['mutation_controls'])!=set(changes): raise ValueError('Incomplete write controls')
        for name,task in d['mutation_controls'].items():
            verify_record(controls/name,task)
            if task['status']!='FAIL' or not task['witnesses_sha256']: raise ValueError('Missing real write FAIL/VCD')
            filename,old,new=changes[name]
            for n in task['generated_inputs_sha256']:
                baseline=(diagnostic/'diagnostic/src'/n).read_bytes()
                if n==filename:
                    text=baseline.decode()
                    if text.count(old)!=1: raise ValueError('Changed write mutation anchor')
                    baseline=text.replace(old,new,1).encode()
                if (controls/name/'src'/n).read_bytes()!=baseline: raise ValueError('Unrelated write mutation')
            if (controls/name/'config.sby').read_bytes()!=(diagnostic/'diagnostic/config.sby').read_bytes(): raise ValueError('Changed write control task')
        faults=dict(receipt_sha256=sha(p),mutation_controls=d['mutation_controls'])
    out.write_text(json.dumps(dict(ci_run=proof['ci_run'],source_revision=revision,source_sha256=proof['source_sha256'],
        proof_receipt_sha256=sha(receipt),decoder_source_sha256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__)),
        'scripts/ci/phase4_i2c_read_byte_witness.py':sha(ROOT/'scripts/ci/phase4_i2c_read_byte_witness.py'),
        'scripts/ci/phase4_coverage.py':sha(ROOT/'scripts/ci/phase4_coverage.py')},
        covers=decoded,bounded_safety=bounded,design_controls=faults,finite_cold_write_transaction_accepted=True,
        unbounded_acceptance=False,phase4_gate_complete=False,
        scope='Finite cold A0/pointer07/dataA5 write/page wrap/STOP/drained idle, actual native lanes/fabric/pins and one mutable SRAM word. No generic/warm/repeated/recovery or whole L5b acceptance.'),indent=2)+'\n')
    print('Complete finite native write independently decoded; no unbounded acceptance')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,required=True);p.add_argument('--diagnostic',type=Path);p.add_argument('--controls',type=Path)
    a=p.parse_args();main(a.folder,a.diagnostic,a.controls)
