#!/usr/bin/env python3
"""Compose compiled SPI payload service with native token delivery and MISO TX.

One host byte, at most one competing receive EVENT, continuously selected target.
This closes the service-to-TX boundary; arbitrary transactions remain separate.
"""
import json
import argparse
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT,run,sha
from formal_protocol_service import HARNESS
from formal_i2c_ack_hold import HARNESS as ACK_HARNESS

sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S

DRIVER='''
    localparam [`TRW_PC_BITS-1:0] CFG=@CFG@;
    wire tx_available,tx_take,tx_last;
    wire [17:0] tx_word;
    trw_chan_port #(.N(1)) tx_port(.clk(clk),.rst_n(rst_n),.cfg_we(boot==1),
        .cfg_en(1'b1),.cfg_tap(1'b0),.cfg_sel(4'd0),.cfg_accept(4'b1111),
        .clr_dropped(1'b0),.src_valid(valid[0]),.src_seq(seq[0]),.src_load(loads[0]),
        .src_tok(tokens[17:0]),.take(tx_take),.avail(tx_available),.head(tx_word),
        .en(),.tap(),.sel(),.accept(),.blocking(),.last_seq(tx_last),.dropped());
    (* anyseq *) reg advance;
    reg [1:0] phase=0;
    reg [7:0] sample_age=0;
    reg [3:0] samples=0;
    wire scl=phase==1;
    wire synced_scl;
    reg previous_scl=0;
    trw_sync #(.W(1)) sync_scl(.clk(clk),.d(scl),.q(synced_scl));
    always @(posedge clk) previous_scl<=synced_scl;
    wire rise=synced_scl&&!previous_scl;
    wire fall=!synced_scl&&previous_scl;
    wire level,oe,late;
@TX@
    always @(posedge clk) begin
        if(!running) begin phase<=0;sample_age<=0;samples<=0;end
        else begin
            assert(!late);
            if(sample_age!=255) sample_age<=sample_age+1'b1;
            // HOST_IN publishes in clock 2. First sample is at least eight
            // clocks later; subsequent high/low phases last >= two clocks.
            if(phase!=3 && advance && sample_age>=(phase==0?10:1)) begin
                sample_age<=0;
                if(phase==0 || phase==2) begin
                    assert(oe);
                    assert(samples<8);
                    assert(level==value[7-samples]);
                    samples<=samples+1'b1;
                    phase<=1;
                end else phase<=samples==8?3:2;
            end
            cover(phase==3 && samples==8 && value==8'hA5 && competition);
            cover(phase==3 && samples==8 && value==8'h5A && !competition);
        end
    end
'''


