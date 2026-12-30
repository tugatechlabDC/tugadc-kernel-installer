"""Percorre a janela: temas, línguas, tarefas de administrador, cancelar uma compilação."""
import os, sys
sys.argv = ["x", "/tmp/g", "dark", "pt", "960", "860"]
from shots import *  # noqa
import shots
from tugadc_kernel import tasks, messages, builder
os.environ.pop("TUGADC_THEME"); os.environ.pop("TUGADC_LANG")
w = shots.win; res = []
w.ask = lambda *a, **k: True
w.error = lambda text: res.append("ERR " + text)
def until(limit=60000):
    n = 0
    while w.task and n < limit: wait(100); n += 100
for m in ("light", "dark", "auto"): w.set_mode(m); wait(100)
for l in ("en", "es", "fr", "it", "de", "pt_BR", "pt"): w.set_lang(l); wait(100); print(l, "|", w.tabs.button(2).text(), "|", w.kernels.cards["debian"]["chip"].text(), "|", w.compile.version.count())
w.go(2); w.installed.checks[shots.R[1]].setChecked(True)
w.installed.remove(); until(); print("remover kernel que não existe ->", w.progress.stepl.text()); w.leave_progress()
os.environ["FAKE"] = "no"; w.kernels.install("debian-rt"); until(); print("sem palavra-passe ->", w.progress.stepl.text()); os.environ["FAKE"] = ""
w.close(); print("fecha sem tarefa:", not w.isVisible()); w.show()
c.missing_build_deps = lambda: []
fetches = builder.fetch
def slow(self):
    self.emit("step", "compile"); self.sh(["sh", "-c", "echo a compilar; sleep 60"])
builder.Builder.get_bore = lambda s: []; builder.Builder.download = slow
w.go(1); w.compile.start(); wait(1500); print("a compilar:", bool(w.task), w.progress.log.toPlainText().split("\n")[-1])
w.close(); print("recusa fechar:", w.isVisible(), res[-1:]); w.cancel(); until(); print("cancelar ->", w.progress.stepl.text(), "| pasta apagada:", not os.path.exists(builder.BUILD_DIR))
