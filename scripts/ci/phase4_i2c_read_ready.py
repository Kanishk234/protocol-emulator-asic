"""Review actual native return persistence and idle-ready ACK admission."""
import argparse
import json
import re
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_read_followup import frames,READS
from phase4_i2c_read_byte_witness import verify_record

EXTRA={'first_returned','saw_idle_ready','saw_ready_take','saw_unused_head','smt_step','rotation'}


def extra_frames(path):
    scope=[];names={};values={};rows=[];now=None;rotation_written=False
    def save():
        if now is not None and now%10==0:rows.append(dict({n:values.get(c) for n,c in names.items()},model_state_present=rotation_written))
    for line in path.read_text().splitlines():
        words=line.split()
        if not words:continue
        if words[0]=='$scope':scope.append(words[2])
        elif words[0]=='$upscope':scope.pop()
        elif words[0]=='$var' and ((scope==['first_cached_reply'] and words[4] in EXTRA) or (not scope and words[4]=='smt_step')):names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:]);rotation_written=False
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<={'0','1'} else None
            if names.get('rotation')==code:rotation_written=True
    save()
    if set(names)!=EXTRA:raise ValueError('Missing native readiness observations')
    return rows


def cover_goals(log,source):
    lines=source.splitlines();goals={}
    pattern=r'Reached cover statement in step (\d+) at first_cached_reply: service\.sv:(\d+)\.\d+-(\d+)\.\d+[^\n]*\n[^\n]*Writing trace to VCD file: (\S+\.vcd)'
    for step,start,end,path in re.findall(pattern,log):
        text='\n'.join(lines[int(start)-1:int(end)])
        if 'cover(' not in text or path in goals:raise ValueError('Invalid covered source range')
        if ('queued_ack' in text)==('saw_idle_ready' in text):raise ValueError('Unknown readiness cover kind')
        if 'release_mask[0]' not in text:raise ValueError('Missing cover release choice')
        goals[path]=dict(sample_step=int(step)-1,busy=('queued_ack' in text),released=('!release_mask[0]' not in text))
    if len(goals)!=4:raise ValueError('Missing four source-bound cover goals')
    return goals


