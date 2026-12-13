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

    def test_onboarding_pages_and_first_run(self):
        from threadback.onboarding import WelcomeDialog, PAGES
        from unittest.mock import patch
        dialog=WelcomeDialog(self.w)
        self.assertEqual(dialog.index,0); self.assertFalse(dialog.previous.isEnabled())
        for i in range(len(PAGES)):
            self.assertFalse(dialog.pixmap.isNull(), PAGES[i][2]); self.assertEqual(dialog.index,i)
            if i < len(PAGES)-1: dialog.advance()
        dialog.back(); self.assertEqual(dialog.index,len(PAGES)-2); dialog.advance(); dialog.advance()
        self.assertEqual(dialog.result(),1)
        with patch('threadback.ui.WelcomeDialog') as guide:
            self.w.maybe_show_onboarding(); self.w.maybe_show_onboarding(); self.assertEqual(guide.call_count,1)
            self.assertTrue(self.s.setting('onboarding_seen')); self.w.show_onboarding(); self.assertEqual(guide.call_count,2)
        self.assertFalse(self.s.items())

    def test_onboarding_topic_navigation_and_p0_coverage(self):
        from threadback.onboarding import WelcomeDialog,PAGES
        required={'resume.png','stack.png','park-settings.png','parking.png','project-workspace.png','pinned.png','timeline.png','history-search.png','command-palette.png','hotkey.png','tasks.png','vscode-import.png','backup.png'}
        self.assertTrue(required <= {page[2] for page in PAGES})
        dialog=WelcomeDialog(self.w)
        dialog.topic.setCurrentIndex(10)
        self.assertEqual(dialog.index,10)
        self.assertEqual(dialog.heading.text(),PAGES[10][0])
        dialog.back(); self.assertEqual(dialog.topic.currentIndex(),9)
        dialog.topic.setCurrentIndex(len(PAGES)-1)
        self.assertEqual(dialog.next.text(),'開始使用')
        dialog.skip.click();self.assertEqual(dialog.result(),0)

    def test_existing_workspace_does_not_interrupt(self):
        from unittest.mock import patch
        from threadback.onboarding import WelcomeDialog
        self.s.create('existing','work')
        with patch('threadback.ui.WelcomeDialog') as guide:
            self.w.maybe_show_onboarding(); guide.assert_not_called()

    def test_task_dialog_can_close(self):
        self.s.create('- [ ] task','work')
        dialog=TaskDialog(self.w); dialog.reject(); self.assertEqual(dialog.result(),0)

    def test_premium_layout_focus_theme_and_selection(self):
        from PySide6 import QtCore as C
        self.w.resize(860,560);self.w.show();self.app.processEvents()
        self.assertLessEqual(self.w.size().width(),1000)
        a=self.s.create('first','work','First','Project')
        b=self.s.create('second','work','Second','Project')
        self.w.refresh_workspaces();self.w.load(a)
        self.assertEqual(self.w.list.count(),2)
        item=next(self.w.list.item(i) for i in range(self.w.list.count()) if self.w.list.item(i).data(C.Qt.UserRole)==b)
        self.w.pick(item);self.assertEqual(self.w.current,b)
        self.w.editor.appendPlainText('## pending')
        self.w.toggle_focus();self.app.processEvents()
        self.assertFalse(self.w.rail.isVisible());self.assertFalse(self.w.library.isVisible());self.assertTrue(self.w.editor.isVisible())
        self.assertIn('pending',self.w.editor.toPlainText())
        self.w.theme();self.assertTrue(self.s.setting('dark'));self.assertTrue(self.w.list.property('dark'))
        self.w.focus_search();self.app.processEvents()
        self.assertTrue(self.w.rail.isVisible());self.assertTrue(self.w.library.isVisible())
        self.assertTrue(self.w.flush());self.assertIn('pending',self.s.get(b)['body'])
        self.w.theme();self.assertFalse(self.s.setting('dark'))

    def test_markdown_preview(self):
        self.w.editor.setPlainText('# Title\n\n**bold**');self.w.toggle_preview();self.assertIn('Title',self.w.preview.toPlainText());self.w.toggle_preview();self.assertEqual(self.w.editor.toPlainText(),'# Title\n\n**bold**')

if __name__=='__main__':unittest.main()
