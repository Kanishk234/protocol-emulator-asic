#!/usr/bin/env python3
"""Compose native ACK TX, raw open-drain feedback and receive framing.

Selected, immediately drained U0; one response command within the declared
window after each byte. Lane/guard/memory delivery remains separate.
"""
import json
from formal_channels import ROOT, run, sha
from formal_i2c_prefix_composition import replace_once
from formal_i2c_wire_rx import RTL, prepare


def observe_frame(folder):
    """Add only read-only observation ports to scratch copies of native RTL."""
    transforms = {
        'trw_pin_rx.v': [
            ('    output wire        ovr_set\n',
             '    output wire        ovr_set,\n    output wire [22:0] formal_frame\n'),
            ('    wire m_srx =', '    assign formal_frame = {ftaint,fph,fc,fw};\n    wire m_srx ='),
        ],
        'trw_pin_tx.v': [
            ('    output wire        late_set\n',
             '    output wire        late_set,\n    output wire [29:0] formal_tx\n'),
            ('    wire m_shift =',
             '    assign formal_tx = {lk_ret,rem,bi,sreg,lk_pre,rxset,smp,echo};\n    wire m_shift ='),
        ],
        'trw_pin_unit.v': [
            ('    input  wire                    clr_overrun\n',
             '    input  wire                    clr_overrun,\n    output wire [22:0] formal_frame,\n    output wire [29:0] formal_tx\n'),
            ('.rx_data (data_h), .ovr_set (ovr_h)',
             '.rx_data (data_h), .ovr_set (ovr_h), .formal_frame(formal_frame)'),
            ('.smp (smp), .late_set (late_t)',
             '.smp (smp), .late_set (late_t), .formal_tx(formal_tx)'),
        ],
    }
    for name, edits in transforms.items():
        path = folder / name
        original = path.read_text()
        text = original
        for old, new in edits:
            text = replace_once(text, old, new)
        restored = text
        for old, new in reversed(edits):
            restored = replace_once(restored, new, old)
        if restored != original:
            raise ValueError('Observation changed native functional text')
        path.write_text(text)