def validate(rows,extra,sample_step=None,expected_busy=None,expected_release=None):
    if len(rows)!=len(extra):raise ValueError('Mismatching readiness clocks')
    # SMTBMC appends a clock-only footer, including the next smt_step but no
    # model values. Require actual rotation observations for sampled states;
    # reject a missing state in the middle rather than fabricating a cycle.
    while extra and extra[-1].get('model_state_present') is False:
        rows=rows[:-1];extra=extra[:-1]
    if any(r.get('model_state_present') is not True for r in extra):raise ValueError('Missing model observations before footer')
    model=[]
    for i,r in enumerate(rows):
        r=dict(r,**extra[i]);step=r.get('smt_step')
        if type(step) is not int:raise ValueError('Unknown formal model step')
        if model and step==model[-1]['smt_step']:
            if r!=model[-1]:raise ValueError('Changed observations within repeated model step')
            continue  # VCD closing clock events do not advance the model state.
        if model and step!=model[-1]['smt_step']+1:raise ValueError('Missing formal model step')
        model.append(r)
    rows=[r for r in model if r.get('active')]
    if sample_step is not None:
        selected=[i for i,r in enumerate(rows) if r['smt_step']==sample_step]
        if len(selected)!=1:raise ValueError('Missing sampled cover model state')
        rows=rows[:selected[0]+1]
    if not rows or rows[-1].get('complete')!=1:raise ValueError('Missing actual cover endpoint')
    history=[];takes=[];replies=[];seq=0;busy=False;idle=[];ready_takes=[]
    for i,r in enumerate(rows):
        if r.get('memory_we')!=0:raise ValueError('Unexpected SRAM write')
        if i:
            prev=rows[i-1]
            if r.get('rotation')!=(prev['rotation']+1)%4:raise ValueError('Wrong native grant cadence')
            if r.get('stage')!=prev.get('stage') and not (
                prev.get('pending')==1 and prev.get('memory_take')==1 and r['stage']==prev['stage']+1):
                raise ValueError('Input advanced without native consumption')
        if r.get('pending')==1 and r.get('memory_take')==1:takes.append(r.get('stage'))
        if r.get('stage')==2 and r.get('pending')==1 and r.get('memory_take')==0 and r.get('debug_flags',0)&8:busy=True
        if r.get('stage')==2 and r.get('first_returned')==1:
            actual_return=(len(history)==7 and r.get('debug_regs')==0x000000ff00ff0001 and
                r.get('debug_state')==7 and r.get('debug_flags')==0 and r.get('debug_rpc')==304 and r.get('debug_rir_valid')==0)
            if not actual_return or r.get('memory_en')!=0:raise ValueError('First-return state did not persist')
            if type(r.get('release_mask')) is not int:raise ValueError('Unknown ready-output release')
            if r['release_mask']&1:
                if r.get('pending')==0:idle.append(i)
                else:
                    if r.get('memory_take')!=1:raise ValueError('Ready ACK not taken immediately')
                    ready_takes.append(i)
        if r.get('memory_en'):
            if r.get('rotation')!=1 or i+1>=len(rows):raise ValueError('Missing granted memory return')
            history.append((r.get('memory_addr'),rows[i+1].get('memory_data')))
        if r.get('memory_valid') not in [0,1] or r.get('memory_seq') not in [0,1]:raise ValueError('Unknown/active unused output')
        if r['memory_valid']:
            if r.get('memory_token')!=255:raise ValueError('Wrong native cached response')
            if r['memory_seq']!=seq:replies.append(255)
        seq=r['memory_seq']
    if takes!=[0,1,2,3] or history!=READS or replies!=[255,255]:raise ValueError('Wrong actual token/SRAM/reply history')
    end=rows[-1];expected=dict(stage=4,debug_regs=0x000000ff00ff0002,debug_state=0,
        debug_flags=0,debug_rpc=304,debug_rir_valid=0,expected_replies=2,memory_valid=1,memory_seq=0)
    if any(end.get(n)!=v for n,v in expected.items()):raise ValueError('Wrong actual native return endpoint')
    late=any(a<b for a in idle for b in ready_takes)
    if end.get('queued_ack')!=int(busy):raise ValueError('Queued marker lacks actual busy-time evidence')
    if busy==late:raise ValueError('Missing distinct busy-queued or idle-ready scenario')
    if late and any(end.get(n)!=1 for n in ['saw_idle_ready','saw_ready_take','saw_unused_head']):raise ValueError('Missing idle-ready cover markers')
    if type(end.get('release_mask')) is not int or not 0<=end['release_mask']<=3:raise ValueError('Unknown final release')
    if expected_busy is not None and busy!=expected_busy:raise ValueError('Wrong sampled cover kind')
    if expected_release is not None and bool(end['release_mask']&1)!=expected_release:raise ValueError('Wrong sampled cover release')
    return dict(reads=history,replies=replies,actual_busy_queue=busy,actual_idle_ready_wait=late,
        released_at_cover=bool(end['release_mask']&1),sampled_cover_model_step=end['smt_step'],
        pointer=2,cache=255,state='M_IDLE',routine_returned=True)


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    if not proof.get('source_sha256'):raise ValueError('Missing readiness source binding')
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed readiness source: '+n)
    if set(proof['proofs'])!={'safety','reachable'} or proof['proofs']['safety']['engine']!='abc pdr' or 'Property proved.' not in (folder/'safety.log').read_text():raise ValueError('Missing unbounded readiness safety')
    if set(proof['mutation_controls'])!={'corrupt_return','blocked_ready_take'}:raise ValueError('Missing readiness fault controls')
    for group in ['proofs','mutation_controls']:
        for n,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete readiness evidence')
            verify_record(folder/n,r)
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=4:raise ValueError('Missing queued/late readiness cover set')
    # Clocked cover predicates are sampled into Yosys check cells: the log's
    # reported step observes the predicate from the preceding model state.
    goals=cover_goals((folder/'reachable.log').read_text(),(folder/'reachable/src/service.sv').read_text())
    if set(goals)!=set(covers):raise ValueError('Cover log/witness inventory differs')
    decoded={n:validate(frames(folder/'reachable'/n),extra_frames(folder/'reachable'/n),
        goals[n]['sample_step'],goals[n]['busy'],goals[n]['released']) for n in covers}
    if {(r['actual_busy_queue'],r['released_at_cover']) for r in decoded.values()}!={(False,False),(False,True),(True,False),(True,True)}:raise ValueError('Incomplete readiness scenarios')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_read_ready.py','scripts/ci/phase4_i2c_read_followup.py',
        'scripts/ci/phase4_i2c_advance_read.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']}
    out.write_text(json.dumps(dict(source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),covers=decoded,native_read_wait_and_ack_ready_accepted=True,
        scope=proof['scope'],phase4_gate_complete=False),indent=2)+'\n')
    print('Native return persistence and actual queued/idle-ready ACK scenarios independently verified')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_read_ready')
    main(p.parse_args().folder)
