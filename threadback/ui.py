import datetime as dt, os, pathlib, sys, traceback, concurrent.futures
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from .store import Store, now
from .onboarding import WelcomeDialog
from .context_ui import ContextUI
from .vscode_import import default_roots, scan_backups, read_live_export

STYLE='''QWidget{font-family:"Segoe UI","Microsoft JhengHei UI",sans-serif;font-size:14px;color:#243b30;background:#fff} QMainWindow{background:#f5f7f1} QLabel{background:transparent} QWidget#sidebar{background:#f2f5ef} QLabel#brand{font-size:23px;font-weight:600;color:#315e48} QLabel#heading{font-size:27px;font-weight:600} QLabel#muted{color:#65756a;font-size:12px} QLineEdit,QPlainTextEdit,QTextBrowser,QListWidget,QDateTimeEdit{border:1px solid #d9e2d6;border-radius:8px;padding:8px;selection-background-color:#c5dfc8;background:#fff} QPlainTextEdit{font-size:15px;line-height:1.5} QListWidget{border:none;background:transparent;outline:0} QListWidget::item{padding:11px;border-radius:7px} QListWidget::item:selected{background:#dfeadd;color:#203c2c} QPushButton{border:1px solid #d6dfd2;border-radius:8px;padding:8px 13px;background:#fff} QPushButton:hover{background:#edf3e9} QPushButton#primary{background:#315e48;color:white;border:1px solid #315e48} QPushButton#primary:hover{background:#254a37} QPushButton:disabled{color:#a5afa5} QWidget#returnbar{background:#e9f0e5;border-radius:10px} QLineEdit#next{background:#f0f5ec;border:1px solid #d4e2d0} QLabel#error{color:#a14a26;font-weight:600} QCheckBox{spacing:8px} QToolTip{background:#fff;color:#243b30;border:1px solid #d6dfd2}'''

def label(text, name=''):
    x=W.QLabel(text);x.setObjectName(name);x.setWordWrap(True);return x

def button(text, action, primary=False):
    b=W.QPushButton(text);b.clicked.connect(action);b.setObjectName('primary' if primary else '');return b

def row(*widgets):
    x=W.QHBoxLayout();x.setSpacing(8)
    for w in widgets:
        if w is None:x.addStretch(1)
        else:x.addWidget(w)
    return x

def title(x):return x['title'] or next((s.strip()[:44] for s in x['body'].splitlines() if s.strip()),'未命名的思緒')

def icon():
    p=G.QPixmap(64,64);p.fill(C.Qt.transparent);g=G.QPainter(p);g.setRenderHint(G.QPainter.Antialiasing);g.setBrush(G.QColor('#315e48'));g.setPen(C.Qt.NoPen);g.drawRoundedRect(0,0,64,64,15,15);g.setPen(G.QPen(G.QColor('#ffffff'),5,C.Qt.SolidLine,C.Qt.RoundCap));g.drawLine(18,20,46,20);g.drawLine(18,32,37,32);g.drawLine(18,44,46,44);g.end();return G.QIcon(p)

