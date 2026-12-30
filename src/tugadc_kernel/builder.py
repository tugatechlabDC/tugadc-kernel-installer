"""Compilação de kernels a partir do kernel.org, sem privilégios (a instalação é feita pelo helper).
"""
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import time
import urllib.error
import urllib.request

from . import PKG, __version__, catalog as c

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), PKG)
STATE = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), PKG)
DATA = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), PKG)
BUILD_DIR = os.path.join(CACHE, "build")
LOG_FILE = os.path.join(STATE, "build.log")
HISTORY = os.path.join(DATA, "history.json")
RELEASES_URL = "https://www.kernel.org/releases.json"
BORE_API = "https://api.github.com/repos/firelzrd/bore-scheduler/contents/patches/stable"
MIN_FREE_GB = 25
UA = {"User-Agent": f"{PKG}/{__version__}"}

E, D, M = "--enable", "--disable", "--module"
HZ = {n: [(D, f"HZ_{x}") for x in (100, 250, 300, 1000) if x != n] + [(E, f"HZ_{n}")] for n in (250, 1000)}
FULL = [(D, "PREEMPT_LAZY"), (D, "PREEMPT_VOLUNTARY"), (D, "PREEMPT_NONE"), (E, "PREEMPT")]
PROFILES = {
    "gaming": FULL + HZ[1000] + [(D, "TRANSPARENT_HUGEPAGE_MADVISE"), (E, "TRANSPARENT_HUGEPAGE_ALWAYS"),
                                 (E, "MQ_IOSCHED_KYBER"), (E, "CPU_FREQ_GOV_PERFORMANCE")],
    "audio": FULL + HZ[1000] + [(E, "EXPERT"), (D, "PREEMPT_DYNAMIC"), (E, "PREEMPT_RT"), (E, "HIGH_RES_TIMERS"),
                                (M, "SND_USB_AUDIO"), (M, "SND_HRTIMER")],
    "minimal": [(D, "PREEMPT"), (E, "PREEMPT_LAZY")] + HZ[250] + [
        (D, x) for x in ("HAMRADIO", "INPUT_JOYSTICK", "GAMEPORT", "ATALK", "JFS_FS", "NILFS2_FS", "INFINIBAND", "ISDN",
                         "WAN", "PCMCIA", "MEDIA_DIGITAL_TV_SUPPORT", "COMEDI", "FTRACE")],
    "hardware": FULL + HZ[1000],
}
SUFFIX = {"gaming": "gaming", "audio": "lowlatency", "minimal": "minimal", "hardware": "optimized"}

FIXES = [
    ("--set-str", "SYSTEM_TRUSTED_KEYS", ""), ("--set-str", "SYSTEM_REVOCATION_KEYS", ""),
    # Os módulos não são assinados: sem isto o arranque com Secure Boot recusava-os
    (D, "MODULE_SIG"), (D, "MODULE_SIG_ALL"), (D, "SECURITY_LOCKDOWN_LSM"), (D, "SECURITY_LOCKDOWN_LSM_EARLY"),
    (D, "IMA_ARCH_POLICY"),
    # Sem informação de depuração: compila em muito menos tempo e espaço
    (D, "DEBUG_INFO_BTF"), (D, "DEBUG_INFO_DWARF_TOOLCHAIN_DEFAULT"), (D, "DEBUG_INFO_DWARF4"), (D, "DEBUG_INFO_DWARF5"),
    (E, "DEBUG_INFO_NONE"),
    # Imagem no arranque (Plymouth) antes de o driver da placa gráfica carregar
    (E, "SYSFB_SIMPLEFB"), (E, "DRM_SIMPLEDRM"),
]


class BuildError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(key)
        self.key, self.detail = key, str(detail)


class Cancelled(Exception):
    pass


