"""Optional first-run walkthrough with screenshots captured from the real UI."""
from pathlib import Path
import sys
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

PAGES = (
    ('回來接著做', '接續中心會顯示上次工作、尚未接回的回程、已浮現的思緒和今天／逾期／到點的待辦。選擇一筆，按「接著做」。', 'resume.png', '不想每次啟動都顯示？取消下方的「啟動時顯示接續中心」，日後仍可由左側開啟。'),
    ('隨時開始寫', '直接在工作紙上寫下文字，不需要先命名或建立專案。支援 Markdown；按「閱讀預覽」或「返回編輯」切換。內容會自動保存。', 'workspace.png', '下一步欄位選填：寫一句回來時要做的事。已寫入本機的內容不需手動存檔。'),
    ('先放這裡', '按左側「先放這裡」或 Ctrl + Alt + Space（預設全域快捷鍵），隨時記下想到的內容。', 'capture.png', '放好回去：保留這張紙條，繼續原本的工作。'),
    ('被打斷也能接回去', '紙條若需要立即處理，就按「現在處理」。原工作會留下回程。', 'return.png', '按「回去接著做」返回原本的位置，包含游標及捲動位置。'),
    ('任意跳回：回程堆疊', '連續被打斷時，按左側「回程堆疊」。選擇任一尚未接回的工作，按「跳回所選工作」。', 'stack.png', '只消耗所選回程，其他回程仍會保留；不用照順序返回。'),
    ('先停一下：設定浮現條件', '在有內容的工作右上方「更多操作」選「暫存目前工作」，選擇手動取回、指定時間、完成另一件工作後，或下次開啟工作區。', 'park-settings.png', '等待另一項工作時，在那項工作的更多操作選「完成／重新開啟工作」，即可觸發條件。'),
    ('把思緒從停車場取回', '按左側「停車場」查看所有暫存工作，選擇一筆並按「取回所選思緒」。符合條件的項目會標記「已可接續」，也會出現在接續中心。', 'parking.png', '暫存不等於刪除。即使條件尚未達成，仍然能手動取回。'),
    ('不同專案，切換工作區', '左上方下拉選單選擇專案，近期工作、搜尋和待辦就會依專案篩選；選「＋ 建立工作區…」新增專案名稱。', 'project-workspace.png', '選「所有工作區」即可跨專案查找；每筆工作的專案欄可修改歸屬。工作區共用同一份本機資料庫。'),
    ('固定重要工作與完成狀態', '右上方「更多操作」可固定／取消固定工作，固定項目以 ★ 顯示並優先排列；完成／重新開啟工作可管理處理狀態。', 'pinned.png', '已完成的工作仍保留，可透過搜尋或指令面板再次開啟；工作完成與 Markdown 待辦勾選是不同狀態。'),
    ('試另一條路：思緒分支', '按上方「試另一條路」，以選取文字或全文建立支線，不影響原始工作。完成後按「帶回結論」，只將你確認的文字追加至主線。', 'timeline.png', '「分支／版本」可查看主線、支線及版本；用「與分支時來源比較」看差異，或還原所選版本（目前版本仍保留）。'),
    ('找回現在與過去的文字', '中欄搜尋框可搜尋目前工作中的標題、專案、正文和下一步，包含中文及程式碼。「更多操作」→「搜尋歷史版本」可查找舊版本內容。', 'history-search.png', '歷史搜尋會顯示符合的版本與全文預覽，即使該文字已從目前版本改掉也能找到。'),
    ('用鍵盤快速操作', '按 Ctrl + Shift + P 或「指令面板」，輸入操作名稱或工作文字，選擇結果後雙擊或按 Enter。', 'command-palette.png', '在面板輸入「快捷鍵設定」，即可在 Windows 自訂全域快速記錄快捷鍵；重複啟動同一資料庫會喚回既有視窗。'),
    ('自訂全域快速記錄快捷鍵', '「更多操作」→「全域快捷鍵設定」，按下想使用的組合，再按「套用快捷鍵」。', 'hotkey.png', '支援 Ctrl／Alt／Shift 搭配英文字母、數字、Space 或 F1–F12；若被其他程式占用會提示，可重新選擇。'),
    ('專注寫作：隱藏其他欄位', '按右上「專注」或 Ctrl + Shift + F 暫時隱藏工作室導覽與思緒清單，保留完整寫作空間。再按一次即可回到三欄。', 'focus.png', '左側「切換外觀」可在亮色及暗色之間切換；文字、自動保存與回程不受影響。'),
    ('待辦與提醒', '輸入 - [ ] 待辦文字，再打開「待辦事項與提醒」，分別設定完成期限和提醒時間。可完成、重新開啟或延後提醒。', 'tasks.png', '程式常駐時才會即時提醒；重新開啟後會補查未確認的到點提醒。'),
    ('搬進 VS Code 的思緒', '按「匯入 VS Code 分頁」，預覽並勾選要搬進來的文字。', 'vscode-import.png', '預設備份可直接讀取；即時文字可用隨附的 VS Code 擴充功能匯出 JSON。'),
    ('把工作完整帶走', '使用「備份與資料」建立完整備份 ZIP，或匯出 Markdown 與關聯資料。完整備份含工作、回程、停車條件、待辦和歷史版本。', 'backup.png', '備份會驗證完整性；還原到新的資料庫，不覆蓋原資料。完整退出後才搬移 Portable 資料夾。'),
)



