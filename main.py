import argparse, pathlib, sys, os
from PySide6 import QtCore as C, QtWidgets as W
from threadback.store import Store
from threadback.ui import Main
from threadback.onboarding import PAGES, screenshot_path

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=pathlib.Path);parser.add_argument('--smoke-test',action='store_true');args=parser.parse_args()
    root=pathlib.Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
    path=(args.data or root/'data'/'threadback.db').resolve();app=W.QApplication(sys.argv[:1]);app.setApplicationName('Threadback');app.setQuitOnLastWindowClosed(True)
    try:path.parent.mkdir(parents=True,exist_ok=True)
    except OSError as e:W.QMessageBox.critical(None,'資料目錄無法寫入',str(e));return 1
    lock=C.QLockFile(str(path)+'.lock');lock.setStaleLockTime(0)
    if not lock.tryLock(0):W.QMessageBox.information(None,'續線已開啟','此資料庫正在使用中，請從系統匣開啟續線。');return 1
    try:store=Store(path)
    except Exception as e:W.QMessageBox.critical(None,'資料無法開啟',str(e));return 1
    win=Main(store);win.show()
    if args.smoke_test:
        win.editor.setPlainText("Portable smoke test / 測試");ok=win.flush() and all(screenshot_path(page[2]).is_file() for page in PAGES);win.allow_exit=True;win.close();store.close();lock.unlock();return 0 if ok else 1
    C.QTimer.singleShot(0, win.maybe_show_onboarding)
    # RegisterHotKey works without a keyboard hook. Failure leaves the toolbar available.
    hotkey=None
    if sys.platform=='win32':
        import ctypes
        from ctypes import wintypes
        class Hotkey(C.QAbstractNativeEventFilter):
            def nativeEventFilter(self,event_type,message):
                if bytes(event_type) in (b'windows_generic_MSG',b'windows_dispatcher_MSG'):
                    msg=wintypes.MSG.from_address(int(message))
                    if msg.message==0x312 and msg.wParam==1:C.QTimer.singleShot(0,win.capture);return True,0
                return False,0
        hotkey=Hotkey();app.installNativeEventFilter(hotkey)
        if not ctypes.windll.user32.RegisterHotKey(None,1,0x4000|0x0001|0x0002,0x20):win.status.setText('全域快捷鍵 Ctrl+Alt+Space 已被使用；可從系統匣開啟。')
    try:return app.exec()
    finally:
        if hotkey:ctypes.windll.user32.UnregisterHotKey(None,1)
        store.close();lock.unlock()

if __name__=='__main__':raise SystemExit(main())
