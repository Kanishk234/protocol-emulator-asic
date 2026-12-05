#!/usr/bin/env python3
"""Run the source-bound assume/guarantee UART receive-service proof chain.

This composes three unbounded native-RTL lemmas, rather than treating a timed-out
monolithic proof as a pass. See PHASE4_UART_SERVICE_LEMMA.md for its premises.
"""
import json

from formal_channels import ROOT, run, sha
import formal_uart_fabric_service as service
import formal_uart_rx_cadence as cadence
from formal_pin_rx import FILES, prepare


def main():
    output = ROOT / 'build/formal_uart_rx_program'
    output.mkdir(parents=True, exist_ok=True)
    inputs = sorted(set(FILES + [
        'src/trw_lane.v', 'src/trw_alu.v', 'src/trw_chan_port.v', 'src/trw_fabric.v',
        'programs/uart.trw', 'spec/tripwire.yaml', 'tools/tripwire_spec.py',
        'scripts/formal_channels.py', 'scripts/formal_pin_rx.py',
        'scripts/formal_uart_program_service.py', 'scripts/formal_uart_fabric_service.py',
        'scripts/formal_uart_rx_cadence.py',
        'scripts/formal_uart_rx_program.py'] + [
            str(p.relative_to(ROOT)) for package in ['tripc', 'tripsim']
            for p in (ROOT / 'tools' / package).rglob('*.py')]))
    before = {name: sha(ROOT / name) for name in inputs}
    # Rerun every prerequisite; an old receipt cannot qualify changed sources.
    service.main()
    cadence.main()
    scratch = output / 'rx_contract_sources'
    prepare(ROOT, scratch)
    contract = {}
    for task, engine in [('safety', 'abc pdr'), ('reachable', 'smtbmc z3')]:
        contract[task] = run('pin_rx.sby', scratch / 'formal', task,
                             output / ('rx_contract_' + task), 'PASS', engine)
    service_path = ROOT / 'build/formal_uart_fabric_service/result.json'
    cadence_path = ROOT / 'build/formal_uart_rx_cadence/result.json'
    service_receipt = json.loads(service_path.read_text())
    cadence_receipt = json.loads(cadence_path.read_text())
    if service_receipt['pin_registers'] != cadence_receipt['pin_registers']:
        raise ValueError('Program and receiver configuration differ')
    if cadence_receipt['quiet_reset_clocks'] < service_receipt['minimum_boot_for_arrival']:
        raise ValueError('Receiver startup lemma is weaker than fabric initialization')
    for receipt in [service_receipt, cadence_receipt]:
        for name, digest in receipt['source_sha256'].items():
            if before.get(name) != digest:
                raise ValueError('Prerequisite source differs: ' + name)
    if before != {name: sha(ROOT / name) for name in inputs}:
        raise ValueError('Composition sources changed during proof')
    record = dict(
        method='Composition of unbounded native-RTL lemmas; not a monolithic proof',
        property='Receive-only UART at the shipped 115200-baud configuration has '
                 'no blocked completion/OVERRUN when the host consumes each reply before the next frame arrives.',
        premises=[
            'Initial reset and normal compiled L0 register/constant initialization.',
            'U1 continuously selected with fixed compiled configuration; no restart, '
            'TX commands, echo or simultaneous sample commands.',
            'No HOST_IN traffic or SRAM routine; lane runs continuously, host '
            'consumes the previous reply before the next RX arrival, with exactly '
            'the compiled blocking subscriptions and registered HOST_OUT take.',
            'Digital synchronized inputs; no analog/metastability guarantee.'
        ],
        derivation=[
            'Free-reference native RX defines completion intent. The cadence '
            'proof establishes spacing >= nine clocks, no intent during lane '
            'initialization and no non-blocking overrun causes.',
            'Native full fabric, registered HOST_OUT consumer and compiled L0 accept every arbitrary '
            'raw frame with that spacing: producer free at arrival, service '
            'before age six and correct DATA/ERR transformation.',
            'General native RX contract: actual load = intent AND free; overrun '
            '= free-reference overrun OR blocked intent. Hence no intent is '
            'blocked and no overrun is raised.'
        ],
        source_sha256=before,
        prerequisites={
            'service': {'receipt_sha256': sha(service_path), 'results': service_receipt['results']},
            'cadence': {'receipt_sha256': sha(cadence_path), 'result': cadence_receipt['result'],
                        'mutation_control': cadence_receipt['mutation_control']},
            'rx_contract': contract,
        },
        compiler_reconciliation='The report leaves L0 service unclassified and '
            'does not promise a finite bound. The formal six-clock service bound '
            'adds no-HOST_IN/host-drain-before-next-frame premises; it does not contradict '
            'or promote the compiler report to an unconditional bound.',
        remaining='Fixed-config wire-frame reachability/sampling evidence and '
            'review of this composition before UART L5b acceptance; I2C and SPI '
            'proofs remain separate. No complete Phase 4 gate claim.',
        phase4_gate_complete=False,
    )
    (output / 'composition.json').write_text(json.dumps(record, indent=2)+'\n')
    print('UART source-bound proof chain PASS; acceptance review remains open', flush=True)


if __name__ == '__main__':
    main()
