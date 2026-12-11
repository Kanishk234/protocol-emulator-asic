"""Review cold-cut proofs and check their native lane/SRAM/clock mapping.

This is a conditional first-byte composition, never whole-program L5b.
"""
import argparse
import json
from pathlib import Path
import re
from phase4_coverage import ROOT,sha
from phase4_i2c_read_byte_witness import verify_record,decode,snapshots
from phase4_i2c_owner_witness import mux_frames,validate_mux
from phase4_i2c_memory_refinement import native_frames,interface_frames,validate as native_validate
from phase4_i2c_wire_memory_window import frames as wire_frames,validate as wire_validate


def lane_ports(text):
    marker='trw_lane memory_lane('
    if text.count(marker)!=1:raise ValueError('Missing unique native memory lane')
    text=text.split(marker,1)[1];result={};i=0
    while i<len(text):
        match=re.match(r'\s*,?\s*\.(\w+)\(',text[i:])
        if not match:
            if text[i:].lstrip().startswith(');'):break
            raise ValueError('Unparsed native lane port')
        name=match[1];i+=match.end();start=i;depth=1
        while i<len(text) and depth:
            if text[i]=='(':depth+=1
            elif text[i]==')':depth-=1
            i+=1
        if depth or name in result:raise ValueError('Invalid/duplicate native lane port')
        if not name.startswith(('dbg_','formal_')):result[name]=re.sub(r'\s+','',text[start:i-1])
    return result


def rom_words(text):
    match=re.search(r'function\s+\[15:0\]\s+initial_word;(.*?)endfunction',text,re.S)
    if not match:raise ValueError('Missing literal SRAM initialization')
    block=match[1];words=[0]*512;seen=set()
    if not re.search(r"default:\s*initial_word\s*=\s*(?:0|16'd0|16'h0+);",block):raise ValueError('Changed SRAM default')
    for address,value in re.findall(r"9'd(\d+):\s*initial_word\s*=\s*16'h([0-9a-fA-F]+);",block):
        address=int(address)
        if address>=512 or address in seen:raise ValueError('Invalid duplicate SRAM address')
        seen.add(address);words[address]=int(value,16)
    if not seen:raise ValueError('Empty SRAM ROM')
    return words


