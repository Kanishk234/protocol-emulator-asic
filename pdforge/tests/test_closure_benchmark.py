from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from pdforge.benchmarks.closure import (FrozenCase,conditions,family_split,load_case,plan_arm,
                                        comparable,evaluate_attempt,summarize,attach_materialization)
from pdforge.core.evidence import digest,sha
from pdforge.core.diagnostics import INTERACTIONS


class ClosureBenchmarkTests(unittest.TestCase):
    def case(self,family='se0',case_id='c'):
        return FrozenCase(case_id,family,'setup',{'evidence':{'e':{'text':'observed failure'}},'allowed_sources':{'source.v':'a'*64}},
                          {'source.v':'a'*64},'pinned-engine',1,{'setup':dict(direction='min',limit=0,unit='ns')},'extracted','historical',agent_model='fixture-model')
    def proposal(self,role,ctx):
        return dict(decision='propose',defer_reason='',category='setup',family=role,mechanism='cone',expected_effect='reduce delay',falsifier='no improvement',
                    evidence_ids=['e'],unknowns=['RC'],collateral_checks=INTERACTIONS['setup'],correctness_checks=['equivalence'],
                    change=dict(path='source.v',before_sha256='a'*64,content='changed source'))
    def test_matched_starting_conditions_and_single_shot_scope(self):
        c=self.case()
        plans=[plan_arm(c,arm,self.proposal) for arm in ('ordinary_codex','knowledge_only')]
        self.assertTrue(comparable(plans))
        changed=deepcopy(plans[1]);changed['conditions']['physical_seed']=2;changed['conditions_sha256']=digest(changed['conditions'])
        with self.assertRaises(ValueError):comparable([plans[0],changed])
    def test_family_split_never_splits_rows_within_family(self):
        cases=[self.case('se0','a'),self.case('se0','b'),self.case('fanout','c'),self.case('congestion','d')]
        split=family_split(cases,seed=3)
        self.assertFalse(set(split['training_families'])&set(split['held_out_families']))
        self.assertEqual(('a' in split['held_out']),('b' in split['held_out']))
    def test_synthetic_and_unverified_evidence_never_counts_as_real_closure(self):
        c=self.case();plan=plan_arm(c,'ordinary_codex',self.proposal)
        r=evaluate_attempt(c,plan,dict(correctness=True,immutable_constraints=True,observations={'setup':dict(value=1,unit='ns',evidence='r')}),1)
        self.assertFalse(r['measured_physical_attempt']);self.assertFalse(r['resolved'])
        report=summarize([r]);self.assertEqual(report['real_physical_attempts'],0)
        self.assertIsNone(report['arms'][0]['first_attempt_rate'])
    def test_materialized_source_binding_and_actual_result_required(self):
        c=self.case();plan=attach_materialization(plan_arm(c,'ordinary_codex',self.proposal),
            dict(candidate_inputs={'source.v':'b'*64},patch_hash='c'*64,changed_paths=['source.v']))
        receipt=dict(artifact_verified=True,provenance_valid=True,baseline_identity=digest(c.baseline_inputs),
                     input_identity=digest(plan['candidate_inputs']),patch_sha256='c'*64,tool_identity='pinned-engine',physical_seed=1,
                     stage='extracted',evidence='verified archive',execution_kind='github_physical',correctness=True,immutable_constraints=True,
                     observations={'setup':dict(value=1,unit='ns',evidence='actual report')})
        self.assertTrue(evaluate_attempt(c,plan,receipt,1)['resolved'])
        receipt['input_identity']='wrong candidate'
        self.assertFalse(evaluate_attempt(c,plan,receipt,1)['resolved'])
    def test_evaluator_labels_are_absent_agent_context_and_visible_leaks_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'outcome.json').write_text(json.dumps({'ground_truth':'future'}))
            c=self.case()
            record=dict(c.__dict__);record.pop('evaluator_path')
            record['evaluator']=dict(path='outcome.json',sha256=sha(root/'outcome.json'))
            (root/'case.json').write_text(json.dumps(record))
            loaded=load_case(root/'case.json')
            self.assertNotIn('evaluator',loaded.agent_context());self.assertNotIn('ground_truth',json.dumps(loaded.agent_context()))
            record['visible']['ground_truth']='leak';(root/'case.json').write_text(json.dumps(record))
            with self.assertRaises(ValueError):load_case(root/'case.json')
