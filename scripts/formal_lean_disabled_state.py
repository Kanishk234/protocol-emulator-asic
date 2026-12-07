#!/usr/bin/env python3
"""Prove reset-qualified carrier/PULSE state invariants in native FULL=0 TX."""
import json
import shutil
from formal_channels import ROOT,run,sha
from formal_i2c_prefix_composition import configuration,replace_once

RTL=['trw_pin_tx.v','trw_defs.vh']
WIDTHS=dict(ct=25,cph=1,pt=12,ps=8,pl_ph=1)
HARNESS='''`include "trw_defs.vh"
module lean_disabled_state(input wire clk);
    reg awake=0;
    always @(posedge clk) awake<=1;
    (* anyseq *) reg restart,live,order,idle,idle_next,lentok,preload,stretch;
    (* anyseq *) reg [2:0] mode;
    (* anyseq *) reg [1:0] edge_kind,tag;
    (* anyseq *) reg [23:0] period,carrier;
    (* anyseq *) reg [7:0] presc;
    (* anyseq *) reg [3:0] nbits;
    (* anyseq *) reg [11:0] s01,s02,s11,s12;
    (* anyseq *) reg s0f,s1f,carrier_active;
    (* anyseq *) reg a_in,rise,fall,selected,deselected,available;
    (* anyseq *) reg [15:0] data;
    wire take;
    wire [46:0] disabled_state;
    trw_pin_tx #(.FULL(0),.USE_LEVEL_CACHE(1),.FRAC(8)) native(
        .clk(clk),.rst_n(awake),.restart(restart),.live(live),.txmode(mode),
        .order(order),.idle(idle),.idle_next(idle_next),.tx_lentok(lentok),
        .tx_preload(preload),.stretch(stretch),.tx_edge(edge_kind),
        .period(period),.presc(presc),.nbits(nbits),
        .sym0_t1(s01),.sym0_first(s0f),.sym0_t2(s02),
        .sym1_t1(s11),.sym1_first(s1f),.sym1_t2(s12),
        .carrier(carrier),.carrier_active(carrier_active),.a_in(a_in),
        .b_rise(rise),.b_fall(fall),.sel(selected),.sel_fall(deselected),
        .tx_avail(available),.tx_tag(tag),.tx_data(data),.tx_take(take),
        .lvl(),.oe(),.echo(),.rxset(),.rxset_n(),.smp(),.lvl_next(),.late_set(),
        .formal_disabled(disabled_state));
    always @(posedge clk) if(awake) begin
        assert(disabled_state==0);
        cover(!restart && take && tag==`TRW_TAG_DATA && mode==`TRW_PCE_TXMODE_SHIFT);
        cover(!restart && take && tag==`TRW_TAG_CTRL && data==16'h3001 && mode==`TRW_PCE_TXMODE_CLKGEN);
    end
endmodule
'''


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for name in RTL:shutil.copyfile(ROOT/'src'/name,folder/name)
    path=folder/'trw_pin_tx.v';original=path.read_text()
    old='    output wire        late_set\n'
    new='    output wire        late_set,\n    output wire [46:0] formal_disabled\n'
    export='    assign formal_disabled={ct,cph,pt,ps,pl_ph};\n'
    observed=replace_once(original,old,new)
    observed=replace_once(observed,'    wire m_shift =',export+'    wire m_shift =')
    if replace_once(replace_once(observed,export,''),new,old)!=original:
        raise ValueError('Disabled-state observer changed native function')
    path.write_text(observed);(folder/'service.sv').write_text(HARNESS)
    (folder/'proof.sby').write_text(configuration('lean_disabled_state',RTL,[],16))


def main():
    out=ROOT/'build/formal_lean_disabled_state';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    names=['src/'+p for p in RTL]+['scripts/formal_lean_disabled_state.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py']
    before={n:sha(ROOT/n) for n in names}
    native=out/'native';prepare(native)
    proofs={task:run('proof.sby',native,task,out/task,'PASS',engine)
        for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    changes={
        'bad_reset':("ct <= 25'd0;", "ct <= 25'd1;"),
        'enable_carrier':('wire car_on = (FULL != 0) && carrier_active;', 'wire car_on = carrier_active;'),
        'enable_pulse':('wire m_pulse = (FULL != 0) && (txmode == `TRW_PCE_TXMODE_PULSE);',
                        'wire m_pulse = (txmode == `TRW_PCE_TXMODE_PULSE);')}
    controls={}
    for name,(old,new) in changes.items():
        folder=out/(name+'-source');prepare(folder)
        path=folder/'trw_pin_tx.v'
        if name=='bad_reset':
            old="pt <= 12'd0;  ps <= 8'd0;  pl_ph <= 1'b0;  ct <= 25'd0;"
            new="pt <= 12'd0;  ps <= 8'd0;  pl_ph <= 1'b0;  ct <= 25'd1;"
        path.write_text(replace_once(path.read_text(),old,new))
        cfg=folder/'proof.sby';s=cfg.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 16').replace('proof: abc pdr','proof: smtbmc z3');cfg.write_text(s)
        controls[name]=run('proof.sby',folder,'safety',out/name,'FAIL','smtbmc z3')
    if before!={n:sha(ROOT/n) for n in names}:raise ValueError('Disabled-state sources changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,parameters=dict(FULL=0,USE_LEVEL_CACHE=1,FRAC=8),
        proved_zero_state_widths=WIDTHS,proofs=proofs,mutation_controls=controls,native_functional_text_unchanged=True,
        scope='After the first synchronous reset, native lean TX carrier/PULSE state remains zero for arbitrary configuration, restarts, tokens, live and pins. No invariant for shared timers, FULL=1 or whole-chip/per-instance coverage.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
