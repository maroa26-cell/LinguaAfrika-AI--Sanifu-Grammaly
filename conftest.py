"""Vifaa vya pamoja vya majaribio. Maktaba nzito (streamlit, google-genai, openai) zinabadilishwa na nakala
rahisi KWA MUDA WA JARIBIO TU (monkeypatch inazirudisha), kwa hiyo majaribio mengine ya repo hayaathiriwi.

Endesha kutoka mzizi wa repo:   pip install pytest pandas requests && pytest tests -q
"""
import contextlib
import importlib.util
import os
import sys
import types
from unittest.mock import MagicMock

import pytest

KIINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIINI not in sys.path:
    sys.path.insert(0, KIINI)


class Rec:
    """Inahifadhi vigezo vilivyopitishwa (mbadala wa GenerateContentConfig, HttpOptions, ThinkingConfig)."""
    def __init__(self, **kw):
        self.kw = kw


def _kupamba(**kw):
    """Mbadala wa @st.cache_data / @st.cache_resource: inakumbuka kwa hoja ya kwanza (kama cache halisi)."""
    def funga(f):
        kumbukumbu = {}

        def g(*a, **k):
            ufunguo = (a[:1], tuple(sorted(k.items())))
            if ufunguo not in kumbukumbu:
                kumbukumbu[ufunguo] = f(*a, **k)
            return kumbukumbu[ufunguo]
        g.clear = kumbukumbu.clear
        return g
    return funga


@pytest.fixture
def stubs(monkeypatch):
    st = MagicMock()
    st.cache_data = _kupamba
    st.cache_resource = _kupamba
    st.session_state = {}
    st.secrets = {}
    ty = types.SimpleNamespace(GenerateContentConfig=Rec, HttpOptions=Rec, ThinkingConfig=Rec)
    google = types.ModuleType("google")
    genai = types.ModuleType("google.genai")
    genai.types, genai.Client = ty, MagicMock()
    google.genai = genai
    for jina, moduli in {"streamlit": st, "kanuni_ya_sarufi": MagicMock(), "openai": MagicMock(),
                         "ukaguzi_wa_pili": MagicMock(), "google": google, "google.genai": genai,
                         "google.genai.types": ty}.items():
        monkeypatch.setitem(sys.modules, jina, moduli)
    return types.SimpleNamespace(st=st, types=ty)


@pytest.fixture
def pakia(stubs):
    """pakia("cerebral_cortex.py") -> moduli iliyopakiwa upya (kwa jina la kipekee)."""
    def f(faili):
        njia = os.path.join(KIINI, faili)
        spec = importlib.util.spec_from_file_location("t_" + faili.replace(".py", ""), njia)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    return f


def sehemu_ya_kamusi_ya_app():
    """Msimbo wa kamusi kutoka app.py (app.py yenyewe haiingizwi: inaanzisha Streamlit nzima)."""
    s = open(os.path.join(KIINI, "app.py"), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    return s[s.index('KAMUSI_CSV_FILE = "kamusi.csv"'):s.index("# --- Hifadhidata")]


class StreamlitBandia:
    """Mbadala wa str_platform unaorekodi miito; session_state ni dict."""
    def __init__(self):
        self.session_state, self.miito, self.nafasi = {}, [], []

    def __getattr__(self, jina):
        def f(*a, **k):
            self.miito.append((jina, a, k))
            return MagicMock()
        return f

    def cache_resource(self, **kw):
        return _kupamba()

    def cache_data(self, **kw):
        return _kupamba()

    def spinner(self, *a, **k):
        return contextlib.nullcontext()

    def empty(self):
        n = MagicMock()
        self.nafasi.append(n)
        return n

    def columns(self, n):
        return [self] * n

    def vitufe(self):
        return [(a[0], k) for jina, a, k in self.miito if jina == "button"]

    def bonyeza(self, funguo):
        """Mfano wa kubonyeza kitufe: kinaita on_click yake."""
        for jina, a, k in self.miito:
            if jina == "button" and k.get("key") == funguo:
                k["on_click"](*k.get("args", ()))
                return
        raise AssertionError(f"kitufe {funguo} hakipo: {self.vitufe()}")
