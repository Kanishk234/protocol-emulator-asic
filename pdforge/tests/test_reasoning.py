import json
from pathlib import Path
import tempfile
import unittest
from pdforge.core.reasoning import triage,stagnation,stage_loss
from pdforge.core.diagnostics import CATEGORIES,INTERACTIONS,objectives
from pdforge.adapters.agents import validate_diagnosis
from pdforge.adapters.metrics import ingest_metrics

class ReasoningTests(unittest.TestCase):
    def test_typed_failure_classification_all_categories(self):
        from pdforge.benchmarks.category_fixtures import evaluate
        r=evaluate();self.assertEqual(r['classified'],13)
    def test_oscillation(self):
        h=[{'gates':{'setup':'pass' if i%2 else 'fail','hold':'fail' if i%2 else 'pass'}} for i in range(4)]
        self.assertEqual(stagnation(h)['reason'],'Cross-objective oscillation')
    def test_plateau_and_unknown(self):
        self.assertEqual(stagnation([{'gates':{'drc':'fail'}}]*3)['action'],'rediagnose')
        self.assertEqual(stagnation([{'gates':{'pdn':'unknown'}}])['action'],'collect_missing_evidence')
    def test_small_sample_no_confidence(self):
        r=stage_loss([dict(family='f',candidate='a',corner='s',path_key='p',early_slack_ns=1,late_slack_ns=-1)])
        self.assertIsNone(r[0]['loss_envelope_ns']);self.assertEqual(r[0]['confidence'],'unknown')
    def test_family_holdout_and_duplicate_rejection(self):
        rows=[dict(family=str(i),candidate=str(i),corner='s',path_key='p',early_slack_ns=2,late_slack_ns=i/10) for i in range(5)]
        r=stage_loss(rows)[0];self.assertEqual(len(r['validation']),5)
        self.assertTrue(all(x['train_n']==4 and x['test_n']==1 for x in r['validation']))
        with self.assertRaises(ValueError):stage_loss(rows+rows[:1])
    def test_triage_all_categories_without_guessing(self):
        r=triage({'observations':[]});self.assertEqual(len(r['categories']),13)
        self.assertTrue(all(c['status']=='unknown' for c in r['categories']))
    def test_metric_backed_failure(self):
        r=triage({'observations':[dict(category='lvs',key='design__lvs_error__count',value=2,unit='count',evidence={'path':'r','line':1,'sha256':'a'*64})]})
        self.assertEqual(next(c for c in r['categories'] if c['category']=='lvs')['status'],'observed_failure')
    def test_collateral_regression_for_every_category(self):
        for cat in CATEGORIES:
            other=INTERACTIONS[cat][0]
            limits={c:dict(unit='count',direction='max',limit=0) for c in (cat,other)}
            obs={cat:dict(value=0,unit='count',evidence='fixture'),other:dict(value=1,unit='count',evidence='fixture')}
            self.assertFalse(objectives(obs,limits)['feasible'],cat)
    def test_agent_citation_and_schema(self):
        value=dict(category='electrical',evidence_ids=['e'],hypotheses=['fanout may cause slew'],unknowns=['driver'])
        self.assertEqual(validate_diagnosis(value,{'e'}),value)
        with self.assertRaises(ValueError):validate_diagnosis(value,{'other'})
        with self.assertRaises(ValueError):validate_diagnosis({**value,'shell':'curl'}, {'e'})
    def test_final_vs_transient_metric(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'m.json';p.write_text(json.dumps({'route__drc_errors__iter:0':3,'route__drc_errors':0}))
            r=ingest_metrics(p,'detailed_route')
            t=triage(r)
            drc=next(c for c in t['categories'] if c['category']=='drc')
            self.assertNotEqual(drc['status'],'observed_failure')
