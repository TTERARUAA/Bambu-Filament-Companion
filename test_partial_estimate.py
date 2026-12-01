import unittest
from partial_estimate import estimate
class Estimator(unittest.TestCase):
 def sample(self,**changes):
  x={'observed_at':1000,'state':'RUNNING','layer':50,'total_layers':100,'percent':50};x.update(changes);return x
 def test_layer_estimate(self):
  e=estimate(20,self.sample(),1010);self.assertEqual(e['grams'],10);self.assertEqual(e['confidence'],'низкая')
 def test_percent_only(self):self.assertEqual(estimate(20,self.sample(layer=None,total_layers=None,percent=25),1010)['grams'],5)
 def test_preheating_no_progress(self):self.assertIsNone(estimate(20,self.sample(layer=0,percent=0),1010))
 def test_no_progress(self):self.assertIsNone(estimate(20,self.sample(layer=None,total_layers=None,percent=None),1010))
 def test_stale_telemetry(self):self.assertIsNone(estimate(20,self.sample(),1300))
 def test_paused(self):self.assertIsNone(estimate(20,self.sample(state='PAUSE'),1010))
 def test_ambiguous_layer_and_percent(self):self.assertIsNone(estimate(20,self.sample(layer=10,percent=90),1010))
 def test_spool_changed(self):self.assertIsNone(estimate(20,self.sample(),1010,False))
 def test_close_to_finish(self):self.assertAlmostEqual(estimate(20,self.sample(layer=99,percent=99),1010)['grams'],19.8)
 def test_zero_and_nans(self):self.assertIsNone(estimate(float('nan'),self.sample(),1010))
if __name__=='__main__':unittest.main()