class Capture(W.QDialog):
    def __init__(self,win):
        super().__init__(win);self.win=win;self.store=win.store;self.setWindowTitle('先放這裡 · Threadback');self.resize(620,420);self.setWindowFlag(C.Qt.WindowStaysOnTopHint);self.id=self.store.setting('draft');self.loading=True
        l=W.QVBoxLayout(self);l.setContentsMargins(24,24,24,24);l.addWidget(label('想到什麼，就先寫下來。','heading'));l.addWidget(label('不用先分類。Esc 收起，內容仍會保存。','muted')); self.editor=W.QPlainTextEdit();self.editor.setPlaceholderText('輸入或貼上 Markdown…');l.addWidget(self.editor,1);self.status=label('準備好接住念頭','muted');l.addWidget(self.status)
        if self.id and self.store.get(self.id):self.editor.setPlainText(self.store.get(self.id)['body'])
        else:self.id=None
        l.addLayout(row(button('現在處理',self.expand),button('另試一條路',self.branch),None,button('放好回去',self.finish,True)))
        self.timer=C.QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.flush);self.editor.textChanged.connect(self.changed);self.loading=False;G.QShortcut(G.QKeySequence('Ctrl+Return'),self,activated=self.finish);self.editor.setFocus()
    def changed(self):
        if not self.loading:
            self.status.setText('保存中…')
            if not self.timer.isActive():self.timer.start(250)
    def flush(self):
        self.timer.stop();body=self.editor.toPlainText()
        try:
            if not self.id and body:
                self.id=self.store.create(body,project=self.win.workspace_filter or '');self.store.set('draft',self.id)
            elif self.id:
                x=self.store.get(self.id);self.store.save(self.id,body,x['title'],x['next_step'],x['project'],self.editor.textCursor().position(),self.editor.verticalScrollBar().value())
            self.status.setText('● 已保存於本機');return True
        except Exception as e:self.status.setText('尚未保存：'+str(e));return False
    def finish(self):
        if self.flush():self.store.set('draft',None);self.accept()
    def expand(self):
        if self.flush() and self.id and self.win.flush():
            self.store.expand(self.id,self.win.current);self.win.load(self.id);self.win.showNormal();self.accept()
    def branch(self):
        if not self.win.current:self.expand();return
        if self.flush() and self.win.flush():
            # Preserve the captured text as the same item, with immutable source revision.
            if not self.id:return
            with self.store.tx():
                parent=self.win.current;rev=self.store._revision(parent);p=self.store.get(parent);self.store._push(parent)
                self.store.db.execute("UPDATE items SET kind='branch',parent=?,base_revision=?,project=? WHERE id=?",(parent,rev,p['project'],self.id));self.store._set('draft',None);self.store._set('active',self.id)
            self.win.load(self.id);self.win.showNormal();self.accept()
    def reject(self):
        if self.flush():super().reject()
    def closeEvent(self,e):
        if self.flush():e.accept()
        else:e.ignore()

class TaskDialog(W.QDialog):
    def __init__(self,win):
        super().__init__(win);self.win=win;self.setWindowTitle('待辦與提醒');self.resize(870,520);self.id=None;self.selected=None
        l=W.QVBoxLayout(self);l.setContentsMargins(20,20,20,20);l.addWidget(label('待辦事項','heading'));l.addWidget(label('完成期限與提醒時間各自獨立。','muted'));s=W.QSplitter();self.list=W.QListWidget();s.addWidget(self.list);p=W.QWidget();f=W.QVBoxLayout(p);self.name=label('選擇一項待辦','heading');f.addWidget(self.name);self.due_on=W.QCheckBox('設定完成期限');self.due=W.QDateTimeEdit(C.QDateTime.currentDateTime().addDays(1));self.rem_on=W.QCheckBox('設定提醒');self.rem=W.QDateTimeEdit(C.QDateTime.currentDateTime().addSecs(3600));
        for x in (self.due,self.rem):x.setCalendarPopup(True);x.setDisplayFormat('yyyy/MM/dd HH:mm')
        for x in (self.due_on,self.due,self.rem_on,self.rem):f.addWidget(x)
        self.due_on.toggled.connect(self.due.setEnabled);self.rem_on.toggled.connect(self.rem.setEnabled);f.addWidget(label('時間以 Windows 本機時區顯示。','muted'));f.addWidget(button('更新日期與提醒',self.save,True));f.addWidget(button('10 分鐘後提醒',self.snooze));f.addWidget(button('完成 / 重新開啟',self.toggle_done));f.addWidget(button('接著做這件事',self.open,True));f.addStretch();s.addWidget(p);s.setSizes([500,350]);l.addWidget(s,1);self.list.currentItemChanged.connect(self.choose);self.refresh()
    def refresh(self):
        self.list.clear()
        for t in self.win.store.tasks(project=self.win.workspace_filter):
            date=dt.datetime.fromisoformat(t['due']).astimezone().strftime('%m/%d %H:%M') if t['due'] else '無期限';it=W.QListWidgetItem(('✓ ' if t['done'] else '□ ')+t['text']+'\n'+date+' · '+(t['project'] or '未分類'));it.setData(C.Qt.UserRole,dict(t));self.list.addItem(it)
        if self.list.count():self.list.setCurrentRow(0)
    def choose(self,it,old=None):
        self.selected=it.data(C.Qt.UserRole) if it else None
        if not self.selected:return
        t=self.selected;self.name.setText(t['text']);self.due_on.setChecked(bool(t['due']));self.rem_on.setChecked(bool(t['reminder']));self.due.setEnabled(bool(t['due']));self.rem.setEnabled(bool(t['reminder']))
        for w,v in ((self.due,t['due']),(self.rem,t['reminder'])):
            if v:w.setDateTime(C.QDateTime.fromSecsSinceEpoch(int(dt.datetime.fromisoformat(v).timestamp())))
    def save(self):
        if not self.selected:return
        def cv(w):return dt.datetime.fromtimestamp(w.dateTime().toSecsSinceEpoch(),dt.timezone.utc).isoformat()
        self.win.store.task_schedule(self.selected['id'],cv(self.due) if self.due_on.isChecked() else None,cv(self.rem) if self.rem_on.isChecked() else None);self.refresh()
    def snooze(self):
        if self.selected:self.win.store.task_schedule(self.selected['id'],self.selected['due'],(dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=10)).isoformat());self.refresh()
    def toggle_done(self):
        if self.selected:self.win.store.task_done(self.selected['id']);self.win.reload_current();self.refresh()
    def open(self):
        if not self.selected:return
        t=self.selected;self.win.store.ack(t['id']);self.win.interrupt_open(t['item']);block=self.win.editor.document().findBlockByNumber(t['line']);c=G.QTextCursor(block);self.win.editor.setTextCursor(c);self.win.editor.centerCursor();self.accept()

