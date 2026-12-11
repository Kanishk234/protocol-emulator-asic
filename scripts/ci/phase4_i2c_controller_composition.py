"""Check conditional native-L1 composition through the first controller take."""
import json
from pathlib import Path
import re
import sys
from phase4_coverage import ROOT,sha
from phase4_i2c_cold_interface import lane_ports,rom_words


def mapping(actual,native):
    a,b=lane_ports(actual),lane_ports(native)
    translations={
        'in_avail':('available[3:2]',"{pending,1'b0}"),
        'in_head':('heads[71:36]',"{(pending?token:unavailable_heads[35:18]),unavailable_heads[17:0]}"),
        'out_all_taken':('released[7:6]','release_mask'),
        'my_slot':('tnow[1:0]==1','rotation==1')}
    if set(a)!=set(b):raise ValueError('Different native functional port inventory')
    for n in a:
        if n in translations:
            if (a[n],b[n])!=translations[n]:raise ValueError('Changed controller cut port: '+n)
        elif a[n]!=b[n]:raise ValueError('Different common lane port: '+n)
    an,bn=(re.sub(r'\s+','',t) for t in [actual,native])
    if 'wirerunning=active&&!controller_done&&(!done||is_read);' not in an:raise ValueError('Changed actual RUN endpoint')
    if 'wireis_read=want&&address[0];' not in an:raise ValueError('Changed matching-read condition')
    if 'wirerunning=active;' not in bn:raise ValueError('Different native RUN premise')
    for text in [an,bn]:
        if 'rst_n=boot>=4' not in text or 'active=boot>=10' not in text:raise ValueError('Different reset/host timing')
        if text.count('memory_data<=initial_word(memory_addr);')!=1 or text.count('memory_data<=')!=1:raise ValueError('Different SRAM response semantics')
    if "if(!rst_n)tnow<=0;elsetnow<=tnow+1'b1;" not in an:raise ValueError('Different actual clock')
    if "if(!rst_n)actual_wire_time<=0;elseactual_wire_time<=actual_wire_time+1'b1;" not in bn or 'assert(actual_wire_time[1:0]==rotation);' not in bn:raise ValueError('Missing native grant-phase assertion')
    if rom_words(actual)!=rom_words(native):raise ValueError('Different actual/component SRAM images')
    return dict(functional_ports=len(a),run_equal_on_matching_read_until_controller_take=True,
        heads_and_release_mapped=True,one_clock_sram_and_grant_phase_matched=True)


def accepted(name,flag):
    p=ROOT/'docs/reports'/(name+'.json');r=ROOT/'docs/reports'/(name+'_review.json')
    proof,review=json.loads(p.read_text()),json.loads(r.read_text())
    if review.get(flag) is not True or review.get('proof_receipt_sha256')!=sha(p) or review.get('source_sha256')!=proof.get('source_sha256'):
        raise ValueError('Unaccepted component: '+name)
    for n,h in dict(proof['source_sha256'],**review['decoder_source_sha256']).items():
        if sha(ROOT/n)!=h:raise ValueError('Changed accepted component source: '+n)
    return proof,dict(proof_sha256=sha(p),review_sha256=sha(r))


