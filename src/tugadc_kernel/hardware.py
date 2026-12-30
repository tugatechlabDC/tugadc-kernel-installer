"""Teste do computador e escolha do kernel recomendado. As escolhas estão separadas da deteção."""
import glob
import os
import re
import shutil
from dataclasses import dataclass, field

from . import catalog as c
from .i18n import t

GAMING = ("steam", "lutris", "gamemode", "heroic", "mangohud", "goverlay", "bottles", "retroarch")
AUDIO = ("ardour", "jackd", "qjackctl", "reaper", "bitwig-studio", "carla", "lmms", "rosegarden", "hydrogen", "mixbus")


@dataclass
class Hardware:
    cpu: str = ""
    threads: int = 1
    level: int = 1
    x3d: bool = False
    ram_gb: float = 0
    gpus: list = field(default_factory=list)
    nvidia: bool = False
    vm: str = ""
    laptop: bool = False
    uefi: bool = False
    secure_boot: object = None
    boot_free: int = 0
    home_free: int = 0
    kernel: str = ""
    dkms: list = field(default_factory=list)
    gaming: list = field(default_factory=list)
    audio: list = field(default_factory=list)


def detect():
    h = Hardware()
    info = c.read("/proc/cpuinfo")
    m = re.search(r"^model name\s*:\s*(.+)$", info, re.M)
    h.cpu = re.sub(r"\s+", " ", m.group(1)) if m else "?"
    h.threads = len(re.findall(r"^processor\s*:", info, re.M)) or 1
    h.x3d = "X3D" in h.cpu
    h.level = c.cpu_level()
    m = re.search(r"MemTotal:\s+(\d+)", c.read("/proc/meminfo"))
    h.ram_gb = int(m.group(1)) / 1048576 if m else 0
    h.nvidia = c.nvidia_gpu()
    for line in c.run(["lspci", "-mm"])[1].splitlines():
        if re.search(r'"(VGA compatible|3D|Display) controller"', line):
            p = re.findall(r'"([^"]*)"', line)
            h.gpus.append(" ".join(p[1:3]))
    code, out = c.run(["systemd-detect-virt", "--vm"])
    h.vm = out.strip() if code == 0 else ""
    h.laptop = bool(glob.glob("/sys/class/power_supply/BAT*"))
    h.uefi = os.path.isdir("/sys/firmware/efi")
    h.secure_boot = c.secure_boot()
    for attr, path in (("boot_free", "/boot"), ("home_free", os.path.expanduser("~"))):
        try:
            setattr(h, attr, shutil.disk_usage(path).free // 1048576)
        except OSError:
            pass
    h.kernel = c.running_release()
    h.dkms = [m.split("/")[0] for m in c.dkms_modules()]
    pkgs = c.installed_packages("*")
    h.gaming = sorted({p for p in pkgs if p.startswith(GAMING)})[:4]
    if not h.gaming and (os.path.isdir(os.path.expanduser("~/.steam")) or os.path.isdir(os.path.expanduser("~/.var/app/com.valvesoftware.Steam"))):
        h.gaming = ["steam"]
    h.audio = sorted({p for p in pkgs if p.startswith(AUDIO) and not p.startswith("jackd2-")})[:4]
    return h


def recommend(h):
    """(kernel, ramo, [razões], [alternativas]) para este computador."""
    why, sb = [], h.secure_boot is True
    if h.vm:
        pick = "debian"
        why.append(t("Está numa máquina virtual ({0}): o kernel do Debian é a escolha mais segura.").format(h.vm))
    elif h.audio:
        pick = "debian-rt"
        why.append(t("Encontrei programas de áudio ({0}): um kernel de tempo real reduz a latência e os cortes no som.").format(", ".join(h.audio)))
    elif sb:
        pick = "debian"
        why.append(t("O Secure Boot está ligado: os kernels oficiais do Debian já vêm assinados e arrancam sem mais passos."))
    elif h.nvidia:
        pick = "debian"
        why.append(t("Tem placa NVIDIA: o kernel do Debian é aquele em que o driver tem menos probabilidade de falhar."))
    elif h.gaming and h.level >= 3:
        pick = "xanmod"
        why.append(t("Encontrei programas de jogos ({0}) e o processador é moderno: o XanMod está compilado para ele.").format(", ".join(h.gaming)))
    elif h.gaming:
        pick = "liquorix"
        why.append(t("Encontrei programas de jogos ({0}): o Liquorix dá prioridade à resposta do ambiente de trabalho.").format(", ".join(h.gaming)))
    else:
        pick = "debian"
        why.append(t("Não encontrei nenhum uso especial: o kernel do Debian é o mais estável e atualiza-se com o sistema."))
    alts = [k for k in ("debian", "liquorix", "xanmod", "debian-rt") if k != pick]
    if h.nvidia and pick != "debian":
        why.append(t("Tem placa NVIDIA: confirme que o driver compila para este kernel antes de reiniciar."))
    if h.gaming and pick == "debian" and not h.vm:
        why.append(t("Para jogos pode experimentar o Liquorix ou o XanMod, tendo em conta os avisos desta aplicação."))
    return pick, "main", why, alts


def checks(h):
    """Linhas do relatório: (estado, título, valor)."""
    r = [("ok", t("Processador"), f"{h.cpu} ({h.threads})"),
         ("ok" if h.level >= 2 else "warn", t("Nível do processador"),
          f"x86-64-v{h.level}" + ("" if h.level >= 2 else " — " + t("só serve o ramo LTS do XanMod"))),
         ("ok" if h.ram_gb >= 3.5 else "warn", t("Memória"), f"{h.ram_gb:.1f} GB")]
    for g in h.gpus or ["—"]:
        r.append(("ok" if g != "—" else "info", t("Placa gráfica"), g))
    r.append(("info", t("Tipo de máquina"), t("Máquina virtual ({0})").format(h.vm) if h.vm else t("Portátil") if h.laptop else t("Computador fixo")))
    r.append(("ok" if h.secure_boot is not True else "warn", "Secure Boot",
              t("Ligado: os kernels de terceiros não arrancam sem assinatura") if h.secure_boot is True else
              t("Desligado: qualquer kernel pode arrancar") if h.secure_boot is False else
              t("Não foi possível saber") if h.uefi else t("BIOS antiga: sem Secure Boot")))
    r.append(("ok" if h.boot_free >= 400 else "warn", t("Espaço livre em /boot"), f"{h.boot_free} MB" if h.boot_free < 10240 else f"{h.boot_free // 1024} GB"))
    r.append(("ok" if h.home_free >= 25600 else "warn", t("Espaço livre para compilar"), f"{h.home_free // 1024} GB"))
    r.append(("info", t("Kernel atual"), h.kernel))
    if h.dkms:
        r.append(("info", t("Módulos DKMS"), ", ".join(h.dkms)))
    if h.gaming:
        r.append(("info", t("Jogos"), ", ".join(h.gaming)))
    if h.audio:
        r.append(("info", t("Áudio"), ", ".join(h.audio)))
    return r
