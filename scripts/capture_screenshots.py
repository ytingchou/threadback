"""Capture real Qt widgets using only a temporary, fictional workspace."""
import os
import pathlib
import sys
import tempfile
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6 import QtCore as C, QtWidgets as W
from threadback.store import Store
from threadback.ui import Main, Capture, TaskDialog
from threadback.vscode_import import Draft
from threadback.onboarding import WelcomeDialog

OUTPUT = ROOT / 'docs' / 'screenshots'
OUTPUT.mkdir(parents=True, exist_ok=True)
app = W.QApplication([])


def capture(widget, filename):
    widget.show(); app.processEvents(); widget.repaint(); app.processEvents()
    if not widget.grab().save(str(OUTPUT / filename)):
        raise RuntimeError(f'Failed to capture {filename}')


with tempfile.TemporaryDirectory() as tmp:
    store = Store(pathlib.Path(tmp) / 'demo.db')
    main = Main(store)
    main.resize(1320, 820)
    base = store.create('## 目前進度\n\n已確認兩種測試情境，下一步比較結果。\n\n## 給 AI 的 prompt\n\n請先找出效能瓶頸，列出可驗證的假設。\n暫時不要修改程式碼。\n\n- [ ] 整理測試結果\n- [ ] 回覆同事的問題', 'work', 'API 效能調查', 'Project Atlas')
    item = store.get(base)
    store.save(base, item['body'], item['title'], '比較兩份 execution plan，確認差異。', item['project'], 0, 0)
    store.create('整理會議結論及待辦。', 'work', '本週會議記錄', 'Project Atlas')
    store.create('試試不同的 API 回傳格式。', 'capture', '下次想試的方向', 'Project Orbit')
    store.create('確認新的資料驗證流程。','work','資料遷移驗證','Project Atlas')
    store.create('整理待確認的問題和驗收條件。','work','待確認的使用者回報','Project Orbit')
    store.create('整理要交給 AI 的背景資訊。','capture','下週 Prompt 草稿','Project Atlas')
    main.refresh_workspaces(); store.pin(base); main.load(base); capture(main, 'workspace.png')
    main.theme();capture(main,'dark.png');main.theme()
    main.toggle_focus();capture(main,'focus.png');main.toggle_focus()
    main.workspace.setCurrentIndex(main.workspace.findData('Project Atlas')); capture(main,'project-workspace.png')
    main.load(base); capture(main,'pinned.png')
    main.workspace.setCurrentIndex(0); main.load(base)
    draft = Capture(main); draft.editor.setPlainText('突然想到：\n\n下次測試要加入不同的資料量。\n- [ ] 補上壓力測試情境'); draft.flush(); capture(draft,'capture.png')
    draft.expand(); main.head.setText('臨時插單：壓力測試'); main.next.setText('先準備三種測試資料量。'); main.flush(); capture(main,'return.png')
    task = store.tasks()[0];store.task_schedule(task['id'],'2027-01-05T09:00:00+00:00','2027-01-05T08:00:00+00:00')
    task_dialog = TaskDialog(main); capture(task_dialog,'tasks.png'); task_dialog.close()
    drafts = [Draft('untitled:Untitled-1','Untitled-1 · API prompt','## 給 AI 的 prompt\n\n比較這兩個實作的差異。','demo','Demo backup'),Draft('untitled:Untitled-2','Untitled-2 · 會議記錄','- [ ] 確認交付範圍','demo','Demo backup')]
    def grab_import():
        dialog = app.activeModalWidget(); capture(dialog,'vscode-import.png'); dialog.reject()
    with patch('threadback.ui.scan_backups',return_value=(drafts,[])):
        C.QTimer.singleShot(0,grab_import); main.import_vscode()
    def grab_backup():
        dialog = app.activeModalWidget(); capture(dialog,'backup.png'); dialog.reject()
    C.QTimer.singleShot(0,grab_backup); main.backups()
    # Additional v0.2 context screens, all populated with demo data.
    parked=store.create('研究另一項假設。','capture','稍後驗證快取策略','Project Atlas');store.park(parked,'time','2026-01-01T09:00:00+00:00')
    def grab_dialog(filename):
        dialog=app.activeModalWidget();capture(dialog,filename);dialog.reject()
    store.task_schedule(task['id'],'2026-01-01T09:00:00+00:00','2026-01-01T08:00:00+00:00')
    C.QTimer.singleShot(0,lambda:grab_dialog('resume.png')); main.resume_center()
    C.QTimer.singleShot(0,lambda:grab_dialog('parking.png')); main.parking_dialog()
    def grab_park_settings():
        dialog=app.activeModalWidget()
        dialog.findChildren(W.QComboBox)[0].setCurrentIndex(1)
        capture(dialog,'park-settings.png');dialog.reject()
    C.QTimer.singleShot(0,grab_park_settings); main.park_current()
    C.QTimer.singleShot(0,lambda:grab_dialog('stack.png')); main.stack_dialog()
    branch=store.branch(base,'## 實驗方向\n\n比較不同 cache 策略。');main.load(branch);main.head.setText('測試快取策略');main.flush()
    main.editor.appendPlainText('\n- 測試兩種快取有效期。'); main.flush()
    def grab_timeline():
        dialog=app.activeModalWidget()
        next(b for b in dialog.findChildren(W.QPushButton) if b.text()=='與分支時來源比較').click()
        capture(dialog,'timeline.png');dialog.reject()
    C.QTimer.singleShot(0,grab_timeline); main.branch_timeline()
    with patch.object(W.QInputDialog,'getText',return_value=('cache',True)):
        C.QTimer.singleShot(0,lambda:grab_dialog('history-search.png'));main.history_search()
    C.QTimer.singleShot(0,lambda:grab_dialog('command-palette.png'));main.command_palette()
    # The actual settings dialog, with a stand-in controller so the demo never registers a system hotkey.
    main.hotkey_controller=object()
    C.QTimer.singleShot(0,lambda:grab_dialog('hotkey.png'));main.hotkey_settings()
    main.hotkey_controller=None
    guide = WelcomeDialog(main); capture(guide,'onboarding.png'); guide.close()
    main.allow_exit=True; main.close(); store.close()
# Optimize PNGs for README and bundled tutorial without changing their dimensions.
try:
    from PIL import Image
    for path in OUTPUT.glob('*.png'):
        with Image.open(path) as im: result=im.convert('RGB').quantize(colors=256,dither=Image.Dither.NONE)
        result.save(path,optimize=True)
except ImportError:
    pass
print('Captured:', ', '.join(p.name for p in sorted(OUTPUT.glob('*.png'))))
