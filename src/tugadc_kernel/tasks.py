"""Trabalhos em segundo plano: operações de administrador, compilação e leituras do sistema."""
import subprocess
import threading

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from . import builder, messages


class Reader(QThread):
    """Corre uma função fora da janela e devolve o resultado."""
    done = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn
        self.finished.connect(self.deleteLater)

    def run(self):
        try:
            self.done.emit(self.fn())
        except Exception as e:  # noqa: BLE001 - a janela mostra o motivo
            self.failed.emit(str(e))


class Task(QThread):
    step = pyqtSignal(str)
    progress = pyqtSignal(int)
    log = pyqtSignal(str)
    warn = pyqtSignal(str)
    ended = pyqtSignal(str, str)  # ok | error | cancelled, texto

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self.can_cancel = False

    def helper(self, args, stdin=None):
        """Corre o helper como root. Devolve (estado, texto)."""
        try:
            p = subprocess.Popen(["pkexec", messages.HELPER, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, errors="replace")
        except OSError as e:
            return "error", messages.error("generic", e)
        try:
            p.stdin.write(stdin or "")
            p.stdin.close()
        except OSError:
            pass
        err = ""
        for line in p.stdout:
            line = line.rstrip()
            kind, _s, rest = line[2:].partition(":") if line.startswith("::") else ("", "", "")
            key, _s, detail = rest.partition("|")
            if kind == "step":
                self.step.emit(messages.step(key, detail))
            elif kind == "warn":
                self.warn.emit(messages.warn(key, detail))
            elif kind == "error":
                err = messages.error(key, detail)
            elif line:
                self.log.emit(line)
        code = p.wait()
        if code == 126 and not err:
            return "cancelled", ""
        if code:
            return "error", err or messages.error("generic", f"pkexec {code}")
        return "ok", ""


class HelperTask(Task):
    def __init__(self, parent, args, stdin=None):
        super().__init__(parent)
        self.args, self.stdin = args, stdin

    def run(self):
        self.ended.emit(*self.helper(self.args, self.stdin))


class BuildTask(Task):
    def __init__(self, parent, recipe, need_tools):
        super().__init__(parent)
        self.need_tools = need_tools
        self.b = builder.Builder(recipe, self.on_emit)
        self.cancel_requested = threading.Event()
        self.can_cancel = True

    def cancel(self):
        self.cancel_requested.set()
        self.b.cancel()

    def on_emit(self, kind, value):
        if kind == "step":
            self.step.emit(messages.step(value))
        elif kind == "progress":
            self.progress.emit(value)
        elif kind == "log":
            self.log.emit(value)
        elif kind == "warn":
            key, _s, detail = value.partition("|")
            self.warn.emit(messages.warn(key, detail))

    def run(self):
        if self.need_tools:
            state, text = self.helper(["build-deps"])
            if state != "ok":
                return self.ended.emit(state, text)
        try:
            folder = self.b.run()
        except builder.Cancelled:
            return self.ended.emit("cancelled", "")
        except builder.BuildError as e:
            return self.ended.emit("error", messages.error(e.key, e.detail))
        except Exception as e:  # noqa: BLE001
            return self.ended.emit("error", messages.error("generic", e))
        self.can_cancel = False
        state, text = self.helper(["install-debs", folder])
        if state == "ok":
            self.b.finish(True)
        else:  # os pacotes ficam guardados: compilar outra vez levaria muito tempo
            text = (text + "\n\n" + messages.t("Os pacotes compilados ficaram em {0}").format(folder)).strip()
            state = "error"
        self.ended.emit(state, text)
