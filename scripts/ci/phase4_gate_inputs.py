"""Require the exact qualified netlist, current physical inputs and replay models."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from verify_integrated_candidate import verify as verify_qualification, CURRENT_MANIFEST


def qualified_receipts(root):
    """Use the accepted manifest, never a hard-coded historical run alias."""
    root=Path(root).resolve()
    verify_qualification(root)
    manifest_path=root/CURRENT_MANIFEST
    manifest=json.loads(manifest_path.read_text())
    paths=[]
    for kind in ['official','showcases']:
        row=manifest['evidence'][kind]
        path=(root/row['path']).resolve()
        if not path.is_relative_to(root) or sha(path)!=row['sha256']:
            raise ValueError('Changed/unsafe qualified replay receipt: '+kind)
        paths.append(path)
    return paths


def validate(root,netlist,pdk_root,qualification,model_identity):
    if not all(qualification['jobs'].get(job)=='success' for job in ['gds','precheck','gl_test','viewer']):
        raise ValueError('Official qualification is incomplete')
    expected=qualification['artifact_hashes']['final/nl/tt_um_tripwire.nl.v']
    if sha(netlist)!=expected or model_identity['netlist_sha256']!=expected:
        raise ValueError('Netlist differs from qualified model replay')
    for name,digest in qualification['physical_inputs'].items():
        path=root/name
        if not path.resolve().is_relative_to(root) or sha(path)!=digest:
            raise ValueError('Qualified physical input differs: '+name)
    cells=pdk_root/'ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog'
    macro=root/'macro/RM_IHPSG13_1P_512x16_c2_bm_bist'
    paths=[cells/'sg13cmos5l_stdcell.v',cells/'sg13cmos5l_udp.v',
           macro/'RM_IHPSG13_1P_core_behavioral_bm_bist.v',
           macro/'RM_IHPSG13_1P_512x16_c2_bm_bist.v']
    for path in paths:
        if sha(path)!=model_identity['model_hashes'][path.name]:
            raise ValueError('Qualified cell/macro model differs: '+path.name)
    return dict(official_run=qualification['official_run'],gate_inputs_match=True,
        netlist_sha256=expected,model_hashes={p.name:sha(p) for p in paths},
        physical_input_count=len(qualification['physical_inputs']),
        functional_gate_level_only=True,sdf_annotated=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--netlist',type=Path,required=True)
    parser.add_argument('--pdk-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    qpath,mpath=qualified_receipts(ROOT)
    result=validate(ROOT,args.netlist,args.pdk_root,json.loads(qpath.read_text()),
                    json.loads(mpath.read_text())['identity'])
    result['qualification_receipt_sha256']=sha(qpath)
    result['model_replay_receipt_sha256']=sha(mpath)
    result['validator_sha256']=sha(__file__)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Exact qualified netlist, physical inputs and four simulation models: PASS')


if __name__=='__main__':main()
