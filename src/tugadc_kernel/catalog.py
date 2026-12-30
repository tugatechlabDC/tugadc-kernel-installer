"""Catálogo dos kernels prontos a instalar e leitura do estado do sistema.

Sem Qt: é usado pela janela (sem privilégios) e pelo programa de administrador.
"""
import os
import re
import subprocess

ENV = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"}

# identificador -> pacotes, ramo e repositório de origem
XANMOD_BRANCHES = {"main": (2, 3), "lts": (1, 2, 3), "rt": (2, 3)}
KERNEL_IDS = ("debian", "debian-rt", "liquorix", "xanmod")

RELEASE_RE = re.compile(r"^\d+\.\d+[0-9A-Za-z.+~_-]*$")
# Pacotes que pertencem a um kernel. Nada fora desta lista pode ser removido pela aplicação.
KERNEL_PKG_RE = re.compile(
    r"^linux-(image|headers|modules|binary|base|kbuild|source|config)-[0-9A-Za-z.+~-]+$|^linux-(headers|image)$|^linux-xanmod[0-9a-z-]*$")


def run(cmd, timeout=60):
    """Corre um comando (lista) e devolve (código, saída). Nunca lança exceção."""
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace",
                           env={**os.environ, **ENV}, timeout=timeout)
        return r.returncode, r.stdout
    except (OSError, subprocess.SubprocessError):
        return 127, ""


def read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def running_release():
    return os.uname().release


def flavour(release):
    """Família de um kernel, a partir do nome: debian, debian-rt, liquorix, xanmod ou custom."""
    r = release.lower()
    if "xanmod" in r:
        return "xanmod"
    if "liquorix" in r:
        return "liquorix"
    if re.search(r"\+?deb\d+.*-amd64$", r) or re.match(r"^\d+\.\d+(\.\d+)?-\d+-(rt-|cloud-)?amd64$", r) \
            or re.match(r"^\d+\.\d+(\.\d+)?(-rt)?-amd64$", r):
        return "debian-rt" if "-rt-" in r else "debian"
    if re.match(r"^\d+\.\d+\.\d+-\d+-(generic|lowlatency)$", r):
        return "distro"
    return "custom"


def version_key(text):
    return tuple(int(x) for x in re.findall(r"\d+", text)[:6])


def boot_releases():
    """Kernels presentes em /boot, do mais novo para o mais antigo."""
    out = []
    try:
        names = os.listdir("/boot")
    except OSError:
        names = []
    for n in names:
        if n.startswith("vmlinuz-"):
            rel = n[8:]
            if RELEASE_RE.match(rel) and not rel.endswith((".old", ".bak", ".signed", ".unsigned", ".dpkg-tmp", ".dpkg-new")):
                out.append(rel)
    return sorted(out, key=version_key, reverse=True)


def installed_packages(pattern="linux-*"):
    """nome -> versão dos pacotes instalados que correspondem ao padrão."""
    _c, out = run(["dpkg-query", "-W", "-f=${Package}\t${Version}\t${db:Status-Abbrev}\n", pattern])
    res = {}
    for line in out.splitlines():
        p = line.split("\t")
        if len(p) == 3 and p[2].strip() in ("ii", "hi"):
            res[p[0]] = p[1]
    return res


def candidates(packages):
    """nome -> versão que o APT instalaria (vazio se não existir)."""
    _c, out = run(["apt-cache", "policy", *packages])
    res, cur = {p: "" for p in packages}, None
    for line in out.splitlines():
        m = re.match(r"^(\S+):$", line)
        if m:
            cur = m.group(1).split(":")[0]
        elif cur and line.strip().startswith("Candidate:"):
            v = line.split(":", 1)[1].strip()
            res[cur] = "" if v.startswith("(") else v
    return res


def os_release():
    info = {}
    for line in read("/etc/os-release").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k] = v.strip().strip('"\'')
    return info


