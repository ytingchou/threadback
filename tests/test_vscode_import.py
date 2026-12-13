import json
import pathlib
import tempfile
import unittest
from threadback.store import Store
from threadback.vscode_import import parse_backup, scan_backups, read_live_export

class VSCodeImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = pathlib.Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def backup(self, workspace, scheme, name, data):
        path = self.root / 'Backups' / workspace / scheme / name
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data); return path
    def test_scan_multiple_workspaces_and_preserve_exact_body(self):
        body = '中文\r\n\n- [ ] 待辦\n'
        source = self.backup('one', 'untitled', '123', b'untitled:Untitled-1 {"typeId":""}\n' + body.encode())
        self.backup('two', 'file', '456', b'file:///c%3A/work/my%20file.txt {"typeId":""}\nunsaved changes')
        self.backup('two', 'untitled', '789', b'untitled:Untitled-1\nother window')
        self.backup('two', 'file', 'bad', b'file:///x {"typeId":"notebook"}\nignored')
        drafts, issues = scan_backups([self.root, self.root / 'Backups'])
        self.assertEqual(len(drafts), 3); self.assertEqual(len(issues), 1)
        result = next(d for d in drafts if d.body == body)
        self.assertEqual(result.body, body); self.assertTrue(result.title.startswith('Untitled-1')); self.assertEqual(source.read_bytes(), b'untitled:Untitled-1 {"typeId":""}\n' + body.encode())
        self.assertEqual(next(d.title for d in drafts if d.body=='unsaved changes'), 'my file.txt')
    def test_dedup_and_changed_snapshot_never_overwrite(self):
        p = self.backup('one', 'untitled', '123', b'untitled:Untitled-1\nfirst')
        drafts,_=scan_backups([self.root]); store=Store(self.root/'db')
        try:
            ids, skipped=store.import_vscode(drafts); self.assertEqual((len(ids),skipped),(1,0))
            self.assertEqual(store.import_vscode(drafts),([],1))
            store.save(ids[0],'edited in Threadback','','','VS Code 匯入',0,0)
            p.write_bytes(b'untitled:Untitled-1\nchanged in Code')
            new,_=scan_backups([self.root]); self.assertEqual(len(store.import_vscode(new)[0]),1)
            self.assertEqual(store.get(ids[0])['body'],'edited in Threadback')
        finally: store.close()
    def test_live_export(self):
        p=self.root/'export.json'; body='  prompt\n\n中文\n'
        p.write_text(json.dumps({'format':'threadback-vscode-drafts-v1','scope':'window-a','drafts':[{'uri':'untitled:Untitled-1','title':'Prompt','body':body},{'uri':'bad'}]}),encoding='utf-8')
        drafts,issues=read_live_export(p); self.assertEqual(len(drafts),1);self.assertEqual(drafts[0].body,body);self.assertEqual(len(issues),1)
    def test_corruption_and_empty_content(self):
        for data in (b'broken', b'file:///x\n\xff', b'file:///x\n\x00', b'file:///x {bad}\ntext'):
            with self.assertRaises(ValueError): parse_backup(data,'s','o')
        self.assertEqual(parse_backup(b'file:///x\n','s','o').body,'')
