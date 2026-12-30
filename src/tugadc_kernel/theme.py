"""Cores e estilo TUGADC, iguais às do TUGADC Gravador Studio (modo claro e modo escuro)."""
import os

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer

ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
DARK = dict(window="#12100c", card="#1c1914", inner="#242019", control="#2d2820", hover="#3b3429", border="#3a3226",
            text="#f8f1e2", sub="#b0a48d", accent="#e0a63a", accentHi="#f3bd4e", red="#e5263c", gold0="#ffdf8f",
            gold1="#cf8d22", onGold="#1c1404", green="#35d07f", amber="#ffb020")
LIGHT = dict(window="#f6f1e5", card="#fffdf8", inner="#f8f2e4", control="#f0e7d3", hover="#e7dabc", border="#e2d5b8",
             text="#251c0b", sub="#6e6048", accent="#c98a1c", accentHi="#9a620b", red="#cf1c33", gold0="#f0bb4b",
             gold1="#c78519", onGold="#1c1404", green="#128a4c", amber="#b96f00")
C = dict(DARK)
dark = True

QSS = """
* { font-size: 10pt; }
QWidget#root, QDialog, QMessageBox, QScrollArea, QScrollArea > QWidget > QWidget#page { background: @window; }
QLabel { color: @text; background: transparent; }
QLabel[role="sub"] { color: @sub; }
QLabel[role="small"] { color: @sub; font-size: 9pt; }
QLabel[role="section"] { font-size: 11pt; font-weight: 700; }
QLabel[role="title"] { font-weight: 700; }
QLabel[role="page"] { font-size: 14pt; font-weight: 800; }
QLabel[role="warn"] { background: @inner; border: 1px solid @accent; border-radius: 8px; padding: 8px; }
QLabel[role="chip"] { background: @control; border: 1px solid @border; border-radius: 8px; padding: 2px 8px; font-size: 9pt; font-weight: 600; }
QLabel[role="chipon"] { background: @accent; color: @onGold; border-radius: 8px; padding: 2px 8px; font-size: 9pt; font-weight: 700; }
QLabel[role="chipwarn"] { color: @amber; border: 1px solid @amber; border-radius: 8px; padding: 2px 8px; font-size: 9pt; font-weight: 700; }
QFrame[role="card"] { background: @card; border: 1px solid @border; border-radius: 14px; }
QFrame[role="banner"] { background: @inner; border: 1px solid @accent; border-radius: 14px; }
QFrame[role="inner"] { background: @inner; border-radius: 10px; }
QFrame[role="line"] { background: @border; max-height: 1px; min-height: 1px; border: none; }
QPushButton { background: @control; color: @text; border: 1px solid @border; border-radius: 9px; padding: 6px 12px; }
QPushButton:hover { background: @hover; border-color: @accent; }
QPushButton:pressed { background: @border; }
QPushButton:focus { border-color: @accentHi; }
QPushButton:checked, QPushButton[role="primary"] { background: qlineargradient(x1:0,y1:0,x2:0.3,y2:1, stop:0 @gold0, stop:1 @gold1); color: @onGold; border-color: @gold1; }
QPushButton[role="primary"] { font-weight: 700; }
QPushButton[role="primary"]:hover { background: @gold0; }
QPushButton[role="tab"] { background: transparent; border-color: transparent; padding: 8px 14px; font-weight: 600; }
QPushButton[role="tab"]:hover { background: @control; }
QPushButton[role="tab"]:checked { background: qlineargradient(x1:0,y1:0,x2:0.3,y2:1, stop:0 @gold0, stop:1 @gold1); color: @onGold; }
QPushButton[role="tab"]:focus, QPushButton[role="profile"]:focus { border-color: @accentHi; }
QPushButton[role="profile"] { padding: 12px 6px; font-weight: 600; }
QPushButton[role="icon"] { padding: 6px; }
QPushButton[role="icon"]::menu-indicator { image: none; width: 0; }
QPushButton[role="danger"]:hover { border-color: @red; color: @red; }
QPushButton:disabled, QPushButton[role="primary"]:disabled { border-color: @border; color: @sub; background: @inner; }
QComboBox, QLineEdit { background: @control; color: @text; border: 1px solid @border; border-radius: 9px; padding: 5px 10px;
  min-height: 18px; selection-background-color: @accent; selection-color: @onGold; }
QComboBox { padding-right: 26px; }
QComboBox:hover, QLineEdit:hover { background: @hover; }
QComboBox:focus, QLineEdit:focus { border-color: @accentHi; }
QComboBox:disabled, QLineEdit:disabled { color: @sub; background: @inner; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url(@arrow); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: @card; color: @text; border: 1px solid @border; padding: 4px; outline: none;
  selection-background-color: @accent; selection-color: @onGold; }
QComboBox QAbstractItemView::item { min-height: 26px; padding: 0 8px; }
QCheckBox { color: @text; spacing: 8px; background: transparent; }
QCheckBox:disabled { color: @sub; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid @sub; border-radius: 5px; background: @control; }
QCheckBox::indicator:hover, QCheckBox::indicator:focus { border-color: @accentHi; }
QCheckBox::indicator:checked { background: @accent; border-color: @accent; image: url(@tick); }
QCheckBox::indicator:disabled { background: @inner; border-color: @border; }
QCheckBox::indicator:checked:disabled { background: @sub; border-color: @sub; }
QProgressBar { background: @control; border: none; border-radius: 6px; min-height: 12px; max-height: 12px; text-align: center; color: transparent; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 @gold1, stop:1 @gold0); border-radius: 6px; }
QPlainTextEdit { background: @card; color: @text; border: 1px solid @border; border-radius: 10px; padding: 6px; font-family: monospace; font-size: 9pt;
  selection-background-color: @accent; selection-color: @onGold; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: @sub; border-radius: 3px; min-height: 40px; }
QScrollBar::handle:vertical:hover { background: @accentHi; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; height: 0; }
QMenu { background: @card; color: @text; border: 1px solid @border; padding: 5px; }
QMenu::item { padding: 6px 22px 6px 12px; border-radius: 6px; }
QMenu::item:selected { background: @accent; color: @onGold; }
QMenu::separator { height: 1px; background: @border; margin: 4px 6px; }
QToolTip { background: @card; color: @text; border: 1px solid @border; padding: 4px; }
"""


