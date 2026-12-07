"""Carry the existing default UART/SPI scopes through proved RX correspondence."""
import json
from pathlib import Path
import sys
from phase4_coverage import ROOT, sha

sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S

PARENT_SHA256={
    'uart':'eb2c6173e08326276ed3656daa99d78618401766ab94aa883956c85794dcb831',
    'spi':'ba6d8d65aeb3d54d530c76e3fdbda78f4e6c436580f08bcb82696de521b5b451',
}


def validate_changes(previous,current,reference_rx):
    if previous.keys()!=current.keys():
        raise ValueError('Missing or unexpected prior-program dependency')
    changed={name for name in previous if previous[name]!=current[name]}
    if changed!={'src/trw_pin_rx.v'} or previous['src/trw_pin_rx.v']!=reference_rx:
        raise ValueError('Program inputs changed beyond the proved historical RX substitution')


def validate_no_reset(bridge,pins):
    proof=bridge['results']['no_reset']
    if proof['safety'].get('status')!='PASS' or proof['safety'].get('engine')!='abc pdr':
        raise ValueError('Missing unbounded no-reset correspondence')
    if proof['reachable'].get('status')!='PASS' or len(proof['reachable'].get('cover_steps',[]))!=2:
        raise ValueError('Missing correspondence reachability')
    control=proof['relaxed_context']
    if control.get('status')!='FAIL' or not control.get('witnesses_sha256'):
        raise ValueError('Missing relaxed-context counterexample')
    bit,width,_=S.PIN_CFG_FIELDS['ev_reset']
    if width!=1 or not pins:
        raise ValueError('Review changed reset field or empty configuration')
    for unit,words in pins.items():
        if len(words)!=32:
            raise ValueError('Incomplete pin configuration: '+unit)
        values=[int(word,16) for word in words]
        if any(value<0 or value>65535 for value in values) or any(values[22:]):
            raise ValueError('Review changed pin-word encoding or padding: '+unit)
        cfg=sum(word<<(16*n) for n,word in enumerate(values))
        if (cfg>>bit)&1:
            raise ValueError('Program leaves no-reset correspondence: '+unit)


def main():
    output=ROOT/'build/phase4-rx-program-carry.json'
    output.unlink(missing_ok=True)
    path=ROOT/'build/formal_rx_event_context/result.json'
    bridge=json.loads(path.read_text())
    for name,digest in bridge['source_sha256'].items():
        if sha(ROOT/name)!=digest:
            raise ValueError('Correspondence input changed: '+name)
    reference=json.loads((ROOT/'docs/reports/phase3_main_official_green_47246278170.json').read_text())
    reference_rx=reference['physical_inputs']['src/trw_pin_rx.v']
    rows={}
    for name,program,parent in [
        ('uart','programs/uart.trw','docs/reports/phase4_uart_accepted.json'),
        ('spi','programs/spi_target.trw','docs/reports/phase4_spi_transactions.json')]:
        if sha(ROOT/parent)!=PARENT_SHA256[name]:
            raise ValueError('Historical accepted parent changed: '+name)
        prior=json.loads((ROOT/parent).read_text())
        current={source:sha(ROOT/source) for source in prior['source_sha256']}
        validate_changes(prior['source_sha256'],current,reference_rx)
        image,report=compile_file(str(ROOT/program))
        validate_no_reset(bridge,image['pin_regs'])
        if 'compiler_report' in prior and prior['compiler_report']!=report:
            raise ValueError('Compiler report changed: '+name)
        if name=='uart' and prior.get('uart_l5b_accepted') is not True:
            raise ValueError('UART parent was not accepted')
        if name=='spi':
            if prior['results']['safety']['status']!='PASS' or prior['results']['reachable']['status']!='PASS':
                raise ValueError('SPI parent did not pass')
        rows[name]=dict(parent=parent,parent_sha256=sha(ROOT/parent),
            original_property=prior.get('property',prior.get('scope')),
            original_premises=prior.get('premises'),pin_registers=image['pin_regs'],
            compiler_report=report,source_sha256=current,profile='no_reset',carried=True)
    output.write_text(json.dumps(dict(programs=rows,bridge_sha256=sha(path),
        bridge_source_sha256=bridge['source_sha256'],reviewer_sha256=sha(__file__),
        method='Old/fixed ordinary-RX interface equality under EV_RESET=0, after common receiver reset, '
               'with every other parent dependency unchanged and all compiled pin images in that profile. '
               'Unchanged surrounding deterministic RTL preserves the existing scoped observable properties. '
               'This is theorem transport, not a rerun or an extension of the original assumptions.',
        uart_default_scope_carried=True,spi_default_scope_carried=True,
        hardware_qualified=False,phase4_gate_complete=False),indent=2)+'\n')
    print('Default UART/SPI conditional scopes carried; I2C, physical qualification and wider configurations remain separate')


if __name__=='__main__':main()