DEBIAN_CODENAMES = ("bookworm", "trixie", "forky", "duke", "sid")


def debian_codename():
    """Nome da versão do Debian que serve de base, mesmo que a distro tenha nome próprio (TUGADC)."""
    info = os_release()
    for key in ("DEBIAN_CODENAME", "VERSION_CODENAME"):
        if info.get(key) in DEBIAN_CODENAMES:
            return info[key]
    _c, out = run(["apt-cache", "policy"])
    names = [m.group(1) for m in re.finditer(r"o=Debian,[^\n]*?n=([a-z]+)[,\s]", out)]
    names = [n for n in names if n in DEBIAN_CODENAMES]
    if names:
        return max(set(names), key=names.count)
    text = read("/etc/debian_version").strip()
    m = re.match(r"([a-z]+)/sid", text)
    if m:
        return m.group(1)
    return {"12": "bookworm", "13": "trixie", "14": "forky"}.get(text.split(".")[0], "forky")


def cpu_level():
    """Nível x86-64 (1 a 4) que o processador suporta, dito pelo próprio sistema."""
    for ld in ("/lib64/ld-linux-x86-64.so.2", "/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"):
        if os.path.exists(ld):
            _c, out = run([ld, "--help"], 10)
            levels = [int(m.group(1)) for m in re.finditer(r"x86-64-v([234])\s+\(supported", out)]
            if levels:
                return max(levels)
            if "x86-64-v" in out:
                return 1
    flags = set(re.findall(r"\S+", (re.search(r"^flags\s*:(.*)$", read("/proc/cpuinfo"), re.M) or [None, ""])[1]))
    v2 = {"cx16", "lahf_lm", "popcnt", "sse4_1", "sse4_2", "ssse3"}
    v3 = v2 | {"avx", "avx2", "bmi1", "bmi2", "f16c", "fma", "abm", "movbe"}
    v4 = v3 | {"avx512f", "avx512bw", "avx512cd", "avx512dq", "avx512vl"}
    return 4 if v4 <= flags else 3 if v3 <= flags else 2 if v2 <= flags else 1


def xanmod_package(branch, level):
    """Pacote XanMod para um ramo e nível de processador, ou None se não houver."""
    levels = [x for x in XANMOD_BRANCHES.get(branch, ()) if x <= level]
    if not levels:
        return None
    prefix = "linux-xanmod" if branch == "main" else f"linux-xanmod-{branch}"
    return f"{prefix}-x64v{max(levels)}"


def packages_for(kernel, branch="main", level=1):
    if kernel == "debian":
        return ["linux-image-amd64", "linux-headers-amd64"]
    if kernel == "debian-rt":
        return ["linux-image-rt-amd64", "linux-headers-rt-amd64"]
    if kernel == "liquorix":
        return ["linux-image-liquorix-amd64", "linux-headers-liquorix-amd64"]
    if kernel == "xanmod":
        p = xanmod_package(branch, level)
        return [p] if p else []
    return []


def repo_configured(host):
    """Se já há um repositório deste endereço nas fontes do APT."""
    paths = ["/etc/apt/sources.list"]
    try:
        paths += [os.path.join("/etc/apt/sources.list.d", f) for f in os.listdir("/etc/apt/sources.list.d")
                  if f.endswith((".list", ".sources"))]
    except OSError:
        pass
    for p in paths:
        for line in read(p).splitlines():
            if host in line and not line.lstrip().startswith("#"):
                return True
    return False


def nvidia_gpu():
    """Se o computador tem placa gráfica NVIDIA (a placa, não o driver)."""
    base = "/sys/bus/pci/devices"
    try:
        for d in os.listdir(base):
            if read(f"{base}/{d}/vendor").strip() == "0x10de" and read(f"{base}/{d}/class").startswith("0x03"):
                return True
    except OSError:
        pass
    return False


