"""Traduções. O português de Portugal é a língua de origem; as outras vêm do i18n.tsv."""
import os

LANGS = {"pt": "Português", "pt_BR": "Português (Brasil)", "es": "Español", "fr": "Français", "de": "Deutsch", "it": "Italiano", "en": "English"}
_COL = {"pt_BR": 1, "es": 2, "fr": 3, "en": 4, "it": 5, "de": 6}
_table = {}
current = "pt"


def detect():
    for v in (os.environ.get("TUGADC_LANG"), *(os.environ.get("LANGUAGE") or "").split(":"), os.environ.get("LC_ALL"),
              os.environ.get("LC_MESSAGES"), os.environ.get("LANG")):
        if v and v.split(".")[0] not in ("C", "POSIX"):
            code = v.split(".")[0].split("@")[0]
            if code.startswith("pt"):
                return "pt_BR" if code == "pt_BR" else "pt"
            return code[:2] if code[:2] in LANGS else "en"
    return "en"


def load(lang=""):
    global current
    current = lang if lang in LANGS else detect()
    _table.clear()
    col = _COL.get(current)
    if col:
        with open(os.path.join(os.path.dirname(__file__), "i18n.tsv"), encoding="utf-8") as f:
            for line in f:
                p = line.rstrip("\n").split("\t")
                if len(p) == 7:
                    _table[p[0]] = p[col]


def t(text):
    return _table.get(text) or text
