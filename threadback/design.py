"""Original, native-widget visual system. No web engine or GPU requirement."""
import sys
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

LIGHT=dict(bg='#F8F9FB',surface='#FFFFFF',rail='#F0F2F6',list='#F8F9FB',text='#222631',muted='#6C7485',line='#E1E5ED',hover='#E8EBF3',selected='#E5EBFF',accent='#4159C7',accent_hover='#324AB5',accent_text='#334CB9',soft='#F0F3FF',white='#FFFFFF',danger='#B34C57',scroll='#CDD2DE')
DARK=dict(bg='#171921',surface='#1D202A',rail='#20232D',list='#191C25',text='#E5E8F1',muted='#A3AABC',line='#353A49',hover='#2A3041',selected='#303B61',accent='#526CE0',accent_hover='#627BEC',accent_text='#B4C2FF',soft='#292F46',white='#FFFFFF',danger='#FF9AA5',scroll='#454C60')
FONT='"Segoe UI","Microsoft JhengHei UI"' if sys.platform=='win32' else '"Noto Sans CJK TC","DejaVu Sans"'

def stylesheet(dark=False):
    p=DARK if dark else LIGHT
    return f"""
    QWidget {{font-family:{FONT};font-size:13px;color:{p['text']};}}
    QMainWindow,QDialog,QWidget#root,QWidget#writing {{background:{p['surface']};}}
    QWidget#sidebar {{background:{p['rail']};border-right:1px solid {p['line']};}}
    QWidget#library {{background:{p['list']};border-right:1px solid {p['line']};}}
    QLabel {{background:transparent;}} QLabel#brand {{font-size:18px;font-weight:700;}}
    QLabel#heading {{font-size:23px;font-weight:700;}} QLabel#section {{font-size:11px;font-weight:700;color:{p['muted']};}}
    QLabel#muted,QLabel#status {{font-size:12px;color:{p['muted']};}}
    QLabel#libraryTitle {{font-size:19px;font-weight:700;}} QLabel#eyebrow {{font-size:11px;font-weight:600;color:{p['accent_text']};}}
    QLabel#error {{color:{p['danger']};font-weight:600;}}
    QLineEdit,QPlainTextEdit,QTextBrowser,QDateTimeEdit,QComboBox,QKeySequenceEdit {{background:{p['surface']};border:1px solid {p['line']};border-radius:7px;padding:7px 10px;selection-background-color:{p['selected']};selection-color:{p['text']};}}
    QLineEdit:focus,QPlainTextEdit:focus,QTextBrowser:focus,QDateTimeEdit:focus,QComboBox:focus,QKeySequenceEdit:focus {{border:1px solid {p['accent']};}}
    QLineEdit#title {{font-size:29px;font-weight:700;border:none;padding:0;background:transparent;}}
    QLineEdit#project {{border:none;background:transparent;padding:4px 0;color:{p['muted']};font-size:13px;}}
    QLineEdit#next {{background:transparent;border:none;padding:5px 0;font-size:13px;}}
    QLineEdit#search {{background:{p['surface']};padding:8px 10px;}}
    QPlainTextEdit#writingEditor,QTextBrowser#readingEditor {{border:none;background:{p['surface']};font-size:15px;padding:4px 0;}}
    QPlainTextEdit {{font-size:14px;}}
    QListWidget,QTreeWidget {{background:{p['surface']};border:1px solid {p['line']};border-radius:9px;outline:0;}}
    QListWidget#workList {{background:transparent;border:none;}}
    QListWidget::item,QTreeWidget::item {{padding:8px;border-radius:5px;}}
    QListWidget::item:selected,QTreeWidget::item:selected {{background:{p['selected']};color:{p['text']};}}
    QListWidget::item:hover,QTreeWidget::item:hover {{background:{p['hover']};}}
    QHeaderView::section {{background:{p['list']};padding:7px;border:none;color:{p['muted']};}}
    QPushButton,QToolButton {{background:{p['surface']};border:1px solid {p['line']};border-radius:7px;padding:7px 12px;}}
    QPushButton:hover,QToolButton:hover {{background:{p['hover']};}}
    QPushButton:focus,QToolButton:focus {{border:1px solid {p['accent']};}}
    QPushButton#primary {{background:{p['accent']};color:{p['white']};border:1px solid {p['accent']};font-weight:600;}}
    QPushButton#primary:hover {{background:{p['accent_hover']};}}
    QPushButton#nav {{text-align:left;border:1px solid transparent;background:transparent;padding:8px 10px;}}
    QPushButton#nav:hover {{background:{p['hover']};}}
    QPushButton#quiet,QToolButton#quiet {{border:1px solid transparent;background:transparent;padding:6px 8px;color:{p['muted']};}}
    QPushButton#quiet:hover,QToolButton#quiet:hover {{background:{p['hover']};color:{p['text']};}}
    QPushButton:disabled,QToolButton:disabled {{color:{p['muted']};background:transparent;}}
    QPushButton::menu-indicator {{subcontrol-position:right center;subcontrol-origin:padding;}}
    QWidget#returnbar,QWidget#nextCard {{background:{p['soft']};border-radius:9px;}}
    QWidget#guideTip {{background:{p['soft']};border-radius:9px;}}
    QMenu {{background:{p['surface']};border:1px solid {p['line']};padding:5px;}}
    QMenu::item {{padding:8px 24px;border-radius:5px;}} QMenu::item:selected {{background:{p['selected']};}}
    QMenu::separator {{height:1px;background:{p['line']};margin:5px 8px;}}
    QComboBox::drop-down {{width:22px;border:none;}} QComboBox QAbstractItemView {{background:{p['surface']};selection-background-color:{p['selected']};selection-color:{p['text']};}}
    QProgressBar {{background:{p['line']};border:none;border-radius:3px;height:5px;text-align:center;}} QProgressBar::chunk {{background:{p['accent']};border-radius:3px;}}
    QScrollBar:vertical {{background:transparent;width:9px;margin:2px;}} QScrollBar::handle:vertical {{background:{p['scroll']};min-height:28px;border-radius:3px;}} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0px;}} QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:transparent;}}
    QScrollBar:horizontal {{background:transparent;height:9px;margin:2px;}} QScrollBar::handle:horizontal {{background:{p['scroll']};min-width:28px;border-radius:3px;}} QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{width:0px;}}
    QSplitter::handle {{background:{p['line']};width:1px;}} QToolTip {{background:{p['surface']};color:{p['text']};border:1px solid {p['line']};}}
    QCheckBox {{spacing:8px;}} QFrame#rule {{background:{p['line']};max-height:1px;}}
    """