def x3d_path():
    """Ficheiro do modo AMD 3D V-Cache, ou "" se o processador ou o kernel não o tiverem."""
    base = "/sys/bus/platform/drivers/amd_x3d_vcache"
    try:
        for d in sorted(os.listdir(base)):
            if os.path.exists(f"{base}/{d}/amd_x3d_mode"):
                return f"{base}/{d}/amd_x3d_mode"
    except OSError:
        pass
    return ""


def x3d_state():
    """None se não for um Ryzen X3D; senão {cpu, mode, fixed}. mode vazio: só um bloco ou sem driver."""
    m = re.search(r"^model name\s*:\s*(.*X3D.*)$", read("/proc/cpuinfo"), re.M)
    path = x3d_path()
    if not m and not path:
        return None
    conf = re.search(r"x3d_mode=(\w+)", read("/etc/modprobe.d/tugadc-x3d.conf"))
    return {"cpu": m.group(1) if m else "AMD Ryzen X3D", "mode": read(path).strip() if path else "", "fixed": conf.group(1) if conf else "auto"}


def secure_boot():
    """True ligado, False desligado, None sem UEFI ou desconhecido."""
    base = "/sys/firmware/efi/efivars"
    try:
        for n in os.listdir(base):
            if n.startswith("SecureBoot-"):
                with open(f"{base}/{n}", "rb") as f:
                    return f.read()[-1] == 1
    except (OSError, IndexError):
        pass
    return None


def dkms_status():
    """Lista de (módulo, kernel, estado). O kernel fica vazio se o módulo só estiver registado."""
    code, out = run(["dkms", "status"])
    res = []
    for line in out.splitlines() if code == 0 else []:
        m = re.match(r"^([^,]+),\s*([^,]+),\s*[^:]+:\s*(\w+)", line)
        if m:
            res.append((m.group(1).strip(), m.group(2).strip(), m.group(3)))
            continue
        m = re.match(r"^([^:,]+):\s*(\w+)", line)
        if m:
            res.append((m.group(1).strip(), "", m.group(2)))
    return res


def dkms_modules():
    return sorted({m for m, _k, _s in dkms_status()})


def dkms_missing(release):
    """Módulos DKMS que não ficaram prontos para este kernel."""
    st = dkms_status()
    ok = {m.split("/")[0] for m, k, s in st if k == release and s == "installed"}
    return sorted({m.split("/")[0] for m, _k, _s in st} - ok)


DEFAULT_CFG = "/etc/default/grub.d/90-tugadc-kernel.cfg"


def default_release():
    """Kernel escolhido como predefinido nesta aplicação, ou "" se for o automático (o mais recente)."""
    m = re.search(r"^#\s*kernel=(\S+)$", read(DEFAULT_CFG), re.M)
    return m.group(1) if m else ""


def bootloader():
    if os.path.exists("/boot/grub/grub.cfg") or os.path.exists("/etc/default/grub"):
        return "GRUB"
    if os.path.isdir("/boot/efi/loader") or os.path.isdir("/efi/loader") or os.path.isdir("/boot/loader"):
        return "systemd-boot"
    return "?"


def initramfs_tool():
    if os.path.exists("/usr/sbin/update-initramfs"):
        return "initramfs-tools"
    return "dracut" if os.path.exists("/usr/bin/dracut") else "?"


# Pacotes necessários para compilar um kernel em pacotes .deb
BUILD_DEPS = ("build-essential", "bc", "bison", "flex", "cpio", "kmod", "rsync", "fakeroot", "debhelper", "dwarves",
              "libdw-dev", "libelf-dev", "libssl-dev", "zlib1g-dev", "openssl", "patch", "python3", "tar", "xz-utils", "zstd")


def missing_build_deps():
    _c, out = run(["dpkg-query", "-W", "-f=${Package}\t${db:Status-Abbrev}\n", *BUILD_DEPS])
    have = {l.split("\t")[0] for l in out.splitlines() if l.split("\t")[-1].strip() in ("ii", "hi")}
    return [p for p in BUILD_DEPS if p not in have]
