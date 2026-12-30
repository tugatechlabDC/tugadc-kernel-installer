"""Arranque da aplicação."""
import os
import signal
import sys

from PyQt6.QtCore import QLibraryInfo, QLocale, QSettings, QTranslator
from PyQt6.QtGui import QIcon
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from . import APP_ID, APP_NAME, PKG, __version__, builder, i18n, theme


def main():
    if "--version" in sys.argv:
        print(APP_NAME, __version__)
        return 0
    if os.geteuid() == 0 and not os.environ.get("TUGADC_ALLOW_ROOT"):
        print("Não corra esta aplicação como root: ela pede a palavra-passe quando precisa.", file=sys.stderr)
        return 1
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setApplicationName(PKG)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("tugadc")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon.fromTheme(PKG, QIcon(theme.pixmap("logo", 128))))
    name = f"{PKG}-{os.getuid()}"
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(300):  # já está aberta: traz a janela para a frente
        return 0
    QLocalServer.removeServer(name)
    server = QLocalServer(app)
    server.listen(name)

    conf = QSettings("tugadc", PKG)
    i18n.load(os.environ.get("TUGADC_LANG") or conf.value("lang", "", str))
    tr = QTranslator(app)
    if tr.load(QLocale(i18n.current), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(tr)
    from .window import Window
    theme.apply(app, os.environ.get("TUGADC_THEME") or conf.value("theme", "auto", str), builder.CACHE)
    win = Window(conf)
    server.newConnection.connect(win.raise_up)
    win.show()
    return app.exec()