def main():
    sys.path.insert(0,str(ROOT/'scripts'))
    from formal_i2c_native_controller import prepare as actual_prepare
    from formal_i2c_cold_interface import prepare_native as cold_prepare
    from formal_i2c_read_ready import prepare as ack_prepare
    from formal_i2c_first_nack import prepare as nack_prepare
    from formal_i2c_controller_window import prepare as window_prepare
    from formal_i2c_memory_refinement import boundary_text
    out=ROOT/'build/i2c_controller_composition';out.mkdir(parents=True,exist_ok=True)
    result=out/'review.json';result.unlink(missing_ok=True)
    banks={};bindings={}
    for name,flag in [
        ('phase4_i2c_cold_interface','conditional_native_first_byte_composition_accepted'),
        ('phase4_i2c_read_ready','native_read_wait_and_ack_ready_accepted'),
        ('phase4_i2c_first_nack','native_first_nack_accepted'),
        ('phase4_i2c_controller_response','controller_wire_delivery_accepted'),
        ('phase4_i2c_controller_window','controller_service_cut_accepted')]:
        banks[name],bindings[name]=accepted(name,flag)
    actual_dir=out/'actual';image,_=actual_prepare(actual_dir)
    actual=(actual_dir/'service.sv').read_text();mappings={};contexts={}
    for label,generator,bank,task in [
        ('cold',cold_prepare,'phase4_i2c_cold_interface','native_safety'),
        ('ack',ack_prepare,'phase4_i2c_read_ready','safety'),
        ('nack',nack_prepare,'phase4_i2c_first_nack','safety')]:
        folder=out/label;generator(folder)
        record=banks[bank]['proofs'][task]
        for n,h in record['generated_inputs_sha256'].items():
            if sha(folder/n)!=h:raise ValueError('Regenerated native snapshot differs: '+label+'/'+n)
        text=(folder/'service.sv').read_text();mappings[label]=mapping(actual,text)
        for n in ['trw_lane.v','memory_slots.hex','memory_regs.hex','memory_k.hex']:
            if sha(actual_dir/n)!=sha(folder/n):raise ValueError('Different native RTL/config: '+label+'/'+n)
        contexts[label]=sha(folder/'service.sv')
    window_dir=out/'window';window_prepare(window_dir)
    for n,h in banks['phase4_i2c_controller_window']['proofs']['safety']['generated_inputs_sha256'].items():
        if sha(window_dir/n)!=h:raise ValueError('Different service-window context: '+n)
    # The original cold miter compares this exact boundary with the native
    # prefix. Later response is disabled up to controller take. more_word is
    # never loaded when first_reply is false, since memory_request=first_reply.
    wire=(window_dir/'service.sv').read_text()
    if "wire more_response=1'b0;" not in wire:raise ValueError('Later reply admitted before cut endpoint')
    bridge=boundary_text(wire.replace("wire more_response=1'b0;",'(* anyseq *) reg more_response;'))
    if bridge not in (out/'cold/service.sv').read_text():raise ValueError('Different controller/cold comparison boundary')
    if 'if(bridge_wait) assert(bridge_age<=40);' not in (out/'cold/service.sv').read_text():raise ValueError('Missing actual native service bound')
    if 'assert(direction_age>=48 && input_gap>=2 && released[6]);' not in wire:raise ValueError('Missing extended wire readiness premise')
    if any(row[1]=='L1.O1' for row in image['connect']):raise ValueError('L1.O1 release no longer structural')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_controller_composition.py',
        'scripts/ci/phase4_i2c_cold_interface.py','scripts/formal_i2c_native_controller.py',
        'scripts/formal_i2c_cold_interface.py','scripts/formal_i2c_read_ready.py',
        'scripts/formal_i2c_first_nack.py','scripts/formal_i2c_controller_window.py',
        'scripts/formal_i2c_memory_refinement.py']}
    result.write_text(json.dumps(dict(prerequisites=bindings,decoder_source_sha256=sources,
        native_mappings=mappings,context_sha256=contexts,actual_context_sha256=sha(actual_dir/'service.sv'),
        native_return_bound_clocks=40,ready_marker_extra_clock=1,wire_service_observer_clocks=48,
        conditional_native_controller_take_composed=True,monolithic_native_induction_claimed=False,
        whole_i2c_accepted=False,phase4_gate_complete=False,
        scope='Conditional cold matching-read START/address/ACK/first FF/controller ACK or NACK consumed by actual compiled L1. Exact prefix boundary/RTL/config/SRAM/host/time/grant/RUN mapping plus proved absent-input/release/service-window and native waiting/ready-admission lemmas. No second wire byte, warm/repeated/write/recovery or complete compiler/L5b acceptance.'),indent=2)+'\n')
    print('Conditional actual-L1/controller take cut checked across five accepted proof banks; whole I2C remains separate')


if __name__=='__main__':main()
