"""Hali ya haraka, mtiririko wa kamusi na kifuatiliaji cha matumizi (cerebral_cortex.py)."""
import threading
import types

import pytest


class Mteja:
    """Gemini bandia: makosa/majibu yanatolewa kwa mfuatano."""
    def __init__(self, hatua=()):
        self.hatua, self.simu, self.models = list(hatua), [], self

    def generate_content(self, model, contents, config):
        self.simu.append(config.kw)
        h = self.hatua.pop(0) if self.hatua else None
        if isinstance(h, Exception):
            raise h
        return types.SimpleNamespace(text="jibu", usage_metadata=None)

    def generate_content_stream(self, model, contents, config):
        self.simu.append(config.kw)
        h = self.hatua.pop(0)
        if isinstance(h, Exception):
            raise h

        def gen():
            for x in h:
                if isinstance(x, Exception):
                    raise x
                yield types.SimpleNamespace(text=x, usage_metadata=None)
        return gen()


@pytest.fixture
def cc(pakia):
    m = pakia("cerebral_cortex.py")
    m._rekodi_gemini = lambda *a, **k: None
    m.CerebralCortex._fikra_haikubaliki = False
    return m


def akili(cc, mteja, modeli="gemini-3.8-flash"):
    c = object.__new__(cc.CerebralCortex)
    c.gemini_client, c.gemini_modeli = mteja, modeli
    c.groq_client = c.openai_client = object()
    c.groq_modeli, c.openai_modeli = "gr", "o"
    return c


def test_kawaida_haina_fikra_na_timeout_ni_25s(cc):
    m = Mteja()
    akili(cc, m)._piga_gemini("s", "u")
    assert "thinking_config" not in m.simu[0] and m.simu[0]["http_options"].kw["timeout"] == 25000


@pytest.mark.parametrize("modeli,tarajio", [("gemini-3.8-flash", {"thinking_level": "low"}),
                                            ("gemini-2.5-flash", {"thinking_budget": 0}),
                                            ("gemini-2.5-pro", None)])
def test_haraka_fikra_kwa_kila_modeli(cc, modeli, tarajio):
    m = Mteja()
    akili(cc, m, modeli)._piga_gemini("s", "u", haraka=True)
    assert m.simu[0]["http_options"].kw["timeout"] == 12000
    assert (m.simu[0]["thinking_config"].kw if "thinking_config" in m.simu[0] else None) == tarajio


def test_modeli_ikikataa_fikra_inarudiwa_bila_hiyo(cc):
    m = Mteja([Exception("400 INVALID_ARGUMENT thinking_level"), None])
    c = akili(cc, m)
    assert c._piga_gemini("s", "u", haraka=True) == "jibu"
    assert "thinking_config" in m.simu[0] and "thinking_config" not in m.simu[1]
    m2 = Mteja()
    akili(cc, m2)._piga_gemini("s", "u", haraka=True)
    assert "thinking_config" not in m2.simu[0]          # haitumwi tena


def test_kosa_la_kawaida_halirudiwi(cc):
    m = Mteja([Exception("503 UNAVAILABLE")])
    assert akili(cc, m)._piga_gemini("s", "u", haraka=True) is None and len(m.simu) == 1


def test_mnyororo_muda_na_kigezo(cc):
    c = akili(cc, None)
    miito = []
    c._piga_gemini = lambda mfumo, mtumiaji, **k: (miito.append(("gemini", k)), None)[1]
    c._piga_oai = lambda mt, modeli, uj, temp, json_mode=False, muda_s=60: (
        miito.append((modeli, muda_s)), None if modeli == "gr" else "ok")[1]
    msg = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    assert c._piga_mnyororo(msg, 0.2, haraka=True) == "ok"
    assert miito == [("gemini", {"temperature": 0.2, "json_mode": False, "haraka": True}), ("gr", 20), ("o", 20)]
    miito.clear()
    c._piga_mnyororo(msg, 0.2)
    assert miito == [("gemini", {"temperature": 0.2, "json_mode": False}), ("gr", 60), ("o", 60)]


def test_jibu_halipitishi_haraka_isipowashwa(cc):
    c = akili(cc, None)
    tazama = {}
    c._piga_mnyororo = lambda uj, t, json_mode=False, **k: tazama.update(k) or "x"
    c._jibu([], 0.2)
    assert tazama == {}
    c._jibu([], 0.2, haraka=True)
    assert tazama == {"haraka": True}


DB0 = types.SimpleNamespace(query_neuroplasticity_lookup=lambda n: None)


def akili_ya_mtiririko(cc, hatua):
    c = akili(cc, Mteja(hatua))
    c._piga_oai = lambda mt, modeli, uj, temp, json_mode=False, muda_s=60: "AKIBA-" + modeli
    return c


def test_mtiririko_kawaida(cc):
    c = akili_ya_mtiririko(cc, [["Maana ", "ya ", "neno"]])
    v = list(c.chakata_kamusi_kuu_mtiririko("kitabu", DB0))
    assert v == [cc.CerebralCortex._KICHWA_CHA_AI_YA_KAMUSI + "Maana ", "ya ", "neno"]


def test_mtiririko_kosa_kabla_ya_maneno_linaenda_kwa_groq(cc):
    c = akili_ya_mtiririko(cc, [Exception("503 UNAVAILABLE")])
    assert list(c.chakata_kamusi_kuu_mtiririko("kitabu", DB0)) == [
        cc.CerebralCortex._KICHWA_CHA_AI_YA_KAMUSI + "AKIBA-gr"]
    assert len(c.gemini_client.simu) == 1            # Gemini haikurudiwa


def test_mtiririko_kosa_katikati_linatupwa(cc):
    it = akili_ya_mtiririko(cc, [["Maana ", Exception("connection reset")]]).chakata_kamusi_kuu_mtiririko("k", DB0)
    assert next(it).endswith("Maana ")
    with pytest.raises(Exception, match="connection reset"):
        next(it)


def test_mtiririko_kamusi_ya_ndani_haitumii_gemini(cc):
    c = akili_ya_mtiririko(cc, [])
    db = types.SimpleNamespace(query_neuroplasticity_lookup=lambda n: "maana ya ndani")
    assert list(c.chakata_kamusi_kuu_mtiririko("k", db)) == ["\u2728 Kutoka kamusi ya ndani:\n\nmaana ya ndani"]
    assert not c.gemini_client.simu


def test_kifuatiliaji_salama_kwa_nyuzi_nyingi(cc):
    k = cc.KifuatiliajiWaMatumizi()
    nyuzi = [threading.Thread(target=lambda: [k.ongeza("gemini", 1, 1) for _ in range(2000)]) for _ in range(8)]
    [n.start() for n in nyuzi]
    [n.join() for n in nyuzi]
    assert k.mitoa["gemini"]["simu"] == 16000
