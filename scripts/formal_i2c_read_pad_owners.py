#!/usr/bin/env python3
"""Extend the accepted cold first-byte graph through native four-unit owners."""
import json
import shutil
from formal_channels import ROOT,sha
from formal_i2c_first_read_byte import prepare as cold_byte
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def prepare(folder):
    image,report=cold_byte(folder)
    if image['own']!=[[16,0],[15,1]]:raise ValueError('Changed compiled owner map')
    text=(folder/'service.sv').read_text()
    text=replace_once(text,'(* keep *) wire target_low=target_oe && !target_out;',
        '(* keep *) wire target_low=mux_oe[8] && !mux_out[8];')
    text=replace_once(text,'    // uo7 is direct driven feedback. Static ownership is checked by the runner;\n    // this harness does not instantiate the pad owner mux.\n    wire [23:0] pads={6\'d0,synced,guard_level,15\'d0};', '''    // Actual static owner writes occur before native lane execution. Other
    // units may drive arbitrary pins/levels/OEs, including the owned pins.
    wire [15:0] mux_out,mux_oe;
    wire [47:0] mux_owners;
    (* anyseq *) reg [1:0] other_a_out,other_a_oe;
    (* anyseq *) reg [3:0] other_n_out,other_n_oe;
    (* anyseq *) reg [9:0] other_pin_a;
    (* anyseq *) reg [19:0] other_pin_n;
    wire owner_write=boot==4 || boot==5;
    trw_pins #(.NU(4)) owners(.clk(clk),.rst_n(rst_n),
        .own_we(owner_write),.own_waddr(boot==4 ? 4'd8 : 4'd7),
        .own_wdata(boot==4 ? 3'd0 : 3'd1),.own_raddr(4'd8),.own_q(),
        .a_out({other_a_out,guard_level,target_out}),
        .a_oe({other_a_oe,guard_oe,target_oe}),
        .n_out(other_n_out),.n_oe(other_n_oe),
        .pin_a({other_pin_a,5'd15,5'd16}),.pin_n(other_pin_n),
        .pad_out(mux_out),.pad_oe(mux_oe),.observed_owners(mux_owners));
    localparam [47:0] EXPECTED_OWNERS=({16{3'd7}} & ~(48'h7<<24) & ~(48'h7<<21)) | (48'h1<<21);
    always @(posedge clk) if(active) begin
        assert(mux_owners==EXPECTED_OWNERS);
        assert(mux_out[8]==target_out && mux_oe[8]==target_oe);
        assert(mux_out[7]==guard_level && mux_oe[7]==guard_oe);
    end
    wire guard_pad=mux_out[7] && mux_oe[7];
    wire [23:0] pads={6'd0,synced,guard_pad,15'd0};''')
    (folder/'service.sv').write_text(text)
    native=(ROOT/'src/trw_pins.v').read_text()
    native=replace_once(native,'    output wire [2:0]    own_q,','    output wire [2:0]    own_q,\n    output wire [47:0] observed_owners,')
    native=replace_once(native,'    reg [47:0] own;','    reg [47:0] own;\n    assign observed_owners=own;')
    (folder/'trw_pins.v').write_text(native)
    config=(folder/'proof.sby').read_text().replace(' trw_sync.v',' trw_pins.v trw_sync.v')
    config=replace_once(config,'[files]\n','[files]\ntrw_pins.v\n')
    (folder/'proof.sby').write_text(config)
    return image,report


def main():
    out=ROOT/'build/formal_i2c_read_pad_owners';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    receipt=ROOT/'docs/reports/phase4_i2c_first_read_byte.json';accepted=json.loads(receipt.read_text())
    names=set(accepted['source_sha256'])|{'scripts/formal_i2c_read_pad_owners.py','docs/reports/phase4_i2c_first_read_byte.json','src/trw_pins.v'}
    stamp={name:sha(ROOT/name) for name in sorted(names)}
    for name,digest in accepted['source_sha256'].items():
        if stamp[name]!=digest:raise ValueError('Changed accepted cold-byte dependency')
    folder=out/'native';image,report=prepare(folder)
    safety=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=900,require_induction=True)
    # One read completion cover supplements symbolic safety. The previously
    # accepted byte receipt separately supplies write/nonmatch native covers.
    cover=out/'cover-source';shutil.copytree(folder,cover,dirs_exist_ok=True)
    path=cover/'service.sv';text=path.read_text()
    text=replace_once(text,'(* anyconst *) reg [7:0] address;',"wire [7:0] address=8'ha1;")
    goals=[line for line in text.splitlines() if line.strip().startswith('cover(done')]
    if len(goals)!=3:raise ValueError('Changed byte cover goals')
    text='\n'.join(line for line in text.splitlines() if line not in goals or line.strip().startswith('cover(done && is_read'))+'\n'
    path.write_text(text)
    reachable=run_checkpoint('proof.sby',cover,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    fault=out/'stolen_owner-source';shutil.copytree(folder,fault,dirs_exist_ok=True)
    path=fault/'service.sv';path.write_text(replace_once(path.read_text(),".own_wdata(boot==4 ? 3'd0 : 3'd1)",".own_wdata(boot==4 ? 3'd2 : 3'd1)"))
    path=fault/'proof.sby';path.write_text(replace_once(path.read_text(),'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 32'))
    control=run_checkpoint('proof.sby',fault,'safety',out/'stolen_owner','FAIL','smtbmc z3',timeout_seconds=900)
    if stamp!={name:sha(ROOT/name) for name in stamp}:raise ValueError('Changed owner proof inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=stamp,proofs=dict(safety=safety,reachable=reachable),mutation_controls=dict(stolen_owner=control),safety_kind='unbounded k-induction',
        scope='Accepted cold native I2C START/address ACK and first cached FF read byte now routed through actual trw_pins NU=4 for SDA and internal guard feedback. Compiled static owner map programmed before execution; other-unit outputs/selectors symbolic. Same cold-L1 reduction/timing/static configuration, stops before controller ACK/NACK; no later SRAM/queued/warm/repeated/recovery or whole I2C theorem.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
