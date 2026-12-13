"""Desktop controls for the context stack, parking, workspaces and history."""
import datetime as dt
import difflib
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from .design import style_context_list


def label(text='', name='muted'):
    w=W.QLabel(text);w.setWordWrap(True);w.setObjectName(name);return w


def btn(text,fn,primary=False):
    w=W.QPushButton(text);w.setObjectName('primary' if primary else '');w.clicked.connect(fn);return w


def caption(r):return r['title'] or next((x.strip()[:65] for x in r['body'].splitlines() if x.strip()),'未命名思緒')


def listing(parent, rows, text, key):
    w=W.QListWidget(parent)
    owner=parent.parent();style_context_list(w,owner.store.setting('dark',False) if hasattr(owner,'store') else False)
    for r in rows:
        it=W.QListWidgetItem(text(r));it.setData(C.Qt.UserRole,key(r));w.addItem(it)
    if w.count():w.setCurrentRow(0)
    return w


class ContextUI:
    def context_init(self, side, add_nav=True):
        self.workspace_filter=self.store.setting('workspace_filter');self.workspace_loading=False;self.hotkey_controller=None
        self.workspace=W.QComboBox();self.workspace.setToolTip('依專案切換工作區');side.addWidget(self.workspace)
        self.workspace.currentIndexChanged.connect(self.change_workspace)
        if add_nav:
            side.addWidget(btn('接續中心',self.resume_center,True))
            bar=W.QHBoxLayout();bar.addWidget(btn('回程堆疊',self.stack_dialog));bar.addWidget(btn('停車場',self.parking_dialog));side.addLayout(bar)
        G.QShortcut(G.QKeySequence('Ctrl+Shift+P'),self,activated=self.command_palette)
        self.refresh_workspaces()

    def refresh_workspaces(self):
        self.workspace_loading=True
        try:
            current=self.workspace_filter;self.workspace.clear();self.workspace.addItem('所有工作區',None);self.workspace.addItem('未分類','')
            names=self.store.projects()
            if current and current not in names:names.append(current)
            for name in sorted(names):self.workspace.addItem(name,name)
            self.workspace.addItem('＋ 建立工作區…','__new_workspace__')
            for i in range(self.workspace.count()):
                if self.workspace.itemData(i)==current:self.workspace.setCurrentIndex(i);break
        finally:self.workspace_loading=False

    def change_workspace(self,index):
        if self.workspace_loading:return
        value=self.workspace.itemData(index)
        if not self.flush():self.refresh_workspaces();return
        if value=='__new_workspace__':
            name,ok=W.QInputDialog.getText(self,'新工作區','專案名稱')
            if not ok or not name.strip():self.refresh_workspaces();return
            value=name.strip()
            if value=='__new_workspace__':self.refresh_workspaces();return
        self.workspace_filter=value;self.store.set('workspace_filter',value);self.refresh_workspaces();self.store.surface_project(value)
        rows=self.store.summaries(project=value,limit=1)
        if value is not None and (not self.current or self.store.get(self.current)['project']!=value):
            self.load(rows[0]['id'] if rows else None)
            if not rows:
                self.loading=True;self.project.setText(value);self.loading=False
        self.refresh()

    def select_context(self,id):
        if not self.flush():return False
        r=self.store.get(id)
        if not r or r['status']=='deleted':return False
        if self.workspace_filter is not None and r['project']!=self.workspace_filter:
            self.workspace_filter=r['project'];self.store.set('workspace_filter',self.workspace_filter);self.refresh_workspaces()
        self.store.unpark(id);self.load(id);self.show_main();return True

    def pin_current(self):
        if self.flush() and self.current:self.store.pin(self.current);self.refresh()

    def complete_current(self):
        if self.flush() and self.current:
            self.store.complete(self.current);self.status.setText('工作狀態已更新');self.refresh()

    def stack_dialog(self):
        if not self.flush():return
        d=W.QDialog(self);d.setWindowTitle('思緒暫存堆疊');d.resize(650,470);l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);l.addWidget(label('尚未接回的工作','heading'));l.addWidget(label('選擇任意回程位置。跳轉只消耗所選回程，其餘位置仍保留。'))
        w=listing(d,self.store.frames(),lambda r:caption(r)+'\n'+(r['next_step'] or r['project'] or '上次編輯位置'),lambda r:r['seq']);l.addWidget(w,1)
        def jump():
            if w.currentItem():
                id=self.store.jump_frame(w.currentItem().data(C.Qt.UserRole))
                if id:self.select_context(id);d.accept()
        l.addWidget(btn('跳回所選工作',jump,True));w.itemDoubleClicked.connect(lambda _:jump());d.exec()

    def park_current(self):
        if not self.flush() or not self.current:return
        d=W.QDialog(self);d.setWindowTitle('先停在這裡');d.resize(500,340);l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);l.addWidget(label('什麼時候再浮現？','heading'))
        mode=W.QComboBox();mode.addItems(['手動取回','指定時間','完成另一件工作後','下次開啟工作區']);l.addWidget(mode)
        when=W.QDateTimeEdit(C.QDateTime.currentDateTime().addDays(1));when.setCalendarPopup(True);when.setDisplayFormat('yyyy/MM/dd HH:mm');l.addWidget(when)
        after=W.QComboBox()
        for r in self.store.summaries(limit=10000,include_closed=True):
            if r['id']!=self.current:after.addItem(caption(r),r['id'])
        l.addWidget(after);project=W.QComboBox();project.setEditable(True);project.addItems(self.store.projects());l.addWidget(project)
        def update(i):when.setVisible(i==1);after.setVisible(i==2);project.setVisible(i==3)
        mode.currentIndexChanged.connect(update);update(0)
        def save():
            try:
                i=mode.currentIndex();target=[None,dt.datetime.fromtimestamp(when.dateTime().toSecsSinceEpoch(),dt.timezone.utc).isoformat(),after.currentData(),project.currentText().strip()][i]
                self.store.park(self.current,['manual','time','after','project'][i],target);self.load(None);d.accept()
            except ValueError as e:W.QMessageBox.warning(d,'無法暫存',str(e))
        l.addWidget(btn('放進停車場',save,True));d.exec()

    def parking_dialog(self):
        if not self.flush():return
        d=W.QDialog(self);d.setWindowTitle('思緒停車場');d.resize(640,450);l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);l.addWidget(label('先放下，適當時再回來','heading'))
        rows=self.store.parking_items();modes={'manual':'手動取回','time':'指定時間','after':'等待另一工作完成','project':'開啟工作區時'}
        def text(r):
            target=r['target'] or ''
            if r['mode']=='time':target=dt.datetime.fromisoformat(target).astimezone().strftime('%m/%d %H:%M')
            if r['mode']=='after':
                item=self.store.get(target);target=caption(item) if item else '來源已不存在'
            return ('● 已可接續 · ' if r['ready'] else '')+caption(r)+'\n'+modes[r['mode']]+' '+target
        w=listing(d,rows,text,lambda r:r['item']);l.addWidget(w,1)
        def resume():
            if w.currentItem():
                id=w.currentItem().data(C.Qt.UserRole);self.store.unpark(id);self.select_context(id);d.accept()
        l.addWidget(btn('取回所選思緒',resume,True));l.addWidget(btn('暫存目前工作',lambda:(d.accept(),self.park_current())));w.itemDoubleClicked.connect(lambda _:resume());d.exec()

    def resume_center(self):
        if not self.flush():return
        d=W.QDialog(self);d.setWindowTitle('接續中心');d.resize(720,560);l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);l.addWidget(label('RESUME CENTER  /  接續中心','eyebrow'));l.addWidget(label('回來接著做','heading'));l.addWidget(label('選擇一個位置，繼續還沒完成的思緒。'))
        rows=[];active=self.store.get(self.current) if self.current else None
        if active and active['status']=='open':rows.append(('上次停在這裡',caption(active),active['next_step'],active['id'],'item'))
        for r in self.store.frames()[:12]:rows.append(('尚有回程',caption(r),r['next_step'] or r['project'],r['seq'],'frame'))
        for r in self.store.parking_items():
            if r['ready']:rows.append(('思緒已浮現',caption(r),r['next_step'] or r['project'],r['item'],'park'))
        today=dt.datetime.now().astimezone().date();reminders={r['id'] for r in self.store.due()}
        for t in self.store.tasks():
            if not t['done'] and (t['id'] in reminders or (t['due'] and dt.datetime.fromisoformat(t['due']).astimezone().date()<=today)):rows.append(('今天／逾期／到點提醒',t['text'],dt.datetime.fromisoformat(t['due'] or t['reminder']).astimezone().strftime('%m/%d %H:%M'),(t['item'],t['line'],t['id']),'task'))
        if not rows:
            for r in self.store.summaries(limit=5):rows.append(('近期工作',caption(r),r['next_step'] or r['project'],r['id'],'item'))
        w=W.QListWidget();style_context_list(w,self.store.setting('dark',False));l.addWidget(w,1)
        for kind,name,next_,id,action in rows:
            it=W.QListWidgetItem(kind+' · '+name+'\n'+(next_ or '直接開始'));it.setData(C.Qt.UserRole,(id,action));w.addItem(it)
        if w.count():w.setCurrentRow(0)
        else:l.addWidget(label('目前沒有待接續的工作，直接開始寫吧。'))
        def resume():
            if not w.currentItem():d.accept();return
            id,action=w.currentItem().data(C.Qt.UserRole)
            if action=='frame':id=self.store.jump_frame(id)
            elif action=='park':self.store.unpark(id)
            elif action=='task':
                id,line,taskid=id
                if self.select_context(id):
                    self.store.ack(taskid)
                    block=self.editor.document().findBlockByNumber(line)
                    if block.isValid():self.editor.setTextCursor(G.QTextCursor(block));self.editor.centerCursor()
                d.accept();return
            if id:self.select_context(id)
            d.accept()
        l.addWidget(btn('接著做',resume,True));w.itemDoubleClicked.connect(lambda _:resume());check=W.QCheckBox('啟動時顯示接續中心');check.setChecked(self.store.setting('resume_on_start',True));check.toggled.connect(lambda x:self.store.set('resume_on_start',x));l.addWidget(check);d.exec()

    def startup_context(self):
        if not self.store.summaries(limit=1,include_closed=True):self.maybe_show_onboarding()
        elif self.store.setting('resume_on_start',True):self.resume_center()

    def branch_timeline(self):
        if not self.flush() or not self.current:return
        d=W.QDialog(self);d.setWindowTitle('思緒分支與版本差異');d.resize(980,650);l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);l.addWidget(label('思緒分支時間軸','heading'))
        split=W.QSplitter();tree=W.QTreeWidget();tree.setHeaderLabel('主線 / 支線');split.addWidget(tree);panel=W.QWidget();p=W.QVBoxLayout(panel);versions=W.QListWidget();p.addWidget(versions,1);diff=W.QPlainTextEdit();diff.setReadOnly(True);p.addWidget(diff,2);split.addWidget(panel);split.setSizes([300,680]);l.addWidget(split,1)
        nodes={}
        for r in self.store.branch_tree(self.current):
            node=W.QTreeWidgetItem([caption(r)+(' [回收區]' if r['status']=='deleted' else '')]);node.setData(0,C.Qt.UserRole,r['id']);parent=nodes.get(r['parent']);(parent.addChild(node) if parent else tree.addTopLevelItem(node));nodes[r['id']]=node
        def selected(node,old=None):
            versions.clear();diff.clear()
            if not node:return
            id=node.data(0,C.Qt.UserRole)
            for r in self.store.revisions(id):
                it=W.QListWidgetItem(r['created'][:19]+' · '+r['body'][:80].replace('\n',' '));it.setData(C.Qt.UserRole,r['id']);versions.addItem(it)
            if versions.count():versions.setCurrentRow(0)
        def compare(base=False):
            node=tree.currentItem();v=versions.currentItem()
            if not node or not v:return
            id=node.data(0,C.Qt.UserRole);note=self.store.get(id);rev=self.store.revision_detail(id,v.data(C.Qt.UserRole))
            if base and note['parent'] and note['base_revision']:
                rev=self.store.revision_detail(note['parent'],note['base_revision'])
            if rev:diff.setPlainText(''.join(difflib.unified_diff(rev['body'].splitlines(True),note['body'].splitlines(True),fromfile='來源版本',tofile='目前內容')) or '文字內容相同。')
        def restore():
            node=tree.currentItem();v=versions.currentItem()
            if not node or not v:return
            id=node.data(0,C.Qt.UserRole)
            if self.store.get(id)['status']=='deleted':return
            if W.QMessageBox.question(d,'還原版本','保留目前版本，再還原所選文字？')==W.QMessageBox.Yes:
                self.store.restore_revision(id,v.data(C.Qt.UserRole));self.select_context(id);d.accept()
        tree.currentItemChanged.connect(selected);versions.currentItemChanged.connect(lambda *_:compare());tree.expandAll();tree.setCurrentItem(nodes[self.current]);bar=W.QHBoxLayout();bar.addWidget(btn('與分支時來源比較',lambda:compare(True)));bar.addWidget(btn('還原所選版本',restore));bar.addWidget(btn('開啟所選支線',lambda:(self.select_context(tree.currentItem().data(0,C.Qt.UserRole)),d.accept()) if tree.currentItem() else None,True));l.addLayout(bar);d.exec()

    def history_search(self):
        q,ok=W.QInputDialog.getText(self,'搜尋歷史版本','文字（含中文）')
        if not ok or not q.strip():return
        d=W.QDialog(self);d.resize(700,490);d.setWindowTitle('歷史搜尋結果');l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);rows=self.store.history_matches(q);w=listing(d,rows,lambda r:caption(r)+' · '+r['created'][:19]+'\n'+r['body'][:100],lambda r:(r['item'],r['id']));l.addWidget(w,1);preview=W.QPlainTextEdit();preview.setReadOnly(True);l.addWidget(preview,1)
        def show():
            if w.currentItem():
                id,rev=w.currentItem().data(C.Qt.UserRole);preview.setPlainText(self.store.revision_detail(id,rev)['body'])
        w.currentItemChanged.connect(lambda *_:show());show();l.addWidget(label(f'最多顯示 {len(rows)} 筆（上限 100）歷史結果'));d.exec()

    def command_palette(self):
        if not self.flush():return
        d=W.QDialog(self);d.setWindowTitle('Command Palette');d.resize(660,480);l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);l.addWidget(label('COMMAND PALETTE  /  指令面板','eyebrow'));q=W.QLineEdit();q.setPlaceholderText('輸入操作名稱或搜尋工作…');l.addWidget(q);w=W.QListWidget();style_context_list(w,self.store.setting('dark',False));l.addWidget(w,1);l.addWidget(label('↑ ↓ 選擇  ·  Enter 開啟  ·  Esc 關閉'))
        commands=[('快速記錄 / Capture',self.capture),('新工作',self.new),('接續中心',self.resume_center),('回程堆疊',self.stack_dialog),('思緒停車場',self.parking_dialog),('暫存目前工作',self.park_current),('固定 / 取消固定目前工作',self.pin_current),('完成 / 重新開啟工作',self.complete_current),('分支時間軸和差異',self.branch_timeline),('搜尋歷史版本',self.history_search),('待辦與提醒',self.tasks),('匯入 VS Code',self.import_vscode),('備份與資料',self.backups),('快捷鍵設定',self.hotkey_settings),('新手引導',self.show_onboarding),('切換專注模式',self.toggle_focus),('切換亮色 / 暗色外觀',self.theme)]
        actions=[]
        def refresh():
            w.clear();actions.clear();query=q.text().strip()
            for name,fn in commands:
                if not query or query.casefold() in name.casefold():w.addItem(name);actions.append(fn)
            for r in self.store.summaries(query,project=self.workspace_filter,limit=30,include_closed=True):
                w.addItem('工作 · '+caption(r));actions.append(lambda id=r['id']:self.select_context(id))
            if w.count():w.setCurrentRow(0)
        def go():
            i=w.currentRow()
            if 0<=i<len(actions):fn=actions[i];d.accept();C.QTimer.singleShot(0,fn)
        def step(delta):
            if w.count():w.setCurrentRow(max(0,min(w.count()-1,w.currentRow()+delta)))
        G.QShortcut(G.QKeySequence('Down'),q,activated=lambda:step(1))
        G.QShortcut(G.QKeySequence('Up'),q,activated=lambda:step(-1))
        q.textChanged.connect(refresh);q.returnPressed.connect(go);w.itemDoubleClicked.connect(lambda _:go());refresh();q.setFocus();d.exec()

    def hotkey_settings(self):
        if not self.hotkey_controller:W.QMessageBox.information(self,'全域快捷鍵','全域快捷鍵僅在 Windows 啟用。');return
        d=W.QDialog(self);d.setWindowTitle('全域快捷鍵設定');l=W.QVBoxLayout(d);l.setContentsMargins(24,23,24,22);l.setSpacing(10);l.addWidget(label('設定快速記錄快捷鍵（Ctrl / Alt / Shift + 字母、數字、Space 或 F1–F12）'));edit=W.QKeySequenceEdit(G.QKeySequence(self.store.setting('capture_hotkey','Ctrl+Alt+Space')));l.addWidget(edit)
        def save():
            value=edit.keySequence().toString(G.QKeySequence.PortableText)
            try:self.hotkey_controller.configure(value);self.store.set('capture_hotkey',value);d.accept()
            except ValueError as e:W.QMessageBox.warning(d,'快捷鍵無法使用',str(e))
        l.addWidget(btn('套用快捷鍵',save,True));d.exec()
