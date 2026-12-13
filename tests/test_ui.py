import os,pathlib,tempfile,unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from threadback.store import Store
from threadback.ui import Main,Capture,TaskDialog

class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.s=Store(pathlib.Path(self.tmp.name)/'data.db');self.w=Main(self.s)
    def tearDown(self):self.w.allow_exit=True;self.w.close();self.s.close();self.tmp.cleanup()
    def test_first_typing_capture_return(self):
        self.w.editor.setPlainText('first\n- [ ] task');self.assertTrue(self.w.flush());a=self.w.current;d=Capture(self.w);d.editor.setPlainText('interrupt');d.expand();self.assertNotEqual(a,self.w.current);self.w.go_back();self.assertEqual(a,self.w.current);self.assertIn('first',self.w.editor.toPlainText());self.assertEqual(len(self.s.tasks()),1)
    def test_capture_close_and_reopen(self):
        c=Capture(self.w);c.editor.setPlainText('leave me');c.reject();d=Capture(self.w);self.assertEqual(d.editor.toPlainText(),'leave me');d.finish();self.assertIsNone(self.s.setting('draft'))
    def test_vscode_import_dialog_creates_note(self):
        from unittest.mock import patch
        from PySide6 import QtCore as C, QtWidgets as W
        from threadback.vscode_import import Draft
        draft=Draft('untitled:Untitled-1','A prompt','latest text','scope','fixture')
        def act():
            dialog=W.QApplication.activeModalWidget()
            buttons=dialog.findChildren(W.QPushButton)
            next(b for b in buttons if b.text()=='匯入所選分頁').click()
        with patch('threadback.ui.scan_backups',return_value=([draft],[])), patch.object(W.QMessageBox,'information'):
            C.QTimer.singleShot(0,act); self.w.import_vscode()
        self.assertEqual(self.s.items()[0]['body'],'latest text')

    def test_markdown_preview(self):
        self.w.editor.setPlainText('# Title\n\n**bold**');self.w.toggle_preview();self.assertIn('Title',self.w.preview.toPlainText());self.w.toggle_preview();self.assertEqual(self.w.editor.toPlainText(),'# Title\n\n**bold**')

if __name__=='__main__':unittest.main()