def mm(version):
    m = re.match(r"(\d+)\.(\d+)", version)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def fetch(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def parse_releases(text):
    """releases.json do kernel.org -> [{version, kind, source, eol}], com o estável mais recente primeiro."""
    data = json.loads(text)
    latest = (data.get("latest_stable") or {}).get("version", "")
    out = []
    for r in data.get("releases", []):
        ver, kind, src = r.get("version", ""), r.get("moniker", ""), r.get("source") or ""
        if kind == "linux-next" or not re.fullmatch(r"\d+\.\d+(\.\d+)?(-rc\d+)?", ver) or not src.startswith("https://"):
            continue
        if kind == "mainline" and "-rc" not in ver:  # acabado de sair: ainda é "mainline" até ao .1
            kind = "stable"
        out.append({"version": ver, "kind": "latest" if ver == latest else kind, "source": src, "eol": bool(r.get("iseol"))})
    order = {"latest": 0, "stable": 1, "longterm": 2, "mainline": 3}
    out.sort(key=lambda r: (order.get(r["kind"], 9), [-x for x in c.version_key(r["version"])]))
    return out


def fetch_releases():
    return parse_releases(fetch(RELEASES_URL).decode())


def bore_candidates(names, version):
    """Patches BORE para esta série do kernel, do mais próximo da versão pedida para o mais afastado."""
    want, point = mm(version), (re.match(r"\d+\.\d+\.(\d+)", version) or [0, 0])[1]
    res = []
    for n in names:
        m = re.search(r"linux(\d+)\.(\d+)(?:\.(\d+)|\.y|-rc(\d+))?-bore", n)
        if m and (int(m.group(1)), int(m.group(2))) == want:
            res.append((abs(int(m.group(3) or 0) - int(point)), n))
    return [n for _d, n in sorted(res, key=lambda x: (x[0], [-v for v in c.version_key(x[1].split("bore")[-1])]))]


def base_config():
    """Configuração de partida: a do kernel do Debian mais recente; senão, a do kernel em uso."""
    files = [f"/boot/config-{r}" for r in c.boot_releases() if c.flavour(r) == "debian"]
    files += [f"/boot/config-{c.running_release()}"]
    files += [f"/boot/config-{r}" for r in c.boot_releases()]
    return next((f for f in files if os.access(f, os.R_OK)), None)


def load_history():
    try:
        with open(HISTORY) as f:
            d = json.load(f)
            return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def save_history(entry):
    items = [entry] + [h for h in load_history() if h.get("release") != entry["release"]]
    os.makedirs(DATA, exist_ok=True)
    with open(HISTORY, "w") as f:
        json.dump(items[:50], f, indent=1)


class Builder:
    """Uma compilação completa. `emit(tipo, valor)` recebe: step, progress, log, warn."""

    def __init__(self, recipe, emit):
        self.r = recipe  # version, source, profile, name, march, bore, ntsync, lowlat, x3d, cleanup
        self.emit = emit
        self.proc = None
        self.cancelled = False
        self.release = ""
        self.src = os.path.join(BUILD_DIR, f"linux-{recipe['version']}")
        self.started = time.time()

    # -------------------------------------------------------------- processos
    def cancel(self):
        self.cancelled = True
        p = self.proc
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

    def check(self):
        if self.cancelled:
            raise Cancelled()

    def log(self, line):
        self.logf.write(line + "\n")
        self.emit("log", line)

    def sh(self, cmd, cwd=None, on_line=None, env=None, stdin=None):
        self.check()
        self.log("$ " + " ".join(cmd))
        self.proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     errors="replace", start_new_session=True, stdin=stdin or subprocess.DEVNULL,
                                     env={**os.environ, "LC_ALL": "C.UTF-8", "PATH": c.ENV["PATH"], **(env or {})})
        for line in self.proc.stdout:
            line = line.rstrip()
            if line:
                self.log(line)
                if on_line:
                    on_line(line)
        code = self.proc.wait()
        self.check()
        return code

    def config(self, ops):
        args = [x for op in ops for x in op]
        if self.sh(["./scripts/config", *args], cwd=self.src):
            raise BuildError("config")

    # ----------------------------------------------------------------- etapas
    def run(self):
        """Compila e devolve a pasta com os .deb. O chamador instala-os e chama finish()."""
        os.makedirs(STATE, exist_ok=True)
        self.logf = open(LOG_FILE, "w")
        try:
            shutil.rmtree(BUILD_DIR, ignore_errors=True)
            os.makedirs(BUILD_DIR)
            free = shutil.disk_usage(BUILD_DIR).free / 1024 ** 3
            if free < MIN_FREE_GB:
                raise BuildError("space", f"{free:.0f} GB / {MIN_FREE_GB} GB")
            patches = self.get_bore() if self.r["bore"] else []
            tar = self.download()
            self.verify(tar)
            self.extract(tar)
            if patches:
                self.patch(patches)
            self.configure()
            self.compile()
            return BUILD_DIR
        except BaseException:
            shutil.rmtree(BUILD_DIR, ignore_errors=True)
            raise
        finally:
            self.logf.close()

    def finish(self, ok):
        if self.r["cleanup"] or not ok:
            shutil.rmtree(BUILD_DIR, ignore_errors=True)
        if ok:
            save_history({"release": self.release, "profile": self.r["profile"], "date": time.strftime("%Y-%m-%d %H:%M"),
                          "minutes": round((time.time() - self.started) / 60)})

    def get_bore(self):
        self.emit("step", "bore")
        try:
            items = json.loads(fetch(BORE_API))
            by = {i["name"]: i["download_url"] for i in items if i["name"].endswith(".patch")}
            names = bore_candidates(by, self.r["version"])
            res = []
            for n in names[:3]:
                if by[n].startswith("https://raw.githubusercontent.com/firelzrd/bore-scheduler/"):
                    path = os.path.join(BUILD_DIR, os.path.basename(n))
                    with open(path, "wb") as f:
                        f.write(fetch(by[n]))
                    res.append(path)
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise BuildError("bore-net", e)
        if not res:
            raise BuildError("bore-none", self.r["version"])
        return res

    def download(self):
        self.emit("step", "download")
        url = self.r["source"]
        path = os.path.join(BUILD_DIR, os.path.basename(url))
        self.log("$ GET " + url)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r, open(path, "wb") as f:
                total, done = int(r.headers.get("Content-Length") or 0), 0
                while chunk := r.read(1 << 18):
                    self.check()
                    f.write(chunk)
                    done += len(chunk)
                    if total:
                        self.emit("progress", int(done * 100 / total * 0.08))
                if total and done != total:
                    raise OSError(f"{done}/{total}")
        except OSError as e:
            raise BuildError("download", e)
        return path

    def verify(self, path):
        """Confere o ficheiro com a lista de somas SHA-256 do kernel.org (não existe para as versões -rc)."""
        if "cdn.kernel.org" not in self.r["source"]:
            self.emit("warn", "no-hash")
            return
        self.emit("step", "verify")
        try:
            sums = fetch(os.path.dirname(self.r["source"]) + "/sha256sums.asc", 60).decode(errors="replace")
        except OSError as e:
            raise BuildError("verify-net", e)
        m = re.search(r"^([0-9a-f]{64})\s+" + re.escape(os.path.basename(path)) + "$", sums, re.M)
        if not m:
            raise BuildError("verify-net", os.path.basename(path))
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(1 << 20):
                h.update(chunk)
        if h.hexdigest() != m.group(1):
            raise BuildError("verify")
        self.log("SHA-256 OK " + m.group(1))

    def extract(self, tar):
        self.emit("step", "extract")
        self.emit("progress", 9)
        if self.sh(["tar", "-xf", tar, "-C", BUILD_DIR]) or not os.path.exists(self.src + "/Makefile"):
            raise BuildError("extract")
        os.remove(tar)

    def patch(self, paths):
        self.emit("step", "patch")
        for p in paths:  # só aplica um patch que caiba por inteiro
            if self.sh(["patch", "-p1", "--dry-run", "-s", "-f", "-i", p], cwd=self.src) == 0:
                if self.sh(["patch", "-p1", "-s", "-f", "-i", p], cwd=self.src):
                    raise BuildError("bore-none", self.r["version"])
                return
        raise BuildError("bore-none", self.r["version"])

    def local_version(self):
        name = re.sub(r"[^a-z0-9]+", "", self.r["name"].lower())[:20] or "tugadc"
        return f"-{name}-{SUFFIX[self.r['profile']]}"

    def config_ops(self):
        ops = list(PROFILES[self.r["profile"]]) + list(FIXES)
        if self.r["lowlat"] and self.r["profile"] != "audio":
            ops += FULL + HZ[1000]
        if self.r["bore"]:
            ops.append((E, "SCHED_BORE"))
        if self.r["ntsync"] and mm(self.r["version"]) >= (6, 14):
            ops.append((E, "NTSYNC"))
        if self.r["x3d"] and mm(self.r["version"]) >= (6, 13):
            ops.append((M, "AMD_3D_VCACHE"))
        ops.append(("--set-str", "LOCALVERSION", self.local_version()))
        ops.append((D, "LOCALVERSION_AUTO"))
        return ops

    def configure(self):
        self.emit("step", "configure")
        self.emit("progress", 11)
        base = base_config()
        if base:
            self.log("$ cp " + base + " .config")
            shutil.copyfile(base, self.src + "/.config")
        elif self.sh(["make", "defconfig"], cwd=self.src):
            raise BuildError("config")
        ops = self.config_ops()
        self.config(ops)
        if self.sh(["make", "olddefconfig"], cwd=self.src):
            raise BuildError("config")
        cfg = c.read(self.src + "/.config")
        want = [n for o, n, *_ in ops if o in (E, M) and n in ("SCHED_BORE", "NTSYNC", "PREEMPT_RT", "PREEMPT", "HZ_1000", "AMD_3D_VCACHE")]
        lost = [n for n in dict.fromkeys(want) if not re.search(rf"^CONFIG_{n}=[ym]", cfg, re.M)]
        if lost:
            self.emit("warn", "config-lost|" + ", ".join(lost))
        self.total = len(re.findall(r"^CONFIG_\w+=[ym]$", cfg, re.M)) * 2.6 or 10000

    def compile(self):
        self.emit("step", "compile")
        n, errors = 0, []

        def on_line(line):
            nonlocal n
            if re.match(r"\s+(CC|LD|AR|AS|RUSTC|BTF|HOSTCC)\b", line):
                n += 1
                if n % 25 == 0:
                    self.emit("progress", 12 + int(min(n / self.total, 1) * 78))
            elif "dpkg-deb: building package" in line:
                self.emit("step", "package")
                self.emit("progress", 93)
            elif re.search(r"error:|fatal error|undefined reference|No rule to make target|Unmet build dep|not found\b.*\*\*\*", line):
                errors.append(line.strip())

        env = {"DEB_BUILD_PROFILES": "pkg.linux-upstream.nokerneldbg", "KDEB_CHANGELOG_DIST": "unstable",
               "KDEB_PKGVERSION": self.r["version"].replace("-rc", "~rc") + "-" + time.strftime("%Y%m%d%H%M"),
               "KBUILD_BUILD_USER": "tugadc", "KBUILD_BUILD_HOST": "tugadc"}
        cmd = ["nice", "-n", "10", "make", f"-j{os.cpu_count() or 1}", "bindeb-pkg"]
        if self.r["march"] > 1:
            cmd.append(f"KCFLAGS=-march=x86-64-v{self.r['march']}")
        if self.sh(cmd, cwd=self.src, on_line=on_line, env=env):
            raise BuildError("compile", " / ".join(errors[:3])[:600])
        debs = glob.glob(BUILD_DIR + "/linux-image-*_amd64.deb")
        debs = [d for d in debs if "-dbg_" not in d]
        if not debs:
            raise BuildError("compile", "linux-image")
        self.release = os.path.basename(debs[0])[len("linux-image-"):].split("_")[0]
        self.emit("progress", 95)