def main(words=1):
    out=ROOT/('build/formal_spi_program_burst' if words==2 else 'build/formal_spi_program');out.mkdir(parents=True,exist_ok=True)
    rtl=['trw_lane.v','trw_alu.v','trw_chan_prod.v','trw_chan_port.v',
         'trw_pin_tx.v','trw_sync.v','trw_defs.vh','trw_assert.vh']
    inputs=['src/'+p for p in rtl]+['programs/spi_target.trw','tools/tripwire_spec.py',
        'spec/tripwire.yaml','scripts/formal_channels.py','scripts/formal_spi_program.py',
        'scripts/formal_protocol_service.py','scripts/formal_i2c_ack_hold.py']
    if words==2:inputs.append('formal/props/spi_burst_schedule.sv')
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    image,report=compile_file(str(ROOT/'programs/spi_target.trw'));lane=image['lanes']['L0']
    if image['connect']!=[['L0.I0','U0.rx','blocking',15],
        ['L0.I1','HOST_IN','blocking',15],['U1.tx','L0.O0','blocking',15],
        ['HOST_OUT','L0.O1','blocking',15]]:
        raise ValueError('Review changed SPI program routing')
    pin=image['pins']['U1']
    if any(pin.get(k)!=v for k,v in dict(txmode='shift',tx_edge='rise',order='msb',
        tx_preload=True,tx_lentok=True,idle=1).items()):
        raise ValueError('Review changed SPI transmitter configuration')
    cfg=sum(int(w,16) << (16*n) for n,w in enumerate(image['pin_regs']['U1']))
    for field in ['carrier','stretch']:
        bit,width,_=S.PIN_CFG_FIELDS[field]
        if cfg >> bit & ((1<<width)-1):raise ValueError('Review changed SPI TX premises')
    if lane['k']!=[0x7000,0,0,0] or image['routines']:
        raise ValueError('Review changed compiled SPI service image')
    start=ACK_HARNESS.index('    trw_pin_tx #(')
    end=ACK_HARNESS.index('    );',start)+len('    );')
    tx=ACK_HARNESS[start:end]
    replacements=[('FULL(1)','FULL(0)'),('.tx_avail(command_available)','.tx_avail(tx_available)'),
        ('.tx_tag(`TRW_TAG_DATA)','.tx_tag(tx_word[17:16])'),
        ('.tx_data({15\'d0,!ack})','.tx_data(tx_word[15:0])'),('.tx_take(take)','.tx_take(tx_take)')]
    for old,new in replacements:
        if tx.count(old)!=1:raise ValueError('Changed TX composition anchor: '+old)
        tx=tx.replace(old,new)
    source=HARNESS.replace('module protocol_service','module spi_program')
    if words==2:
        source=source.replace('reg [7:0] value;', 'reg [15:0] value;')
        source=source.replace('reg [5:0] clock=0;', 'reg [3:0] clock=0;').replace('clock!=63','clock!=15')
        source=source[:source.index('    reg tracking=0')]+"""
    reg [1:0] delivered=0;
    reg previous_seq=0;
    always @(posedge clk) if(running) begin
        assert(!mem_en);
        if(publish!=0) assert((producer_free & publish)==publish);
        previous_seq<=seq[0];
        if(valid[0] && seq[0]!=previous_seq) begin
            assert(delivered<2);
            assert(tokens[17:0]=={`TRW_TAG_DATA,4'h7,4'd0,
                (delivered==0 ? value[15:8] : value[7:0])});
            delivered<=delivered+1'b1;
        end
    end
endmodule
"""

    values=dict(PUBLISH='{clock==2,competition && clock==2}',
        TOKENS="{{`TRW_TAG_DATA,8'd0,value},{`TRW_TAG_EVENT,16'd0}}",STATE="16'd0",
        WANT="1'b1",START='available[1]',BOUND='3',
        EXPECTED="(16'h7000 | {8'd0,value})",TARGET="1'b1",ENTRY='',COVERS='')

    if words==2:
        values['PUBLISH']="{(clock==2 || clock==12),competition && clock==2}"
        values['TOKENS']="{{`TRW_TAG_DATA,8'd0,(clock==2 ? value[15:8] : value[7:0])},{`TRW_TAG_EVENT,16'd0}}"
    for key,value in values.items():source=source.replace('@'+key+'@',value)
    anchor=".out_all_taken(2'b11)"
    if source.count(anchor)!=1:raise ValueError('Changed native output boundary')
    source=source.replace(anchor,".out_all_taken({1'b1,tx_last==seq[0]})")
    driver=DRIVER.replace('@CFG@',f"352'h{cfg:088x}").replace('@TX@',tx)
    if words==2:
        driver=(driver.replace('reg [3:0] samples=0;', 'reg [4:0] samples=0;')
            .replace('samples<8','samples<16').replace('samples==8','samples==16')
            .replace('value[7-samples]','value[15-samples]')
            .replace("value==8'hA5", "value==16'hA55A")
            .replace("value==8'h5A", "value==16'h5AA5")
            .replace('reg [7:0] sample_age=0;', 'reg [3:0] sample_age=0;')
            .replace('sample_age!=255','sample_age!=15'))
        driver=driver.replace('    wire scl=phase==1;',
            '    wire scl=phase==1;\n    wire [7:0] expected_byte=samples<8 ? value[15:8] : value[7:0];')
        driver=driver.replace('assert(level==value[15-samples]);',
            'assert(level==expected_byte[7-samples[2:0]]);')
        driver=driver.replace('            assert(!late);', '''            assert(!late);
            assert(samples<=16);
            if(phase==0) assert(samples==0);
            if(phase==1) assert(samples>=1);
            if(phase==2) assert(samples>=1 && samples<=15);
            if(phase==3) assert(samples==16);''')

    if source.count('endmodule')!=1:raise ValueError('Changed compiled-lane harness boundary')
    source=source.replace('endmodule',driver+'\nendmodule')
    native=out/'native';native.mkdir(exist_ok=True)
    for name in rtl:shutil.copyfile(ROOT/'src'/name,native/name)
    (native/'program.sv').write_text(source)
    slot_words=[int(w,0) for w in lane['slots']]+[0]*(12-len(lane['slots']))
    for file,word_values,width in [('slots',slot_words,14),('regs',lane['regs'],4),('k',lane['k'],4)]:
        (native/(file+'.hex')).write_text(''.join(f'{w:0{width}x}\n' for w in word_values))
    config='''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 64
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. trw_lane.v trw_alu.v trw_chan_prod.v trw_chan_port.v trw_pin_tx.v trw_sync.v program.sv
prep -top spi_program -flatten
techmap
opt -fast
setundef -anyseq
[files]
'''+ '\n'.join(rtl)+'\nprogram.sv\nslots.hex\nregs.hex\nk.hex\n'
    if words==2:config=config.replace('cover: depth 64','cover: depth 100')
    (native/'proof.sby').write_text(config)
    results={}
    if words==2:
        schedule=out/'schedule';schedule.mkdir(exist_ok=True)
        shutil.copyfile(ROOT/'formal/props/spi_burst_schedule.sv',schedule/'schedule.sv')
        schedule_config='''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 20
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv schedule.sv
prep -top spi_burst_schedule
[files]
schedule.sv
'''
        (schedule/'schedule.sby').write_text(schedule_config)
        for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
            results['schedule_'+task]=run('schedule.sby',schedule,task,out/('schedule-'+task),'PASS',engine)
        fault=schedule/'fault';fault.mkdir(exist_ok=True)
        text=(schedule/'schedule.sv').read_text()
        (fault/'schedule.sv').write_text(text.replace('reg [3:0] reduced_clock = 0;',
            'reg [1:0] reduced_clock = 0;').replace('reduced_clock != 15','reduced_clock != 3'))
        (fault/'schedule.sby').write_text(schedule_config.replace('proof: mode prove',
            'proof: mode bmc\nproof: depth 20').replace('proof: abc pdr','proof: smtbmc z3'))
        results['schedule_fault']=run('schedule.sby',fault,'safety',out/'schedule-control','FAIL','smtbmc z3')
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        results[task]=run('proof.sby',native,task,out/task,'PASS',engine)
    fault=out/'wrong_bit';fault.mkdir(exist_ok=True)
    for name in rtl+['program.sv','slots.hex','regs.hex','k.hex']:
        shutil.copyfile(native/name,fault/name)
    p=fault/'trw_pin_tx.v';s=p.read_text();anchor='wire        bit_o = sreg[bi];'
    if s.count(anchor)!=1:raise ValueError('Changed bit fault anchor')
    p.write_text(s.replace(anchor,'wire        bit_o = !sreg[bi];'))
    control=('[tasks]\nsafety\n[options]\nmode bmc\ndepth 64\n[engines]\nsmtbmc z3\n[script]'+
             config.split('[script]',1)[1])
    (fault/'proof.sby').write_text(control)
    results['wrong_bit']=run('proof.sby',fault,'safety',out/'control','FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('SPI composition source changed')
    scope_override=('Two host bytes publish at running clocks 2 and 12, with at most one '
        'competing RX EVENT at clock 2. Native compiled lane/input/output/TX/SCK '
        'composition checks all 16 external MISO sample bits. Continuously selected, '
        'HOST_OUT ready; first sample >=8 clocks after first HOST_IN publication, '
        'high/low phases >=2 clocks. No arbitrary-length/CS/owner/analog claim.'
        if words==2 else None)
    result=dict(source_sha256=before,results=results,
        words=words,compiler_report=report,pin_registers=image['pin_regs']['U1'],scope='Compiled SPI L0 '
        'plus native input producers/ports, native output consumer and native U1 TX/SCK '
        'synchronizer. One host byte, at most one competing RX EVENT, ready HOST_OUT, '
        'continuously selected target. First external sample >=8 clocks after HOST_IN '
        'publishes, SCK high/low >=2 clocks. Arbitrary transactions, physical host SPI, '
        'full routing/select/owner logic and analog pad timing remain separate.',
        phase4_gate_complete=False)
    if scope_override:result['scope']=scope_override
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--words',type=int,choices=[1,2],default=1)
    main(parser.parse_args().words)
