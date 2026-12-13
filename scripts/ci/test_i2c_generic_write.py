"""Generalized stimuli must retain the original native graph and all oracles."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_generic_write import prepare,HEADER
from formal_i2c_write_transaction import prepare as original


def test_generic_write_retains_original_oracles_and_native_inputs(tmp_path):
    old,new=tmp_path/'fixed',tmp_path/'generic'
    assert original(old)==prepare(new)
    text=(new/'service.sv').read_text()
    header=HEADER.replace('@PAYLOADS@','(* anyconst *) reg [7:0] write_pointer,write_data;')
    assert text.count('assert(')==(old/'service.sv').read_text().count('assert(')+1
    text=text.replace(header+'\n','',1)
    for generic,fixed in [('{write_pointer,write_data}',"16'h07a5"),("{8'd0,write_data}","16'ha5"),
                          ("{8'd0,write_pointer}","16'h07"),('write_pointer',"8'h07"),('write_data',"8'ha5"),
                          ('memory_addr==write_address','memory_addr==39'),('memory_addr==write_next_address','memory_addr==32'),
                          ('write_final_regs',"64'h00f8000000ff0000")]:text=text.replace(generic,fixed)
    text=text.replace("wire advance=1'b1;",'(* anyseq *) reg advance;',1)
    assert text==(old/'service.sv').read_text()
    for p in old.iterdir():
        if p.is_file() and p.name not in ['service.sv','proof.sby']:assert p.read_bytes()==(new/p.name).read_bytes()
    assert (new/'proof.sby').read_text()==(old/'proof.sby').read_text().replace('proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 650',1)
