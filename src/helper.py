#!/usr/bin/python3 -I
"""Programa de administrador do TUGADC Kernel Installer.

Corre como root através do pkexec. Só aceita as operações da tabela OPS e volta a
validar cada argumento: a janela da aplicação nunca corre como root.

Mensagens para a janela:  ::step:CHAVE   ::warn:CHAVE|detalhe   ::error:CHAVE|detalhe
"""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, os.environ.get("TUGADC_LIB") if os.getuid() and os.environ.get("TUGADC_LIB")
                else "/usr/share/tugadc-kernel-installer")
from tugadc_kernel import catalog as c  # noqa: E402

KEYRINGS = "/etc/apt/keyrings"
SOURCES = "/etc/apt/sources.list.d"
REPOS = {
    "liquorix": {"host": "liquorix.net", "key": "https://liquorix.net/liquorix-keyring.gpg",
                 "uri": "https://liquorix.net/debian"},
    "xanmod": {"host": "deb.xanmod.org", "key": "https://dl.xanmod.org/archive.key",
               "uri": "http://deb.xanmod.org"},
}
STATE = "/var/lib/tugadc-kernel-installer"
MOK = f"{STATE}/mok"
SIGN_HOOK = "/etc/kernel/postinst.d/zy-tugadc-sign"
APT = ["apt-get", "-o", "DPkg::Lock::Timeout=180", "-o", "Dpkg::Use-Pty=0"]
APT_OPTS = ["-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold"]


class Fail(Exception):
    def __init__(self, key, detail=""):
        super().__init__(key)
        self.key, self.detail = key, detail


def say(kind, key, detail=""):
    detail = str(detail).replace("\n", " ")
    print(f"::{kind}:{key}" + (f"|{detail}" if detail else ""), flush=True)


def sh(cmd, check=None, **kw):
    """Corre um comando com a saída a seguir para a janela. Com `check`, falha com essa mensagem."""
    print("$ " + " ".join(cmd), flush=True)
    code = subprocess.run(cmd, stderr=subprocess.STDOUT, stdin=kw.pop("stdin", subprocess.DEVNULL), **kw).returncode
    if code and check:
        raise Fail(check, cmd[0])
    return code


def apt_install(pkgs):
    sh([*APT, *APT_OPTS, "install", "-y", *pkgs], "apt-install")


def write(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), 0o755, exist_ok=True)
    tmp = path + ".tugadc-tmp"
    with open(tmp, "w" if isinstance(text, str) else "wb") as f:
        f.write(text)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def drop(*paths):
    for p in paths:
        try:
            os.remove(p)
        except FileNotFoundError:
            pass


def update_grub():
    if shutil.which("update-grub"):
        say("step", "bootloader")
        sh(["update-grub"])


# ------------------------------------------------------------------ repositórios
def repo_files(name):
    return f"{SOURCES}/tugadc-{name}.sources", f"{KEYRINGS}/tugadc-{name}.asc", f"{KEYRINGS}/tugadc-{name}.gpg"


def add_repo(name):
    """Junta o repositório oficial e confirma que o APT o lê. Se falhar, desfaz tudo."""
    repo = REPOS[name]
    src, asc, gpg = repo_files(name)
    if not os.path.exists(src) and c.repo_configured(repo["host"]):
        print(f"{repo['host']}: repositório já configurado", flush=True)
        sh([*APT, "update"])
        return
    say("step", "repo-add", repo["host"])
    r = subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "3", "--connect-timeout", "20", repo["key"]],
                       stdout=subprocess.PIPE)
    if r.returncode or len(r.stdout) < 200:
        raise Fail("repo-key", repo["host"])
    armored = b"BEGIN PGP PUBLIC KEY" in r.stdout[:400]
    if not armored and not r.stdout[0] & 0x80:
        raise Fail("repo-key", repo["host"])
    key = asc if armored else gpg
    drop(gpg if armored else asc)
    write(key, r.stdout)
    suites = [c.debian_codename()]
    if "sid" not in suites:
        suites.append("sid")
    for suite in suites:
        write(src, f"Types: deb\nURIs: {repo['uri']}\nSuites: {suite}\nComponents: main\nArchitectures: amd64\nSigned-By: {key}\n")
        if sh(["apt-get", "update", "--error-on=any", "-o", f"Dir::Etc::sourcelist={src}",
               "-o", "Dir::Etc::sourceparts=-", "-o", "APT::Get::List-Cleanup=0"]) == 0:
            break
    else:
        drop(src, asc, gpg)
        raise Fail("repo-read", repo["host"])
    sh([*APT, "update"])


