import datetime as dt, os, pathlib, sys, traceback, concurrent.futures
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from .store import Store, now
from .onboarding import WelcomeDialog
from .context_ui import ContextUI
from .vscode_import import default_roots, scan_backups, read_live_export

from .design import stylesheet, glyph, WorkDelegate, LIGHT, DARK, style_context_list, MarkdownHighlighter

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
    p=G.QPixmap(64,64);p.fill(C.Qt.transparent);g=G.QPainter(p);g.setRenderHint(G.QPainter.Antialiasing);g.setBrush(G.QColor('#4159C7'));g.setPen(C.Qt.NoPen);g.drawRoundedRect(0,0,64,64,15,15);g.setPen(G.QPen(G.QColor('#ffffff'),5,C.Qt.SolidLine,C.Qt.RoundCap));g.drawLine(18,20,46,20);g.drawLine(18,32,37,32);g.drawLine(18,44,46,44);g.end();return G.QIcon(p)

class Capture(W.QDialog):
    def __init__(self,win):
        super().__init__(win);self.win=win;self.store=win.store;self.setWindowTitle('先放這裡 · Threadback');self.resize(650,430);self.setWindowFlag(C.Qt.WindowStaysOnTopHint);self.id=self.store.setting('draft');self.loading=True
        l=W.QVBoxLayout(self);l.setContentsMargins(26,25,26,23);l.setSpacing(12);l.addWidget(label('QUICK CAPTURE  /  隨手記','eyebrow'));l.addWidget(label('想到什麼，就先寫下來。','heading'));l.addWidget(label('不用先分類。Esc 收起，內容仍會保存。','muted')); self.editor=W.QPlainTextEdit();self.editor.setPlaceholderText('輸入或貼上 Markdown…');l.addWidget(self.editor,1);self.status=label('準備好接住念頭','muted');l.addWidget(self.status)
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
            self.store.expand(self.id,self.win.current);self.win.load(self.id);self.win.show_main();self.accept()
    def branch(self):
        if not self.win.current:self.expand();return
        if self.flush() and self.win.flush():
            # Preserve the captured text as the same item, with immutable source revision.
            if not self.id:return
            with self.store.tx():
                parent=self.win.current;rev=self.store._revision(parent);p=self.store.get(parent);self.store._push(parent)
                self.store.db.execute("UPDATE items SET kind='branch',parent=?,base_revision=?,project=? WHERE id=?",(parent,rev,p['project'],self.id));self.store._set('draft',None);self.store._set('active',self.id)
            self.win.load(self.id);self.win.show_main();self.accept()
    def reject(self):
        if self.flush():super().reject()
    def closeEvent(self,e):
        if self.flush():e.accept()
        else:e.ignore()

