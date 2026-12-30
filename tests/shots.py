"""Capturas da janela com um sistema Debian simulado."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ["XDG_CONFIG_HOME"] = "/tmp/tk-conf"; os.environ["XDG_CACHE_HOME"] = "/tmp/tk-cache"
out, theme_mode, lang, W, H = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
os.environ["TUGADC_LANG"], os.environ["TUGADC_THEME"] = lang, theme_mode
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication
from tugadc_kernel import builder, catalog as c, hardware, i18n, theme
R = ["7.3.11+deb14-amd64", "7.3.10-1-liquorix-amd64", "7.3.11-tugadc-gaming", "7.3.9+deb14-amd64"]
nv = "nv" in sys.argv
c.running_release = lambda: R[0]
c.cpu_level = lambda: 3
c.os_release = lambda: {"PRETTY_NAME": "TUGADC Linux"}
c.bootloader = lambda: "GRUB"; c.initramfs_tool = lambda: "initramfs-tools"
builder.load_history = lambda: [{"release": R[2], "date": "2026-12-29 21:40", "minutes": 64}]
KJ = json.dumps({"latest_stable": {"version": "7.3.11"}, "releases": [
 {"moniker": "mainline", "version": "7.4-rc7", "iseol": False, "source": "https://git.kernel.org/torvalds/t/linux-7.4-rc7.tar.gz"},
 {"moniker": "stable", "version": "7.3.11", "iseol": False, "source": "https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.11.tar.xz"},
 {"moniker": "longterm", "version": "6.18.71", "iseol": False, "source": "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.18.71.tar.xz"},
 {"moniker": "linux-next", "version": "next-20261224", "iseol": False, "source": None}]})
builder.fetch_releases = lambda: builder.parse_releases(KJ)
app = QApplication(sys.argv[:1]); app.setStyle("Fusion")
i18n.load(lang); theme.apply(app, theme_mode, "/tmp/tk-cache")
from tugadc_kernel import window
ST = {"releases": R, "running": R[0], "installed": {"linux-image-amd64": "7.3.11-1", "linux-image-liquorix-amd64": "7.3.10-1"},
      "cand": {"linux-image-amd64": "7.3.11-1", "linux-image-rt-amd64": "7.3.11-1", "linux-image-liquorix-amd64": "7.3.11-1"},
      "repo": {"liquorix": True, "xanmod": False}, "nvidia": nv, "sb": nv, "uefi": True, "dkms": ["nvidia-current/550.163.01"] if nv else [],
      "dkms_bad": {R[1]: ["nvidia-current"]} if nv else {}, "default": R[0], "bootloader": "GRUB", "mok": False, "home_free": 182, "nvidia_src": nv,
      "x3d": {"cpu": "AMD Ryzen 9 7950X3D", "mode": "cache", "fixed": "cache"} if nv else None}
window.Window.read_state = staticmethod(lambda: ST)
HW = hardware.Hardware(cpu="AMD Ryzen 7 5800X 8-Core Processor", threads=16, level=3, ram_gb=31.3, gpus=["NVIDIA GeForce RTX 3060"] if nv else ["AMD Radeon RX 7800 XT"], nvidia=nv,
    uefi=True, secure_boot=nv, boot_free=109145, home_free=109000, kernel=R[0], dkms=["nvidia-current"] if nv else [], gaming=["steam", "lutris"])
hardware.detect = lambda: HW
win = window.Window(QSettings("tugadc-test", "x")); win.show()
def wait(ms):
    from PyQt6.QtTest import QTest
    QTest.qWait(ms)
wait(900); win.resize(W, H); wait(100)
if __name__ == "__main__":
    for i, n in enumerate(("kernels", "compilar", "instalados", "secureboot")):
        win.go(i); wait(150); win.grab().save(f"{out}-{n}.png")
    d = window.RecommendDialog(win); d.show(); wait(500); d.grab().save(f"{out}-recom.png"); d.close()
    a = window.AboutDialog(win); a.show(); wait(200); a.grab().save(f"{out}-sobre.png"); a.close()
    p = win.progress; p.begin(i18n.t("Compilar o Linux {0}").format("7.3.11"), True); win.stack.setCurrentIndex(1); p.bar.setValue(47)
    from tugadc_kernel import messages
    p.stepl.setText(messages.step("compile")); [p.log.appendPlainText(f"  CC [M]  drivers/net/{x}.o") for x in ("tun", "veth", "vxlan", "bonding")]
    wait(2200); win.grab().save(f"{out}-progresso.png")
