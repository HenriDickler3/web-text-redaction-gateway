import json,tempfile,unittest
from pathlib import Path
from redact import transform,run,policy_rules
ROOT=Path(__file__).resolve().parents[1]
class RedactionTests(unittest.TestCase):
 def policy(self,literals=None,detectors=None):return {'literals':literals or [],'detectors':detectors or []}
 def test_overlapping_literals_merged(self):
  text,report=transform('violet observatory',self.policy(['violet','violet observatory']));self.assertEqual(text,'[REDACTED]');self.assertEqual(report['replacement_spans'],1);self.assertEqual(sum(x['matches'] for x in report['rule_counts']),2)
 def test_unicode_literal_exact(self):self.assertEqual(transform('Café Violet',self.policy(['Café Violet']))[0],'[REDACTED]')
 def test_case_sensitive_literals(self):self.assertEqual(transform('Violet violet',self.policy(['violet']))[0],'Violet [REDACTED]')
 def test_fixed_email_detector(self):self.assertEqual(transform('Write a@example.test.',self.policy(detectors=['email']))[0],'Write [REDACTED].')
 def test_code_blocks_are_included(self):self.assertEqual(transform('```\nLABKEY-AB12CD34\n```',self.policy(detectors=['lab_key']))[0],'```\n[REDACTED]\n```')
 def test_no_arbitrary_regex(self):
  with self.assertRaises(ValueError):policy_rules(self.policy(detectors=['(a+)+']))
 def test_empty_or_duplicate_rules_rejected(self):
  for policy in [self.policy(),self.policy(['same','same']),{'literals':['same'],'detectors':[],'regex':'x'}]:
   with self.subTest(policy=policy),self.assertRaises(ValueError):policy_rules(policy)
 def test_reports_do_not_copy_sensitive_values(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'out';report=run(ROOT/'fixtures/pages.json',ROOT/'policy.json',out);self.assertEqual(report['summary'],{'pages':2,'transformed':1,'review':1,'replacement_spans':6})
   combined=''.join(p.read_text() for p in out.iterdir())
   for value in ['rover@example.test','LABKEY-AB12CD34','violet observatory','Café Violet']:self.assertNotIn(value,combined)
   self.assertNotIn('url',json.dumps(report));self.assertNotIn('sha256',json.dumps(report))
 def test_unmatched_text_remains(self):self.assertIn('public text',transform('public text',self.policy(['private']))[0])
 def test_literal_regex_metacharacters_are_literal(self):self.assertEqual(transform('a.b axb',self.policy(['a.b']))[0],'[REDACTED] axb')
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as tmp:
   with self.assertRaises(FileExistsError):run(ROOT/'fixtures/pages.json',ROOT/'policy.json',tmp)
 def test_match_limit_fails_without_partial_result(self):
  with self.assertRaisesRegex(ValueError,'match limit'):transform('private '*10001,self.policy(['private']))