def generate(folder):
    registers = prepare(folder)
    observe_frame(folder)
    path = folder / 'service.sv'
    text = path.read_text()
    changes = [
        ('module i2c_wire_rx(', 'module i2c_ack_rx('),
        ('(* anyconst *) reg ack_bit;', '''(* anyconst *) reg [1:0] ack_bits;
    (* anyconst *) reg [3:0] first_delay, second_delay;
    wire [3:0] command_delay = bit_index <= 8 ? first_delay : second_delay;
    always @(posedge clk) begin
        assume(first_delay >= 3 && first_delay <= 9);
        assume(second_delay >= 3 && second_delay <= 9);
    end'''),
        ('reg [1:0] age = 0;', 'reg [3:0] age = 0;'),
        ('wire data_bit =', '''wire ack_slot = bit_index == 8 || bit_index == 17;
    wire after_byte = bit_index == 7 || bit_index == 16;
    // Receive framing is checked for a broader timing family than signoff's
    // protocol profiles. Only the byte-ending high phase must admit delivery.
    wire [3:0] phase_limit = phase == 3 && after_byte ? 12 : 3;
    wire response_ack = bit_index <= 8 ? ack_bits[0] : ack_bits[1];
    wire [22:0] observed_frame;
    wire [29:0] observed_tx;
    wire target_out, target_oe, command_take;
    wire target_low = target_oe && !target_out;
    wire data_bit ='''),
        ('bit_index == 8 ? ack_bit : bit_index < 17 ?', 'bit_index == 8 ? 1\'b1 : bit_index < 17 ?'),
        ('second_byte[7-(bit_index-9)] : ack_bit;', "second_byte[7-(bit_index-9)] : 1'b1;"),
        ('wire raw_sda =', 'wire master_sda ='),
        ("phase == 2 || phase == 3 ? data_bit : 1'b0;", "phase == 2 || phase == 3 ? data_bit : 1'b0;\n    wire raw_sda = master_sda && !target_low;"),
        ("if (age != 3) age <= age + 1'b1;", "if (age < phase_limit) age <= age + 1'b1;"),
        ('if (advance && age == 3 && phase != 6)', 'if (advance && age >= phase_limit && phase != 6)'),
        ('.tx_avail(1\'b0), .tx_tag(2\'d0), .tx_data(16\'d0), .tx_take(),',
         ".tx_avail(command_available), .tx_tag(`TRW_TAG_DATA), .tx_data({15'd0,!response_ack}), .tx_take(command_take),"),
        ('.a_out(), .a_oe(), .n_out(), .n_oe(),', '.a_out(target_out), .a_oe(target_oe), .n_out(), .n_oe(),'),
        (".clr_late(1'b0), .clr_overrun(1'b0)",
         ".clr_late(1'b0), .clr_overrun(1'b0), .formal_frame(observed_frame), .formal_tx(observed_tx)"),
        ('    reg [7:0] assembled = 0;', '''    reg [7:0] assembled = 0;
    reg [21:0] monitor_frame1 = 0, monitor_frame2 = 0;
    always @(posedge clk) begin
        monitor_frame1 <= {ack_phase,1'b0,count,8'd0,assembled};
        monitor_frame2 <= monitor_frame1;
        if (running) begin
            assert(phase <= 6 && bit_index <= 17);
            assert(age <= phase_limit);
            if (phase <= 1) assert(bit_index == 0);
            if (phase >= 4) assert(bit_index == 17);
            if (phase <= 1 || phase == 4) assert(count == 0 && assembled == 0 && !ack_phase);
            if (phase == 5) assert(count == (age == 0 ? 0 : 1) && assembled == 0 && !ack_phase);
            if (phase == 6) assert(count == (age == 0 ? 1 : 0) && assembled == 0 && !ack_phase);
            if (phase == 2 || (phase == 3 && age == 0)) begin
                assert(ack_phase == ack_slot);
                assert(count == (ack_slot ? 0 : bit_index < 9 ? bit_index : bit_index-9));
            end
            if (phase == 3 && age != 0) begin
                assert(ack_phase == after_byte);
                assert(count == (ack_slot || after_byte ? 0 : bit_index < 9 ? bit_index+1 : bit_index-8));
            end
            assert(count <= 7);
            assert((assembled >> count) == 0);
            if (ack_phase) assert(count == 0 && assembled == 0);
            assert(!observed_frame[22]);
            assert(observed_tx[28:24] <= 1);
            if (observed_tx[28:24] != 0) begin
                assert(observed_tx[23:20] == 0);
                assert((phase == 3 && after_byte) || (phase == 2 && ack_slot));
                assert(!observed_tx[29] && !observed_tx[0]);
            end
            assert(observed_tx[19:4] <= 1);
            assert(observed_tx[3:1] == 0);
            assert(observed_tx[0] == observed_tx[29]);
            assert(target_low == (observed_tx[0] && !observed_tx[4]));
            if (command_take) assert(!observed_tx[0]);
            if (observed_tx[28:24] != 0 || (ack_slot && observed_tx[0]))
                assert(observed_tx[4] == !response_ack);
            if (phase == 3) assert(observed_tx[0] == ack_slot);
            if (phase <= 1 || (phase == 2 && !ack_slot && age >= 3))
                assert(!observed_tx[0]);
            if (phase == 2 && ack_slot && age >= 3) assert(observed_tx[0]);
            if ((phase == 4 && age >= 3) || phase >= 5) assert(!observed_tx[0]);
            if (phase == 2 && ack_slot && age < 3) assert(observed_tx[28:24] == 1);
            if (command_pending) begin
                assert(phase == 3 && after_byte);
                assert(command_age == age);
            end
            if (phase == 3 && after_byte && age != 0)
                assert(command_pending || observed_tx[28:24] == 1);
            if (phase == 3 && after_byte && age >= 10)
                assert(observed_tx[28:24] == 1);
            assert(observed_frame[21] == monitor_frame2[21]);
            assert(observed_frame[20:16] == monitor_frame2[20:16]);
            assert(observed_frame[15:0] == monitor_frame2[15:0]);
        end
    end'''),
        ('wire publish = running && (delimiter || complete_word);',
         'wire publish = running && (delimiter || (complete_word && !ack_phase));'),
        ('cover(accepted == 6 && first_byte == 8\'hA0 && second_byte == 8\'h5A);',
         "cover(accepted == 4 && first_byte == 8'hA0 && second_byte == 8'h5A && ack_bits == 3 && first_delay == 9 && second_delay == 9);"),
        ('cover(accepted == 6 && first_byte == 8\'hA1 && second_byte == 8\'hA5);',
         "cover(accepted == 4 && first_byte == 8'hA1 && second_byte == 8'hA5 && ack_bits == 1 && first_delay == 9 && second_delay == 9);"),
    ]
    for old, new in changes:
        text = replace_once(text, old, new)
    text = replace_once(text, '    reg previous_scl = 1, previous_sda = 1;', '''
    reg command_pending = 0;
    reg [3:0] command_age = 0;
    wire command_available = running && command_pending && command_age >= command_delay;
    always @(posedge clk) begin
        if (!running) begin command_pending <= 0; command_age <= 0; end
        else begin
            if (sample && after_byte) begin
                assert(!command_pending);
                command_pending <= 1;
                command_age <= 1;
            end else if (command_pending && command_age != 15)
                command_age <= command_age + 1'b1;
            if (command_take) begin assert(command_pending); command_pending <= 0; end
            if (phase == 3 && ack_slot) assert(target_low == response_ack);
            if (phase == 2 && !ack_slot && age >= 3) assert(!target_low);
        end
    end
    reg previous_scl = 1, previous_sda = 1;''')
    path.write_text(text)
    config = (folder / 'proof.sby').read_text().replace('i2c_wire_rx -flatten', 'i2c_ack_rx -flatten')
    config = config.replace('cover: depth 190', 'cover: depth 230').replace('cover: skip 170', 'cover: skip 190')
    config = config.replace('proof: mode prove', 'proof: mode prove\nproof: depth 24')
    config = config.replace('proof: abc pdr', 'proof: smtbmc z3')
    (folder / 'proof.sby').write_text(config)
    return registers