def remove_repo(name):
    drop(*repo_files(name))


# ------------------------------------------------------------------ driver NVIDIA
NV_SRC = "/usr/src"
NV_PATCHES = "/usr/share/tugadc-kernel-installer/nvidia-patches"


def nv_plan(root, branch):
    """Patches de que este código da NVIDIA precisa: (alternativas, prefixo -p).

    Cada correção tem a sua condição, para nunca ser aplicada duas vezes nem onde não faz falta.
    """
    def f(rel):
        return c.read(os.path.join(root, rel))
    mmap, crtc, drv, osif = f("nvidia/nv-mmap.c"), f("nvidia-drm/nvidia-drm-crtc.c"), f("nvidia-drm/nvidia-drm-drv.c"), f("nvidia/os-interface.c")
    uvm, conf, linux_h = f("nvidia-uvm/uvm_hmm.c"), f("conftest.sh"), f("common/inc/nv-linux.h")
    drm = branch in ("550", "580", "590", "610")
    is_open = branch in ("580", "590", "610", "620")
    plan = []
    # Linux 7.0: nome novo do bloqueio das zonas de memória
    if "VMA_LOCK_OFFSET" in mmap and "VM_REFCNT_EXCLUDE_READERS_FLAG" not in mmap:
        plan.append((["nvidia-610-kernel7.patch", "nvidia-590-kernel7.patch"], 1))
    # Linux 7.4: DRM, consola gráfica e memória partilhada
    if drm and "drm_atomic_helper_plane_reset(plane)" in crtc and "NV_DRM_PLANE_FUNCS_HAS_ATOMIC_CREATE_STATE" not in crtc:
        plan.append(([f"nvidia-{branch}-kernel7.4.patch"], 1))
    if (drm or is_open) and "drm/drm_fb_helper.h" in drv and "drm_fbdev_helper.h" not in drv:
        plan.append(([f"nvidia-{branch}-fbdev-kernel7.4.patch"], 1))
    if is_open and conf and uvm and "vma_is_hugetlb)" not in conf:
        plan.append((["nvidia-vma-is-hugetlb-kernel7.4.patch"], 1))
    if is_open and "is_vm_hugetlb_page" in uvm and "NV_VMA_IS_HUGETLB_PRESENT" not in uvm:
        plan.append(([f"nvidia-{branch}-uvm-kernel7.4.patch"], 1))
    # Linux 7.2: declarações que deixaram de vir com outros ficheiros
    if osif and "#include <linux/string.h>" not in osif:
        plan.append((["nvidia-string-h-kernel7.2.patch"], 1))
    # Linux 7.3: contabilidade da memória da placa gráfica
    if "NV_USE_DMEM_CGROUP_API" in osif and "dmem_cgroup_register_region(size" in osif and "dmem_cgroup_register_region(&init" not in osif:
        plan.append((["nvidia-dmem-kernel7.3.patch"], 2))
    if re.search(r"^#include <linux/of_gpio.h>", linux_h, re.M) and "__has_include(<linux/of_gpio.h>)" not in linux_h \
            and "strncpy(buf, current->comm, len - 1)" in osif:
        if "NV_LINUX_OF_GPIO_H_PRESENT" in linux_h:
            plan.append((["nvidia-550-kernel7.2-compat.patch"], 1))
        elif uvm:
            plan.append((["nvidia-590-kernel7.2-compat.patch"], 1))
    return plan


def nv_apply(root, name, strip):
    """Aplica um patch só se ele couber por inteiro."""
    cmd = ["patch", "-N", "--batch", "--fuzz=5", "--no-backup-if-mismatch", "-r", "-", f"-p{strip}", "-d", root,
           "-i", os.path.join(NV_PATCHES, name)]
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
    return subprocess.run([*cmd, "--dry-run"], **quiet).returncode == 0 and subprocess.run(cmd, **quiet).returncode == 0


def nv_sources():
    try:
        return [os.path.join(NV_SRC, d) for d in sorted(os.listdir(NV_SRC)) if d.startswith("nvidia-") and os.path.isdir(os.path.join(NV_SRC, d))]
    except OSError:
        return []


