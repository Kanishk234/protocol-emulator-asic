from pathlib import Path
import os, sys, subprocess, re, hashlib, concurrent.futures as futures, json, xml.etree.ElementTree as ET
from cocotb_tools.runner import get_runner, get_results
out=Path(__file__).resolve().parent
root=out.parents[1]
cad=root.parent/'cad/oss-cad-suite'
os.environ['PATH']=str(cad/'bin')+';'+str(cad/'lib')+';'+os.environ["PATH"]
cases={
    "boundary":("host","test_boundary",1),
    'lockstep':('l2','test_l2',1),
    'host':('host','test_host',8),
    'transactions':('host','test_transactions',1),
    'rotation':('chip','test_rot',1),
    'masks':('chip','test_rotation_coverage',1),
    'extremes':('host','test_readback_extremes',1),
    'cursor':('l2','test_l2',1),
    'seeded':('l2','test_l2',1),
    'million':('l2','test_l2',1),
}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(case):
    suite,module,expected=cases[case]
    src=root/'src'
    tests=root/'test_internal'/suite
    make=(tests/'Makefile').read_text()
    top='tb_'+suite
    if suite=='host':
        files=make.split('VERILOG_SOURCES =')[1].split('COMPILE_ARGS')[0]
    elif suite=='chip':
        files=make.split('CHIP_SOURCES =')[1].split('MACRO_MODELS =')[0]
    else:
        files=make.split('RTL_FILES =')[1].split('VERILOG_SOURCES =')[0]
    sources=[src/f for f in re.findall(r'(?:trw_\w+|tt_um_tripwire)\.v',files)]
    defines={'SIM_ASSERT':1}
    if suite!='host':
        macro=root/'macro'/'RM_IHPSG13_1P_512x16_c2_bm_bist'
        sources.extend([macro/'RM_IHPSG13_1P_core_behavioral_bm_bist.v',macro/'RM_IHPSG13_1P_512x16_c2_bm_bist.v'])
        defines['FUNCTIONAL']=1
    sources.append(tests/(top+'.v'))
    sys.path.insert(0,str(tests))
    os.environ.update(TRIPWIRE_ROTATION_RESULT=str(Path.cwd()/'rotation.json'),
        TRIPWIRE_HOST_EXTREMES_RESULT=str(Path.cwd()/'extremes.json'),TRIPWIRE_HOST_TRANSACTIONS_RESULT=str(Path.cwd()/'transactions.json'))
    rev=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if suite=='l2':
        os.environ.update(RTL_DIR=str(src),RTL_REV=rev,L2_CYCLES={'seeded':'100000','million':'1000000'}.get(case,'2048'))
        if case=='cursor':
            os.environ['L2_SCENARIO']='cursor'
        if case=='seeded':
            os.environ['L2_STIMULUS_SEED']='4194304'
    inputs=[*sources,*src.glob('*.vh'),tests/'Makefile',tests/('test_host.py' if case=='boundary' else module+'.py'),root/'tools/tripwire_spec.py']
    hashes={str(p.relative_to(root)): digest(p) for p in inputs}
    assert all(digest(root.parent/'base'/p)==h for p,h in hashes.items())
    meta=dict(case=case,suite=suite,module=module,seed=4194304,rev=rev,inputs=hashes)
    if case=='boundary':
        meta['boundary_file']=digest(out/'test_boundary.py')
        meta['sdk']=digest(root/'tools/host/rolling_core.py')
    Path('meta.json').write_text(json.dumps(meta,indent=2))
    runner=get_runner('icarus')
    runner.build(build_args=['-gno-strict-declaration'],sources=sources,includes=[src],defines=defines,hdl_toplevel=top,timescale=('1ns','1ps'),build_dir='sim')
    r=runner.test(hdl_toplevel=top,test_module=module,seed=4194304)
    total,failed=get_results(r)
    assert total==expected and not failed and not list(ET.parse(r).iter('skipped'))
    assert all(digest(root/p)==h for p,h in hashes.items())
    Path("ok.json").write_text(json.dumps(dict(count=total,xml_sha256=digest(r))))
def spawn(case):
    d=out/case
    d.mkdir()
    with (d/'run.log').open('w') as log:
        rc=subprocess.run([sys.executable,__file__,'single',case],cwd=d,stdout=log,stderr=subprocess.STDOUT).returncode
    print(case,rc,flush=True)
    return rc
if sys.argv[1]=='single':
    run(sys.argv[2])
else:
    with futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(spawn,sys.argv[1:]))
    sys.exit(int(any(results)))