def glyph(name,color,size=20):
    """Small original monochrome line pictograms, rendered at device-independent size."""
    pix=G.QPixmap(size*2,size*2);pix.setDevicePixelRatio(2);pix.fill(C.Qt.transparent)
    q=G.QPainter(pix);q.setRenderHint(G.QPainter.Antialiasing);q.scale(size/24,size/24)
    q.setPen(G.QPen(G.QColor(color),1.65,C.Qt.SolidLine,C.Qt.RoundCap,C.Qt.RoundJoin))
    def line(*points):q.drawPolyline(G.QPolygonF([C.QPointF(*v) for v in points]))
    def rect(x,y,w,h,r=2):q.drawRoundedRect(C.QRectF(x,y,w,h),r,r)
    def circle(x,y,r):q.drawEllipse(C.QPointF(x,y),r,r)
    if name=='plus':line((12,5),(12,19));line((5,12),(19,12))
    elif name=='resume':circle(12,12,8);line((10,8),(15,12),(10,16),(10,8))
    elif name=='stack':rect(5,4,14,5);rect(5,10,14,5);rect(5,16,14,5)
    elif name=='park':rect(5,4,14,16);line((10,17),(10,8),(14,8),(16,10),(14,12),(10,12))
    elif name=='tasks':rect(4,4,16,16);line((7,12),(10,15),(17,8))
    elif name=='import':line((12,3),(12,15));line((7,10),(12,15),(17,10));line((4,14),(4,20),(20,20),(20,14))
    elif name=='backup':rect(4,5,16,14);line((4,10),(20,10));line((9,15),(15,15))
    elif name=='help':circle(12,12,8);line((9,9),(10,7),(14,7),(15,10),(12,12),(12,14));line((12,17),(12,17.2))
    elif name=='theme':circle(12,12,5);line((12,2),(12,5));line((12,19),(12,22));line((2,12),(5,12));line((19,12),(22,12));line((5,5),(7,7));line((17,17),(19,19));line((19,5),(17,7));line((7,17),(5,19))
    elif name=='trash':line((4,7),(20,7));line((8,7),(8,4),(16,4),(16,7));line((6,7),(7,20),(17,20),(18,7))
    elif name=='branch':circle(6,5,2);circle(6,19,2);circle(18,5,2);line((6,7),(6,17));line((16,5),(12,5),(12,12),(6,14))
    elif name=='clock':circle(12,12,8);line((12,7),(12,12),(16,14))
    elif name=='focus':line((9,4),(4,4),(4,9));line((15,4),(20,4),(20,9));line((4,15),(4,20),(9,20));line((20,15),(20,20),(15,20))
    elif name=='command':rect(4,4,16,16);line((8,9),(12,12),(8,15));line((13,15),(16,15))
    elif name=='return':line((10,5),(4,11),(10,17));line((4,11),(15,11),(20,15),(20,19))
    elif name=='search':circle(10,10,6);line((14.5,14.5),(20,20))
    else: rect(5,4,14,16);line((8,9),(16,9));line((8,13),(16,13))
    q.end();return G.QIcon(pix)