class Main(W.QMainWindow, ContextUI):
    def __init__(self,store):
        super().__init__();self.store=store;self.current=None;self.loading=False;self.dirty=False;self.allow_exit=False;self.capture_window=None;self.notified=set();self.park_notified=set();self.setWindowTitle('續線 Threadback');self.setWindowIcon(icon());self.resize(1180,760);self.setMinimumSize(760,560);self.setStyleSheet(STYLE)
        root=W.QWidget();self.setCentralWidget(root);layout=W.QHBoxLayout(root);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        side=W.QWidget();side.setObjectName('sidebar');side.setFixedWidth(248);s=W.QVBoxLayout(side);s.setContentsMargins(15,22,15,16);s.addWidget(label('續線  Threadback','brand'));s.addWidget(label('讓每次離開都有回來的地方','muted'));self.context_init(s);s.addWidget(button('＋ 先放這裡',self.capture,True));s.addWidget(button('待辦事項與提醒',self.tasks));s.addWidget(button('匯入 VS Code 未存檔分頁',self.import_vscode));self.search=W.QLineEdit();self.search.setPlaceholderText('搜尋工作 / 專案 / 文字');s.addWidget(self.search);self.search_timer=C.QTimer(self);self.search_timer.setSingleShot(True);self.search_timer.timeout.connect(self.refresh);self.search.textChanged.connect(lambda:self.search_timer.start(150));s.addWidget(label('最近留下的位置','muted'));self.list=W.QListWidget();self.list.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff);self.list.setTextElideMode(C.Qt.ElideRight);self.list.itemClicked.connect(self.pick);s.addWidget(self.list,1);s.addWidget(button('備份與資料',self.backups));s.addWidget(button('回收區',self.trash));s.addWidget(button('切換亮色 / 暗色',self.theme));s.addWidget(button('新手引導',self.show_onboarding));s.addWidget(label('Windows 11 · 本機 Portable','muted'));layout.addWidget(side)
        main=W.QWidget();m=W.QVBoxLayout(main);m.setContentsMargins(30,22,30,16);m.setSpacing(12);layout.addWidget(main,1);m.addLayout(row(label('工作空間 / Markdown','muted'),None,button('新工作',self.new),button('試另一條路',self.branch),button('接續包',self.pack),button('分支／版本',self.branch_timeline)))
        self.head=W.QLineEdit();self.head.setPlaceholderText('標題（可留空）');self.head.setStyleSheet('font-size:24px;font-weight:600;border:none;padding:6px');m.addWidget(self.head);self.project=W.QLineEdit();self.project.setPlaceholderText('專案（選填）');m.addWidget(self.project);m.addWidget(label('回來後，從這裡繼續','muted'));self.next=W.QLineEdit();self.next.setObjectName('next');self.next.setPlaceholderText('下一步（選填，隨時可修改）');m.addWidget(self.next)
        self.editor=W.QPlainTextEdit();self.editor.setPlaceholderText('直接開始寫，支援 Markdown…');self.editor.setTabStopDistance(32);self.preview=W.QTextBrowser();self.preview.setOpenLinks(False);self.preview.setOpenExternalLinks(False);self.stack=W.QStackedWidget();self.stack.addWidget(self.editor);self.stack.addWidget(self.preview);m.addLayout(row(button('編輯 / 閱讀',self.toggle_preview),button('設為待辦',self.make_task),button('帶回結論',self.conclusion),None,button('指令面板',self.command_palette),button('複製全文',lambda:W.QApplication.clipboard().setText(self.editor.toPlainText()))));m.addWidget(self.stack,1)
        self.more_menu=W.QMenu(self);
        for name,fn in [('固定／取消固定',self.pin_current),('暫存目前工作',self.park_current),('完成／重新開啟工作',self.complete_current),('搜尋歷史版本',self.history_search),('全域快捷鍵設定',self.hotkey_settings)]:self.more_menu.addAction(name,fn)
        more=W.QPushButton('更多操作');more.setMenu(self.more_menu);m.addWidget(more,0,C.Qt.AlignRight)
        self.ret=W.QWidget();self.ret.setObjectName('returnbar');r=W.QHBoxLayout(self.ret);self.retlabel=label('');r.addWidget(self.retlabel,1);r.addWidget(button('回去接著做',self.go_back,True));m.addWidget(self.ret);self.status=label('● 準備好','muted');m.addLayout(row(self.status,None,button('救援另存',self.rescue),button('移入回收區',self.delete)))
        self.timer=C.QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.flush)
        for w in (self.head,self.project,self.next,self.editor):w.textChanged.connect(self.changed)
        self.editor.cursorPositionChanged.connect(self.position_changed);self.editor.verticalScrollBar().valueChanged.connect(self.position_changed)
        self.tray=W.QSystemTrayIcon(icon(),self);self.tray.setToolTip('續線 Threadback');menu=W.QMenu();menu.addAction('開啟續線',self.show_main);menu.addAction('先放這裡',self.capture);menu.addAction('待辦事項與提醒',self.tasks);menu.addAction('完全退出',self.quit);self.tray.setContextMenu(menu);self.tray.activated.connect(lambda reason:self.show_main() if reason==W.QSystemTrayIcon.Trigger else None);self.tray.messageClicked.connect(self.resume_center)
        if W.QSystemTrayIcon.isSystemTrayAvailable():self.tray.show()
        self.reminder_timer=C.QTimer(self);self.reminder_timer.timeout.connect(self.check_reminders);self.reminder_timer.start(15000)
        self.backup_pool=concurrent.futures.ThreadPoolExecutor(max_workers=1);self.backup_future=None;self.maintenance_future=None;self.backup_timer=C.QTimer(self);self.backup_timer.timeout.connect(self.auto_backup);self.backup_timer.start(60000);self.maintenance_timer=C.QTimer(self);self.maintenance_timer.timeout.connect(self.maintenance);self.maintenance_timer.start(60000)
        for key,fn in [('Ctrl+N',self.capture),('Ctrl+K',self.search.setFocus),('Ctrl+Alt+Left',self.go_back),('Ctrl+Shift+B',self.branch),('Ctrl+Shift+T',self.make_task),('Ctrl+S',self.flush)]:G.QShortcut(G.QKeySequence(key),self,activated=fn)
        old=store.setting('active');old=old if old and store.get(old) and store.get(old)['status']!='deleted' else None
        self.load(old);self.refresh();self.apply_theme();C.QTimer.singleShot(500,self.check_reminders)
    def show_onboarding(self):
        if not self.flush(): return
        dialog = WelcomeDialog(self)
        dialog.exec()
        try: self.store.set('onboarding_seen', True)
        except Exception as e: self.status.setText('無法保存引導設定：'+str(e))
        self.editor.setFocus()

    def maybe_show_onboarding(self):
        # Existing workspaces are never interrupted by a first-run modal.
        if not self.store.setting('onboarding_seen', False) and not self.store.summaries(limit=1,include_closed=True) and not self.dirty:
            self.show_onboarding()

    def apply_theme(self):
        dark=self.store.setting('dark',False)
        style=STYLE
        if dark:
            colors={'#fff':'#222a26','#243b30':'#e7eee7','#f5f7f1':'#191f1d','#f2f5ef':'#1e2822','#315e48':'#315e48','#65756a':'#b0bfb4','#d9e2d6':'#3f4c43','#d6dfd2':'#3f4c43','#edf3e9':'#34483a','#dfeadd':'#34483a','#203c2c':'#e7eee7','#e9f0e5':'#2d3c31','#f0f5ec':'#2d3c31','#d4e2d0':'#465449'}
            import re
            style=re.sub(r'#[0-9a-fA-F]{3,6}\b',lambda m:colors.get(m[0],m[0]),style)
        self.setStyleSheet(style)
    def theme(self):
        self.store.set('dark',not self.store.setting('dark',False));self.apply_theme()
    def show_main(self):self.showNormal();self.raise_();self.activateWindow()
    def changed(self):
        if self.loading:return
        self.dirty=True;self.status.setText('保存中…')
        if not self.timer.isActive():self.timer.start(250)
    def position_changed(self,*a):
        if not self.loading and self.current:
            self.dirty=True
            if not self.timer.isActive():self.timer.start(250)
    def flush(self):
        self.timer.stop()
        if not self.dirty:return True
        try:
            body=self.editor.toPlainText();t=self.head.text();p=self.project.text();n=self.next.text()
            if not self.current:
                if not any((body,t,p,n)):self.dirty=False;return True
                self.current=self.store.create(kind='work',project=p or self.workspace_filter or '');self.store.activate(self.current)
            old=self.store.get(self.current);old_project=old['project'];content_changed=(body,t,n,p)!=(old['body'],old['title'],old['next_step'],old_project);self.store.save(self.current,body,t,n,p,self.editor.textCursor().position(),self.editor.verticalScrollBar().value());
            if p!=old_project:
                if self.workspace_filter is not None:self.workspace_filter=p;self.store.set('workspace_filter',p)
                self.refresh_workspaces()
            self.dirty=False;self.status.setText('● 已保存於本機');self.status.setStyleSheet('');
            if content_changed:self.refresh()
            return True
        except Exception as e:self.status.setText('尚有內容未寫入：'+str(e));self.status.setStyleSheet('color:#a14a26;font-weight:bold');return False
    def load(self,id):
        self.loading=True;self.current=id;self.dirty=False;self.timer.stop();x=self.store.get(id) if id else None
        if x and self.workspace_filter is not None and x['project']!=self.workspace_filter:
            self.workspace_filter=x['project'];self.store.set('workspace_filter',self.workspace_filter);self.refresh_workspaces()
        self.head.setText(x['title'] if x else '');self.project.setText(x['project'] if x else (self.workspace_filter or ''));self.next.setText(x['next_step'] if x else '');self.editor.setPlainText(x['body'] if x else '');self.stack.setCurrentIndex(0)
        if x:
            c=self.editor.textCursor();c.setPosition(min(x['cursor'],self.editor.document().characterCount()-1));self.editor.setTextCursor(c);self.editor.verticalScrollBar().setValue(x['scroll']);self.store.activate(id)
        else:self.store.activate(None)
        self.loading=False;self.status.setText('● 已保存於本機' if x else '準備好接住第一個念頭');self.status.setStyleSheet('');self.refresh();self.editor.setFocus()
    def reload_current(self):self.load(self.current)
    def refresh(self,*a):
        self.list.clear();query=self.search.text()
        for x in self.store.summaries(query,project=self.workspace_filter):
            it=W.QListWidgetItem(('★ ' if x['pinned'] else '')+title(x)+'\n'+(x['next_step'] or x['project'] or {'capture':'隨手記','branch':'支線','work':'工作'}.get(x['kind'],'工作'))[:55]);it.setData(C.Qt.UserRole,x['id']);self.list.addItem(it)
            if x['id']==self.current:self.list.setCurrentItem(it)
        f=self.store.frame();self.ret.setVisible(bool(f));self.retlabel.setText('回程已留下 · '+title(f)+'\n'+(f['next_step'] or '回到上次的位置') if f else '')
    def pick(self,it):
        id=it.data(C.Qt.UserRole)
        self.select_context(id)
    def capture(self):
        if self.capture_window and self.capture_window.isVisible():self.capture_window.raise_();return
        if not self.flush():return
        d=Capture(self);self.capture_window=d;d.finished.connect(lambda _:self.refresh());d.show();d.raise_();d.activateWindow()
    def new(self):
        if self.flush():self.load(self.store.create(kind='work',project=self.workspace_filter or ''))
    def branch(self):
        if self.flush() and self.current:
            text=self.editor.textCursor().selectedText().replace('\u2029','\n') or self.editor.toPlainText();self.load(self.store.branch(self.current,text))
    def conclusion(self):
        if not self.flush() or not self.current:return
        x=self.store.get(self.current)
        if not x['parent']:return
        text=self.editor.textCursor().selectedText().replace('\u2029','\n');text,ok=W.QInputDialog.getMultiLineText(self,'帶回主線','只追加以下結論，保留來源：',text)
        if ok and text.strip():self.load(self.store.return_conclusion(self.current,text))
    def go_back(self):
        if self.flush():
            id=self.store.back()
            if id:self.load(id)
    def interrupt_open(self,id):
        if self.flush():
            with self.store.tx():
                if self.current!=id:self.store._push(self.current)
                self.store._set('active',id)
            self.load(id);self.show_main()
    def toggle_preview(self):
        if self.stack.currentIndex()==0:
            # Qt's document Markdown parser, not a web engine. No remote image loading.
            text=self.editor.toPlainText();import re
            text=re.sub(r'!\[([^\]]*)\]\([^)]*\)',r'[圖片：\1]',text);self.preview.document().setMarkdown(text,G.QTextDocument.MarkdownFeature.MarkdownDialectGitHub | G.QTextDocument.MarkdownFeature.MarkdownNoHTML);self.stack.setCurrentIndex(1)
        else:self.stack.setCurrentIndex(0);self.editor.setFocus()
    def make_task(self):
        self.stack.setCurrentIndex(0);c=self.editor.textCursor();c.movePosition(G.QTextCursor.StartOfBlock);c.insertText('- [ ] ');self.editor.setTextCursor(c);self.editor.setFocus()
    def tasks(self):
        if self.flush():self.show_main();TaskDialog(self).exec()
    def check_reminders(self):
        due=self.store.due();new=[t for t in due if (t['id'],t['reminder']) not in self.notified]
        if new:
            self.notified.update((t['id'],t['reminder']) for t in new);self.status.setText(f'有 {len(due)} 項待處理提醒（點待辦查看）') if not self.dirty else None;self.tray.showMessage('續線 · 待處理提醒',f'有 {len(due)} 項提醒，開啟續線查看。',W.QSystemTrayIcon.Information,5000)
        self.notified.intersection_update((t['id'],t['reminder']) for t in due)
        ready={r['item'] for r in self.store.parking_items() if r['ready']}
        if ready-self.park_notified:
            self.tray.showMessage('續線 · 思緒停車場',f'{len(ready)} 條思緒已可以接續，開啟接續中心查看。',W.QSystemTrayIcon.Information,5000)
        self.park_notified=ready
    def history(self):
        if not self.flush() or not self.current:return
        rows=self.store.revisions(self.current);names=[r['created']+' · '+r['body'][:45].replace('\n',' ') for r in rows];choice,ok=W.QInputDialog.getItem(self,'版本歷史','選擇要恢復的版本（目前內容仍保留）',names,0,False)
        if ok:self.store.restore_revision(self.current,rows[names.index(choice)]['id']);self.reload_current()
    def pack(self):
        if not self.flush():return
        text='# '+(self.head.text() or '工作接續')+'\n\n## 專案\n'+self.project.text()+'\n\n## 目前內容\n'+self.editor.toPlainText()+'\n\n## 下一步\n'+self.next.text();dialog=W.QDialog(self);dialog.resize(650,510);dialog.setWindowTitle('接續包 · 可編輯預覽');l=W.QVBoxLayout(dialog);e=W.QPlainTextEdit(text);l.addWidget(e);l.addWidget(button('複製 Markdown',lambda:(W.QApplication.clipboard().setText(e.toPlainText()),dialog.accept()),True));dialog.exec()
    def maintenance(self):
        if self.maintenance_future and self.maintenance_future.done():
            try:self.maintenance_future.result()
            except Exception:
                if not self.dirty:self.status.setText('版本維護暫時無法完成。')
            self.maintenance_future=None
        if self.dirty or self.maintenance_future or self.backup_future:return
        path=self.store.path
        def run():
            s=Store(path,maintenance=True)
            try:s.compact_history(batch=1000);s.db.execute('PRAGMA wal_checkpoint(PASSIVE)')
            finally:s.close()
        self.maintenance_future=self.backup_pool.submit(run)

    def auto_backup(self):
        if self.backup_future and self.backup_future.done():
            try:self.backup_future.result();self.store.set('last_auto_backup',now())
            except Exception:
                if not self.dirty:self.status.setText('自動備份失敗；請檢查磁碟空間。')
            self.backup_future=None
        if self.backup_future or self.maintenance_future or self.dirty or not self.store.setting('auto_backup',True) or not self.store.summaries(limit=1,include_closed=True):return
        last=self.store.setting('last_auto_backup')
        if last and (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(last)).total_seconds()<86400:return
        path=self.store.path
        def run():
            folder=path.parent/'backups';folder.mkdir(exist_ok=True);dest=folder/('daily-'+dt.date.today().isoformat()+'.zip');s=Store(path,maintenance=True)
            try:s.compact_history(batch=1000);s.backup(dest)
            finally:s.close()
            for old in sorted(folder.glob('daily-????-??-??.zip'),reverse=True)[7:]:old.unlink()
        self.backup_future=self.backup_pool.submit(run)
    def import_vscode(self):
        if not self.flush():
            return
        dialog = W.QDialog(self)
        dialog.setWindowTitle('匯入 VS Code 未存檔分頁')
        dialog.resize(900, 620)
        layout = W.QVBoxLayout(dialog)
        layout.addWidget(label('把未存檔的思緒帶進續線', 'heading'))
        layout.addWidget(label('備份模式：掃描 VS Code / Insiders / OSS 的本機 Hot Exit 備份，可能包含舊工作區或尚未同步的內容。即時模式：用隨附擴充功能匯出目前視窗所有未存檔文字分頁。原始 VS Code 資料不會被修改。', 'muted'))
        state = {'drafts': [], 'issues': []}
        split = W.QSplitter()
        listing = W.QListWidget()
        preview = W.QPlainTextEdit(); preview.setReadOnly(True)
        split.addWidget(listing); split.addWidget(preview); split.setSizes([340, 560]); layout.addWidget(split, 1)
        status = label('', 'muted'); layout.addWidget(status)
        details = W.QPlainTextEdit(); details.setReadOnly(True); details.setMaximumHeight(100); details.hide(); layout.addWidget(details)
        def populate(result):
            drafts, issues = result; state.update(drafts=drafts, issues=issues)
            listing.clear(); preview.clear()
            for draft in drafts:
                duplicate = self.store.setting('vscode-import:' + draft.fingerprint) is not None
                item = W.QListWidgetItem(draft.title + (' · 已匯入' if duplicate else '') + '\n' + draft.uri)
                item.setToolTip(draft.origin); item.setFlags(item.flags() | C.Qt.ItemIsUserCheckable)
                item.setCheckState(C.Qt.Unchecked if duplicate else C.Qt.Checked); listing.addItem(item)
            if listing.count(): listing.setCurrentRow(0)
            status.setText(f'找到 {len(drafts)} 筆文字快照；{len(issues)} 筆略過或無法讀取。請預覽並選取。')
            details.setPlainText('\n'.join(issues)); details.setVisible(bool(issues))
        def scan(roots):
            W.QApplication.setOverrideCursor(C.Qt.WaitCursor)
            try: populate(scan_backups(roots))
            finally: W.QApplication.restoreOverrideCursor()
        def choose_folder():
            folder = W.QFileDialog.getExistingDirectory(dialog, '選擇 VS Code Backups / user-data / Portable 資料夾')
            if folder: scan([folder])
        def open_export():
            path, _ = W.QFileDialog.getOpenFileName(dialog, '選擇 VS Code 即時匯出', '', 'Threadback JSON (*.json)')
            if path:
                try: populate(read_live_export(path))
                except (OSError, ValueError, UnicodeError) as e: W.QMessageBox.warning(dialog, '無法讀取匯出', str(e))
        def select_all(checked):
            for i in range(listing.count()): listing.item(i).setCheckState(C.Qt.Checked if checked else C.Qt.Unchecked)
        def selected(i):
            preview.setPlainText(state['drafts'][i].body if 0 <= i < len(state['drafts']) else '')
        def import_selected():
            chosen = [d for i, d in enumerate(state['drafts']) if listing.item(i).checkState() == C.Qt.Checked]
            if not chosen:
                status.setText('請勾選要匯入的分頁。'); return
            try:
                ids, skipped = self.store.import_vscode(chosen)
                self.refresh()
                W.QMessageBox.information(dialog, '匯入完成', f'已新增 {len(ids)} 筆，略過 {skipped} 筆重複快照。可在左側搜尋 VS Code 匯入。')
                dialog.accept()
            except Exception as e: W.QMessageBox.warning(dialog, '匯入失敗', str(e))
        listing.currentRowChanged.connect(selected)
        layout.insertLayout(2, row(button('重新掃描預設備份', lambda: scan(default_roots())), button('選擇備份資料夾', choose_folder), button('開啟即時匯出 JSON', open_export)))
        layout.addLayout(row(button('全選', lambda: select_all(True)), button('清除選取', lambda: select_all(False)), None, button('取消', dialog.reject), button('匯入所選分頁', import_selected, True)))
        scan(default_roots()); dialog.exec()

    def backups(self):
        if not self.flush():return
        d=W.QDialog(self);d.setWindowTitle('備份與資料');d.resize(500,300);l=W.QVBoxLayout(d);l.addWidget(label('你的資料，隨時帶得走。','heading'));l.addWidget(label(str(self.store.path),'muted'))
        def export(full):
            path,_=W.QFileDialog.getSaveFileName(d,'選擇匯出位置','Threadback-'+dt.date.today().isoformat()+'.zip','ZIP (*.zip)')
            if path:
                try:(self.store.backup if full else self.store.export)(path);W.QMessageBox.information(d,'完成','已寫入 '+path)
                except Exception as e:W.QMessageBox.warning(d,'失敗',str(e))
        def restore():
            p,_=W.QFileDialog.getOpenFileName(d,'選擇備份','','ZIP (*.zip)')
            if p:
                dst,_=W.QFileDialog.getSaveFileName(d,'還原至新資料庫','threadback-restored.db','SQLite (*.db)')
                if dst:
                    try:Store.restore(p,dst);W.QMessageBox.information(d,'完成','已還原到 '+dst+'。完全退出後可用 --data 參數開啟此資料庫。')
                    except Exception as e:W.QMessageBox.warning(d,'失敗',str(e))
        auto=W.QCheckBox('每日自動備份（保留最近 7 份）');auto.setChecked(self.store.setting('auto_backup',True));auto.toggled.connect(lambda val:self.store.set('auto_backup',val));l.addWidget(auto);l.addWidget(button('完整備份 ZIP',lambda:export(True),True));l.addWidget(button('匯出 Markdown + JSON',lambda:export(False)));l.addWidget(button('還原至新資料庫',restore));
        def verify():
            p,_=W.QFileDialog.getOpenFileName(d,'選擇備份以驗證','','ZIP (*.zip)')
            if p:
                try:self.store.verify_backup(p);W.QMessageBox.information(d,'驗證通過','SHA-256 與 SQLite 完整性檢查通過。')
                except Exception as e:W.QMessageBox.warning(d,'驗證失敗',str(e))
        l.addWidget(button('驗證備份完整性',verify));l.addWidget(label('備份未加密，請妥善保存。','muted'));d.exec()
    def rescue(self):
        p,_=W.QFileDialog.getSaveFileName(self,'另存文字救援','threadback-rescue.md','Markdown (*.md)')
        if p:
            try:pathlib.Path(p).write_text(self.editor.toPlainText(),encoding='utf-8')
            except OSError as e:W.QMessageBox.warning(self,'失敗',str(e))
    def delete(self):
        if self.current and self.flush() and W.QMessageBox.question(self,'回收區','將目前工作移入回收區？')==W.QMessageBox.Yes:self.store.delete(self.current);self.load(None)
    def trash(self):
        rows=self.store.db.execute("SELECT * FROM items WHERE status='deleted'").fetchall();names=[title(r)+' · '+r['id'][:8] for r in rows]
        if not rows:return
        x,ok=W.QInputDialog.getItem(self,'回收區','選擇要還原的工作',names,0,False)
        if ok and self.flush():id=rows[names.index(x)]['id'];self.store.recover(id);self.load(id)
    def closeEvent(self,e):
        if not self.flush():e.ignore();return
        if self.allow_exit:self.backup_pool.shutdown(wait=True);e.accept();return
        if self.tray.isVisible():self.hide();e.ignore()
        else:self.backup_pool.shutdown(wait=True);e.accept()
    def quit(self):
        if self.capture_window and self.capture_window.isVisible() and not self.capture_window.flush():return
        if self.flush():self.allow_exit=True;self.tray.hide();self.backup_pool.shutdown(wait=True);W.QApplication.quit()
