"""The write harness retains native L1 and checks the shadow-memory restriction."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_first_cached_reply import prepare as cached
from formal_i2c_write_byte import prepare,narrow_mask_control


def test_write_preserves_native_lane_and_asserts_memory_restrictions(tmp_path):
    a=tmp_path/'cached';b=tmp_path/'write';cached(a);prepare(b)
    original=(a/'service.sv').read_text()
    native=original[original.index('    reg [`TRW_SLOT_BITS-1:0] memory_image'):original.index('    reg prior_active=0;')]
    native=native.replace('.my_slot(tnow[1:0]==1)', '.my_slot(rotation==1)').replace(
        '.dbg_rpc(),.dbg_rir_valid()', '.dbg_rpc(debug_rpc),.dbg_rir_valid(debug_rir_valid)')
    text=(b/'service.sv').read_text()
    assert text.count(native)==1
    for name in ['trw_lane.v','trw_alu.v','memory_slots.hex','memory_regs.hex','memory_k.hex']:
        assert (a/name).read_bytes()==(b/name).read_bytes()
    assert 'assume(' not in text
    assert 'assert(memory_we==(accesses==6));' in text
    assert 'assert(memory_wdata=={8\'d0,write_byte} && !written);' in text
    assert "assert(memory_addr==9'd32+{1'b0,next_pointer});" in text
    assert "cover(cover_endpoint && queued_write && pointer==7" in text
    assert "cover(cover_endpoint && queued_write && pointer==6" in text


def test_only_mask_control_adds_legal_counterexample_restriction(tmp_path):
    prepare(tmp_path)
    original=(tmp_path/'service.sv').read_text()
    text=narrow_mask_control(original)
    assert 'assume(' not in original
    assert text.replace("    always @* assume(pointer==8'd6 && write_byte==8'ha5 && publish);\n",'')==original
