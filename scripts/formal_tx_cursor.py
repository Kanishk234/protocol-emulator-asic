#!/usr/bin/env python3
"""Reference-clock and inductive checks of TX cursor and pending actions."""
import subprocess

from formal_channels import ROOT


def main():
    output = ROOT / 'build/formal_tx_cursor'
    output.mkdir(parents=True, exist_ok=True)
    source = (ROOT / 'src/trw_pin_tx.v').read_text()
    if source.count('endmodule') != 1:
        raise ValueError('Expected one module in the TX source')
    check(output, source, 'bounded', 'test_decision', 28)
    check(output, source, 'queued', 'test_second_due', 29)
    check(output, source, 'sync_gap', 'test_decision', 29)
    clock_properties = (ROOT / 'formal/props/tx_pending_clock.vh').read_text()
    verify(output, 'pending-clock', source, clock_properties,
           '-seq 2 -tempinduct -maxsteps 4 -verify', 'Induction step proven: SUCCESS!')
    due = "pend_v && (eq == 16'hffff) && (er == presc)"
    clock_faults = (
        ('frozen', 'eq <= q_inc;', 'eq <= pend_v ? eq : q_inc;'),
        ('early', due, "pend_v && (eq == 16'hffff)"),
        ('missing-late', 'assign late_set = tk_late &&', "assign late_set = 1'b0 &&"),
    )
    for name, old, new in clock_faults:
        if source.count(old) != 1:
            raise ValueError(f'Missing or ambiguous {name} cursor negative control')
        verify(output, f'pending-clock-{name}', source.replace(old, new),
               clock_properties, '-seq 8', 'model found: FAIL!')
    guard = 'wire pend_ok = !pend_v || (pend_go && (pend_k != K_START));'
    if source.count(guard) != 1:
        raise ValueError('Expected one pending admission guard')
    properties = (ROOT / 'formal/props/tx_pending.vh').read_text()
    verify(output, 'pending-native', source, properties,
           '-seq 3 -tempinduct -verify', 'Induction step proven: SUCCESS!')
    verify(output, 'pending-unguarded', source.replace(guard, "wire pend_ok = 1'b1;"),
           properties, '-seq 6', 'model found: FAIL!')
    sample = 'smp       <= (pend_go && pend_k == K_SMP) || (tk_now && c_smp);'
    if source.count(sample) != 1:
        raise ValueError('Expected one SAMPLE dispatch assignment')
    verify(output, 'pending-lost-sample', source.replace(sample, 'smp       <= (tk_now && c_smp);'),
           clock_properties, '-seq 8', 'model found: FAIL!')
    start = "p_act   <= 1'b1;"
    if source.count(start) != 1:
        raise ValueError('Expected one burst start assignment')
    verify(output, 'pending-lost-start', source.replace(start, "p_act   <= 1'b0;"),
           properties, '-seq 8', 'model found: FAIL!')
    oe_update = 'oe <= due_oe;'
    if source.count(oe_update) != 1:
        raise ValueError('Expected one pad output-enable update')
    verify(output, 'pending-lost-oe', source.replace(oe_update, 'oe <= oe;'),
           properties, '-seq 8', 'model found: FAIL!')
    carrier_mask = 'nlvx[0] && !(car_on && cph_next)'
    # The merged-output prototype exposes the same cached next level to
    # its caller. Corrupt both copies for this fault control.
    expected_masks = 2 if '    output wire        lvl_next,' in source else 1
    if source.count(carrier_mask) != expected_masks:
        raise ValueError('Unexpected cached carrier mask count')
    verify(output, 'pending-uncarried', source.replace(carrier_mask, 'nlvx[0]'),
           properties, '-seq 8', 'model found: FAIL!', configurations=(1,))
    carrier_properties = (ROOT / 'formal/props/tx_carrier_effect.vh').read_text()
    effects = (
        ('level', 'oe <= due_oe;', 'oe <= oe;', (0, 1)),
        ('shift', 'bt_pre - BT_ONE', 'bt_pre', (0, 1)),
        ('pulse', "ps <= ps - 8'd1;", 'ps <= ps;', (1,)),
        ('clkgen', "p_sw <= 1'b1;", "p_sw <= 1'b0;", (0, 1)),
        ('carrier', 'cph <= !cph;', 'cph <= cph;', (1,)),
    )
    for mode, old, new, configurations in effects:
        mutated = source.replace(old, new)
        if mutated == source:
            raise ValueError(f'Missing {mode} effect negative control')
        effect = (ROOT / f'formal/props/tx_{mode}_effect.vh').read_text()
        if mode != 'carrier':
            effect = clock_properties + carrier_properties + effect
        verify(output, f'{mode}-effect-native', source, effect,
               '-seq 2 -tempinduct -maxsteps 4 -verify', 'Induction step proven: SUCCESS!',
               configurations=configurations)
        verify(output, f'{mode}-effect-mutated', mutated, effect,
               '-seq 12', 'model found: FAIL!', configurations=configurations)


def check(output, source, scenario, deadline, depth):
    properties = (ROOT / f'formal/props/tx_cursor_{scenario}.vh').read_text()
    # Move the reference deadline by one edge as a negative control.
    wrong_deadline = properties.replace(f'{deadline} + 2', f'{deadline} + 3')
    if wrong_deadline == properties:
        raise ValueError('Missing reference deadline')
    for name, body, expected in (
        ('actual', properties, 'no model found: SUCCESS!'),
        ('late_oracle', wrong_deadline, 'model found: FAIL!'),
    ):
        verify(output, f'{scenario}-{name}', source, body, f'-seq {depth}', expected)


def verify(output, name, source, properties, options, expected, configurations=(0, 1)):
    design = output / f'{name}.v'
    design.write_text(source.replace('endmodule', properties + 'endmodule'))
    # Production enables the level cache in both kinds of pin unit.
    # Retain the default uncached lean instance as additional coverage.
    variants = [(full, 1) for full in configurations]
    if 0 in configurations:
        variants.append((0, 0))
    for full, cache in variants:
        cmd = (
            f'read_verilog -formal -sv -I src build/formal_tx_cursor/{design.name}; '
            f'hierarchy -top trw_pin_tx -chparam FULL {full} -chparam USE_LEVEL_CACHE {cache}; '
            f'prep -top trw_pin_tx; chformal -lower; sat {options} -set-assumes -prove-asserts'
        )
        run = subprocess.run(['yosys', '-QT', '-p', cmd], cwd=ROOT,
                             capture_output=True, text=True)
        (output / f'{name}-{full}-cache{cache}.log').write_text(run.stdout + run.stderr)
        run.check_returncode()
        if expected not in run.stdout:
            raise RuntimeError(f'Unexpected SAT result for {name}, FULL={full}, cache={cache}')
        print(f'{name}, FULL={full}, cache={cache}: {expected}')


if __name__ == '__main__':
    main()
