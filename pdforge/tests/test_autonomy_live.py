"""Provider boundary tests use a fake process; no live model/runner is claimed here."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from pdforge.core.autonomy import (CodexPublicProvider, public_bundle, independent_round,
                                  materialize_selected, validate_candidate_policy, validate_role)
from pdforge.core.diagnostics import INTERACTIONS
from pdforge.core.evidence import ROOT,digest,sha,snapshot
from pdforge.core.ledger import Ledger


class AutonomyTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name);(self.root/'design.v').write_text('module design; endmodule\n')
        self.sources=snapshot(self.root,['design.v'])
        self.evidence={'public-source':{'text':'reviewed fixture','url':'https://raw.githubusercontent.com/o/r/'+'a'*40+'/doc','revision':'a'*40,'sha256':'b'*64,'start_line':1,'end_line':1,'license':'fixture'}}
    def implementation(self,role):
        return dict(decision='propose',defer_reason='',category='setup',family=role,mechanism=role,expected_effect='Reduce measured delay',
                    falsifier='No matched path improvement',evidence_ids=['public-source'],unknowns=['physical effect'],
                    collateral_checks=INTERACTIONS['setup'],correctness_checks=['equivalence'],
                    change=dict(path='design.v',before_sha256=self.sources['design.v'],content='module design; wire unused; endmodule\n'))
    def invoke(self,role,ctx):
        self.assertEqual(ctx['evidence']['public-source']['text'],'reviewed fixture')
        ctx['evidence']['public-source']['text']='mutated by prior role'
        if role=='diagnosis':return dict(category='setup',evidence_ids=['public-source'],mechanism='cone',falsifier='disjoint cones',hypotheses=['cone'],unknowns=['RC'])
        if role=='skeptical_review':
            return dict(selected_proposal=next(iter(ctx['proposals'])),evidence_ids=['public-source'],concerns=['proof pending'],unknowns=['routing'],correctness_checks_required=['equivalence'],collateral_checks_required=['hold'],reject_reason='')
        self.assertNotIn('proposals',ctx);self.assertNotIn('diagnosis',ctx)
        return self.implementation(role)
    def test_actual_single_file_materialization_and_independent_contexts(self):
        result=independent_round(self.evidence,self.sources,self.invoke)
        self.assertEqual(len(result['role_records']),5)
        scratch=ROOT/'pdforge/.local';scratch.mkdir(exist_ok=True)
        dest=Path(tempfile.mkdtemp(dir=scratch));dest.rmdir();self.addCleanup(lambda:shutil.rmtree(dest,ignore_errors=True))
        receipt=materialize_selected(result,self.root,self.sources,dest)
        self.assertEqual(receipt['changed_paths'],['design.v'])
        self.assertFalse(receipt['experiment_authorized'])
        self.assertEqual(snapshot(self.root,self.sources),self.sources)
    def test_public_disclosure_and_hash_mandatory(self):
        p=self.root/'doc';p.write_text('line one\nline two\n')
        record=dict(id='e',path=str(p),url='https://raw.githubusercontent.com/o/r/'+'a'*40+'/doc',revision='a'*40,
                    sha256=sha(p),license='BSD-3-Clause',start_line=1,end_line=1,classification='public_reference')
        with self.assertRaises(PermissionError):public_bundle([record])
        self.assertEqual(public_bundle([record],disclosure_authorized=True)['e']['text'],'line one')
        for change in ({'classification':'private_chip'},{'url':'https://localhost/a'},{'sha256':'f'*64}):
            with self.assertRaises(ValueError):public_bundle([{**record,**change}],disclosure_authorized=True)
    def test_constraint_weakening_rejected_even_if_allowlisted(self):
        p=self.root/'config.json';p.write_text(json.dumps({'CLOCK_PERIOD':20,'PL_TARGET_DENSITY_PCT':56}))
        proposal=self.implementation('physical_proposal')
        proposal['change']=dict(path='config.json',before_sha256=sha(p),content=json.dumps({'CLOCK_PERIOD':30,'PL_TARGET_DENSITY_PCT':56}))
        with self.assertRaises(ValueError):validate_candidate_policy(self.root,proposal,allowed_config_keys=['CLOCK_PERIOD'])
        proposal['change']['content']=json.dumps({'CLOCK_PERIOD':20,'PL_TARGET_DENSITY_PCT':54})
        self.assertTrue(validate_candidate_policy(self.root,proposal,allowed_config_keys=['PL_TARGET_DENSITY_PCT'])['immutable_policy_preserved'])
    def test_unknown_citation_and_baseline_rejected(self):
        proposal=self.implementation('rtl_proposal');proposal['evidence_ids']=['invented']
        with self.assertRaises(ValueError):validate_role('rtl_proposal',proposal,set(self.evidence),self.sources)
        proposal=self.implementation('rtl_proposal');proposal['change']['path']='../production.v'
        with self.assertRaises(ValueError):validate_role('rtl_proposal',proposal,set(self.evidence),self.sources)
    def test_live_provider_process_contract_and_budget(self):
        ledger=Ledger(self.root/'ledger.sqlite');ledger.configure();self.addCleanup(ledger.db.close)
        cap=dict(available=True,path='/fake/codex',version='test',help_sha256='a'*64)
        def runner(argv,cwd,*args,**kwargs):
            self.addCleanup(lambda:shutil.rmtree(cwd,ignore_errors=True))
            self.assertIn('--disable',argv);self.assertEqual(kwargs['environment']['CODEX_HOME'],str(cwd/'credentials'))
            final=Path(argv[argv.index('-o')+1]);final.write_text(json.dumps(self.invoke('diagnosis',deepcopy(context))))
            return dict(status='completed',exit_code=0,wall_s=.1,cpu_s=.05,log=json.dumps({'type':'turn.completed','usage':{'input_tokens':100,'output_tokens':20}}))
        context=dict(role='diagnosis',data_policy='manifest-verified-public-reference',evidence=self.evidence,allowed_sources=self.sources)
        with patch.dict(os.environ,{'CODEX_HOME':str(self.root)}),patch('pdforge.core.autonomy.capabilities',return_value=cap):
            provider=CodexPublicProvider(ledger,public_disclosure_authorized=True,resource_authorized=True,runner=runner)
            value=provider('diagnosis',context)
        self.assertEqual(value['category'],'setup');self.assertEqual(ledger.rows()[0]['state'],'completed')
        self.assertEqual(provider.receipts[0]['usage']['input_tokens'],100)