def screenshot_path(name):
    root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
    return root / 'docs' / 'screenshots' / name


class WelcomeDialog(W.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('歡迎使用續線 · 新手引導')
        self.resize(1000, 740)
        self.setMinimumSize(620, 500)
        self.index = 0
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20); layout.setSpacing(10)
        self.progress = W.QLabel(); self.progress.setObjectName('muted'); layout.addWidget(self.progress)
        self.progress_bar=W.QProgressBar();self.progress_bar.setRange(0,len(PAGES));self.progress_bar.setTextVisible(False);self.progress_bar.setFixedHeight(5);layout.addWidget(self.progress_bar)
        self.topic = W.QComboBox(); self.topic.setAccessibleName('選擇引導主題'); self.topic.addItems([f'{i+1:02d} · {page[0]}' for i,page in enumerate(PAGES)]); self.topic.currentIndexChanged.connect(self.jump_to); layout.addWidget(self.topic)
        self.heading = W.QLabel(); self.heading.setObjectName('heading'); self.heading.setWordWrap(True); layout.addWidget(self.heading)
        self.description = W.QLabel(); self.description.setWordWrap(True); layout.addWidget(self.description)
        self.image = W.QLabel(); self.image.setAlignment(C.Qt.AlignCenter); self.image.setMinimumHeight(100); self.image.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Expanding); layout.addWidget(self.image, 1)
        tip=W.QWidget();tip.setObjectName('guideTip');tl=W.QVBoxLayout(tip);tl.setContentsMargins(13,9,13,9);tl.setSpacing(2);tip_title=W.QLabel('小提示');tip_title.setObjectName('eyebrow');tl.addWidget(tip_title);self.hint = W.QLabel(); self.hint.setWordWrap(True); self.hint.setObjectName('muted');tl.addWidget(self.hint);layout.addWidget(tip)
        controls = W.QHBoxLayout(); self.skip = W.QPushButton('略過引導'); self.skip.clicked.connect(self.reject); controls.addWidget(self.skip); controls.addStretch(1)
        self.previous = W.QPushButton('上一步'); self.previous.clicked.connect(self.back); controls.addWidget(self.previous)
        self.next = W.QPushButton(); self.next.setObjectName('primary'); self.next.clicked.connect(self.advance); controls.addWidget(self.next); layout.addLayout(controls)
        self.render_page()

    def render_page(self):
        heading, description, filename, hint = PAGES[self.index]
        with C.QSignalBlocker(self.topic): self.topic.setCurrentIndex(self.index)
        self.progress_bar.setValue(self.index+1)
        self.progress.setText(f'續線 · 新手引導  {self.index + 1} / {len(PAGES)}')
        self.heading.setText(heading); self.description.setText(description); self.hint.setText(hint)
        self.pixmap = G.QPixmap(str(screenshot_path(filename)))
        self.image.setAccessibleName(f'{heading}：程式實際畫面示範')
        self.previous.setEnabled(self.index > 0)
        self.next.setText('開始使用' if self.index == len(PAGES)-1 else '下一步')
        self.fit_image()

    def fit_image(self):
        if self.pixmap.isNull():
            self.image.setText('請依上方步驟操作。')
            return
        self.image.setPixmap(self.pixmap.scaled(self.image.size(), C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'pixmap'): self.fit_image()

    def jump_to(self, index):
        if 0 <= index < len(PAGES) and index != self.index:
            self.index = index; self.render_page()

    def back(self):
        if self.index:
            self.index -= 1; self.render_page()

    def advance(self):
        if self.index == len(PAGES)-1: self.accept()
        else:
            self.index += 1; self.render_page()
