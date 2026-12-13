"""Optional first-run walkthrough with screenshots captured from the real UI."""
from pathlib import Path
import sys
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

PAGES = (
    ('回來接著做', '接續中心顯示上次工作、尚未完成的回程、已浮現思緒和待辦。', 'resume.png', '啟動時顯示接續中心可隨時取消。'),
    ('隨時開始寫', '直接在工作紙上寫下文字，不需要先命名或建立專案。內容會自動保存。', 'workspace.png', '下一步欄位選填：寫一句回來時要做的事。'),
    ('先放這裡', '按左側「先放這裡」或 Ctrl + Alt + Space，隨時記下想到的內容。', 'capture.png', '放好回去：保留這張紙條，繼續原本的工作。'),
    ('被打斷也能接回去', '紙條若需要立即處理，就按「現在處理」。原工作會留下回程。', 'return.png', '按「回去接著做」返回原本的位置；試另一條路可建立獨立支線。'),
    ('讓思緒稍後浮現', '在更多操作選擇暫存目前工作，可設定日期、等待另一件工作完成或下次開啟工作區時浮現。', 'parking.png', '回程堆疊可任意跳回；其餘回程仍保留。'),
    ('待辦與提醒', '輸入 - [ ] 待辦文字，再打開「待辦事項與提醒」，分別設定完成期限和提醒時間。', 'tasks.png', '程式常駐時才會即時提醒；重新開啟後會補查錯過的提醒。'),
    ('搬進 VS Code 的思緒', '按「匯入 VS Code 未存檔分頁」，預覽並勾選要搬進來的文字。', 'vscode-import.png', '預設備份可直接讀取；即時文字可用隨附的 VS Code 擴充功能匯出 JSON。'),
    ('把工作完整帶走', '使用「備份與資料」建立完整備份 ZIP，或匯出 Markdown 與關聯資料。', 'backup.png', '定期備份到另一個磁碟；完整退出後，才搬移 Portable 資料夾。'),
)


def screenshot_path(name):
    root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
    return root / 'docs' / 'screenshots' / name


class WelcomeDialog(W.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('歡迎使用續線 · 新手引導')
        self.resize(850, 680)
        self.setMinimumSize(620, 500)
        self.index = 0
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20); layout.setSpacing(10)
        self.progress = W.QLabel(); self.progress.setObjectName('muted'); layout.addWidget(self.progress)
        self.heading = W.QLabel(); self.heading.setObjectName('heading'); self.heading.setWordWrap(True); layout.addWidget(self.heading)
        self.description = W.QLabel(); self.description.setWordWrap(True); layout.addWidget(self.description)
        self.image = W.QLabel(); self.image.setAlignment(C.Qt.AlignCenter); self.image.setMinimumHeight(100); self.image.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Expanding); layout.addWidget(self.image, 1)
        self.hint = W.QLabel(); self.hint.setWordWrap(True); self.hint.setObjectName('muted'); layout.addWidget(self.hint)
        controls = W.QHBoxLayout(); self.skip = W.QPushButton('略過引導'); self.skip.clicked.connect(self.reject); controls.addWidget(self.skip); controls.addStretch(1)
        self.previous = W.QPushButton('上一步'); self.previous.clicked.connect(self.back); controls.addWidget(self.previous)
        self.next = W.QPushButton(); self.next.setObjectName('primary'); self.next.clicked.connect(self.advance); controls.addWidget(self.next); layout.addLayout(controls)
        self.render_page()

    def render_page(self):
        heading, description, filename, hint = PAGES[self.index]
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

    def back(self):
        if self.index:
            self.index -= 1; self.render_page()

    def advance(self):
        if self.index == len(PAGES)-1: self.accept()
        else:
            self.index += 1; self.render_page()
