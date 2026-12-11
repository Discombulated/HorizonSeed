import hashlib,unittest
import generate_stage2 as g
class T(unittest.TestCase):
 def test_request_count(self):
  ids=[f'd{i}|rep{r}|{m}|{c}' for i in range(54) for r in range(1,4) for m,cs in (('chunked',range(5)),('whole_document',('whole',))) for c in cs]
  self.assertEqual((len(ids),len(set(ids))),(972,972))
 def test_validity_thresholds(self):
  self.assertIn('all five',g.VALID['chunked'].lower());self.assertIn('>=12',g.VALID['plant_cell_mode']);self.assertIn('15',g.VALID['plant_cell_mode'])
  self.assertIn('10%',g.HALT['transport_failure_rate']);self.assertIn('5%',g.HALT['finish_reason_length_rate'])
 def test_no_secrets_or_model_calls(self):
  from pathlib import Path
  s=Path(g.__file__).read_text();self.assertNotIn('NVIDIA_API_KEY',s);self.assertNotIn('OpenAI(',s)
if __name__=='__main__':unittest.main()