def main():
    out = ROOT / 'build/formal_i2c_ack_rx'
    inputs = ['src/' + p for p in RTL] + ['src/trw_chip.v',
        'formal/props/i2c_wire_rx.sv', 'scripts/formal_i2c_ack_rx.py',
        'scripts/formal_i2c_wire_rx.py', 'scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_channels.py', 'programs/i2c_target_eeprom_guard.trw',
        'tools/tripwire_spec.py', 'spec/tripwire.yaml']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'tools' / package).rglob('*.py'))
    before = {p: sha(ROOT / p) for p in inputs}
    folder = out / 'native'
    registers = generate(folder)
    proofs = {task: run('proof.sby', folder, task, out / task, 'PASS', engine)
              for task, engine in [('safety', 'smtbmc z3'), ('reachable', 'smtbmc z3')]}
    if 'successful proof by k-induction.' not in (out / 'safety.log').read_text():
        raise ValueError('No unbounded inductive success')
    controls = {}
    mutations = {
        'publish_own_ack': ('trw_pin_rx.v', 'wire emit  = done && (!taint || rx_echo);', 'wire emit  = done;'),
        'suppress_ack': ('trw_pin_tx.v', 'wire        bit_o = sreg[bi];', "wire        bit_o = 1'b1;"),
    }
    for name, (source, old, new) in mutations.items():
        fault = out / (name + '-source')
        generate(fault)
        path = fault / source
        path.write_text(replace_once(path.read_text(), old, new))
        config = (fault / 'proof.sby').read_text().replace('proof: depth 24\n', '').replace('proof: mode prove',
            'proof: mode bmc\nproof: depth 230').replace('proof: abc pdr', 'proof: smtbmc z3')
        config = config.replace('proof: read -formal -sv -I.',
                                'proof: read -formal -sv -DTRW_RX_FIXED_WITNESS -I.')
        (fault / 'proof.sby').write_text(config)
        controls[name] = run('proof.sby', fault, 'safety', out / name, 'FAIL', 'smtbmc z3')
    if before != {p: sha(ROOT / p) for p in inputs}:
        raise ValueError('ACK/RX proof inputs changed during run')
    receipt = dict(source_sha256=before, pin_registers=registers,
        proofs=proofs, mutation_controls=controls,
        unbounded_induction_pass=True, command_window_clocks=[3, 9],
        native_functional_text_unchanged=True,
        instrumentation='Read-only state ports in scratch RX/TX/unit copies; removing exports restores original native text byte for byte. State equalities and bounds are asserted, never assumed.',
        observed_copy_sha256={name: sha(folder / name) for name in ['trw_pin_rx.v', 'trw_pin_tx.v', 'trw_pin_unit.v']},
        scope='Continuously selected and immediately drained native U0 with raw '
        'open-drain feedback. Two external bytes with two native one-bit ACK/NACK '
        'responses, independently chosen command availability at 3..9 clocks '
        'after each raw byte-end edge. '
        'Arbitrary pauses, high/low >=4 clocks, byte-ending high >=13. '
        'Protocol-specific ACK setup/hold remains separately proved. '
        'Correct byte publication and suppression of self-echo ACK '
        'samples; no extra EVENT during responses. Fixed allowed schedules only '
        'for covers/fault witnesses. No lane/guard/memory delivery or full L5b claim.',
        phase4_gate_complete=False)
    (out / 'result.json').write_text(json.dumps(receipt, indent=2) + '\n')


if __name__ == '__main__':
    main()