def system_dark():
    scheme = QGuiApplication.styleHints().colorScheme()
    if scheme != Qt.ColorScheme.Unknown:
        return scheme == Qt.ColorScheme.Dark
    return QGuiApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128


def _svg(name, color):
    with open(os.path.join(ICONS, name + ".svg"), encoding="utf-8") as f:
        return f.read().replace("currentColor", color)


def pixmap(name, size=20, color=None):
    ratio = max(1.0, QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0) * 2
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(_svg(name, color or C["text"]).encode())).render(p, QRectF(0, 0, pm.width(), pm.height()))
    p.end()
    pm.setDevicePixelRatio(ratio)
    return pm


def icon(name, color=None):
    ic = QIcon(pixmap(name, 24, color))
    if color is None:
        ic.addPixmap(pixmap(name, 24, C["onGold"]), QIcon.Mode.Normal, QIcon.State.On)
        ic.addPixmap(pixmap(name, 24, C["sub"]), QIcon.Mode.Disabled, QIcon.State.Off)
    return ic


def badge(name, size=44):
    """Ícone num círculo dourado, como nos perfis."""
    pm = pixmap(name, size)
    pm.fill(Qt.GlobalColor.transparent)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><defs><linearGradient id="g" x1="0" y1="0" x2=".3" y2="1">'
           f'<stop offset="0" stop-color="{C["gold0"]}"/><stop offset="1" stop-color="{C["gold1"]}"/></linearGradient></defs>'
           '<circle cx="24" cy="24" r="23.500" fill="url(#g)"/></svg>')
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, size, size))
    m = size * 0.22
    QSvgRenderer(QByteArray(_svg(name, C["onGold"]).encode())).render(p, QRectF(m, m, size - 2 * m, size - 2 * m))
    p.end()
    return pm


def apply(app, mode, cache_dir):
    """mode: auto, light ou dark."""
    global dark
    dark = system_dark() if mode not in ("light", "dark") else mode == "dark"
    C.clear()
    C.update(DARK if dark else LIGHT)
    pal = QPalette()
    R = QPalette.ColorRole
    for role, key in ((R.Window, "window"), (R.WindowText, "text"), (R.Base, "card"), (R.AlternateBase, "inner"),
                      (R.Text, "text"), (R.Button, "control"), (R.ButtonText, "text"), (R.ToolTipBase, "card"),
                      (R.ToolTipText, "text"), (R.Highlight, "accent"), (R.HighlightedText, "onGold"),
                      (R.Link, "accentHi"), (R.PlaceholderText, "sub")):
        pal.setColor(role, QColor(C[key]))
    app.setPalette(pal)
    os.makedirs(cache_dir, exist_ok=True)
    files = {}
    for key, name, color in (("arrow", "down", C["text"]), ("tick", "check-on", C["onGold"])):
        files[key] = os.path.join(cache_dir, f"{key}-{'dark' if dark else 'light'}.svg")
        with open(files[key], "w", encoding="utf-8") as f:
            f.write(_svg(name, color))
    qss = QSS
    for key in sorted({**C, **files}, key=len, reverse=True):
        qss = qss.replace("@" + key, (files.get(key) or C.get(key)))
    app.setStyleSheet(qss)
