import argparse, pathlib, sys, os
from PySide6 import QtCore as C, QtWidgets as W
from threadback.store import Store
from threadback.ui import Main
from threadback.onboarding import PAGES, screenshot_path
from threadback.desktop import instance_name, wake_existing, activation_server, HotkeyController

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=pathlib.Path);parser.add_argument('--smoke-test',action='store_true');args=parser.parse_args()
    root=pathlib.Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
    path=(args.data or root/'data'/'threadback.db').resolve();app=W.QApplication(sys.argv[:1]);app.setApplicationName('Threadback');app.setQuitOnLastWindowClosed(True)
    try:path.parent.mkdir(parents=True,exist_ok=True)
    except OSError as e:W.QMessageBox.critical(None,'資料目錄無法寫入',str(e));return 1
    lock=C.QLockFile(str(path)+'.lock');lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if wake_existing(instance_name(path)):return 0
        W.QMessageBox.information(None,'續線已開啟','此資料庫正在使用中，請從系統匣開啟續線。');return 1
    try:store=Store(path)
    except Exception as e:W.QMessageBox.critical(None,'資料無法開啟',str(e));return 1
    win=Main(store);win.show()
    if args.smoke_test:
        win.editor.setPlainText("Portable smoke test / 測試");ok=win.flush() and all(screenshot_path(page[2]).is_file() for page in PAGES);win.allow_exit=True;win.close();store.close();lock.unlock();return 0 if ok else 1
    server=activation_server(instance_name(path),win.show_main,app)
    C.QTimer.singleShot(0,win.startup_context)
    if sys.platform=='win32':
        hotkey=HotkeyController(app,win.capture);win.hotkey_controller=hotkey
        try:hotkey.configure(store.setting('capture_hotkey','Ctrl+Alt+Space'))
        except ValueError as e:win.status.setText(str(e)+'；可從指令面板重新設定。')
    else:hotkey=None
    try:return app.exec()
    finally:
        if hotkey:hotkey.close()
        if server:server.close()
        store.close();lock.unlock()

if __name__=='__main__':raise SystemExit(main())
