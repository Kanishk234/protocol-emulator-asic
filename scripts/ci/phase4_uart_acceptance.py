"""Review UART formal composition with a source-bound, independently decoded wire witness."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from phase4_coverage import ROOT,sha


def require_status(row,expected):
    if row.get('status')!=expected:
        raise ValueError('Unexpected UART prerequisite status')
    if expected=='FAIL' and not row.get('witnesses_sha256'):
        raise ValueError('UART negative control lacks a concrete witness')


def validate_records(composition,service,cadence,wire):
    if service['pin_registers']!=cadence['pin_registers'] or service['pin_registers']!=wire['pin_registers']:
        raise ValueError('UART pin configurations differ')
    if cadence['quiet_reset_clocks']<service['minimum_boot_for_arrival']:
        raise ValueError('UART startup guarantee is weaker than service premise')
    for key in ['safety','reachable']:require_status(service['results'][key],'PASS')
    require_status(service['results']['wrong_accept_mask'],'FAIL')
    require_status(cadence['result'],'PASS')
    require_status(cadence['mutation_control'],'FAIL')
    for key in ['safety','reachable']:
        require_status(composition['prerequisites']['rx_contract'][key],'PASS')
    if composition['prerequisites']['service']['results']!=service['results']:
        raise ValueError('Composition does not use this service result')
    if (composition['prerequisites']['cadence']['result']!=cadence['result'] or
        composition['prerequisites']['cadence']['mutation_control']!=cadence['mutation_control']):
        raise ValueError('Composition does not use this cadence result')
    if (wire['frames']!=256 or wire['framing_errors']!=4 or wire['host_drain_checks']!=256 or
        wire['native_status']!=0 or wire['sigrok_bytes']!=256 or
        wire['minimum_completion_spacing']<9):
        raise ValueError('Incomplete or failing fixed-config UART witness')
    sources={}
    for receipt in [composition,service,cadence,wire]:
        for name,digest in receipt['source_sha256'].items():
            if name in sources and sources[name]!=digest:
                raise ValueError('UART prerequisite sources conflict: '+name)
            sources[name]=digest
    required={'src/trw_pin_rx.v','src/trw_lane.v','src/trw_fabric.v','programs/uart.trw',
              'test_internal/chip/test_uart_acceptance.py'}
    if not required<=set(sources):raise ValueError('Missing UART native/wire input binding')
    return sources


def validate_xml(path):
    cases=list(ET.parse(path).getroot().iter('testcase'))
    if (len(cases)!=1 or cases[0].get('name')!='test_default_uart_all_bytes_back_to_back' or
        any(cases[0].find(tag) is not None for tag in ['failure','error','skipped'])):
        raise ValueError('UART wire testcase failed, skipped or incomplete')


def main():
    names=dict(composition='build/formal_uart_rx_program/composition.json',
        service='build/formal_uart_fabric_service/result.json',
        cadence='build/formal_uart_rx_cadence/result.json',wire='build/phase4-uart-acceptance.json')
    receipts={key:json.loads((ROOT/path).read_text()) for key,path in names.items()}
    sources=validate_records(**receipts)
    xml=ROOT/'build/phase4-uart-acceptance.xml';validate_xml(xml)
    for name,digest in sources.items():
        path=ROOT/name
        if not path.resolve().is_relative_to(ROOT) or sha(path)!=digest:
            raise ValueError('UART source changed: '+name)
    comp=receipts['composition']
    for name in ['service','cadence']:
        if comp['prerequisites'][name]['receipt_sha256']!=sha(ROOT/names[name]):
            raise ValueError('UART composition dependency receipt differs')
    result=dict(uart_l5b_accepted=True,phase4_gate_complete=False,
        property='Configured receive-only UART has no blocked RX completion or OVERRUN '
            'under the documented host-drain deadline. Unbounded native-RTL '
            'assume/guarantee proof; finite full-chip wire reachability witness.',
        premises=comp['premises'],source_sha256=sources,
        receipt_sha256={name:sha(ROOT/path) for name,path in names.items()},
        xml_sha256=sha(xml),reviewer_sha256=sha(__file__),
        blind_spots='No simultaneous UART TX, missed host deadline, analog/metastability '
            'or universal wire-data-correctness proof. I2C/SPI L5b remain separate.')
    out=ROOT/'build/phase4-uart-accepted.json';out.write_text(json.dumps(result,indent=2)+'\n')
    print('UART conditional L5b acceptance PASS; other program gates remain open')


if __name__=='__main__':main()
