import datetime as dt, pathlib, tempfile, unittest, zipfile
from threadback.store import Store,now

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name);self.s=Store(self.root/'data.db')
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def test_nested_interrupt_and_restart(self):
        a=self.s.create('first','work');self.s.save(a,'first','','next','Project',3,7);b=self.s.create('second');self.s.expand(b,a);c=self.s.create('third');self.s.expand(c,b)
        self.s.close();self.s=Store(self.root/'data.db');self.assertEqual(self.s.setting('active'),c);self.assertEqual(self.s.back(),b);self.assertEqual(self.s.back(),a);self.assertEqual(self.s.get(a)['cursor'],3);self.assertEqual(self.s.get(a)['scroll'],7);self.assertIsNone(self.s.back())
    def test_branch_snapshot_and_conclusion(self):
        a=self.s.create('original','work');b=self.s.branch(a,'experiment');self.s.save(b,'result','','','',0,0);self.assertEqual(self.s.get(a)['body'],'original');self.assertEqual(self.s.return_conclusion(b,'result'),a);body=self.s.get(a)['body'];self.assertIn('result',body);self.s.return_conclusion(b,'result');self.assertEqual(body,self.s.get(a)['body']);self.assertEqual(self.s.get(b)['body'],'result')
    def test_task_dates_reminder_completion(self):
        a=self.s.create('- [ ] follow up','work');t=self.s.tasks()[0];due=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=2)).isoformat();self.s.task_schedule(t['id'],due,now());self.assertEqual(len(self.s.due()),1);self.s.save(a,'meeting\n- [ ] follow up','','','',0,0);self.assertEqual(self.s.tasks()[0]['due'],due);self.s.task_done(t['id']);self.assertIn('[x]',self.s.get(a)['body']);self.assertFalse(self.s.due());self.s.task_done(t['id']);self.assertIn('[ ]',self.s.get(a)['body']);self.assertFalse(self.s.due())
    def test_backup_restore_export(self):
        a=self.s.create('中文\n- [ ] 任務','work');self.s.activate(a);self.s.task_schedule(self.s.tasks()[0]['id'],now(),now());backup=self.root/'backup.zip';self.s.backup(backup);dst=self.root/'restored.db';Store.restore(backup,dst);b=Store(dst)
        try:self.assertEqual(b.get(a)['body'],self.s.get(a)['body']);self.assertEqual(b.setting('active'),a);self.assertEqual(len(b.tasks()),1)
        finally:b.close()
        with self.assertRaises(ValueError):Store.restore(backup,dst)
        self.s.export(self.root/'export.zip');withzip=zipfile.ZipFile(self.root/'export.zip');self.assertEqual(withzip.read('notes/'+a+'.md').decode(),self.s.get(a)['body']);withzip.close()
    def test_revision_recovery_and_trash(self):
        a=self.s.create('old','work');old=self.s.revisions(a)[0]['id'];self.s.save(a,'new','','','',0,0);self.s.restore_revision(a,old);self.assertEqual(self.s.get(a)['body'],'old');self.assertIn('new',[r['body'] for r in self.s.revisions(a)]);self.s.delete(a);self.assertFalse(self.s.items());self.s.recover(a);self.assertEqual(self.s.items()[0]['id'],a)
    def test_invalid_restore(self):
        p=self.root/'bad.zip'
        with zipfile.ZipFile(p,'w') as z:z.writestr('../evil','bad');z.writestr('manifest.json','{}')
        with self.assertRaises(ValueError):Store.restore(p,self.root/'recovered.db')
        self.assertFalse((self.root/'recovered.db').exists())

if __name__=='__main__':unittest.main()
