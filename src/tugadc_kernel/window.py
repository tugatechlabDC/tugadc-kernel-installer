"""Janela principal."""
import os
import subprocess
import time
import webbrowser

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
                             QLabel, QLineEdit, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                             QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from . import APP_NAME, AUTHOR, __version__, builder, catalog as c, hardware, i18n, theme
from .i18n import t
from .tasks import BuildTask, HelperTask, Reader


# ------------------------------------------------------------------ peças pequenas
def label(text="", role="", wrap=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        w.setProperty("role", role)
    w.setWordWrap(wrap)
    return w


def set_role(w, role):
    w.setProperty("role", role)
    w.style().unpolish(w)
    w.style().polish(w)


def button(text="", icon="", role="", tip="", fn=None):
    b = QPushButton(("  " if icon and text else "") + text)  # o espaço afasta o texto do ícone
    if icon:
        b.setIcon(theme.icon(icon, theme.C["onGold"] if role == "primary" else None))
        b.setIconSize(QSize(18, 18))
    if role:
        b.setProperty("role", role)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(text or tip)
    if fn:
        b.clicked.connect(lambda *_: fn())
    return b


def frame(role="card", margins=(16, 14, 16, 14), spacing=10):
    f = QFrame()
    f.setProperty("role", role)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return f, lay


def line():
    f = QFrame()
    f.setProperty("role", "line")
    return f


def row(*items, spacing=10):
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    for it in items:
        if it is None:
            lay.addStretch(1)
        elif isinstance(it, tuple):
            (lay.addLayout if isinstance(it[0], (QHBoxLayout, QVBoxLayout)) else lay.addWidget)(it[0], it[1])
        elif isinstance(it, (QHBoxLayout, QVBoxLayout, QGridLayout)):
            lay.addLayout(it)
        else:
            lay.addWidget(it)
    return lay


def column(*items, spacing=4):
    lay = QVBoxLayout()
    lay.setSpacing(spacing)
    for it in items:
        lay.addWidget(it)
    return lay


def picture(name, size=40):
    w = QLabel()
    w.setPixmap(theme.badge(name, size))
    w.setFixedSize(size, size)
    return w


def clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            clear(it.layout())


class Page(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w = QWidget()
        w.setObjectName("page")
        self.box = QVBoxLayout(w)
        self.box.setContentsMargins(2, 4, 12, 8)
        self.box.setSpacing(12)
        self.setWidget(w)


def fit(win, w, h):
    """Tamanho que cabe sempre no ecrã livre (sem o painel), ao centro."""
    a = (win.parentWidget().screen() if win.parentWidget() else QGuiApplication.primaryScreen()).availableGeometry()
    w, h = min(w, a.width() - 40), min(h, a.height() - 70)
    win.resize(w, h)
    win.move(a.x() + (a.width() - w) // 2, a.y() + max(30, (a.height() - h) // 2))


WINDOW_FLAGS = (Qt.WindowType.Window | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint
                | Qt.WindowType.WindowCloseButtonHint | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowSystemMenuHint)


def kernel_info(kernel):
    return {
        "debian": ("debian", t("Kernel padrão do Debian"),
                   t("O kernel oficial do Debian Testing. É o mais estável, atualiza-se com o sistema e vem assinado para o Secure Boot.")),
        "debian-rt": ("clock", t("Kernel RT (tempo real)"),
                      t("O kernel oficial do Debian com PREEMPT_RT, de baixa latência. Indicado para gravação e produção de áudio.")),
        "liquorix": ("bolt", "Liquorix",
                     t("Baseado no kernel Zen. Feito para o ambiente de trabalho, multimédia e jogos, com resposta rápida.")),
        "xanmod": ("pad", "XanMod",
                   t("Afinado para desempenho e jogos, com versões compiladas para processadores modernos. Bom para placas gráficas e periféricos recentes.")),
    }[kernel]


# ------------------------------------------------------------------ página Kernels
class KernelsPage(Page):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.level = c.cpu_level()
        self.notice = label("", "warn", True)
        self.notice.hide()
        self.box.addWidget(self.notice)
        self.cards = {}
        for title, ids in ((t("Kernels oficiais do Debian"), ("debian", "debian-rt")),
                           (t("Kernels de terceiros (desempenho e jogos)"), ("liquorix", "xanmod"))):
            self.box.addWidget(label(title, "section"))
            for k in ids:
                self.box.addWidget(self.card(k))
        self.box.addWidget(label(t("Os kernels de terceiros usam os repositórios oficiais liquorix.net e xanmod.org, que só são adicionados ao sistema quando os instala e são retirados quando os remove."), "small", True))
        self.box.addStretch(1)

    def card(self, k):
        icon, title, desc = kernel_info(k)
        f, lay = frame()
        d = {"chip": label("…", "chip"), "pkg": label("", "small", True)}
        d["install"] = button(t("Instalar"), "download", "primary", fn=lambda: self.install(k))
        d["remove"] = button(t("Remover"), "trash", "danger", fn=lambda: self.remove(k))
        d["install"].setEnabled(False)
        d["remove"].hide()
        text = column(label(title, "section"), label(desc, "sub", True), d["pkg"], spacing=3)
        side = QVBoxLayout()
        side.setSpacing(6)
        side.addWidget(d["chip"], 0, Qt.AlignmentFlag.AlignRight)
        side.addLayout(row(d["remove"], d["install"], spacing=6))
        if k == "xanmod":
            d["branch"] = QComboBox()
            d["branch"].setAccessibleName(t("Ramo do XanMod"))
            for b, name in (("main", t("Mais recente (MAIN)")), ("lts", t("Suporte prolongado (LTS)")), ("rt", t("Tempo real (RT)"))):
                if c.xanmod_package(b, self.level):
                    d["branch"].addItem(name, b)
            d["branch"].currentIndexChanged.connect(lambda *_: self.show_state())
            text.addSpacing(4)
            text.addLayout(row(label(t("Ramo:"), "sub"), d["branch"], None))
        side.addStretch(1)
        pic = QVBoxLayout()
        pic.addWidget(picture(icon))
        pic.addStretch(1)
        lay.addLayout(row(pic, (text, 1), side, spacing=14))
        self.cards[k] = d
        return f

    def branch(self):
        return self.cards["xanmod"]["branch"].currentData() or "main"

    def update_state(self, st):
        self.st = st
        self.show_state()

    def show_state(self):
        if not hasattr(self, "st"):
            return
        st = self.st
        rels = {}
        for r in st["releases"]:
            rels.setdefault(c.flavour(r), r)
        for k, d in self.cards.items():
            pkgs = c.packages_for(k, self.branch(), self.level)
            main = pkgs[0] if pkgs else ""
            inst, cand = st["installed"].get(main, ""), st["cand"].get(main, "")
            d["pkg"].setText(main)
            third = k in ("liquorix", "xanmod")
            known = bool(cand) or (third and not st["repo"][k])
            newer = inst and cand and inst != cand
            if inst:
                role, text = "chipon", (t("Atualização: {0}").format(cand) if newer else t("Instalado: {0}").format(inst))
            elif cand:
                role, text = "chip", t("Disponível: {0}").format(cand)
            else:
                role, text = "chip", t("Não instalado") if known else t("Não disponível")
            in_use = c.flavour(st["running"]) == k
            if inst and in_use:
                text += " · " + t("em uso")
            d["chip"].setText(text)
            set_role(d["chip"], role)
            d["install"].setText("  " + (t("Atualizar") if newer else t("Instalar")))
            d["install"].setVisible(not inst or bool(newer))
            d["install"].setEnabled(known and bool(pkgs))
            d["remove"].setVisible(bool(inst) or (third and k in rels))
            d["remove"].setEnabled(not in_use)
            d["remove"].setToolTip(t("O kernel {0} está em uso. Arranque com outro kernel e tente de novo.").format(st["running"]) if in_use else "")
        parts = []
        if st["nvidia"]:
            parts.append(t("Placa NVIDIA: com os kernels de terceiros, o driver (nvidia-kernel-dkms) tem de voltar a compilar em cada atualização. A aplicação confirma isso no fim de cada instalação e avisa se falhar."))
        if st["sb"] is True:
            parts.append(t("Secure Boot ligado: os kernels do Debian arrancam sem mais nada. Os de terceiros não vêm assinados: desligue o Secure Boot na BIOS ou use o assistente da página Drivers e Secure Boot."))
        self.notice.setText("\n\n".join(parts))
        self.notice.setVisible(bool(parts))

    def install(self, k):
        branch, st = self.branch(), self.st
        pkgs = c.packages_for(k, branch, self.level)
        text = [t("Vai ser instalado: {0}").format(", ".join(pkgs))]
        if k in ("liquorix", "xanmod"):
            if not st["repo"][k]:
                text.append(t("O repositório oficial {0} vai ser adicionado ao sistema.").format({"liquorix": "liquorix.net", "xanmod": "deb.xanmod.org"}[k]))
            if st["nvidia"] or any(m.startswith("nvidia") for m in st["dkms"]):
                text.append(t("NVIDIA: o driver vai ser compilado para este kernel. Mantenha o kernel do Debian instalado, para poder voltar a ele se algo falhar."))
            if st["sb"] is True and not st["mok"]:
                text.append(t("Secure Boot: este kernel não vai arrancar enquanto o Secure Boot estiver ligado e o kernel não for assinado."))
        if self.win.ask(t("Instalar {0}?").format(kernel_info(k)[1]), "\n\n".join(text), t("Instalar")):
            self.win.start(HelperTask(self.win, ["install", k] + ([branch] if k == "xanmod" else [])), t("Instalar {0}").format(kernel_info(k)[1]), reboot=True)

    def remove(self, k):
        name = kernel_info(k)[1]
        rels = [r for r in self.st["releases"] if c.flavour(r) == k]
        if c.running_release() in rels:
            return self.win.error(t("O kernel {0} está em uso. Arranque com outro kernel e tente de novo.").format(c.running_release()))
        text = t("Vão ser removidos:") + "\n" + "\n".join("• " + r for r in rels or [name])
        if self.win.ask(t("Remover {0}?").format(name), text, t("Remover")):
            self.win.start(HelperTask(self.win, ["remove-kernel", k]), t("Remover {0}").format(name))


# ----------------------------------------------------------------- página Compilar
class BuildPage(Page):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.versions = []
        self.box.addWidget(label(t("Para que vai usar o computador?"), "section"))
        self.profiles = QButtonGroup(self)
        lay = QHBoxLayout()
        lay.setSpacing(10)
        self.keys = ["gaming", "audio", "minimal", "hardware"]
        tips = {"gaming": t("Resposta imediata, 1000 Hz e gestão de memória para jogos."),
                "audio": t("Kernel de tempo real (PREEMPT_RT) para gravação e produção de áudio e vídeo."),
                "minimal": t("Kernel mais leve, sem hardware antigo. Bom para escritório e computadores modestos."),
                "hardware": t("Compilado para o nível exato do seu processador.")}
        for i, (k, ic, name) in enumerate((("gaming", "pad", t("Jogos")), ("audio", "audio", t("Áudio / Vídeo")),
                                           ("minimal", "doc", t("Mínimo / Escritório")), ("hardware", "gauge", t("Otimizado para o hardware")))):
            b = button(name, ic, "profile", tips[k])
            b.setCheckable(True)
            b.setIconSize(QSize(22, 22))
            self.profiles.addButton(b, i)
            lay.addWidget(b, 1)
        self.profiles.button(0).setChecked(True)
        self.box.addLayout(lay)
        self.hint = label(tips["gaming"], "sub", True)
        self.box.addWidget(self.hint)

        f, card = frame()
        self.version = QComboBox()
        self.version.setAccessibleName(t("Versão do kernel"))
        self.reload = button("", "refresh", "icon", t("Procurar versões de novo (F5)"), self.load_versions)
        self.vnote = label("", "small", True)
        self.name = QLineEdit("tugadc")
        self.name.setMaxLength(20)
        self.name.setAccessibleName(t("Nome do kernel"))
        self.result = label("", "small")
        g = QGridLayout()
        g.setHorizontalSpacing(16)
        g.setVerticalSpacing(5)
        g.addWidget(label(t("Versão do kernel"), "title"), 0, 0)
        g.addWidget(label(t("Nome do kernel"), "title"), 0, 1)
        g.addLayout(row((self.version, 1), self.reload, spacing=6), 1, 0)
        g.addWidget(self.name, 1, 1)
        g.addWidget(self.vnote, 2, 0)
        g.addWidget(self.result, 2, 1, Qt.AlignmentFlag.AlignTop)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        card.addLayout(g)
        card.addWidget(line())
        self.level = c.cpu_level()
        self.march = QComboBox()
        self.march.setAccessibleName(t("Nível do processador"))
        names = {1: t("Qualquer PC de 64 bits"), 2: t("desde 2009"), 3: t("desde 2013-2015"), 4: "AVX-512"}
        for n in range(1, self.level + 1):
            self.march.addItem(f"x86-64-v{n} · {names[n]}" + (f" ({t('o seu')})" if n == self.level else ""), n)
        self.bore = QCheckBox(t("Agendador BORE"))
        self.bore.setToolTip(t("Dá prioridade às tarefas curtas: o computador responde melhor quando está carregado. O patch é descarregado do projeto oficial."))
        self.ntsync = QCheckBox("NTSYNC")
        self.ntsync.setToolTip(t("Sincronização do Windows no kernel, para jogos com Wine e Proton (kernel 6.14 ou mais recente)."))
        self.lowlat = QCheckBox(t("Baixa latência (1000 Hz)"))
        self.lowlat.setToolTip(t("Preempção completa e temporizador a 1000 Hz."))
        self.x3d = QCheckBox("AMD Ryzen X3D")
        self.x3d.setToolTip(t("Ativa o driver AMD 3D V-Cache, que dá preferência aos núcleos com mais cache."))
        self.x3d.setChecked("X3D" in c.read("/proc/cpuinfo"))
        self.bore.setChecked(True)
        self.ntsync.setChecked(True)
        o = QGridLayout()
        o.setHorizontalSpacing(16)
        o.setVerticalSpacing(8)
        o.addWidget(label(t("Nível do processador"), "title"), 0, 0)
        o.addWidget(self.march, 1, 0, 2, 1, Qt.AlignmentFlag.AlignTop)
        o.addWidget(label(t("Otimizações"), "title"), 0, 1, 1, 2)
        for i, w in enumerate((self.bore, self.ntsync, self.lowlat, self.x3d)):
            o.addWidget(w, 1 + i // 2, 1 + i % 2)
        o.setColumnStretch(0, 2)
        o.setColumnStretch(1, 1)
        o.setColumnStretch(2, 1)
        card.addLayout(o)
        card.addWidget(line())
        self.cleanup = QCheckBox(t("Apagar os ficheiros da compilação no fim (poupa espaço no disco)"))
        self.cleanup.setChecked(True)
        card.addWidget(self.cleanup)
        self.box.addWidget(f)

        f, card = frame("inner", (16, 10, 16, 10))
        g = QGridLayout()
        g.setHorizontalSpacing(16)
        self.info = {}
        for i, (k, name) in enumerate((("distro", t("Distribuição")), ("kernel", t("Kernel atual")),
                                       ("boot", t("Gestor de arranque")), ("space", t("Espaço livre")))):
            self.info[k] = label("…", "title", True)
            g.addWidget(label(name, "small"), 0, i)
            g.addWidget(self.info[k], 1, i, Qt.AlignmentFlag.AlignTop)
            g.setColumnStretch(i, 1)
        card.addLayout(g)
        self.box.addWidget(f)
        self.go = button(t("Descarregar, compilar e instalar"), "download", "primary", fn=self.start)
        self.go.setMinimumHeight(42)
        self.box.addWidget(self.go)
        self.box.addStretch(1)
        self.profiles.idToggled.connect(lambda i, on: on and self.profile_changed(tips))
        self.name.textChanged.connect(lambda *_: self.preview())
        self.version.currentIndexChanged.connect(lambda *_: self.preview())
        self.profile_changed(tips)
        self.info["distro"].setText(c.os_release().get("PRETTY_NAME", "Linux"))
        self.info["kernel"].setText(c.running_release())
        self.info["boot"].setText(f"{c.bootloader()} · {c.initramfs_tool()}")

    def profile(self):
        return self.keys[self.profiles.checkedId()]

    def profile_changed(self, tips):
        p = self.profile()
        self.hint.setText(tips[p])
        self.lowlat.setChecked(p != "minimal")
        self.lowlat.setEnabled(p == "minimal")
        self.march.setCurrentIndex(self.march.count() - 1 if p in ("hardware", "gaming") else 0)
        # O BORE trabalha sobre o agendador normal e não traz vantagem num kernel de tempo real
        self.bore.setChecked(p in ("gaming", "hardware"))
        self.ntsync.setChecked(p in ("gaming", "hardware"))
        self.preview()

    def recipe(self):
        v = self.version.currentData() or {}
        return {"version": v.get("version", ""), "source": v.get("source", ""), "profile": self.profile(), "name": self.name.text(),
                "march": self.march.currentData(), "bore": self.bore.isChecked(), "ntsync": self.ntsync.isChecked(),
                "lowlat": self.lowlat.isChecked(), "x3d": self.x3d.isChecked(), "cleanup": self.cleanup.isChecked()}

    def preview(self):
        r = self.recipe()
        r["version"] = r["version"] or "7.x"
        self.result.setText(t("Resultado: {0}").format(r["version"] + builder.Builder(r, lambda *_: None).local_version()))
        v = self.version.currentData() or {}
        notes = {"mainline": t("Versão de teste: pode ter falhas. Só para experimentar."),
                 "longterm": t("Suporte prolongado: recebe correções durante anos.")}
        self.vnote.setText(t("Esta série já não recebe atualizações.") if v.get("eol") else notes.get(v.get("kind"), "") if v else self.vnote.text())
        self.go.setEnabled(bool(v))

    def load_versions(self):
        self.reload.setEnabled(False)
        self.version.clear()
        self.vnote.setText(t("A procurar versões no kernel.org…"))
        r = Reader(builder.fetch_releases, self)
        r.done.connect(self.show_versions)
        r.failed.connect(lambda _e: self.show_versions([]))
        r.start()

    def show_versions(self, items):
        self.reload.setEnabled(True)
        self.versions = items
        self.version.clear()
        names = {"latest": t("mais recente"), "stable": t("estável"), "longterm": "LTS", "mainline": t("teste")}
        for v in items:
            self.version.addItem(f"Linux {v['version']} · {names.get(v['kind'], v['kind'])}", v)
        if not items:
            self.vnote.setText(t("Não foi possível obter as versões. Confirme a ligação e procure de novo."))
        self.preview()

    def update_state(self, st):
        free = st["home_free"]
        self.info["space"].setText(f"{free} GB")
        self.st = st

    def start(self):
        r = self.recipe()
        if not r["source"]:
            return
        missing = c.missing_build_deps()
        text = [t("Vai compilar o Linux {0}. Demora entre 20 minutos e algumas horas, conforme o computador, e precisa de cerca de {1} GB livres.").format(r["version"], builder.MIN_FREE_GB)]
        if missing:
            text.append(t("Vão ser instaladas as ferramentas em falta: {0}").format(", ".join(missing)))
        if self.win.st and self.win.st["nvidia"]:
            text.append(t("NVIDIA: o driver vai ser compilado para este kernel. Mantenha o kernel do Debian instalado, para poder voltar a ele se algo falhar."))
        if self.win.st and self.win.st["sb"] is True and not self.win.st["mok"]:
            text.append(t("Secure Boot: este kernel não vai arrancar enquanto o Secure Boot estiver ligado e o kernel não for assinado."))
        text.append(t("A palavra-passe é pedida no fim, para instalar."))
        if self.win.ask(t("Compilar o Linux {0}?").format(r["version"]), "\n\n".join(text), t("Compilar")):
            self.win.start(BuildTask(self.win, r, bool(missing)), t("Compilar o Linux {0}").format(r["version"]), reboot=True)


# --------------------------------------------------------------- página Instalados
class InstalledPage(Page):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.box.addWidget(label(t("Kernels instalados"), "section"))
        self.auto = label("", "sub", True)
        self.auto_btn = button(t("Usar sempre o mais recente"), "refresh", fn=lambda: self.set_default("auto"))
        self.box.addLayout(row((self.auto, 1), self.auto_btn))
        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        self.box.addLayout(self.rows)
        self.remove_btn = button(t("Remover selecionados"), "trash", "danger", fn=self.remove)
        self.box.addLayout(row(None, self.remove_btn))
        self.box.addStretch(1)
        self.checks = {}

    def update_state(self, st):
        clear(self.rows)
        self.checks = {}
        hist = {h.get("release"): h for h in builder.load_history()}
        kinds = {"debian": "Debian", "debian-rt": "Debian RT", "liquorix": "Liquorix", "xanmod": "XanMod",
                 "custom": t("Compilado"), "distro": t("Distribuição")}
        grub = st["bootloader"] == "GRUB"
        for rel in st["releases"]:
            f, lay = frame(margins=(14, 10, 14, 10))
            cb = QCheckBox()
            cb.setAccessibleName(t("Selecionar {0}").format(rel))
            run = rel == st["running"]
            cb.setEnabled(not run)
            cb.toggled.connect(lambda *_: self.buttons())
            h = hist.get(rel)
            sub = kinds[c.flavour(rel)]
            if h:
                sub = f"{t('Compilado')} · {h.get('date', '')} · {h.get('minutes', '?')} min"
            chips = []
            if run:
                chips.append(label(t("em uso"), "chipon"))
            if rel == st["default"]:
                chips.append(label(t("predefinido"), "chip"))
            bad = st["dkms_bad"].get(rel)
            if bad:
                w = label(t("driver em falta"), "chipwarn")
                w.setToolTip(", ".join(bad))
                chips.append(w)
            b = button(t("Predefinir"), "star", tip=t("Arrancar sempre com este kernel"), fn=lambda r=rel: self.set_default(r))
            b.setVisible(grub and rel != st["default"])
            for x in chips:
                x.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum)
            lay.addLayout(row(cb, picture("chip", 34), (column(label(rel, "title"), label(sub, "small"), spacing=1), 1), *chips, b))
            self.rows.addWidget(f)
            self.checks[rel] = cb
        if not st["releases"]:
            self.rows.addWidget(label(t("Não encontrei kernels em /boot."), "sub"))
        self.auto.setText(t("Arranca sempre com o kernel {0}.").format(st["default"]) if st["default"] else
                          t("Arranca com o kernel mais recente (modo automático)."))
        self.auto_btn.setVisible(bool(st["default"]) and grub)
        self.buttons()

    def chosen(self):
        return [r for r, cb in self.checks.items() if cb.isChecked()]

    def buttons(self):
        self.remove_btn.setEnabled(bool(self.chosen()))

    def set_default(self, rel):
        self.win.start(HelperTask(self.win, ["default", rel]), t("Mudar o kernel predefinido"))

    def remove(self):
        rels = self.chosen()
        if len(rels) >= len(self.checks):
            return self.win.error(t("Não é possível remover o único kernel do sistema."))
        if self.win.ask(t("Remover kernels?"), t("Vão ser removidos:") + "\n" + "\n".join("• " + r for r in rels), t("Remover")):
            self.win.start(HelperTask(self.win, ["remove", *rels]), t("Remover kernels"))


# ------------------------------------------------- página Drivers e Secure Boot
class SecurityPage(Page):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.box.addWidget(label(t("Drivers (DKMS)"), "section"))
        f, lay = frame()
        lay.addWidget(label(t("O DKMS volta a compilar os drivers, como o da NVIDIA, sempre que entra um kernel novo. Confirme aqui que estão prontos antes de reiniciar."), "sub", True))
        self.dkms = QVBoxLayout()
        self.dkms.setSpacing(6)
        lay.addLayout(self.dkms)
        self.nv = label(t("Tem o código do driver NVIDIA neste computador: a aplicação corrige-o para os kernels 7.x antes de cada compilação, também nas atualizações do sistema."), "small", True)
        lay.addWidget(self.nv)
        self.box.addWidget(f)
        self.x3d_title = label("AMD Ryzen X3D", "section")
        self.box.addWidget(self.x3d_title)
        self.x3d_card, lay = frame()
        self.x3d_text = label("", "sub", True)
        lay.addWidget(self.x3d_text)
        self.x3d = QComboBox()
        self.x3d.setAccessibleName(t("Núcleos preferidos"))
        for v, name in (("auto", t("Automático")), ("cache", t("Mais cache (melhor para jogos)")), ("frequency", t("Mais velocidade (melhor para trabalho)"))):
            self.x3d.addItem(name, v)
        self.x3d_apply = button(t("Aplicar"), "ok", fn=lambda: self.win.start(HelperTask(self.win, ["x3d", self.x3d.currentData()]), t("Mudar os núcleos preferidos")))
        self.x3d_row = QWidget()
        inner = row(label(t("Núcleos preferidos"), "title"), self.x3d, self.x3d_apply, None)
        inner.setContentsMargins(0, 0, 0, 0)
        self.x3d_row.setLayout(inner)
        lay.addWidget(self.x3d_row)
        self.box.addWidget(self.x3d_card)
        self.box.addWidget(label("Secure Boot", "section"))
        f, lay = frame()
        self.sb = label("…", "title", True)
        lay.addWidget(self.sb)
        lay.addWidget(label(t("Os kernels oficiais do Debian funcionam com o Secure Boot ligado. Para os kernels de terceiros ou compilados há duas opções:"), "sub", True))
        lay.addWidget(label("1.  " + t("Desligar o Secure Boot na BIOS/UEFI. É a mais simples."), "", True))
        lay.addWidget(label("2.  " + t("Assinar os kernels com uma chave sua, que só existe neste computador. Precisa de GRUB com o shim do Debian."), "", True))
        lay.addWidget(line())
        self.key = label("", "sub", True)
        lay.addWidget(self.key)
        self.create = button(t("Criar a chave e assinar os kernels"), "key", "primary", fn=self.mok)
        self.sign = button(t("Assinar de novo"), "shield", fn=lambda: self.win.start(HelperTask(self.win, ["sign"]), t("Assinar os kernels")))
        lay.addLayout(row(self.create, self.sign, None))
        self.box.addWidget(f)
        self.box.addStretch(1)

    def update_state(self, st):
        x = st["x3d"]
        self.x3d_title.setVisible(bool(x))
        self.x3d_card.setVisible(bool(x))
        if x:
            self.x3d_row.setVisible(bool(x["mode"]))
            self.x3d.setCurrentIndex(max(0, self.x3d.findData(x["fixed"])))
            self.x3d_text.setText(t("Este processador tem dois blocos de núcleos: um com mais cache e outro mais rápido. Escolha qual o sistema usa primeiro. A escolha mantém-se depois de reiniciar.")
                                  if x["mode"] else t("Não precisa de escolher nada: este processador só tem um bloco de núcleos, ou o kernel em uso não tem o driver (precisa do 6.13 ou mais recente)."))
        self.nv.setVisible(st["nvidia_src"])
        clear(self.dkms)
        if not st["dkms"]:
            self.dkms.addWidget(label(t("Não há drivers DKMS instalados: não precisa de fazer nada."), "", True))
        for rel in st["releases"] if st["dkms"] else []:
            bad = st["dkms_bad"].get(rel)
            ic = QLabel()
            ic.setPixmap(theme.pixmap("warn" if bad else "ok", 18, theme.C["amber" if bad else "green"]))
            text = label(t("Em falta: {0}").format(", ".join(bad)) if bad else t("Pronto: {0}").format(", ".join(m.split("/")[0] for m in st["dkms"])), "small", True)
            w = QWidget()
            b = button(t("Compilar de novo"), "hammer", fn=lambda r=rel: self.win.start(HelperTask(self.win, ["dkms", r]), t("Compilar os drivers")))
            b.setVisible(bool(bad))
            inner = row(ic, (column(label(rel, "title"), text, spacing=1), 1), b)
            inner.setContentsMargins(0, 0, 0, 0)
            w.setLayout(inner)
            self.dkms.addWidget(w)
        self.sb.setText({True: t("O Secure Boot está ligado."), False: t("O Secure Boot está desligado: qualquer kernel pode arrancar.")}.get(
            st["sb"], t("Este computador arranca em modo BIOS: não usa Secure Boot.") if not st["uefi"] else t("Não foi possível ler o estado do Secure Boot.")))
        self.key.setText(t("A chave já existe. Os kernels novos são assinados automaticamente.") if st["mok"] else
                         t("Ainda não existe uma chave neste computador."))
        self.create.setText("  " + (t("Registar a chave de novo") if st["mok"] else t("Criar a chave e assinar os kernels")))
        self.create.setEnabled(st["uefi"])
        self.sign.setVisible(st["mok"])

    def mok(self):
        d = PasswordDialog(self.win)
        if d.exec() == QDialog.DialogCode.Accepted:
            self.win.start(HelperTask(self.win, ["mok"], d.value() + "\n"), t("Criar a chave do Secure Boot"), mok=True)


class PasswordDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("Chave do Secure Boot"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        lay.addWidget(label(t("Escolha uma palavra-passe só para este passo (8 ou mais caracteres, sem acentos). Vai escrevê-la uma única vez, no ecrã azul que aparece ao reiniciar. O teclado aí é o inglês: use só letras e números."), "", True))
        self.a, self.b = QLineEdit(), QLineEdit()
        for w, ph in ((self.a, t("Palavra-passe")), (self.b, t("Repita a palavra-passe"))):
            w.setEchoMode(QLineEdit.EchoMode.Password)
            w.setPlaceholderText(ph)
            w.setAccessibleName(ph)
            w.textChanged.connect(self.check)
            lay.addWidget(w)
        self.note = label("", "small", True)
        lay.addWidget(self.note)
        self.ok = button(t("Continuar"), role="primary", fn=self.accept)
        self.ok.setDefault(True)
        lay.addLayout(row(None, button(t("Cancelar"), fn=self.reject), self.ok))
        self.setMinimumWidth(480)
        self.check()

    def value(self):
        return self.a.text()

    def check(self):
        v = self.a.text()
        good = 8 <= len(v) <= 64 and v.isascii() and v.isalnum()
        self.ok.setEnabled(good and v == self.b.text())
        self.note.setText("" if not v or self.ok.isEnabled() else t("Use 8 ou mais letras e números, sem acentos.") if not good else
                          t("As duas palavras-passe ainda não são iguais.") if self.b.text() else "")


# ------------------------------------------------------------ página de progresso
class ProgressPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 8, 2, 4)
        lay.setSpacing(12)
        self.title = label("", "page")
        self.stepl = label("", "", True)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.stats = label("", "small", True)
        self.warnl = label("", "warn", True)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(6000)
        self.log.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.log.setAccessibleName(t("Registo"))
        self.cancel = button(t("Cancelar"), "close", "danger", fn=self.win.cancel)
        self.back = button(t("Voltar"), role="primary", fn=self.win.leave_progress)
        self.reboot = button(t("Reiniciar agora"), "refresh", fn=self.win.reboot)
        for w in (self.title, self.stepl, self.bar, self.stats, self.warnl):
            lay.addWidget(w)
        lay.addWidget(self.log, 1)
        lay.addLayout(row(None, self.cancel, self.reboot, self.back))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.cpu = None

    def begin(self, title, cancellable):
        self.title.setText(title)
        self.stepl.setText(t("A começar…"))
        self.log.clear()
        self.warnl.setText("")
        self.warnl.hide()
        self.bar.setRange(0, 100 if cancellable else 0)
        self.bar.setValue(0)
        self.bar.show()
        self.cancel.setVisible(cancellable)
        self.cancel.setEnabled(True)
        self.back.hide()
        self.reboot.hide()
        self.t0, self.cpu, self.last = time.time(), None, []
        self.stats.setVisible(cancellable)
        self.tick()
        self.timer.start(2000)

    def add_warning(self, text):
        self.warnl.setText((self.warnl.text() + "\n\n" + text).strip())
        self.warnl.show()

    def end(self, text, reboot):
        self.timer.stop()
        self.stepl.setText(text)
        self.bar.setRange(0, 100)
        self.bar.setValue(100)
        self.bar.hide()
        self.cancel.hide()
        self.back.show()
        self.back.setFocus()
        self.reboot.setVisible(reboot)

    def tick(self):
        s = int(time.time() - self.t0)
        p = [t("Tempo: {0}").format(f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}")]
        v = [int(x) for x in c.read("/proc/stat").split("\n")[0].split()[1:9]] or [0] * 8
        now = (sum(v), v[3] + v[4])
        if self.cpu and now[0] > self.cpu[0]:
            p.append(f"CPU: {100 - 100 * (now[1] - self.cpu[1]) // (now[0] - self.cpu[0])}%")
        self.cpu = now
        m = dict(x.split(":", 1) for x in c.read("/proc/meminfo").splitlines() if ":" in x)
        try:
            tot, av = (int(m[k].split()[0]) for k in ("MemTotal", "MemAvailable"))
            p.append(t("Memória: {0}").format(f"{(tot - av) / 1048576:.1f} / {tot / 1048576:.1f} GB"))
        except (KeyError, ValueError):
            pass
        temp = cpu_temp()
        if temp:
            p.append(t("Temperatura: {0}").format(f"{temp} °C"))
        self.stats.setText("     ".join(p))


def cpu_temp():
    base = "/sys/class/hwmon"
    try:
        for h in os.listdir(base):
            if c.read(f"{base}/{h}/name").strip() in ("coretemp", "k10temp", "zenpower"):
                v = c.read(f"{base}/{h}/temp1_input").strip()
                if v:
                    return int(v) // 1000
    except (OSError, ValueError):
        pass
    return 0


# ------------------------------------------------------- kernel recomendado / sobre
class RecommendDialog(QDialog):
    def __init__(self, win):
        super().__init__(win, WINDOW_FLAGS)
        self.setWindowTitle(t("Kernel recomendado para este computador"))
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.win = win
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(12)
        self.page = Page()
        lay.addWidget(self.page, 1)
        self.apply = button(t("Instalar o recomendado"), "download", "primary")
        self.apply.setEnabled(False)
        lay.addLayout(row(None, button(t("Fechar"), fn=self.close), self.apply))
        self.page.box.addWidget(label(t("A testar o computador…"), "sub"))
        fit(self, 700, 760)
        r = Reader(self.test, self)
        r.done.connect(self.show_result)
        r.failed.connect(lambda e: self.page.box.addWidget(label(e, "warn", True)))
        r.start()

    @staticmethod
    def test():
        h = hardware.detect()
        return h, hardware.recommend(h)

    def choose(self, k):
        self.close()
        self.win.go(0)
        d = self.win.kernels.cards[k]
        if d["install"].isVisibleTo(self.win) and d["install"].isEnabled():
            self.win.kernels.install(k)

    def show_result(self, res):
        h, (pick, _branch, why, alts) = res
        box = self.page.box
        clear(box)
        icon, name, desc = kernel_info(pick)
        f, lay = frame("banner")
        lay.addLayout(row(picture(icon, 46), (column(label(t("Recomendado para o seu PC"), "small"), label(name, "page"), spacing=0), 1), spacing=14))
        lay.addWidget(label(desc, "", True))
        for w in why:
            lay.addWidget(label("•  " + w, "sub", True))
        box.addWidget(f)
        box.addWidget(label(t("Resultados do teste"), "section"))
        f, lay = frame()
        g = QGridLayout()
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(6)
        g.setColumnStretch(2, 1)
        for i, (state, title, value) in enumerate(hardware.checks(h)):
            ic = QLabel()
            ic.setPixmap(theme.pixmap(state, 16, theme.C[{"ok": "green", "warn": "amber", "info": "sub"}[state]]))
            g.addWidget(ic, i, 0, Qt.AlignmentFlag.AlignTop)
            g.addWidget(label(title, "sub"), i, 1, Qt.AlignmentFlag.AlignTop)
            g.addWidget(label(value, "", True), i, 2)
        lay.addLayout(g)
        box.addWidget(f)
        box.addWidget(label(t("Outras opções"), "section"))
        for k in alts:
            icon, name, desc = kernel_info(k)
            f, lay = frame(margins=(14, 10, 14, 10))
            lay.addLayout(row(picture(icon, 34), (column(label(name, "title"), label(desc, "small", True), spacing=2), 1),
                              button(t("Usar este"), fn=lambda k=k: self.choose(k))))
            box.addWidget(f)
        box.addWidget(label(t("Esta sugestão baseia-se no hardware e nos programas instalados. Mantenha sempre um kernel do Debian instalado, para poder voltar a ele."), "small", True))
        box.addStretch(1)
        installed = bool(self.win.st and self.win.st["installed"].get((c.packages_for(pick, "main", h.level) or [""])[0]))
        self.apply.setText("  " + (t("Já está instalado") if installed else t("Instalar o recomendado")))
        self.apply.setEnabled(not installed)
        self.apply.clicked.connect(lambda *_: self.choose(pick))


class AboutDialog(QDialog):
    def __init__(self, win):
        super().__init__(win, WINDOW_FLAGS)
        self.setWindowTitle(t("Sobre"))
        self.setWindowModality(Qt.WindowModality.WindowModal)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 18)
        lay.setSpacing(8)
        logo = QLabel()
        logo.setPixmap(theme.pixmap("logo", 110))
        lay.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)
        name = QLabel(f"<span style='font-size:19pt;font-weight:800;color:{theme.C['accent']}'>TUGADC</span>"
                      "<span style='font-size:19pt;font-weight:300'>&nbsp;Kernel Installer</span>")
        lay.addWidget(name, 0, Qt.AlignmentFlag.AlignHCenter)
        for text, role in ((t("Versão {0}").format(__version__), "sub"), (t("Criado por {0}").format(AUTHOR), "title"),
                           (t("Instala, compila e gere kernels Linux em Debian com KDE Plasma."), ""),
                           (t("Software livre, licença GPL-3.0. O Debian, o Liquorix, o XanMod, o BORE e a NVIDIA são projetos e marcas independentes."), "small")):
            w = label(text, role, True)
            w.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            lay.addWidget(w)
        lay.addStretch(1)
        links = [button(n, "globe", fn=lambda u=u: webbrowser.open(u)) for n, u in (("Liquorix", "https://liquorix.net"), ("XanMod", "https://xanmod.org"), ("kernel.org", "https://www.kernel.org"), (t("Projeto"), "https://github.com/tugatechlabDC/tugadc-kernel-installer"))]
        lay.addLayout(row(None, *links, None))
        lay.addLayout(row(None, button(t("Fechar"), role="primary", fn=self.close), None))
        fit(self, 560, 480)


# ---------------------------------------------------------------- janela principal
class Window(QWidget):
    def __init__(self, conf):
        super().__init__()
        self.conf, self.task, self.st, self.reader = conf, None, None, None
        self.setObjectName("root")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle(APP_NAME)
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.body = None
        self.build()
        self.setMinimumSize(720, 480)
        fit(self, 960, 860)
        for keys, fn in (("F5", self.refresh_all), ("Ctrl+Q", self.close), ("F1", self.about), ("Ctrl+R", self.recommend)):
            QShortcut(QKeySequence(keys), self, fn)
        for i in range(4):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, lambda i=i: self.go(i))
        QGuiApplication.styleHints().colorSchemeChanged.connect(lambda *_: self.mode() == "auto" and self.set_mode("auto"))
        self.refresh()
        self.compile.load_versions()

    def mode(self):
        return os.environ.get("TUGADC_THEME") or self.conf.value("theme", "auto", str)

    def build(self, tab=0):
        """Monta (ou volta a montar) o conteúdo. Usado ao mudar de tema ou de língua."""
        if self.body:
            self.outer.removeWidget(self.body)
            self.body.hide()
            self.body.deleteLater()
        self.body = QWidget()
        root = QVBoxLayout(self.body)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(theme.pixmap("logo", 46))
        name = QLabel(f"<span style='font-size:15pt;font-weight:800;color:{theme.C['accent']}'>TUGADC</span>"
                      "<span style='font-size:15pt;font-weight:300'>&nbsp;Kernel Installer</span>")
        self.run_label = label(t("Kernel em uso: {0}").format(c.running_release()), "sub")
        self.menu_btn = button("", "menu", "icon", t("Menu"))
        self.menu_btn.setMenu(self.menu())
        root.addLayout(row(logo, (column(name, self.run_label, spacing=0), 1), self.menu_btn, spacing=12))

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        main = QWidget()
        lay = QVBoxLayout(main)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        f, b = frame("banner", (16, 10, 14, 10))
        b.addLayout(row((column(label(t("Qual é o melhor kernel para este PC?"), "section"),
                                label(t("Faça um teste ao computador e veja o kernel recomendado."), "sub", True), spacing=1), 1),
                        button(t("Kernel recomendado"), "target", "primary", fn=self.recommend)))
        lay.addWidget(f)
        tabs, tl = frame("card", (5, 5, 5, 5))
        self.tabs = QButtonGroup(self)
        tr = QHBoxLayout()
        tr.setSpacing(4)
        self.pages = QStackedWidget()
        self.kernels, self.compile, self.installed, self.security = KernelsPage(self), BuildPage(self), InstalledPage(self), SecurityPage(self)
        for i, (p, ic, text) in enumerate(((self.kernels, "chip", t("Kernels")), (self.compile, "hammer", t("Compilar")),
                                           (self.installed, "list", t("Instalados")), (self.security, "shield", t("Drivers e Secure Boot")))):
            bt = button(text, ic, "tab")
            bt.setCheckable(True)
            bt.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self.tabs.addButton(bt, i)
            tr.addWidget(bt, 1)
            self.pages.addWidget(p)
        self.tabs.idClicked.connect(self.go)
        tl.addLayout(tr)
        lay.addWidget(tabs)
        lay.addWidget(self.pages, 1)
        self.stack.addWidget(main)
        self.progress = ProgressPage(self)
        self.stack.addWidget(self.progress)
        self.outer.addWidget(self.body)
        self.go(tab)

    def menu(self):
        m = QMenu(self.body)

        def add(text, ic, fn, key=""):
            a = m.addAction(theme.icon(ic), text + (f"\t{key}" if key else ""))
            a.triggered.connect(lambda *_: fn())
        add(t("Kernel recomendado"), "target", self.recommend, "Ctrl+R")
        add(t("Atualizar a lista de pacotes"), "refresh", lambda: self.start(HelperTask(self, ["update"]), t("Atualizar a lista de pacotes")))
        m.addSeparator()
        for title, key, options, cur, fn in (
                (t("Tema"), "theme", {"auto": t("Automático"), "light": t("Claro"), "dark": t("Escuro")}, self.conf.value("theme", "auto", str), self.set_mode),
                (t("Idioma"), "lang", {"": t("Automático"), **i18n.LANGS}, self.conf.value("lang", "", str), self.set_lang)):
            sub = m.addMenu(title)
            grp = QActionGroup(sub)
            for v, text in options.items():
                a = QAction(text, sub, checkable=True, checked=v == cur)
                a.triggered.connect(lambda _c, v=v, fn=fn: QTimer.singleShot(0, lambda: fn(v)))
                grp.addAction(a)
                sub.addAction(a)
        m.addSeparator()
        add(t("Sobre"), "info", self.about, "F1")
        add(t("Sair"), "close", self.close, "Ctrl+Q")
        return m

    def rebuild(self):
        if self.task:
            return
        tab, versions = self.pages.currentIndex(), self.compile.versions
        self.build(tab)
        self.compile.show_versions(versions)
        self.show_state(self.st)

    def set_mode(self, mode):
        self.conf.setValue("theme", mode)
        theme.apply(QApplication.instance(), mode, builder.CACHE)
        self.rebuild()

    def set_lang(self, lang):
        self.conf.setValue("lang", lang)
        i18n.load(lang)
        self.rebuild()

    def raise_up(self):
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def go(self, i):
        self.tabs.button(i).setChecked(True)
        self.pages.setCurrentIndex(i)

    # ------------------------------------------------------------ estado do sistema
    @staticmethod
    def read_state():
        level = c.cpu_level()
        pk = [c.packages_for(k, "main", level) for k in ("debian", "debian-rt", "liquorix")]
        main = [p[0] for p in pk if p] + [c.xanmod_package(b, level) for b in c.XANMOD_BRANCHES if c.xanmod_package(b, level)]
        rels, dkms = c.boot_releases(), c.dkms_modules()
        s = os.statvfs(os.path.expanduser("~"))
        return {"releases": rels, "running": c.running_release(), "installed": c.installed_packages(), "cand": c.candidates(main),
                "repo": {"liquorix": c.repo_configured("liquorix.net"), "xanmod": c.repo_configured("deb.xanmod.org")},
                "nvidia": c.nvidia_gpu(), "sb": c.secure_boot(), "uefi": os.path.isdir("/sys/firmware/efi"), "dkms": dkms, "x3d": c.x3d_state(),
                "nvidia_src": any(m.startswith("nvidia") for m in dkms),
                "dkms_bad": {r: c.dkms_missing(r) for r in rels} if dkms else {}, "default": c.default_release(),
                "bootloader": c.bootloader(), "mok": os.path.isdir("/var/lib/tugadc-kernel-installer/mok"),
                "home_free": s.f_bavail * s.f_frsize // 1024 ** 3}

    def refresh(self):
        r = Reader(self.read_state, self)
        r.done.connect(self.show_state)
        r.start()

    def refresh_all(self):
        if not self.task:
            self.refresh()
            self.compile.load_versions()

    def show_state(self, st):
        if st:
            self.st = st
            for p in (self.kernels, self.compile, self.installed, self.security):
                p.update_state(st)

    # -------------------------------------------------------------------- trabalhos
    def start(self, task, title, reboot=False, mok=False):
        if self.task:
            return
        self.task = task
        self.menu_btn.setEnabled(False)
        p = self.progress
        p.begin(title, task.can_cancel)
        self.stack.setCurrentIndex(1)
        task.step.connect(p.stepl.setText)
        task.progress.connect(p.bar.setValue)
        task.log.connect(p.log.appendPlainText)
        task.warn.connect(p.add_warning)
        task.ended.connect(lambda state, text: self.ended(state, text, title, reboot, mok))
        task.start()

    def ended(self, state, text, title, reboot, mok):
        self.task.wait()
        self.task.deleteLater()
        self.task = None
        self.menu_btn.setEnabled(True)
        p = self.progress
        self.refresh()
        warned = bool(p.warnl.text())
        if state == "ok":
            msg = t("Concluído com avisos.") if warned else t("Concluído com sucesso.")
            if mok:
                msg += "\n\n" + t("Reinicie o computador. No ecrã azul escolha «Enroll MOK», «Continue», «Yes», escreva a palavra-passe e reinicie. Só depois ligue o Secure Boot na BIOS.")
            elif reboot and not warned:
                msg += " " + t("Reinicie o computador para usar o kernel novo.")
            p.end(msg, (reboot or mok) and not warned)
        elif state == "cancelled":
            p.end(t("Cancelado. Nada foi alterado."), False)
        else:
            p.end(text, False)
        if not self.isActiveWindow():
            try:
                subprocess.Popen(["notify-send", "-a", APP_NAME, "-i", "tugadc-kernel-installer", title, p.stepl.text()[:200]])
            except OSError:
                pass

    def cancel(self):
        if self.task and self.task.can_cancel and self.ask(t("Cancelar a compilação?"), t("O trabalho feito até agora perde-se."), t("Cancelar a compilação"), t("Continuar a compilar")):
            if self.task and self.task.can_cancel:
                self.progress.cancel.setEnabled(False)
                self.progress.stepl.setText(t("A cancelar…"))
                self.task.cancel()

    def leave_progress(self):
        self.stack.setCurrentIndex(0)

    def reboot(self):
        if self.ask(t("Reiniciar agora?"), t("Guarde os seus trabalhos antes de continuar."), t("Reiniciar")):
            subprocess.Popen(["systemctl", "reboot"])

    def closeEvent(self, e):
        if self.task:
            e.ignore()
            self.error(t("Há um trabalho em curso. Espere que termine ou cancele-o antes de fechar."))
        else:
            e.accept()

    # ---------------------------------------------------------------------- diálogos
    def ask(self, title, text, yes, no=None):
        d = QMessageBox(self)
        d.setWindowTitle(title)
        d.setText(title)
        d.setInformativeText(text)
        d.setIconPixmap(theme.badge("chip", 46))
        ok = d.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
        set_role(ok, "primary")
        cancel = d.addButton(no or t("Cancelar"), QMessageBox.ButtonRole.RejectRole)
        d.setEscapeButton(cancel)
        d.setDefaultButton(cancel)
        d.exec()
        return d.clickedButton() is ok

    def error(self, text):
        d = QMessageBox(self)
        d.setWindowTitle(APP_NAME)
        d.setText(text)
        d.setIconPixmap(theme.badge("warn", 46))
        set_role(d.addButton(t("Fechar"), QMessageBox.ButtonRole.AcceptRole), "primary")
        d.exec()

    def recommend(self):
        if not self.task:
            RecommendDialog(self).show()

    def about(self):
        AboutDialog(self).show()
