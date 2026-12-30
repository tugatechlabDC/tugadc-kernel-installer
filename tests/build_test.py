"""Compila um kernel real (configuração mínima) com o Builder, servindo os ficheiros de uma pasta local."""
import os, sys, hashlib, shutil, json, subprocess, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.update(XDG_CACHE_HOME="/tmp/tkb/cache", XDG_STATE_HOME="/tmp/tkb/state", XDG_DATA_HOME="/tmp/tkb/data")
from tugadc_kernel import builder, catalog as c
tar, bore, cfg = sys.argv[1:4]
real = builder.fetch
def fetch(url, timeout=25):
    if url.endswith("sha256sums.asc"):
        return f"{hashlib.sha256(open(tar,'rb').read()).hexdigest()}  {os.path.basename(tar)}\n".encode()
    if url == builder.BORE_API:
        return json.dumps([{"name": n, "download_url": "https://raw.githubusercontent.com/firelzrd/bore-scheduler/main/patches/stable/" + n} for n in os.listdir(bore)]).encode()
    if "bore-scheduler" in url:
        return open(os.path.join(bore, os.path.basename(url)), "rb").read()
    return real(url, timeout)
builder.fetch = fetch
class R:
    def __init__(s): s.f = open(tar, "rb"); s.headers = {"Content-Length": str(os.path.getsize(tar))}
    def read(s, n): return s.f.read(n)
    def __enter__(s): return s
    def __exit__(s, *a): s.f.close()
builder.urllib.request.urlopen = lambda *a, **k: R()
builder.base_config = lambda: cfg
steps = []
def emit(k, v):
    if k != "log" and (k != "progress" or v % 20 == 0): print(k, v, flush=True)
b = builder.Builder(dict(version="7.3.11", source="https://cdn.kernel.org/pub/linux/kernel/v7.x/" + os.path.basename(tar), profile="gaming", name="tugadc", march=3, bore=True, ntsync=True, lowlat=True, x3d=True, cleanup=True), emit)
t = time.time(); d = b.run(); print("OK", b.release, round(time.time() - t), "s"); print(sorted(f for f in os.listdir(d) if f.endswith(".deb")))
shutil.copy(b.src + "/.config", "/tmp/tkb/config")
