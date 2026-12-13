"""Reconcile fresh UART/SPI proof inputs and compiler images on qualified hardware."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from phase4_coverage import ROOT,sha
from phase4_uart_acceptance import validate_records,validate_xml
from formal_task_checkpoint import dump_config
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash
from verify_integrated_candidate import verify


def task(source,config,name,folder,record):
    text=dump_config(config,source,name)
    if (folder/'config.sby').read_text().strip()!=text.strip():raise ValueError('Different legacy task config')
    snapshot={};section=None
    for line in text.splitlines():
        if line.startswith('['):section=line
        elif section=='[files]' and line.strip() and not line.lstrip().startswith('#'):
            words=shlex.split(line);destination=Path(words[0]).name if len(words)==1 else words[0]
            if len(words) not in [1,2] or Path(destination).name!=destination:raise ValueError('Unexpected snapshot mapping')
            original=source/words[-1]
            if sha(original)!=sha(folder/'src'/destination):raise ValueError('Different native snapshot: '+destination)
            snapshot[destination]=sha(original)
    log=folder.with_suffix('.log');body=log.read_text();status=(folder/'status').read_text().split()[0]
    expected=record['status'];done=re.findall(r'DONE \((PASS|FAIL), rc=(\d+)\)',body)
    if (status!=expected or not done or done[-1][0]!=expected or sha(log)!=record['log_sha256']
            or (expected=='PASS')!=(int(done[-1][1])==0)):
        raise ValueError('Incomplete legacy solver result')
    if record['engine']=='abc pdr' and expected=='PASS' and 'Property proved.' not in body:raise ValueError('No actual PDR success')
    if record['engine'] not in text.split('[engines]',1)[1].split('[script]',1)[0]:raise ValueError('Different proof engine')
    for name,digest in record['witnesses_sha256'].items():
        if sha(folder/name)!=digest:raise ValueError('Changed actual witness')
    if expected=='FAIL' and not record['witnesses_sha256']:raise ValueError('Missing semantic failure VCD')
    return dict(status=status,engine=record['engine'],log_sha256=sha(log),config_sha256=sha(folder/'config.sby'),
        status_sha256=sha(folder/'status'),snapshot_sha256=snapshot,witnesses_sha256=record['witnesses_sha256'])


def main(artifacts,output):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True);qualification=verify(ROOT)
    def read(name):return json.loads((artifacts/name).read_text())
    composition=read('formal_uart_rx_program/composition.json');service=read('formal_uart_fabric_service/result.json')
    cadence=read('formal_uart_rx_cadence/result.json');wire=read('phase4-uart-acceptance.json')
    uart=read('phase4-uart-accepted.json');spi=read('formal_spi_transactions/result.json')
    sources=validate_records(composition,service,cadence,wire);validate_xml(artifacts/'phase4-uart-acceptance.xml')
    if uart['uart_l5b_accepted'] is not True or uart['source_sha256']!=sources:raise ValueError('Different UART acceptance')
    for receipt in [spi]:
        for name,digest in receipt['source_sha256'].items():
            if name in sources and sources[name]!=digest:raise ValueError('Conflicting UART/SPI sources')
            sources[name]=digest
    for name,digest in sources.items():
        if sha(ROOT/name)!=digest:raise ValueError('Stale final-source audit: '+name)
    for key,name in dict(composition='formal_uart_rx_program/composition.json',service='formal_uart_fabric_service/result.json',cadence='formal_uart_rx_cadence/result.json',wire='phase4-uart-acceptance.json').items():
        if uart['receipt_sha256'][key]!=sha(artifacts/name):raise ValueError('UART acceptance receipt binding differs')
    if uart['xml_sha256']!=sha(artifacts/'phase4-uart-acceptance.xml'):raise ValueError('Different UART XML')
    if uart['reviewer_sha256']!=sha(ROOT/'scripts/ci/phase4_uart_acceptance.py'):raise ValueError('Changed UART reviewer')
    images={};reports={}
    for name in ['uart','spi_target']:
        images[name],reports[name]=compile_file(str(ROOT/'programs'/(name+'.trw')))
    if (images['uart']['pin_regs']['U1']!=service['pin_registers'] or images['spi_target']['pin_regs']!=spi['pin_registers']
            or reports['spi_target']!=spi['compiler_report']):raise ValueError('Compiler and proof images/report disagree')
    for name,folder in [('uart','formal_uart_fabric_service'),('spi_target','formal_spi_transactions/native')]:
        lane=images[name]['lanes']['L0'];expected=''.join(f'{int(w,0):014x}\n' for w in lane['slots'])
        # UART historical generator pads with single-character zero lines.
        padding=('0\n' if name=='uart' else '00000000000000\n')*(12-len(lane['slots']))
        if (artifacts/folder/'slots.hex').read_text()!=expected+padding:raise ValueError('Different actual compiled slots')
    for field in ['regs','k']:
        expected=''.join(f'{v:04x}\n' for v in images['spi_target']['lanes']['L0'][field])
        if (artifacts/'formal_spi_transactions/native'/(field+'.hex')).read_text()!=expected:
            raise ValueError('Different compiled SPI '+field)
    expected=(ROOT/'formal/props/spi_transactions.sv').read_text()
    for key,unit in [('RX','U0'),('TX','U1')]:
        cfg=sum(int(w,16)<<(16*n) for n,w in enumerate(images['spi_target']['pin_regs'][unit]))
        expected=expected.replace('@'+key+'_CFG@',f"352'h{cfg:088x}")
    if (artifacts/'formal_spi_transactions/native/transactions.sv').read_text()!=expected:
        raise ValueError('Different configured native SPI property graph')
    evidence={};s=artifacts/'formal_uart_fabric_service' 
    for key,folder,source in [('safety','safety',s),('reachable','reachable',s),('wrong_accept_mask','wrong_mask_control',s/'wrong_accept_mask')]:
        evidence['uart_service_'+key]=task(source,'proof.sby','reachable' if key=='reachable' else 'safety',s/folder,service['results'][key])
    s=artifacts/'formal_uart_rx_cadence'
    evidence['uart_cadence']=task(s,'proof.sby','safety',s/'safety',cadence['result'])
    evidence['uart_cadence_control']=task(s/'publish_every_clock','proof.sby','safety',s/'mutation',cadence['mutation_control'])
    s=artifacts/'formal_uart_rx_program'
    for key,record in composition['prerequisites']['rx_contract'].items():
        evidence['uart_contract_'+key]=task(s/'rx_contract_sources/formal','pin_rx.sby',key,s/('rx_contract_'+key),record)
    s=artifacts/'formal_spi_transactions'
    if set(spi['results'])!={'safety','reachable','wrong_bit','ignore_cs','early_sample','fast_cs_abort'}:raise ValueError('Changed SPI control inventory')
    if len(spi['results']['reachable']['witnesses_sha256'])!=2:raise ValueError('Missing SPI covers')
    if not (spi['native_sources_unchanged'] and spi['safety_inputs_unrestricted'] and spi['cover_schedule_restricted']):
        raise ValueError('Changed SPI proof/schedule qualification')
    for key,record in spi['results'].items():
        if record['status']!=('PASS' if key in ['safety','reachable'] else 'FAIL'):raise ValueError('Missing actual SPI safety/cover/control result')
        source=s/('native' if key=='safety' else 'cover_sources' if key=='reachable' else key)
        actual=s/(key if key in ['safety','reachable'] else 'control-'+key)
        evidence['spi_'+key]=task(source,'proof.sby','reachable' if key=='reachable' else 'safety',actual,record)
    output.write_text(json.dumps(dict(ci_run='49044166729',source_revision='77788e1d44e52407ec803ded43dfb757e16d8947',
        source_sha256=sources,qualification=qualification,task_evidence=evidence,
        uart=dict(conditional_no_overrun_accepted=True,premises=uart['premises'],wire_frames=wire['frames'],
            compiler_report_sha256=hashlib.sha256(reports['uart'].encode()).hexdigest(),compiled_image_sha256=compiled_image_hash(images['uart']),
            reconciliation=composition['compiler_reconciliation']),
        spi=dict(conditional_repeated_byte_accepted=True,premises=spi['premises'],compiled_image_sha256=compiled_image_hash(images['spi_target']),
            compiler_report_sha256=hashlib.sha256(reports['spi_target'].encode()).hexdigest()),
        reviewer_sha256=sha(Path(__file__)),phase4_gate_complete=False,
        scope='Fresh qualified-hardware UART/SPI source, compiled pin/slot image, actual native snapshots/config/log/status/negative witnesses and maintained acceptance audit. UART compiler remains unclassified without formal drain/no-HOST_IN premises. SPI preserves setup/phase/gap/drain/whole-byte restrictions. No unrestricted protocol conformance, rate-matrix completion or whole L5b claim.'),indent=2)+'\n')
    print('Fresh qualified UART/SPI source, compiled images, actual solver records and conditional premises audited')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.output)
