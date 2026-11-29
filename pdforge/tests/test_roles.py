import unittest
from pdforge.core.roles import roundtable
from pdforge.core.diagnostics import INTERACTIONS

class RoleTests(unittest.TestCase):
    def test_independent_contexts_and_review_hashes(self):
        calls=[]
        def invoke(role,ctx):
            calls.append(role)
            self.assertEqual(ctx['evidence']['e']['value'],1)
            ctx['evidence']['e']['value']=999
            if role=='diagnosis':return dict(category='setup',evidence_ids=['e'],hypotheses=['shared cone'],unknowns=['SPEF'])
            if role=='skeptical_review':
                self.assertEqual(len(ctx['hypotheses']),3)
                return dict(worth_investigating=list(ctx['hypotheses']),concerns=['Needs proof'],evidence_ids=['e'],unknowns=['extraction'])
            self.assertNotIn('hypotheses',ctx)
            return dict(category='setup',family=role,mechanism=role,expected_effect='Reduce delay',falsifier='Unchanged matched path',
                        required_evidence=['correctness proof'],collateral_checks=INTERACTIONS['setup'],evidence_ids=['e'],unknowns=['routing'])
        evidence={'e':{'value':1}}
        result=roundtable(evidence,invoke)
        self.assertEqual(len(calls),5);self.assertEqual(len(result['role_records']),5)
        self.assertFalse(result['dispatch_authorized']);self.assertEqual(evidence['e']['value'],1)
    def test_uncited_agent_data_rejected(self):
        with self.assertRaises(ValueError):roundtable({'e':{}},lambda role,ctx:dict(category='setup',evidence_ids=['invented'],hypotheses=['guess'],unknowns=['everything']))