def validate_mapping(actual,native):
    a=lane_ports(actual);b=lane_ports(native)
    translations={
        'in_avail':('available[3:2]',"{pending,1'b0}"),
        'in_head':('heads[71:36]',"{(pending?token:unavailable_heads[35:18]),unavailable_heads[17:0]}"),
        'out_all_taken':('released[7:6]','release_mask'),
        'my_slot':('tnow[1:0]==1','rotation==1')}
    if set(a)!=set(b):raise ValueError('Changed native functional port set')
    for n in a:
        if n in translations:
            if (a[n],b[n])!=translations[n]:raise ValueError('Changed native cut connection: '+n)
        elif a[n]!=b[n]:raise ValueError('Changed common native connection: '+n)
    for text in [actual,native]:
        normalized=re.sub(r'\s+','',text)
        if 'rst_n=boot>=4' not in normalized or 'active=boot>=10' not in normalized:raise ValueError('Changed cold initialization timing')
        if text.count('memory_data<=initial_word(memory_addr);')!=1 or text.count('memory_data<=')!=1:raise ValueError('Changed one-clock SRAM return')
    an=re.sub(r'\s+','',actual);bn=re.sub(r'\s+','',native)
    if "if(!rst_n)tnow<=0;elsetnow<=tnow+1'b1;" not in an:raise ValueError('Changed actual time counter')
    if "if(!rst_n)actual_wire_time<=0;elseactual_wire_time<=actual_wire_time+1'b1;" not in bn:raise ValueError('Changed clock comparison counter')
    if 'assert(actual_wire_time[1:0]==rotation);' not in bn:raise ValueError('Unproved grant phase')
    if 'wirerunning=active&&!done;' not in an or 'wirerunning=active;' not in bn:raise ValueError('Changed RUN cut')
    if rom_words(actual)!=rom_words(native):raise ValueError('Different compiled SRAM images')
    return dict(functional_port_count=len(a),same_lane_and_host_connections=True,
        conditional_input_heads_and_release_mapped=True,grant_phase_asserted=True,
        literal_512_word_sram_equal=True,one_clock_memory_returns=True,
        run_equal_until_first_done=True)


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    if not proof.get('source_sha256'):raise ValueError('Missing cold-cut source binding')
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed cold-cut proof source: '+n)
    if set(proof['proofs'])!={'native_safety','native_reachable','wire_safety','wire_reachable'}:raise ValueError('Missing cold-cut proofs/covers')
    if proof['proofs']['native_safety']['engine']!='abc pdr' or 'Property proved.' not in (folder/'native_safety.log').read_text():raise ValueError('No unbounded native proof')
    if 'successful proof by k-induction.' not in (folder/'wire_safety.log').read_text():raise ValueError('No unbounded wire proof')
    if set(proof['mutation_controls'])!={'wrong_native_boundary','erase_input_gap'}:raise ValueError('Missing cold-cut fault witnesses')
    for group in ['proofs','mutation_controls']:
        for n,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete cold-cut evidence')
            verify_record(folder/n,r)
    for task,source in [('native_safety','native'),('native_reachable','native'),
                        ('wire_safety','wire'),('wire_reachable','wire-cover-source')]:
        for n,h in proof['proofs'][task]['generated_inputs_sha256'].items():
            if sha(folder/source/n)!=h:raise ValueError('Proof and reviewed context differ: '+task+'/'+n)
    nc=proof['proofs']['native_reachable']['witnesses_sha256'];wc=proof['proofs']['wire_reachable']['witnesses_sha256']
    if len(nc)!=2 or len(wc)!=1:raise ValueError('Missing cold-cut cover alternatives')
    native={n:native_validate(native_frames(folder/'native_reachable'/n),interface_frames(folder/'native_reachable'/n)) for n in nc}
    if {r['released_at_cover'] for r in native.values()}!={False,True}:raise ValueError('Missing release alternatives')
    wire={}
    for n in wc:
        vcd=folder/'wire_reachable'/n;rows=wire_frames(vcd);window=wire_validate(rows)
        active=[r for r in rows if r.get('active')];takes=[i for i,r in enumerate(active) if r.get('running') and r.get('memory_take')==1]
        if len(takes)!=2 or takes[1]-takes[0]<2:raise ValueError('Insufficient actual input spacing')
        decoded=decode(snapshots(vcd))
        if decoded['kind']!='cold_first_read':raise ValueError('Wrong composed wire endpoint')
        wire[n]=dict(window=window,ctrl_to_direction_clocks=takes[1]-takes[0],wire=decoded,mux=validate_mux(mux_frames(vcd)))
    # Regenerate the actual native-L1 wire context for cut mapping only. This
    # does not rerun or claim the earlier timed-out monolithic proof.
    import sys
    sys.path.insert(0,str(ROOT/'scripts'))
    from formal_i2c_native_read import prepare
    context=folder/'review-actual-context';image,_=prepare(context)
    actual=(context/'service.sv').read_text();component=(folder/'native/service.sv').read_text()
    mapping=validate_mapping(actual,component)
    if any(row[1]=='L1.O1' for row in image['connect']):
        raise ValueError('Unused O1 release is no longer structurally constant')
    mapping['unused_o1_has_no_subscriber']=True
    from formal_i2c_memory_refinement import boundary_text
    if boundary_text((folder/'wire/service.sv').read_text()) not in component:
        raise ValueError('Native comparison boundary differs from actual wire boundary')
    mapping['exact_wire_boundary_subclass_checked']=True
    for name in ['trw_lane.v','trw_alu.v','memory_slots.hex','memory_regs.hex','memory_k.hex']:
        if (context/name).read_bytes()!=(folder/'native'/name).read_bytes():raise ValueError('Different actual/native cut input: '+name)
    if rom_words(actual)!=image['sram']+[0]*(512-len(image['sram'])):raise ValueError('SRAM differs from compiled program')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_cold_interface.py',
        'scripts/ci/phase4_i2c_memory_refinement.py','scripts/ci/phase4_i2c_advance_read.py',
        'scripts/ci/phase4_i2c_wire_memory_window.py','scripts/ci/phase4_i2c_owner_witness.py',
        'scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_i2c_ack_witness.py',
        'scripts/ci/phase4_coverage.py','scripts/formal_i2c_native_read.py']}
    out.write_text(json.dumps(dict(source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),native_covers=native,wire_covers=wire,cut_mapping=mapping,
        actual_context_sha256=sha(context/'service.sv'),cold_read_interface_cut_checked=True,
        conditional_native_first_byte_composition_accepted=True,
        scope='Conditional compositional cold START/address/ACK/first FF wire byte with actual native L1 and owner feedback: checked input spacing/absence, arbitrary unavailable heads, boundary trace inclusion, common compiled initialization/SRAM and actual grant phase. Native first-cache routine returns before first-byte end under40 vs48 observer clocks, with full interface mapping rather than matching numbers alone. This is not the timed-out monolithic proof, later transactions, arbitrary initial memory, controller ACK/NACK/writes/recovery or complete L5b. Whole compiler composition flags remain false.',phase4_gate_complete=False),indent=2)+'\n')
    print('Conditional cold first-byte cut mapping and native/wire proof evidence verified; whole L5b remains open')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_cold_interface')
    main(p.parse_args().folder)
