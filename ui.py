from pathlib import Path
try:
    from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
except ImportError:
    from PySide2 import QtCore as C, QtGui as G, QtWidgets as W

logo = str(Path(__file__).with_name("penguin.svg"))
mint = "#6ce3b3"
blue = "#91afff"
paths = {
    "Overview": "M2 12H7L10 4L14 20L17 12H22",
    "Applications": "M3 3H10V10H3ZM14 3H21V10H14ZM3 14H10V21H3ZM14 14H21V21H14Z",
    "Startup": "M12 2V11M6 5A9 9 0 1 0 18 5",
    "Cleanup": "M3 6H21M9 6V3H15V6M5 6L6 21H18L19 6M10 10V17M14 10V17",
    "Appearance": "M3 3H21V10H3ZM18 10V14H12V17M10 17H14V22H10Z"
}

style = """
QWidget { color: #eef1f4; font-size: 14px; }
QMainWindow, QDialog, QMessageBox, QMenu, QToolTip { background: #14171c; }
QWidget#bar { background: #101216; border-right: 1px solid #292d34; }
QWidget#panel {background: #1c2026; border: 1px solid #2b3038; border-radius: 12px;}
QLabel#brand { font-size: 21px; font-weight: 700; }
QLabel#title { font-size: 26px; font-weight: 700; }
QLabel#value { font-size: 25px; font-weight: 600; }
QLabel#strong { font-size: 15px; font-weight: 600; }
QLabel#quiet { color: #a4acb9; font-size: 13px; }
QLabel#section { color: #8d96a6; font-weight: 600; font-size: 11px; }
QPushButton, QComboBox, QLineEdit { background: #242930; border: 1px solid #383e48; padding: 8px 13px; border-radius: 7px; }
QPushButton:hover, QComboBox:hover {background: #303741;}
QPushButton:focus, QComboBox:focus, QLineEdit:focus {border: 1px solid #6ce3b3;}
QPushButton:disabled {color: #868c95; background: #23262c; border-color: #292f34;}
QPushButton#nav {text-align: left; border: none; background: transparent; padding: 12px; color: #b6bdc8;}
QPushButton#nav:hover {background: #20252b;}
QPushButton#nav:checked {background: #1c342e; color: #74ebbb; font-weight: 600;}
QPushButton#primary:enabled {background: #6ce3b3; color: #11291f; font-weight: 600; border-color: #6ce3b3;}
QPushButton#primary:hover:enabled {background: #97f2cc;}
QPushButton#danger:enabled {background: #42292f; color: #ffafb2; border-color: #694045;}
QAbstractItemView, QPlainTextEdit {background: #1c2026; border: 1px solid #30353d; border-radius: 8px; selection-background-color: #23463b; selection-color: #fcfffd; outline: 0;}
QHeaderView::section {background: #22272e; color: #b3bac5; font-size: 13px; font-weight: 600; padding: 9px; border: none; border-bottom: 1px solid #303640;}
QTreeWidget::item {height: 40px; padding-left: 5px;}
QTreeWidget::item:hover:!selected {background: #242a31;}
QScrollArea {border: none; background: transparent;}
QScrollBar:vertical {width: 9px; background: transparent;}
QScrollBar::handle:vertical {background: #444c58; border-radius: 4px; min-height: 28px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height: 0;}
QProgressBar {background: #323941; border: none; border-radius: 4px; max-height: 8px; min-height: 8px;}
QProgressBar::chunk {background: #6ce3b3; border-radius: 4px;}
QToolTip {border: 1px solid #3c4350; padding: 6px;}
"""


def icon(name, active):
    if "PySide6" in C.__name__:
        from PySide6.QtSvg import QSvgRenderer
    else:
        from PySide2.QtSvg import QSvgRenderer
    color = mint if active else "#a5aebb"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{paths[name]}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = G.QPixmap(40,40)
    pix.fill(C.Qt.transparent)
    p = G.QPainter(pix)
    QSvgRenderer(C.QByteArray(svg.encode())).render(p)
    p.end()
    return G.QIcon(pix)


def label(text="", kind="quiet", wrap=False):
    w = W.QLabel(text)
    w.setTextFormat(C.Qt.PlainText)
    w.setObjectName(kind)
    w.setWordWrap(wrap)
    return w


def button(text, fn, kind=""):
    w = W.QPushButton(text)
    w.setObjectName(kind)
    w.setCursor(C.Qt.PointingHandCursor)
    w.clicked.connect(lambda: fn())
    return w


