"""tests/test_uagizaji_wa_mradi.py - Kila 'import' ya mradi lazima iwe na faili lake kwenye repo.

Hitilafu ya ModuleNotFoundError baada ya kupakia app.py (faili jipya lilisahaulika kupakiwa) hukamatwa hapa kabla ya
kuwasha app. Jaribio linaanzia app.py na kurasa za pages/, kisha linafuata kila faili la mradi wanalolingiza (api_server.py na huduma
nyingine tofauti hazihesabiwi isipokuwa app inazifikia). Kila moduli inayoingizwa lazima iwe
(1) ya maktaba ya kawaida ya Python, (2) faili/folda ya mradi, au (3) kifurushi kilichoorodheshwa kwenye requirements.txt.
Uagizaji ndani ya try/except ImportError (wa hiari) hauhesabiwi.
"""
import ast
import glob
import os
import re
import sys

import pytest

KIINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Majina ya import ambayo kifurushi chake kina jina tofauti kwenye requirements.txt.
KIFURUSHI_CHA = {
    "PIL": "pillow", "docx": "python_docx", "yaml": "pyyaml", "bs4": "beautifulsoup4", "cv2": "opencv_python",
    "dotenv": "python_dotenv", "sklearn": "scikit_learn", "dateutil": "python_dateutil", "fitz": "pymupdf",
    "jwt": "pyjwt", "OpenSSL": "pyopenssl", "Crypto": "pycryptodome", "magic": "python_magic", "attr": "attrs",
}
# Maktaba za nje zinazojulikana kutoka kwenye mazingira ya Streamlit Cloud/ya wengine ambazo hazihitaji requirements.
ZINAZOKUBALIWA = {"streamlit"}


def _majina_ya_requirements():
    njia = os.path.join(KIINI, "requirements.txt")
    if not os.path.exists(njia):
        return set()
    out = set()
    for mstari in open(njia, encoding="utf-8"):
        m = re.match(r"^\s*([A-Za-z0-9_.\-]+)", mstari.split("#")[0])
        if m:
            out.add(m.group(1).lower().replace("-", "_").replace(".", "_"))
    return out


def _mafaili_yanayofikiwa_na_app(moduli_za_mradi):
    """Faili za app.py na pages/*.py pamoja na kila faili la mradi wanalolifikia (moja kwa moja au kupitia faili jingine)."""
    kuanzia = [os.path.join(KIINI, "app.py")] + sorted(glob.glob(os.path.join(KIINI, "pages", "*.py")))
    kuanzia = [f for f in kuanzia if os.path.exists(f)]
    ameonekana, foleni = set(), list(kuanzia)
    while foleni:
        f = foleni.pop()
        if f in ameonekana:
            continue
        ameonekana.add(f)
        for jina in _uagizaji_wa_lazima(f):
            faili = os.path.join(KIINI, jina + ".py")
            if jina in moduli_za_mradi and os.path.exists(faili):
                foleni.append(faili)
    return sorted(ameonekana)


def _uagizaji_wa_lazima(njia):
    """Majina ya juu ya moduli zinazoingizwa kwa lazima (zile zilizo nje ya try/except ImportError)."""
    try:
        mti = ast.parse(open(njia, encoding="utf-8").read().lstrip("\ufeff"))
    except (SyntaxError, UnicodeDecodeError):
        return set()
    wazazi = {}
    for n in ast.walk(mti):
        for c in ast.iter_child_nodes(n):
            wazazi[c] = n

    def ndani_ya_try_ya_hiari(n):
        while n in wazazi:
            p = wazazi[n]
            if isinstance(p, ast.Try) and n in p.body:
                for h in p.handlers:
                    t = h.type
                    majina = [t] if not isinstance(t, ast.Tuple) else list(t.elts)
                    if t is None or any(getattr(x, "id", "") in ("ImportError", "ModuleNotFoundError", "Exception") for x in majina):
                        return True
            n = p
        return False

    out = set()
    for n in ast.walk(mti):
        if isinstance(n, ast.Import):
            majina = [a.name.split(".")[0] for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            majina = [n.module.split(".")[0]]
        else:
            continue
        if not ndani_ya_try_ya_hiari(n):
            out.update(majina)
    return out


def _inapatikana(jina, moduli_za_mradi, requirements):
    if jina in sys.stdlib_module_names or jina in moduli_za_mradi or jina in ZINAZOKUBALIWA:
        return True
    n = KIFURUSHI_CHA.get(jina, jina).lower().replace("-", "_")
    return any(r == n or r.startswith(n + "_") or n.startswith(r + "_") for r in requirements)


def test_kila_import_ya_mradi_ina_faili_au_kifurushi():
    moduli_za_mradi = {os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(KIINI, "*.py"))}
    moduli_za_mradi |= {d for d in os.listdir(KIINI) if os.path.isdir(os.path.join(KIINI, d)) and not d.startswith((".", "_"))}
    mafaili = _mafaili_yanayofikiwa_na_app(moduli_za_mradi)
    requirements = _majina_ya_requirements()
    hasara = {}
    for f in mafaili:
        for jina in sorted(_uagizaji_wa_lazima(f)):
            if not _inapatikana(jina, moduli_za_mradi, requirements):
                hasara.setdefault(jina, []).append(os.path.relpath(f, KIINI))
    ujumbe = "; ".join(f"'{j}' (inaingizwa na {', '.join(v[:3])})" for j, v in sorted(hasara.items()))
    assert not hasara, (
        "Moduli hizi zinaingizwa lakini hazina faili kwenye repo wala kifurushi kwenye requirements.txt: " + ujumbe +
        ". Kama ni faili la mradi, lipakie GitHub; kama ni maktaba, iongeze kwenye requirements.txt.")
