from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pdforge.adapters.physical import archive_probe_job,engine,proposal,validate_job,GitHubPhysical
from pdforge.adapters.physical_runner import NativeRunner,native_state

class PhysicalBackendTests(unittest.TestCase):
    def test_native_nonfinite_metrics_are_explicit_unknown_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json'
            p.write_text('{"metrics":{"ws":Infinity,"other":NaN,"valid":1}}')
            state,unknown=native_state(p)
            self.assertEqual(state['metrics'],{'ws':None,'other':None,'valid':1})
            self.assertEqual({v['key'] for v in unknown},{'ws','other'})
            p.write_text('{"odb":Infinity,"metrics":{}}')
            with self.assertRaises(ValueError):native_state(p)
    def test_historical_manifest_pinned_and_bounded(self):
        job=archive_probe_job()
        self.assertEqual(job['engine'],engine())
        self.assertEqual(len(validate_job(job)),64)
        p=proposal(job)
        self.assertEqual(p['cost']['full_flows'],0)
        self.assertEqual(p['cost']['remote_minutes'],20)
    def test_unknown_engine_and_resource_envelope_rejected(self):
        for mutate in ('engine','threads','cpu','member'):
            job=archive_probe_job()
            if mutate=='engine':job['engine']['openroad']='latest'
            if mutate=='threads':job['resources']['threads']=100
            if mutate=='cpu':job['resources']['cpu_s']=1
            if mutate=='member':job['archive']['member']='../../outside.odb'
            with self.assertRaises(ValueError,msg=mutate):validate_job(job)
    def test_flow_config_cannot_execute_custom_tcl_or_shell(self):
        job=archive_probe_job();job.update(kind='librelane',stage='placement',archive=None,
            files={'design.v':{'source':'pdforge/benchmarks/inputs/design.v','sha256':'a'*64}},
            config={'DESIGN_NAME':'isolated','CLOCK_PORT':'clk','CLOCK_PERIOD':20,'DIE_AREA':'0 0 200 200'})
        validate_job(job)
        for field,value in [('PNR_SDC_FILE','evil.tcl'),('DESIGN_NAME','x; exec curl'),('meta',{'flow':['arbitrary']})]:
            changed=deepcopy(job);changed['config'][field]=value
            with self.assertRaises(ValueError):validate_job(changed)
    def test_container_only_mounts_isolated_scratch_and_readonly_pdk(self):
        with tempfile.TemporaryDirectory() as d:
            runner=NativeRunner(archive_probe_job(),'a'*64,Path(d)/'job')
            captured=[]
            runner.command=lambda args,label,**kwargs:captured.append(args) or ''
            runner.docker(['openroad','-version'],'version',pdk=True)
            args=captured[0]
            self.assertIn('none',args);self.assertIn('--read-only',args)
            self.assertTrue(any(x.endswith('target=/pdk,readonly') for x in args))
            self.assertFalse(any('GITHUB_TOKEN' in x or 'GH_TOKEN' in x for x in args))
            self.assertEqual(args[-2:],['openroad','-version'])
    def test_database_roundtrip_is_not_flow_qualification(self):
        with tempfile.TemporaryDirectory() as d:
            runner=NativeRunner(archive_probe_job(),'a'*64,Path(d)/'job')
            runner.native_version=engine()['openroad']
            runner.archive_input=lambda:{'odb_sha256':'f'*64}
            def fake(command,label,**kwargs):
                if label=='native-archive-probe':
                    (runner.results/'clean.def').write_text('known geometry')
                    (runner.results/'checkpoint.odb').write_text('fixture')
                    return 'PDFORGE_INSTANCES 100\nPDFORGE_NETS 90\nPDFORGE_DBU 1000\n'
                (runner.results/'resumed.def').write_text('known geometry')
                return ''
            runner.docker=fake
            result=runner.archive_probe()
            self.assertTrue(result['checkpoint']['qualified'])
            self.assertEqual(result['checkpoint']['kind'],'database_roundtrip')
            self.assertIsNone(result['physical_feasible'])
            self.assertIn('not flow continuation',result['checkpoint']['reusable_for'])
    def test_branch_job_path_guard(self):
        bridge=GitHubPhysical(lambda *args:None)
        with self.assertRaises(ValueError):bridge.plan_job('main','a'*40,'b'*64,'pdforge/job.json','c'*64)
        with self.assertRaises(ValueError):bridge.plan_job('autonomous-pd','a'*40,'b'*64,'../job.json','c'*64)

    def test_pinned_flow_requires_existing_force_run_directory(self):
        import json
        from pdforge.core.evidence import ROOT,sha
        job=archive_probe_job();job.update(kind='librelane',stage='synthesis',archive=None,
            qualify_resume=False,files={'counter.v':{'source':'pdforge/benchmarks/inputs/checkpoint_counter.v',
                'sha256':sha(ROOT/'pdforge/benchmarks/inputs/checkpoint_counter.v')}},
            config={'DESIGN_NAME':'trw_pdforge_checkpoint_counter','CLOCK_PORT':'clk',
                    'CLOCK_PERIOD':20,'DIE_AREA':'0 0 200 200'})
        with tempfile.TemporaryDirectory() as d:
            runner=NativeRunner(job,'a'*64,Path(d)/'job')
            runner.provision_pdk=lambda:'/pdk/pinned'
            def fake(command,label,**kwargs):
                target=runner.results/'clean'
                self.assertTrue(target.is_dir(),'Pinned --force-run-dir requires mkdir before invocation')
                stage=target/'1-yosys-synthesis';stage.mkdir()
                (stage/'state_out.json').write_text(json.dumps({'metrics':{}}))
            runner.docker=fake
            self.assertIsNone(runner.librelane()['physical_feasible'])
