"""Single-instance activation and configurable Windows hotkey without keyboard hooks."""
import hashlib
import os
import re
import sys
from PySide6 import QtCore as C, QtNetwork as N


def instance_name(path):
    canonical=os.path.normcase(str(path.resolve()))
    return 'threadback-'+hashlib.sha256(canonical.encode()).hexdigest()[:28]


def wake_existing(name, timeout=2500):
    socket=N.QLocalSocket();timer=C.QElapsedTimer();timer.start()
    while timer.elapsed()<timeout:
        socket.connectToServer(name)
        if socket.waitForConnected(200):
            socket.write(b'show');socket.flush();socket.waitForBytesWritten(200);socket.disconnectFromServer();return True
        socket.abort();C.QThread.msleep(80)
    return False


def activation_server(name, callback, parent):
    # Only invoked after the database lock has been acquired.
    N.QLocalServer.removeServer(name);server=N.QLocalServer(parent);server.setSocketOptions(N.QLocalServer.UserAccessOption)
    if not server.listen(name):return None
    def received():
        while server.hasPendingConnections():
            socket=server.nextPendingConnection()
            # The endpoint accepts a single harmless action: show the existing UI.
            callback();socket.disconnectFromServer();socket.deleteLater()
    server.newConnection.connect(received);return server


def parse_hotkey(sequence):
    parts=sequence.split('+');key=parts[-1].upper();mod=0
    mods={'CTRL':2,'ALT':1,'SHIFT':4}
    for p in parts[:-1]:
        if p.upper() not in mods or mod & mods[p.upper()]:raise ValueError('請使用 Ctrl / Alt / Shift 組合')
        mod|=mods[p.upper()]
    if not mod:raise ValueError('至少需要一個修飾鍵')
    if key=='SPACE':vk=0x20
    elif re.fullmatch('[A-Z0-9]',key):vk=ord(key)
    elif re.fullmatch('F(?:[1-9]|1[0-2])',key):vk=0x70+int(key[1:])-1
    else:raise ValueError('請選擇字母、數字、Space 或 F1–F12')
    return mod|0x4000,vk


class HotkeyController(C.QAbstractNativeEventFilter):
    def __init__(self,app,callback):
        super().__init__();self.app=app;self.callback=callback;self.id=None;self.sequence=None;app.installNativeEventFilter(self)

    def configure(self,sequence):
        import ctypes
        if sequence==self.sequence:return
        mod,vk=parse_hotkey(sequence);new=2 if self.id==1 else 1
        if not ctypes.windll.user32.RegisterHotKey(None,new,mod,vk):raise ValueError('快捷鍵已被其他程式使用或 Windows 拒絕註冊')
        if self.id is not None:ctypes.windll.user32.UnregisterHotKey(None,self.id)
        self.id=new;self.sequence=sequence

    def nativeEventFilter(self,event_type,message):
        if sys.platform=='win32' and bytes(event_type) in (b'windows_generic_MSG',b'windows_dispatcher_MSG'):
            from ctypes import wintypes
            msg=wintypes.MSG.from_address(int(message))
            if msg.message==0x312 and msg.wParam==self.id:C.QTimer.singleShot(0,self.callback);return True,0
        return False,0

    def close(self):
        import ctypes
        if self.id is not None:ctypes.windll.user32.UnregisterHotKey(None,self.id)
        self.app.removeNativeEventFilter(self)
