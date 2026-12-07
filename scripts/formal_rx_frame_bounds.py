#!/usr/bin/env python3
"""Prove ordinary native RX framing widths under real restart/config coupling."""
import json
import shutil
from formal_channels import ROOT,sha
from formal_i2c_prefix_composition import configuration,replace_once
from formal_task_checkpoint import run_checkpoint

FIELDS=[('rxmode',2),('order',1),('idle',1),('autorearm',1),('rx_echo',1),('rx_edge',1),('ev_pin',1),('ev_edge',2),('ev_qual',2),('ev_reset',1),('period',24),('sampleofs',24),('presc',8),('nbits',4),('rx_nbits',5),('rx_nbits2',5)]
RTL=['trw_pin_rx.v','trw_defs.vh']


def prepare(folder,rx_source=None):
    folder.mkdir(parents=True,exist_ok=True)
    for name in RTL:shutil.copyfile(ROOT/'src'/name,folder/name)
    if rx_source is not None:shutil.copyfile(rx_source,folder/'trw_pin_rx.v')
    path=folder/'trw_pin_rx.v';text=path.read_text()
    text=replace_once(text,'    output wire        ovr_set\n',
        '    output wire        ovr_set,\n    output wire [4:0] formal_fc,formal_fc_b,formal_len,\n    output wire [15:0] formal_fw,formal_fw_b\n')
    text=replace_once(text,'    wire _unused =', '    assign formal_fc=fc;assign formal_fc_b=fc_b;assign formal_len=len;\n    assign formal_fw=fw;assign formal_fw_b=fw_b;\n    wire _unused =')
    path.write_text(text)
    width=sum(w for _,w in FIELDS);offset=0;connections=[]
    for name,w in FIELDS:
        connections.append(f'.{name}(cfg[{offset+w-1}:{offset}])');offset+=w
    port=',\n        '.join(connections)
    harness='''`include "trw_defs.vh"
module rx_frame_bounds(input wire clk);
    (* anyseq *) reg rst_n,restart,live;
    (* anyseq *) reg [@WIDTH@:0] cfg;
    (* anyseq *) reg [13:0] pins;
    (* anyseq *) reg [4:0] rxset_n;
    wire [4:0] fc,fc_b,len;
    wire [15:0] fw,fw_b,data;
    wire load,ovr;
    wire [1:0] tag;
    trw_pin_rx dut(.clk(clk),.rst_n(rst_n),.restart(restart),.live(live),
        @PORTS@,
        .a_in(pins[0]),.a_prev(pins[1]),.b_in(pins[2]),.b_rise(pins[3]),.b_fall(pins[4]),
        .c_in(pins[5]),.c_prev(pins[6]),.sel(pins[7]),.echo(pins[8]),
        .rxset(pins[9]),.rxset_n(rxset_n),.smp(pins[10]),.rx_free(pins[11]),
        .rx_load(load),.rx_tag(tag),.rx_data(data),.ovr_set(ovr),
        .formal_fc(fc),.formal_fc_b(fc_b),.formal_len(len),.formal_fw(fw),.formal_fw_b(fw_b));
    reg initialized=0,previous_reset=0,previous_restart=0;
    reg [@WIDTH@:0] previous_cfg;
    always @(posedge clk) begin
        if(!initialized) assume(!rst_n);
        initialized<=1;previous_reset<=rst_n;previous_restart<=restart;previous_cfg<=cfg;
        // Actual pin configuration changes are paired with restart. Permit
        // changes at either side of a restart/reset clearing edge.
        if(initialized && rst_n && previous_reset && !restart && !previous_restart)
            assume(cfg==previous_cfg);
        if(initialized) begin
            assert(fc<16 && !fw[15]);
            assert(fc_b<16 && !fw_b[15]);
            assert(len>=1 && len<=16);
            if(rst_n && !restart) assert(fc_b<len);
            assert((fw>>fc)==0);
            cover(load && tag==`TRW_TAG_DATA && data==16'hffff && cfg[2]==0);
            cover(load && tag==`TRW_TAG_DATA && data==16'hffff && cfg[2]==1);
        end
    end
endmodule
'''.replace('@WIDTH@',str(width-1)).replace('@PORTS@',port)
    (folder/'service.sv').write_text(harness)
    (folder/'proof.sby').write_text(configuration('rx_frame_bounds',RTL,[],24))


def main(rx_source=None):
    out=ROOT/('build/formal_rx_frame_bounds_candidate' if rx_source is not None else 'build/formal_rx_frame_bounds');out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    names=['src/trw_pin_rx.v','src/trw_defs.vh','src/trw_pin_cfg.v','src/trw_pin_unit.v','src/trw_chip.v',
        'scripts/formal_rx_frame_bounds.py','scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py','scripts/formal_task_runtime.py','scripts/formal_task_checkpoint.py']
    if rx_source is not None:names.append(str(rx_source.relative_to(ROOT)))
    stamp={name:sha(ROOT/name) for name in names};folder=out/'native';prepare(folder,rx_source)
    safety=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','abc pdr',timeout_seconds=900)
    cover=run_checkpoint('proof.sby',folder,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    controls={}
    for name,old,new in [('wrong_reset',"fw <= 16'h0000;  fc <= 5'd0;","fw <= 16'h8000;  fc <= 5'd0;"),
        ('length17',"(rx_nbits > 5'd16) ? 5'd16 : rx_nbits;","(rx_nbits > 5'd16) ? 5'd17 : rx_nbits;")]:
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        p=fault/'trw_pin_rx.v';p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 24').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if stamp!={name:sha(ROOT/name) for name in stamp}:raise ValueError('Changed RX bound inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=stamp,candidate=rx_source is not None,proofs=dict(safety=safety,reachable=cover),mutation_controls=controls,
        scope='Native ordinary RX all modes/length encodings/orders, arbitrary pins/sample/echo/SETN/control/free/restart/reset; configuration stable outside restart/reset clearing edges. Post-reset fc/fw bit15 bounds, actual all-ones 16-bit DATA covers in both orders. No waveform, whole unit/chip/protocol or gate closure theorem.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--rx-source',type=__import__('pathlib').Path)
    args=parser.parse_args();main(args.rx_source.resolve() if args.rx_source else None)