def op_nvidia_patch():
    """Prepara o código do driver NVIDIA (/usr/src) para os kernels 7.x, antes de o DKMS o compilar."""
    srcs = nv_sources()
    if not srcs or not shutil.which("patch"):
        return
    say("step", "nvidia-patch")
    for src in srcs:
        m = re.search(r"-(550|580|590|610|620)\.", os.path.basename(src))
        if not m:
            continue
        for root in (src, os.path.join(src, "kernel-open")):
            if not os.path.isdir(root):
                continue
            for names, strip in nv_plan(root, m.group(1)):
                done = next((n for n in names if nv_apply(root, n, strip)), None)
                print(f"NVIDIA {os.path.basename(src)}: " + (f"aplicado {done}" if done else f"não serve: {names[0]}"), flush=True)


# -------------------------------------------------------------- AMD 3D V-Cache
X3D_CONF = "/etc/modprobe.d/tugadc-x3d.conf"


def op_x3d(mode):
    """Escolhe os núcleos a preferir nos Ryzen X3D com dois blocos: cache, frequency ou auto."""
    if mode not in ("cache", "frequency", "auto"):
        raise Fail("bad-args", mode)
    path = c.x3d_path()
    if not path:
        raise Fail("x3d-none")
    say("step", "x3d")
    if mode == "auto":
        drop(X3D_CONF)
    else:
        write(X3D_CONF, f"# Criado pelo TUGADC Kernel Installer\noptions amd_x3d_vcache x3d_mode={mode}\n")
    with open(path, "w") as f:  # no modo automático volta ao valor de origem do driver
        f.write("frequency" if mode == "auto" else mode)


# ---------------------------------------------------------------------- operações
def op_update():
    say("step", "update")
    sh([*APT, "update"], "apt-update")


def op_install(kernel, branch="main"):
    if kernel not in c.KERNEL_IDS or branch not in c.XANMOD_BRANCHES:
        raise Fail("bad-args")
    pkgs = c.packages_for(kernel, branch, c.cpu_level())
    if not pkgs:
        raise Fail("cpu-level")
    before = set(c.boot_releases())
    if kernel in REPOS:
        add_repo(kernel)
    else:
        op_update()
    cand = c.candidates(pkgs)
    if not all(cand.values()):
        raise Fail("no-package", ", ".join(p for p, v in cand.items() if not v))
    mods = c.dkms_modules()
    if mods:
        extra = ["dkms", "build-essential", "patch"]
        if kernel == "xanmod":  # é compilado com LLVM: os módulos têm de usar o mesmo compilador
            extra += ["clang", "lld", "llvm"]
        say("step", "dkms-tools")
        apt_install(extra)
        op_nvidia_patch()
    say("step", "install", " ".join(pkgs))
    code = sh([*APT, *APT_OPTS, "install", "-y", *pkgs])
    new = sorted(set(c.boot_releases()) - before, key=c.version_key)
    if code:
        if mods and new:
            say("warn", "dkms-failed", f"{new[-1]}: " + ", ".join(c.dkms_missing(new[-1])))
        raise Fail("apt-install", " ".join(pkgs))
    for rel in new:
        finish_kernel(rel)
    update_grub()


def finish_kernel(rel):
    """Confirma que o kernel ficou completo: initramfs, módulos DKMS e assinatura."""
    if shutil.which("update-initramfs") and not os.path.exists(f"/boot/initrd.img-{rel}"):
        say("step", "initramfs")
        sh(["update-initramfs", "-c", "-k", rel])
    if c.dkms_modules():
        say("step", "dkms-check", rel)
        missing = c.dkms_missing(rel)
        if missing:
            sh(["dkms", "autoinstall", "-k", rel])
            missing = c.dkms_missing(rel)
        if missing:
            say("warn", "dkms-failed", f"{rel}: {', '.join(missing)}")


def check_rel(rel):
    if not c.RELEASE_RE.match(rel) or ".." in rel or rel not in c.boot_releases():
        raise Fail("bad-args", rel)


