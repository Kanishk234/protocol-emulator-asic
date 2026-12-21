"""Check START and address reception with arbitrary legal controller pauses."""

import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_read_command_slack.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Address-prefix proof sources changed')
    base = ROOT / 'build/formal-i2c-read-command-slack/native'
    if not (base / 'service.sv').exists():
        from formal_i2c_read_command_slack import main as prepare
        prepare()
    if snapshot_manifest(dump_config('proof.sby', base, 'safety'), base) != (
        receipt['proofs']['safety']['generated_inputs_sha256']
    ):
        raise ValueError('Native pin source snapshot changed')

    out = ROOT / 'build/formal-i2c-wire-address-prefix'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    service = native / 'service.sv'
    original = service.read_text()
    controller = '''
    (* anyconst *) reg [7:0] address;
    (* anyseq *) reg advance;
    reg [2:0] phase=0;
    reg [4:0] age=0;
    reg [3:0] index=0;
    wire tx_out,tx_oe,tx_take;
    wire raw_scl=phase!=2 && phase!=4;
    // Change data on the second low clock, after the falling SCL edge.
    wire prior_bit=index==0 ? 1'b0 : address[8-index];
    wire controller_sda=phase==0 || (phase==2 && age==0 && prior_bit)
                        || ((phase==3 || phase==2 && age!=0) && address[7-index])
                        || (phase==4 && address[0]);
    wire raw_sda=controller_sda && !(tx_oe && !tx_out);
    always @(posedge clk) if (running) begin
        if (age!=31) age<=age+1'b1;
        case (phase)
            0: if (age>=5 && advance) begin phase<=1; age<=0; end
            1: if (age>=5 && advance) begin phase<=2; age<=0; end
            2: if (age>=24 && advance) begin phase<=3; age<=0; end
            3: if (age>=12 && advance) begin
                age<=0;
                if (index==7) phase<=4;
                else begin index<=index+1'b1; phase<=2; end
            end
        endcase
    end
'''
    native_pin = original[original.index('    wire [1:0] synced;'):
                          original.index('    reg [4:0] previous_sda')]
    native_pin = replace_once(native_pin, '.tx_avail(offered)', ".tx_avail(1'b0)")
    native_pin = replace_once(native_pin, ".tx_data({8'h70,payload})", ".tx_data(16'd0)")
    monitor = '''
    reg past_sda=1, past_scl=1, past_seq=0;
    reg [1:0] received=0;
    always @(posedge clk) begin
        past_sda<=raw_sda;
        past_scl<=raw_scl;
        past_seq<=seq;
        if (running) begin
            assert(!tx_oe && !tx_take && !overrun && !late);
            if (raw_scl && past_scl && raw_sda!=past_sda)
                assert(phase==1 && age==0 && !raw_sda);
            if (phase==3) assert(raw_sda==address[7-index]);
            if (seq!=past_seq) begin
                assert(valid && received<2);
                if (received==0)
                    assert(token[17:15]=={`TRW_TAG_EVENT,1'b0} && phase==1);
                else
                    assert(index==7 && phase==3 && token=={`TRW_TAG_DATA,8'd0,address});
                received<=received+1'b1;
            end
            if (phase==4) assert(received==2);
        end
        cover(phase==4 && address==8'ha1);
        cover(phase==4 && address==8'h00);
    end
endmodule
'''
    service.write_text(original[:original.index('    (* anyconst *)')] +
                       controller + native_pin + monitor)
    result = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                            'PASS', 'abc pdr', timeout_seconds=180)
    witness = out / 'witness'
    shutil.copytree(native, witness, dirs_exist_ok=True)
    service = witness / 'service.sv'
    service.write_text(replace_once(service.read_text(),
                                    '(* anyseq *) reg advance;', "wire advance=1'b1;"))
    config = witness / 'proof.sby'
    config.write_text(replace_once(config.read_text(), 'cover: skip 345', 'cover: skip 300'))
    cover = run_checkpoint('proof.sby', witness, 'reachable', out / 'reachable',
                           'PASS', 'smtbmc z3', timeout_seconds=90)
    if len(cover['cover_steps']) != 2:
        raise ValueError('Missing symbolic address endpoint witnesses')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=dict(safety=result, reachable=cover),
        phase4_gate_complete=False,
        scope='Native U0 raw START and one symbolic address with arbitrary phase waits, '
              'at least 25 low and 13 high clocks, selection held, TX offers absent, '
              'and immediately drained RX producer. Ends before the target ACK.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
