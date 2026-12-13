import datetime as dt
import pathlib
import sqlite3
import tempfile
import unittest
import subprocess
import sys
import zipfile
from threadback.store import Store,now
from threadback.desktop import parse_hotkey

class ContextTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name);self.s=Store(self.root/'data.db')
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def test_workspaces_pin_search_and_position(self):
        a=self.s.create('中文 查詢效能','work','A','Alpha');b=self.s.create('English SQL trace','work','B','Beta')
        self.assertEqual([r['id'] for r in self.s.summaries('查詢效能')],[a]);self.assertEqual([r['id'] for r in self.s.summaries('中文')],[a]);self.assertEqual([r['id'] for r in self.s.summaries('SQL')],[b]);self.assertEqual([r['id'] for r in self.s.summaries(project='Alpha')],[a]);self.assertTrue(self.s.pin(a));self.assertEqual(self.s.summaries()[0]['id'],a);self.assertFalse(self.s.pin(a))
        self.s.save(a,'updated 查詢','A','','Alpha',5,2);self.assertFalse(self.s.summaries('效能'));self.assertEqual(self.s.summaries('updated')[0]['id'],a)
    def test_parking_triggers_and_completion(self):
        a=self.s.create('manual');b=self.s.create('time');c=self.s.create('after');d=self.s.create('project');e=self.s.create('work','work',project='Alpha')
        self.s.park(a,'manual');self.s.park(b,'time',now());self.s.park(c,'after',e);self.s.park(d,'project','Alpha');self.assertEqual({r['item'] for r in self.s.parking_items() if r['ready']},{b})
        self.s.activate(e);self.s.complete(e);self.assertEqual({r['item'] for r in self.s.parking_items() if r['ready']},{b,c,d});self.assertEqual(self.s.summaries(),[]);self.s.unpark(a);self.assertEqual(self.s.summaries()[0]['id'],a)
    def test_jump_preserves_other_frames_and_branch_tree(self):
        a=self.s.create('main','work');b=self.s.branch(a,'idea');c=self.s.branch(b,'other');frames=self.s.frames();self.assertEqual(self.s.jump_frame(frames[-1]['seq']),a);self.assertEqual(self.s.frames()[0]['item'],b);self.assertEqual({r['id'] for r in self.s.branch_tree(c)},{a,b,c})
    def test_lossless_compression_history_and_restore(self):
        text='中文 long content '*1000;a=self.s.create(text,'work');original=self.s.db.execute('SELECT id FROM revisions WHERE item=?',(a,)).fetchone()[0]
        for i in range(25):self.s.save(a,text+str(i),'','','',0,0)
        self.assertGreater(self.s.compact_history(keep=5),0);self.assertEqual(self.s.revision_detail(a,original)['body'],text);self.assertTrue(self.s.history_matches('中文 long'));self.s.restore_revision(a,original);self.assertEqual(self.s.get(a)['body'],text)
        path=self.root/'backup.zip';self.s.backup(path);self.assertEqual(self.s.verify_backup(path)['schema'],2);dst=self.root/'restore.db';self.s.restore(path,dst);restored=Store(dst)
        try:self.assertEqual(restored.revision_detail(a,original)['body'],text)
        finally:restored.close()
    def test_migrate_v1_and_invalid_backup(self):
        path=self.root/'v1.db';db=sqlite3.connect(path);db.execute('PRAGMA user_version=1');db.close();old=Store(path)
        try:self.assertEqual(old.db.execute('PRAGMA user_version').fetchone()[0],2)
        finally:old.close()
        p=self.root/'bad.zip';self.s.backup(p)
        with zipfile.ZipFile(p) as z:manifest=z.read('manifest.json');data=z.read('threadback.db')
        with zipfile.ZipFile(p,'w') as z:z.writestr('manifest.json',manifest);z.writestr('threadback.db',data+b'changed')
        with self.assertRaises(ValueError):self.s.verify_backup(p)
    def test_forced_process_exit_recovers_committed_and_not_uncommitted(self):
        path=self.root/'crash.db'
        script="from threadback.store import Store;import sys,os;s=Store(sys.argv[1]);x=s.create(sys.argv[2]);s.db.execute('UPDATE items SET body=? WHERE id=?',('UNCOMMITTED',x));os._exit(42)"
        for i in range(12):
            r=subprocess.run([sys.executable,'-c',script,str(path),str(i)],capture_output=True,timeout=10);self.assertEqual(r.returncode,42,r.stderr)
        recovered=Store(path)
        try:self.assertEqual({r['body'] for r in recovered.items()},{str(i) for i in range(12)})
        finally:recovered.close()
    def test_hotkey_validation(self):
        self.assertEqual(parse_hotkey('Ctrl+Alt+Space'),(0x4003,0x20));self.assertEqual(parse_hotkey('Ctrl+Shift+F8'),(0x4006,0x77))
        for value in ['A','Ctrl+Ctrl+A','Ctrl+Alt+','Meta+A','Ctrl+Space, Ctrl+B']:
            with self.assertRaises(ValueError):parse_hotkey(value)