class TaskDialog(W.QDialog):
    def __init__(self,win):
        super().__init__(win);self.win=win;self.setWindowTitle('待辦與提醒');self.resize(860,540);self.id=None;self.selected=None
        l=W.QVBoxLayout(self);l.setContentsMargins(20,20,20,20);l.addWidget(label('待辦事項','heading'));l.addWidget(label('完成期限與提醒時間各自獨立。','muted'));s=W.QSplitter();self.list=W.QListWidget();style_context_list(self.list,win.store.setting('dark',False));s.addWidget(self.list);p=W.QWidget();f=W.QVBoxLayout(p);f.setContentsMargins(20,8,0,0);self.name=label('選擇一項待辦','heading');f.addWidget(self.name);self.due_on=W.QCheckBox('設定完成期限');self.due=W.QDateTimeEdit(C.QDateTime.currentDateTime().addDays(1));self.rem_on=W.QCheckBox('設定提醒');self.rem=W.QDateTimeEdit(C.QDateTime.currentDateTime().addSecs(3600));
        for x in (self.due,self.rem):x.setCalendarPopup(True);x.setDisplayFormat('yyyy/MM/dd HH:mm')
        for x in (self.due_on,self.due,self.rem_on,self.rem):f.addWidget(x)
        self.due_on.toggled.connect(self.due.setEnabled);self.rem_on.toggled.connect(self.rem.setEnabled);f.addWidget(label('時間以 Windows 本機時區顯示。','muted'));f.addWidget(button('更新日期與提醒',self.save));f.addWidget(button('10 分鐘後提醒',self.snooze));f.addWidget(button('完成 / 重新開啟',self.toggle_done));f.addSpacing(8);f.addWidget(button('接著做這件事',self.open,True));f.addStretch();s.addWidget(p);s.setSizes([500,350]);l.addWidget(s,1);self.list.currentItemChanged.connect(self.choose);self.refresh()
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
        super().__init__();self.store=store;self.current=None;self.loading=False;self.dirty=False;self.allow_exit=False;self.capture_window=None;self.notified=set();self.park_notified=set()
        self.setWindowTitle('續線  Threadback');self.setWindowIcon(icon());self.resize(1320,820);self.setMinimumSize(860,560)
        self._icon_buttons=[];self.focus_mode=False;self.setStyleSheet(stylesheet(store.setting('dark',False)))
        root=W.QWidget();root.setObjectName('root');self.setCentralWidget(root)
        layout=W.QHBoxLayout(root);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        rail_content=W.QWidget();rail_content.setObjectName('sidebar');self.rail=W.QScrollArea();self.rail.setFrameShape(W.QFrame.NoFrame);self.rail.setWidgetResizable(True);self.rail.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff);self.rail.setFixedWidth(200);self.rail.setWidget(rail_content)
        s=W.QVBoxLayout(rail_content);s.setContentsMargins(14,20,14,14);s.setSpacing(5)
        brand= W.QHBoxLayout();brand.setSpacing(9);mark=W.QLabel();mark.setPixmap(icon().pixmap(30,30));brand.addWidget(mark);brand.addWidget(label('Threadback','brand'),1);s.addLayout(brand)
        s.addWidget(label('續線 · 思緒工作室','muted'))
        s.addSpacing(15);s.addWidget(label('工作區','section'));self.context_init(s,add_nav=False)
        s.addSpacing(12);s.addWidget(self.action('先放這裡','plus',self.capture,'primary','Ctrl + Alt + Space'))
        s.addSpacing(13);s.addWidget(label('今天的工作','section'))
        for name,ico,fn in [('接續中心','resume',self.resume_center),('回程堆疊','stack',self.stack_dialog),('停車場','park',self.parking_dialog),('待辦事項與提醒','tasks',self.tasks)]:
            s.addWidget(self.action(name,ico,fn,'nav'))
        s.addStretch(1);s.addWidget(label('工作室','section'))
        for name,ico,fn in [('匯入 VS Code 分頁','import',self.import_vscode),('備份與資料','backup',self.backups),('回收區','trash',self.trash),('新手引導','help',self.show_onboarding),('切換外觀','theme',self.theme)]:
            s.addWidget(self.action(name,ico,fn,'nav'))
        s.addSpacing(7);s.addWidget(label('本機儲存 · 免安裝','muted'));layout.addWidget(self.rail)
        self.library=W.QWidget();self.library.setObjectName('library');self.library.setMinimumWidth(220)
        ls=W.QVBoxLayout(self.library);ls.setContentsMargins(13,21,13,14);ls.setSpacing(10)
        self.library_title=label('所有工作','libraryTitle');ls.addLayout(row(self.library_title,None,self.action('','plus',self.new,'quiet','新工作')))
        self.search=W.QLineEdit();self.search.setObjectName('search');self.search.setPlaceholderText('搜尋思緒  ·  Ctrl+K');self.search.setClearButtonEnabled(True);ls.addWidget(self.search)
        self.search_timer=C.QTimer(self);self.search_timer.setSingleShot(True);self.search_timer.timeout.connect(self.refresh);self.search.textChanged.connect(lambda:self.search_timer.start(150))
        self.list_caption=label('最近留下的位置','section');ls.addWidget(self.list_caption)
        self.list=W.QListWidget();self.list.setObjectName('workList');self.list.setItemDelegate(WorkDelegate(self.list));self.list.setMouseTracking(True);self.list.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff);self.list.setUniformItemSizes(True);self.list.itemClicked.connect(self.pick);self.list.itemActivated.connect(self.pick);ls.addWidget(self.list,1)
        self.empty_list=label('目前沒有符合的工作。\n直接新增，或換個搜尋詞。','muted');ls.addWidget(self.empty_list);self.empty_list.hide()
        ls.addWidget(self.action('指令面板','command',self.command_palette,'quiet','Ctrl + Shift + P'))
        self.writing=W.QWidget();self.writing.setObjectName('writing');self.writing.setMinimumWidth(420)
        self.split=W.QSplitter(C.Qt.Horizontal);self.split.setHandleWidth(1);self.split.setChildrenCollapsible(False);self.split.addWidget(self.library);self.split.addWidget(self.writing);self.split.setSizes([270,840]);self.split.setStretchFactor(0,0);self.split.setStretchFactor(1,1);layout.addWidget(self.split,1)
        m=W.QVBoxLayout(self.writing);self.writing_layout=m;m.setContentsMargins(28,20,28,18);m.setSpacing(10)
        self.breadcrumb=label('工作空間 / Markdown','eyebrow')
        self.focus_btn=self.action('專注','focus',self.toggle_focus,'quiet','專注模式 · Ctrl+Shift+F')
        self.more_menu=W.QMenu(self)
        for name,fn in [('固定／取消固定',self.pin_current),('暫存目前工作',self.park_current),('完成／重新開啟工作',self.complete_current),('搜尋歷史版本',self.history_search),('全域快捷鍵設定',self.hotkey_settings),('複製全文',lambda:W.QApplication.clipboard().setText(self.editor.toPlainText())),('救援另存',self.rescue),('移入回收區',self.delete)]:self.more_menu.addAction(name,fn)
        more=W.QPushButton('更多操作  ···');more.setObjectName('quiet');more.setMenu(self.more_menu)
        m.addLayout(row(self.breadcrumb,None,self.focus_btn,more))
        self.head=W.QLineEdit();self.head.setObjectName('title');self.head.setPlaceholderText('未命名的思緒');self.head.setAccessibleName('工作標題');m.addWidget(self.head)
        self.project=W.QLineEdit();self.project.setObjectName('project');self.project.setPlaceholderText('未分類 · 輸入專案名稱');self.project.setAccessibleName('專案');m.addLayout(row(label('專案','section'),self.project))
        next_card=W.QWidget();next_card.setObjectName('nextCard');nc=W.QVBoxLayout(next_card);nc.setContentsMargins(13,8,13,8);nc.setSpacing(1);nc.addWidget(label('下一步  ·  回來時從這裡開始','eyebrow'));self.next=W.QLineEdit();self.next.setObjectName('next');self.next.setPlaceholderText('寫下你下一個想做的動作…');nc.addWidget(self.next);m.addWidget(next_card)
        self.ret=W.QWidget();self.ret.setObjectName('returnbar');r=W.QHBoxLayout(self.ret);r.setContentsMargins(13,7,9,7);self.retlabel=label('');r.addWidget(self.retlabel,1);r.addWidget(self.action('回去接著做','return',self.go_back,'primary'));m.addWidget(self.ret)
        self.editor=W.QPlainTextEdit();self.editor.setObjectName('writingEditor');self.editor.setPlaceholderText('直接開始寫，支援 Markdown…');self.editor.setTabStopDistance(32);self.editor.document().setDocumentMargin(9);self.highlighter=MarkdownHighlighter(self.editor.document())
        self.preview=W.QTextBrowser();self.preview.setObjectName('readingEditor');self.preview.setOpenLinks(False);self.preview.setOpenExternalLinks(False);self.preview.document().setDocumentMargin(9)
        self.stack=W.QStackedWidget();self.stack.addWidget(self.editor);self.stack.addWidget(self.preview)
        self.preview_btn=self.action('閱讀預覽','file',self.toggle_preview,'quiet')
        m.addLayout(row(self.preview_btn,self.action('設為待辦','tasks',self.make_task,'quiet'),None,self.action('試另一條路','branch',self.branch,'quiet'),self.action('分支／版本','clock',self.branch_timeline,'quiet')))
        rule=W.QFrame();rule.setObjectName('rule');rule.setFixedHeight(1);m.addWidget(rule);m.addWidget(self.stack,1)
        self.status=label('● 準備好','status')
        m.addLayout(row(self.status,None,self.action('帶回結論','return',self.conclusion,'quiet'),self.action('接續包','file',self.pack,'quiet')))
        self.timer=C.QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.flush)
        for w in (self.head,self.project,self.next,self.editor):w.textChanged.connect(self.changed)
        self.editor.cursorPositionChanged.connect(self.position_changed);self.editor.verticalScrollBar().valueChanged.connect(self.position_changed)
        self.tray=W.QSystemTrayIcon(icon(),self);self.tray.setToolTip('續線 Threadback');menu=W.QMenu();menu.addAction('開啟續線',self.show_main);menu.addAction('先放這裡',self.capture);menu.addAction('待辦事項與提醒',self.tasks);menu.addAction('完全退出',self.quit);self.tray.setContextMenu(menu);self.tray.activated.connect(lambda reason:self.show_main() if reason==W.QSystemTrayIcon.Trigger else None);self.tray.messageClicked.connect(self.resume_center)
        if W.QSystemTrayIcon.isSystemTrayAvailable():self.tray.show()
        self.reminder_timer=C.QTimer(self);self.reminder_timer.timeout.connect(self.check_reminders);self.reminder_timer.start(15000)
        self.backup_pool=concurrent.futures.ThreadPoolExecutor(max_workers=1);self.backup_future=None;self.maintenance_future=None;self.backup_timer=C.QTimer(self);self.backup_timer.timeout.connect(self.auto_backup);self.backup_timer.start(60000);self.maintenance_timer=C.QTimer(self);self.maintenance_timer.timeout.connect(self.maintenance);self.maintenance_timer.start(60000)
        for key,fn in [('Ctrl+N',self.capture),('Ctrl+K',self.focus_search),('Ctrl+Alt+Left',self.go_back),('Ctrl+Shift+B',self.branch),('Ctrl+Shift+T',self.make_task),('Ctrl+S',self.flush),('Ctrl+Shift+F',self.toggle_focus)]:G.QShortcut(G.QKeySequence(key),self,activated=fn)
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

    def action(self,text,name,fn,role='',tip=''):
        b=button(text,fn);b.setObjectName(role);b.setIconSize(C.QSize(17,17));self._icon_buttons.append((b,name));b.setToolTip(tip or text);b.setAccessibleName(text or tip);return b
    def apply_theme(self):
        dark=self.store.setting('dark',False);p=DARK if dark else LIGHT
        self.setStyleSheet(stylesheet(dark))
        palette=G.QPalette()
        for role,key in [(G.QPalette.Window,'surface'),(G.QPalette.Base,'surface'),(G.QPalette.AlternateBase,'list'),(G.QPalette.WindowText,'text'),(G.QPalette.Text,'text'),(G.QPalette.Button,'rail'),(G.QPalette.ButtonText,'text'),(G.QPalette.Highlight,'selected'),(G.QPalette.HighlightedText,'text'),(G.QPalette.PlaceholderText,'muted')]:
            palette.setColor(role,G.QColor(p[key]))
        self.setPalette(palette)
        for b,name in self._icon_buttons:b.setIcon(glyph(name,p['white'] if b.objectName()=='primary' else p['muted']))
        self.list.setProperty('dark',dark);self.list.viewport().update();was_loading=self.loading;self.loading=True
        try:self.highlighter.set_dark(dark)
        finally:self.loading=was_loading
        self.preview.document().setDefaultStyleSheet(f"body {{color:{p['text']};}} a {{color:{p['accent_text']};}}")
    def toggle_focus(self):
        self.focus_mode=not self.focus_mode
        self.rail.setVisible(not self.focus_mode);self.library.setVisible(not self.focus_mode)
        self.focus_btn.setText('退出專注' if self.focus_mode else '專注');self.focus_btn.setToolTip('退出專注模式 · Ctrl+Shift+F' if self.focus_mode else '專注模式 · Ctrl+Shift+F')
        self.update_writing_margins();self.editor.setFocus()
    def update_writing_margins(self):
        margin=max(28,(self.width()-920)//2) if self.focus_mode else 28
        self.writing_layout.setContentsMargins(margin,20,margin,18)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'writing_layout'):self.update_writing_margins()
    def theme(self):
        self.store.set('dark',not self.store.setting('dark',False));self.apply_theme()
    def focus_search(self):
        if self.focus_mode:self.toggle_focus()
        self.search.setFocus()
    def show_main(self):
        if self.isMinimized():self.showNormal()
        else:self.show()
        self.raise_();self.activateWindow()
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
            created=False
            if not self.current:
                if not any((body,t,p,n)):self.dirty=False;return True
                self.current=self.store.create(kind='work',project=p or self.workspace_filter or '');self.store.activate(self.current);created=True
            old=self.store.get(self.current);old_project=old['project'];content_changed=(body,t,n,p)!=(old['body'],old['title'],old['next_step'],old_project);self.store.save(self.current,body,t,n,p,self.editor.textCursor().position(),self.editor.verticalScrollBar().value());
            if p!=old_project or created:
                if self.workspace_filter is not None:self.workspace_filter=p;self.store.set('workspace_filter',p)
                self.refresh_workspaces()
            self.dirty=False;self.status.setText('● 已保存於本機');self.status.setStyleSheet('');
            if content_changed or created:self.refresh()
            return True
        except Exception as e:self.status.setText('尚有內容未寫入：'+str(e));self.status.setStyleSheet('color:#a14a26;font-weight:bold');return False
    def load(self,id):
        self.loading=True;self.current=id;self.dirty=False;self.timer.stop();x=self.store.get(id) if id else None
        if x and self.workspace_filter is not None and x['project']!=self.workspace_filter:
            self.workspace_filter=x['project'];self.store.set('workspace_filter',self.workspace_filter);self.refresh_workspaces()
        self.head.setText(x['title'] if x else '');self.project.setText(x['project'] if x else (self.workspace_filter or ''));self.next.setText(x['next_step'] if x else '');self.editor.setPlainText(x['body'] if x else '');self.stack.setCurrentIndex(0);self.preview_btn.setText('閱讀預覽')
        if x:
            c=self.editor.textCursor();c.setPosition(min(x['cursor'],self.editor.document().characterCount()-1));self.editor.setTextCursor(c);self.editor.verticalScrollBar().setValue(x['scroll']);self.store.activate(id)
        else:self.store.activate(None)
        self.loading=False;self.status.setText('● 已保存於本機' if x else '準備好接住第一個念頭');self.status.setStyleSheet('');self.refresh();self.editor.setFocus()
    def reload_current(self):self.load(self.current)
    def refresh(self,*a):
        self.list.clear();query=self.search.text()
        results=self.store.summaries(query,project=self.workspace_filter)
        self.library_title.setText('所有工作' if self.workspace_filter is None else self.workspace_filter or '未分類')
        self.list_caption.setText(('搜尋結果' if query else '最近留下的位置')+'  ·  '+str(len(results))+('+' if len(results)==200 else ''))
        for x in results:
            name=title(x);sub=(x['next_step'] or x['project'] or '尚未設定下一步')[:100];kind={'capture':'隨手記','branch':'支線','work':'工作'}.get(x['kind'],'工作')
            it=W.QListWidgetItem(name+'\n'+sub);it.setData(C.Qt.UserRole,x['id']);it.setData(C.Qt.UserRole+1,(name,sub,kind,bool(x['pinned'])));it.setToolTip(name+'\n'+sub);self.list.addItem(it)
            if x['id']==self.current:self.list.setCurrentItem(it)
        self.empty_list.setVisible(not results)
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
            text=re.sub(r'!\[([^\]]*)\]\([^)]*\)',r'[圖片：\1]',text);self.preview.document().setMarkdown(text,G.QTextDocument.MarkdownFeature.MarkdownDialectGitHub | G.QTextDocument.MarkdownFeature.MarkdownNoHTML);self.stack.setCurrentIndex(1);self.preview_btn.setText('返回編輯')
        else:self.stack.setCurrentIndex(0);self.preview_btn.setText('閱讀預覽');self.editor.setFocus()
    def make_task(self):
        self.stack.setCurrentIndex(0);self.preview_btn.setText('閱讀預覽');c=self.editor.textCursor();c.movePosition(G.QTextCursor.StartOfBlock);c.insertText('- [ ] ');self.editor.setTextCursor(c);self.editor.setFocus()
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
                self.refresh_workspaces();self.refresh()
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