def purge(pkgs, releases):
    """Remove pacotes de kernel, depois de confirmar em simulação que nada mais sai do sistema."""
    r = subprocess.run([*APT, "-s", "purge", *pkgs], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        print(r.stdout, flush=True)
        raise Fail("apt-remove")
    gone = [m.group(1).split(":")[0] for m in re.finditer(r"^(?:Purg|Remv) (\S+)", r.stdout, re.M)]
    if any(m for m in re.finditer(r"^Inst (\S+)", r.stdout, re.M)):
        raise Fail("remove-unsafe", "apt")
    other = [p for p in gone if not c.KERNEL_PKG_RE.match(p)]
    if other:
        raise Fail("remove-unsafe", ", ".join(other[:8]))
    run_rel = c.running_release()
    for p in gone:
        m = re.match(r"^linux-(?:image|modules|binary)-(?:unsigned-)?(\d.*)$", p)
        if m and m.group(1) == run_rel:
            raise Fail("remove-running", run_rel)
    if not set(c.boot_releases()) - set(releases):
        raise Fail("remove-last")
    say("step", "remove", " ".join(releases))
    sh([*APT, "purge", "-y", *pkgs], "apt-remove")


def owner(rel):
    code, out = c.run(["dpkg-query", "-S", f"/boot/vmlinuz-{rel}"])
    names = []
    for line in out.splitlines() if code == 0 else []:
        names += [n.strip().split(":")[0] for n in line.rsplit(": ", 1)[0].split(",") if not n.startswith("diversion")]
    return [n for n in names if c.KERNEL_PKG_RE.match(n)]


def op_remove(*releases):
    """Remove kernels escolhidos na lista de instalados."""
    if not releases:
        raise Fail("bad-args")
    inst = c.installed_packages()
    pkgs = []
    for rel in releases:
        check_rel(rel)
        if rel == c.running_release():
            raise Fail("remove-running", rel)
        own = owner(rel)
        if not own:
            raise Fail("remove-foreign", rel)
        pkgs += own + [p for p in (f"linux-headers-{rel}", f"linux-modules-{rel}", f"linux-image-{rel}",
                                   f"linux-image-{rel}-dbg") if p in inst]
    pkgs = list(dict.fromkeys(pkgs))
    purge(pkgs, releases)
    if c.default_release() in releases:
        clear_default()
    update_grub()


def op_remove_kernel(kernel):
    """Remove um kernel da página inicial: pacotes de atualização, versões instaladas e repositório."""
    if kernel not in c.KERNEL_IDS:
        raise Fail("bad-args")
    inst = c.installed_packages()
    rels = [r for r in c.boot_releases() if c.flavour(r) == kernel]
    if c.running_release() in rels:
        raise Fail("remove-running", c.running_release())
    if kernel == "xanmod":
        metas = [p for p in inst if p.startswith("linux-xanmod") or (p.startswith("linux-") and "-xanmod" in p)]
    elif kernel == "liquorix":
        metas = [p for p in inst if p.startswith("linux-") and "liquorix" in p]
    else:
        metas = [p for p in c.packages_for(kernel) if p in inst]
    pkgs = metas + [p for r in rels for p in owner(r)]
    pkgs += [p for r in rels for p in (f"linux-headers-{r}", f"linux-modules-{r}") if p in inst]
    pkgs = list(dict.fromkeys(p for p in pkgs if c.KERNEL_PKG_RE.match(p)))
    if pkgs:
        purge(pkgs, rels)
    if c.default_release() in rels:
        clear_default()
    if kernel in REPOS:
        say("step", "repo-remove", REPOS[kernel]["host"])
        remove_repo(kernel)
        sh([*APT, "update"])
    update_grub()


def clear_default():
    drop(c.DEFAULT_CFG)
    if shutil.which("grub-editenv"):
        sh(["grub-editenv", "/boot/grub/grubenv", "unset", "saved_entry"])


def op_default(rel):
    """Escolhe o kernel que arranca por predefinição, ou "auto" para o mais recente."""
    if not shutil.which("update-grub"):
        raise Fail("no-grub")
    say("step", "default")
    if rel == "auto":
        clear_default()
        update_grub()
        return
    check_rel(rel)
    write(c.DEFAULT_CFG, "# Criado pelo TUGADC Kernel Installer: kernel que arranca por predefinicao\n"
                         f"# kernel={rel}\nGRUB_DEFAULT=saved\nGRUB_SAVEDEFAULT=false\n")
    update_grub()
    cfg = c.read("/boot/grub/grub.cfg")
    entry = grub_entry(cfg, rel)
    if not entry:
        clear_default()
        update_grub()
        raise Fail("grub-entry", rel)
    sh(["grub-set-default", entry], "grub-entry")


def grub_entry(cfg, rel):
    """Caminho "submenu>entrada" do kernel no menu do GRUB."""
    sub = re.search(r"^submenu .*?\$menuentry_id_option '(gnulinux-advanced-[^']+)'", cfg, re.M)
    ent = re.search(r"^(\s*)menuentry .*?\$menuentry_id_option '(gnulinux-" + re.escape(rel) + r"-advanced-[^']+)'", cfg, re.M)
    if not ent:
        return ""
    return f"{sub.group(1)}>{ent.group(2)}" if sub and ent.group(1) else ent.group(2)


def op_build_deps():
    missing = c.missing_build_deps()
    if missing:
        op_update()
        say("step", "tools")
        apt_install(missing)


def op_install_debs(folder):
    """Instala os .deb acabados de compilar pelo próprio utilizador que pediu a operação."""
    uid = int(os.environ.get("PKEXEC_UID", os.getuid()))
    folder = os.path.realpath(folder)
    names = [n for n in sorted(os.listdir(folder)) if re.match(r"^linux-(image|headers)-\d[0-9A-Za-z.+~-]*_[0-9A-Za-z.+~-]+_amd64\.deb$", n)]
    if not any(n.startswith("linux-image-") for n in names):
        raise Fail("no-debs")
    before = set(c.boot_releases())
    with tempfile.TemporaryDirectory(prefix="tugadc-kernel-") as tmp:
        files = []
        for n in names:
            fd = os.open(os.path.join(folder, n), os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as src:
                st = os.fstat(src.fileno())
                if not stat.S_ISREG(st.st_mode) or st.st_uid not in (uid, 0):
                    raise Fail("bad-args", n)
                dst = os.path.join(tmp, n)
                with open(dst, "wb") as out:  # cópia de root: ninguém a troca depois da verificação
                    shutil.copyfileobj(src, out)
            _x, name = c.run(["dpkg-deb", "-f", dst, "Package"])
            if not re.match(r"^linux-(image|headers)-\d", name) or name.strip().endswith("-dbg"):
                raise Fail("bad-args", n)
            files.append(dst)
        # Os cabeçalhos primeiro: o DKMS precisa deles quando a imagem é configurada
        files.sort(key=lambda f: "linux-image-" in f)
        op_nvidia_patch()
        say("step", "install", " ".join(names))
        code = sh(["dpkg", "-i", *files])
    rels = sorted(set(c.boot_releases()) - before, key=c.version_key)
    if not rels:  # reinstalação da mesma versão
        rels = [r for r in c.boot_releases() if any(n.startswith(f"linux-image-{r}_") for n in names)]
    for rel in rels:
        finish_kernel(rel)
    if code:
        raise Fail("apt-install", "dpkg")
    update_grub()


def op_dkms(rel):
    check_rel(rel)
    if not shutil.which("dkms"):
        raise Fail("no-dkms")
    hdr = f"linux-headers-{rel}"
    if not os.path.exists(f"/lib/modules/{rel}/build/Makefile") and c.candidates([hdr])[hdr]:
        say("step", "headers")
        apt_install([hdr])
    if c.flavour(rel) == "xanmod":
        say("step", "dkms-tools")
        apt_install(["clang", "lld", "llvm"])
    if nv_sources() and not shutil.which("patch"):
        apt_install(["patch"])
    op_nvidia_patch()
    say("step", "dkms-build", rel)
    sh(["dkms", "autoinstall", "-k", rel])
    missing = c.dkms_missing(rel)
    if missing:
        raise Fail("dkms-failed", f"{rel}: {', '.join(missing)}")
    if shutil.which("update-initramfs"):
        sh(["update-initramfs", "-u", "-k", rel])


# -------------------------------------------------------------------- Secure Boot
def op_mok():
    """Cria a chave deste computador e pede ao firmware que confie nela (MOK)."""
    password = sys.stdin.readline().rstrip("\n")
    if not 8 <= len(password) <= 64 or not password.isascii() or not password.isprintable():
        raise Fail("mok-password")
    if any(not shutil.which(x) for x in ("mokutil", "openssl", "sbsign", "sbverify")):
        op_update()
        say("step", "tools")
        apt_install(["mokutil", "openssl", "sbsigntool"])
    os.makedirs(MOK, 0o700, exist_ok=True)
    os.chmod(MOK, 0o700)
    key, pem, der = (f"{MOK}/MOK.{x}" for x in ("key", "pem", "der"))
    if not (os.path.exists(key) and os.path.exists(pem) and os.path.exists(der)):
        say("step", "mok-create")
        os.umask(0o077)
        sh(["openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "36500", "-sha256",
            "-subj", "/CN=TUGADC Kernel Installer MOK/", "-keyout", key, "-out", pem], "mok-create")
        sh(["openssl", "x509", "-in", pem, "-outform", "DER", "-out", der], "mok-create")
        os.umask(0o022)
    certs = [der]
    if os.path.exists("/var/lib/dkms/mok.pub"):  # chave com que o DKMS assina o driver NVIDIA
        certs.append("/var/lib/dkms/mok.pub")
    certs = [x for x in certs if "already enrolled" not in c.run(["mokutil", "--test-key", x])[1]]
    if certs:
        h = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=password + "\n", stdout=subprocess.PIPE, text=True)
        if h.returncode:
            raise Fail("mok-import")
        fd, path = tempfile.mkstemp(prefix="tugadc-mok-")
        try:
            os.write(fd, h.stdout.strip().encode())
            os.close(fd)
            say("step", "mok-import")
            sh(["mokutil", "--import", *certs, "--hash-file", path], "mok-import")
        finally:
            os.remove(path)
    op_sign()
    op_autosign("on")


def signed(path):
    return "signature 1" in c.run(["sbverify", "--list", path])[1]


def sign_one(rel):
    img = f"/boot/vmlinuz-{rel}"
    if signed(img):
        print(f"{rel}: já está assinado", flush=True)
        return True
    tmp = img + ".tugadc-tmp"
    ok = sh(["sbsign", "--key", f"{MOK}/MOK.key", "--cert", f"{MOK}/MOK.pem", "--output", tmp, img]) == 0
    if ok:
        os.chmod(tmp, stat.S_IMODE(os.stat(img).st_mode))
        os.replace(tmp, img)
    else:
        drop(tmp)
    return ok


def op_sign(*rels):
    if not os.path.exists(f"{MOK}/MOK.key"):
        raise Fail("mok-none")
    for r in rels:
        check_rel(r)
    say("step", "sign")
    bad = [r for r in (rels or c.boot_releases()) if not sign_one(r)]
    if bad:
        raise Fail("sign", ", ".join(bad))


def op_autosign(state):
    if state == "on":
        write(SIGN_HOOK, "#!/bin/sh\n# TUGADC Kernel Installer: assina os kernels novos para o Secure Boot\n"
                         "H=/usr/lib/tugadc-kernel-installer/helper\n"
                         '[ -n "$1" ] && [ -x "$H" ] && "$H" sign "$1" || true\nexit 0\n', 0o755)
    elif state == "off":
        drop(SIGN_HOOK)
    else:
        raise Fail("bad-args")


OPS = {"update": (op_update, 0, 0), "install": (op_install, 1, 2), "remove": (op_remove, 1, 40),
       "remove-kernel": (op_remove_kernel, 1, 1), "default": (op_default, 1, 1), "build-deps": (op_build_deps, 0, 0),
       "install-debs": (op_install_debs, 1, 1), "dkms": (op_dkms, 1, 1), "mok": (op_mok, 0, 0),
       "sign": (op_sign, 0, 1), "autosign": (op_autosign, 1, 1),
       "nvidia-patch": (op_nvidia_patch, 0, 0), "x3d": (op_x3d, 1, 1)}


def main(argv):
    if len(argv) < 2 or argv[1] not in OPS:
        print("Uso: helper " + "|".join(OPS), file=sys.stderr)
        return 2
    fn, lo, hi = OPS[argv[1]]
    if not lo <= len(argv) - 2 <= hi:
        return 2
    if os.getuid():
        say("error", "root")
        return 1
    uid = os.environ.get("PKEXEC_UID")
    os.environ.clear()
    os.environ.update(c.ENV, DEBIAN_FRONTEND="noninteractive", NEEDRESTART_SUSPEND="1", HOME="/root")
    if uid and uid.isdigit():
        os.environ["PKEXEC_UID"] = uid
    os.umask(0o022)
    os.chdir("/")
    try:
        fn(*argv[2:])
    except Fail as e:
        say("error", e.key, e.detail)
        return 1
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        say("error", "generic", e)
        return 1
    say("step", "done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