def box(horizontal=False, name="", padding=0, gap=12):
    w = W.QFrame()
    w.setObjectName(name)
    layout = (W.QHBoxLayout if horizontal else W.QVBoxLayout)(w)
    layout.setContentsMargins(padding,padding,padding,padding)
    layout.setSpacing(gap)
    return w


def row(*items):
    w = box(True)
    for item in items:
        if item is None:
            w.layout().addStretch()
        elif isinstance(item, tuple):
            w.layout().addWidget(*item)
        else:
            w.layout().addWidget(item)
    return w


def panel(*items):
    w = box(name="panel", padding=18, gap=9)
    for item in items:
        w.layout().addWidget(item)
    return w


def table(*names):
    w = W.QTreeWidget()
    w.setHeaderLabels(list(names))
    w.setRootIsDecorated(False)
    w.setUniformRowHeights(True)
    w.setMinimumHeight(124)
    w.header().setStretchLastSection(False)
    w.header().setSectionResizeMode(0, W.QHeaderView.Stretch)
    for i in range(1,len(names)):
        w.setColumnWidth(i, 150)
    return w


def entry(tree, values, payload):
    item = W.QTreeWidgetItem(tree, values)
    item.payload = payload
    for i, text in enumerate(values):
        item.setToolTip(i, text)
    return item


class Chart(W.QWidget):
    def __init__(self):
        super().__init__()
        self.points = []
        self.setMinimumHeight(115)
        self.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Expanding)

    def push(self, a, b):
        self.points = self.points[-60:] + [(a,b)]
        self.update()

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        width, height = self.width()-43, self.height()-20
        p.setFont(G.QFont("monospace", 8))
        for percent in (100,75,50,25,0):
            y = int(height*(100-percent)/100)+10
            p.setPen(G.QColor("#303641"))
            p.drawLine(1,y,width,y)
            p.setPen(G.QColor("#929aa7"))
            p.drawText(width+8,y+4,str(percent)+"%")
        for idx,color in [(1,blue),(0,mint)]:
            line = G.QPainterPath()
            for i, point in enumerate(self.points):
                x = width*(61-len(self.points)+i)/60
                y = 10 + height*(1-point[idx]/100)
                if i == 0:
                    line.moveTo(x,y)
                else:
                    line.lineTo(x,y)
            if not self.points:
                continue
            shade = G.QPainterPath(line)
            shade.lineTo(width,height+10)
            shade.lineTo(width*(61-len(self.points))/60,height+10)
            fill = G.QColor(color)
            fill.setAlpha(23)
            p.fillPath(shade,fill)
            p.setPen(G.QPen(G.QColor(color),2))
            p.setBrush(C.Qt.NoBrush)
            p.drawPath(line)
            p.setBrush(G.QColor(color))
            p.drawEllipse(line.currentPosition(),2.0,2.0)
        p.end()


class Job(C.QThread):
    result = C.Signal(object)
    error = C.Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.result.emit(self.fn())
        except Exception as e:
            self.error.emit(str(e))


class Page(W.QWidget):
    def __init__(self, name, subtitle):
        super().__init__()
        self.jobs = []
        self.layout_main = W.QVBoxLayout(self)
        self.layout_main.setContentsMargins(0,0,0,0)
        self.layout_main.setSpacing(16)
        self.add = self.layout_main.addWidget
        self.top = row(label(name,"title"), None)
        self.add(self.top)
        self.note = label(subtitle, wrap=True)
        self.add(self.note)

    def error(self, msg):
        W.QMessageBox.warning(self, "Penguin", str(msg))

    def background(self, fn, done, controls=()):
        for w in controls:
            w.setEnabled(False)
        job = Job(fn)
        self.jobs.append(job)
        job.result.connect(done, C.Qt.QueuedConnection)
        job.error.connect(self.error, C.Qt.QueuedConnection)
        def finish():
            self.jobs.remove(job)
            job.deleteLater()
            for w in controls:
                w.setEnabled(True)
        job.finished.connect(finish, C.Qt.QueuedConnection)
        job.start()

    def ask(self, title, text, action):
        dlg = W.QMessageBox(self)
        dlg.setWindowTitle(title)
        dlg.setTextFormat(C.Qt.PlainText)
        dlg.setText(text)
        dlg.setTextInteractionFlags(C.Qt.TextSelectableByMouse)
        yes = dlg.addButton(action, W.QMessageBox.AcceptRole)
        cancel = dlg.addButton(W.QMessageBox.Cancel)
        dlg.setDefaultButton(cancel)
        dlg.exec() if hasattr(dlg, "exec") else dlg.exec_()
        return dlg.clickedButton() == yes