class WorkDelegate(W.QStyledItemDelegate):
    """Paint lightweight two-line previews without creating a widget per note."""
    def sizeHint(self,opt,index):return C.QSize(120,72)
    def paint(self,painter,opt,index):
        p=DARK if self.parent().property('dark') else LIGHT
        painter.save();painter.setRenderHint(G.QPainter.Antialiasing)
        r=opt.rect.adjusted(3,3,-3,-3)
        if opt.state & W.QStyle.State_Selected:
            painter.setPen(C.Qt.NoPen);painter.setBrush(G.QColor(p['selected']));painter.drawRoundedRect(r,9,9)
            painter.setBrush(G.QColor(p['accent']));painter.drawRoundedRect(C.QRectF(r.x()+1,r.y()+12,3,r.height()-24),1.5,1.5)
        elif opt.state & W.QStyle.State_MouseOver:
            painter.setPen(C.Qt.NoPen);painter.setBrush(G.QColor(p['hover']));painter.drawRoundedRect(r,9,9)
        title,sub,kind,pinned=index.data(C.Qt.UserRole+1) or ('','','',False)
        x=r.x()+12;y=r.y()+9;width=max(10,r.width()-24)
        f=G.QFont(opt.font);f.setPixelSize(13);f.setWeight(G.QFont.DemiBold);painter.setFont(f);painter.setPen(G.QColor(p['text']))
        painter.drawText(C.QRect(x,y,width,20),C.Qt.AlignVCenter, G.QFontMetrics(f).elidedText(('★ ' if pinned else '')+title,C.Qt.ElideRight,width))
        f.setPixelSize(11);f.setWeight(G.QFont.Normal);painter.setFont(f);painter.setPen(G.QColor(p['muted']))
        painter.drawText(C.QRect(x,y+22,width,17),C.Qt.AlignVCenter,G.QFontMetrics(f).elidedText(sub,C.Qt.ElideRight,width))
        painter.setPen(G.QColor(p['accent_text']));painter.drawText(C.QRect(x,y+39,width,15),C.Qt.AlignVCenter,kind)
        painter.restore()

class ContextDelegate(W.QStyledItemDelegate):
    """Readable, accessible list rows for resume, parking and task pickers."""
    def sizeHint(self,opt,index):
        return C.QSize(120,62 if '\n' in str(index.data() or '') else 43)
    def paint(self,painter,opt,index):
        dark=bool(self.parent().property('dark'))
        p=DARK if dark else LIGHT
        painter.save();painter.setRenderHint(G.QPainter.Antialiasing)
        r=opt.rect.adjusted(4,3,-4,-3);selected=bool(opt.state & W.QStyle.State_Selected)
        if selected or opt.state & W.QStyle.State_MouseOver:
            painter.setPen(C.Qt.NoPen);painter.setBrush(G.QColor(p['selected'] if selected else p['hover']));painter.drawRoundedRect(r,8,8)
        lines=str(index.data() or '').split('\n',1);x=r.x()+13;w=max(10,r.width()-26)
        f=G.QFont(opt.font);f.setPixelSize(14);f.setWeight(G.QFont.DemiBold);painter.setFont(f);painter.setPen(G.QColor(p['text']))
        y=r.y()+7 if len(lines)>1 else r.y()
        painter.drawText(C.QRect(x,y,w,24 if len(lines)>1 else r.height()),C.Qt.AlignVCenter,G.QFontMetrics(f).elidedText(lines[0],C.Qt.ElideRight,w))
        if len(lines)>1:
            f.setWeight(G.QFont.Normal);f.setPixelSize(12);painter.setFont(f);painter.setPen(G.QColor(p['muted']))
            painter.drawText(C.QRect(x,y+24,w,20),C.Qt.AlignVCenter,G.QFontMetrics(f).elidedText(lines[1],C.Qt.ElideRight,w))
        painter.restore()

def style_context_list(widget,dark):
    widget.setProperty('dark',dark);widget.setItemDelegate(ContextDelegate(widget));widget.setMouseTracking(True);widget.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)

class MarkdownHighlighter(G.QSyntaxHighlighter):
    """Subtle source highlighting; bounded work per block and no external parser."""
    def __init__(self,document):
        super().__init__(document);self.dark=False
    def set_dark(self,value):
        self.dark=value;self.rehighlight()
    def highlightBlock(self,text):
        if self.document().characterCount()>2_000_000 or len(text)>4096:return
        import re
        p=DARK if self.dark else LIGHT
        def fmt(color,weight=None):
            f=G.QTextCharFormat();f.setForeground(G.QColor(color))
            if weight:f.setFontWeight(weight)
            return f
        if re.match(r'^\s*(```|~~~)',text):
            self.setFormat(0,len(text),fmt(p['accent_text']));self.setCurrentBlockState(0 if self.previousBlockState()==1 else 1);return
        if self.previousBlockState()==1:
            self.setCurrentBlockState(1);self.setFormat(0,len(text),fmt(p['muted']));return
        self.setCurrentBlockState(0)
        if re.match(r'^#{1,6}\s',text):
            self.setFormat(0,len(text),fmt(p['accent_text'],G.QFont.DemiBold));return
        for pattern,color,weight in [(r'^\s*>.*',p['muted'],None),(r'^\s*[-*+]\s+\[[ xX]\]',p['accent_text'],G.QFont.DemiBold),(r'\*\*[^*]+\*\*',p['text'],G.QFont.DemiBold),(r'`[^`]+`',p['accent_text'],None)]:
            for m in re.finditer(pattern,text):self.setFormat(m.start(),m.end()-m.start(),fmt(color,weight))
