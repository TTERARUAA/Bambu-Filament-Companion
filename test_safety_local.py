import copy, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import companion as c
from test_companion_task_snapshot import TASK, A, DEV

class Safety(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name)
        for k,v in [('LEDGER',p/'ledger.json'),('STATUS',p/'status.json'),('LOG',p/'log'),('DATA',p)]:
            q=patch.object(c,k,v); q.start(); self.addCleanup(q.stop)
        self.l=c.default_ledger(); self.l['initialized']=True; self.l['baselineTaskId']=90000; self.l['lastSeenTaskId']=90000
        self.l['taskSpools']['90001']={f'{DEV}|255|0':{'spoolId':'1001'}}
        c.atomic_json(c.LEDGER,self.l)
        self.task=dict(TASK,status=2)
        self.fetch=patch.object(c,'fetch_tasks_for_cycle',return_value=([self.task],90001,1)); self.fetch.start(); self.addCleanup(self.fetch.stop)
        self.api=patch.object(c,'api_json',return_value={'hits':[copy.deepcopy(A)]}); self.api.start(); self.addCleanup(self.api.stop)
        q=patch.object(c,'refresh_running_studio',return_value='mock'); q.start(); self.addCleanup(q.stop)
    def test_ambiguous_write_is_never_retried_after_restart(self):
        with patch.object(c,'update_spool',side_effect=TimeoutError('unknown result')) as update:
            self.assertEqual(c.cycle(),0); self.assertEqual(c.cycle(),0)
            self.assertEqual(update.call_count,1)
            self.assertIn('1001',c.ledger_load()['inflight']['90001'])
            self.assertIn('90001',c.ledger_load()['pending'])
    def test_failed_print_is_pending_without_estimate(self):
        self.task['status']=3
        with patch.object(c,'update_spool') as update:
            self.assertEqual(c.cycle(),0); update.assert_not_called()
            self.assertIn('90001',c.ledger_load()['pending'])
    def test_preexisting_task_is_not_charged(self):
        self.l['baselineTaskId']=90001; c.atomic_json(c.LEDGER,self.l)
        with patch.object(c,'update_spool') as update:
            self.assertEqual(c.cycle(),0); update.assert_not_called()
    def test_offline_does_not_write_or_mark_processed(self):
        with patch.object(c,'fetch_tasks_for_cycle',side_effect=TimeoutError('offline')), patch.object(c,'update_spool') as update:
            self.assertEqual(c.cycle(),2); update.assert_not_called()
            self.assertFalse(c.ledger_load()['processed'])

if __name__=='__main__': unittest.main()
