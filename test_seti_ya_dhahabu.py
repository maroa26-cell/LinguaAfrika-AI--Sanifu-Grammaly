"""tests/test_seti_ya_dhahabu.py - Seti ya dhahabu (jozi 200 Kiingereza -> Kiswahili) na kinga dhidi ya urejeshi.

Majaribio haya HAYAITI AI. Yanapima mambo manne yanayoweza kuthibitishwa kwa uhakika:
  1. Seti yenyewe ni safi (idadi, hakuna marudio, namba za chanzo na marejeleo zinalingana).
  2. Sarufi HAIBADILISHI Kiswahili sahihi cha marejeleo (kinga dhidi ya kanuni zinazoharibu maandishi).
  3. Makosa yanayojulikana yanarekebishwa/yanagunduliwa (makosa ya 'pengo' hayajakamatwa bado: xfail).
  4. Maelekezo ya jozi ya lugha na istilahi yanafika kwenye prompt ya mtafsiri mkuu (tatizo lililowahi kupatikana).

Tathmini ya tafsiri halisi ya AI iko kwenye tathmini_seti_ya_dhahabu.py (inahitaji funguo, haiendeshwi hapa).

Endesha:   pytest tests/test_seti_ya_dhahabu.py -q
"""
import importlib.util
import json
import os
import re
import sys

import pytest

KIINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIINI not in sys.path:
    sys.path.insert(0, KIINI)
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def _soma(jina):
    with open(os.path.join(DATA, jina), encoding="utf-8") as f:
        return json.load(f)


SETI = _soma("seti_ya_dhahabu_tafsiri.json")["visa"]
MAKOSA = _soma("makosa_yanayojulikana.json")["visa"]
VIUNDO = {"namba", "afya", "mkataba", "taasisi", "ngeli", "nahau", "elimu", "kilimo", "biashara", "teknolojia", "kawaida"}


def _sawazisha(x):
    return re.sub(r"[\s.!?,;:]+$", "", (x or "").strip()).lower()


@pytest.fixture(scope="module")
def sarufi():
    import kanuni_ya_sarufi as ks
    return ks.KanuniZaSarufiKiswahili()


# ---------------------------------------------------------------- 1. Usafi wa seti

def test_seti_ina_jozi_200():
    assert len(SETI) == 200


def test_seti_haina_marudio_na_ina_muundo_sahihi():
    ids = [v["id"] for v in SETI]
    assert len(set(ids)) == len(ids)
    assert len({v["en"] for v in SETI}) == len(SETI)
    assert len({v["sw"] for v in SETI}) == len(SETI)
    for v in SETI:
        assert re.fullmatch(r"SD-\d{3}", v["id"]), v["id"]
        assert v["kundi"] in VIUNDO, v["id"]
        assert v["en"].strip() and v["sw"].strip(), v["id"]
        assert v["hali"] in ("rasimu", "imehakikiwa"), v["id"]


def test_kila_kundi_lina_visa_vya_kutosha():
    from collections import Counter
    hesabu = Counter(v["kundi"] for v in SETI)
    assert set(hesabu) == VIUNDO
    assert min(hesabu.values()) >= 6
    assert hesabu["namba"] >= 30 and hesabu["mkataba"] >= 30 and hesabu["afya"] >= 30


@pytest.mark.parametrize("kisa", SETI, ids=[v["id"] for v in SETI])
def test_namba_za_chanzo_na_marejeleo_zinalingana(kisa):
    import kanuni_za_jamii as kj
    t = kj.namba_zilizotofautiana(kisa["en"], kisa["sw"])
    assert not t["zimepotea"] and not t["zimeongezeka"], t


@pytest.mark.parametrize("kisa", [v for v in SETI if v.get("lazima") or v.get("epuka")],
                         ids=lambda v: v["id"])
def test_maneno_ya_lazima_na_ya_kuepuka_yako_kwenye_marejeleo(kisa):
    sw = kisa["sw"].lower()
    for t in kisa.get("lazima", []):
        assert t.lower() in sw, f"haipo: {t}"
    for t in kisa.get("epuka", []):
        assert t.lower() not in sw, f"ipo ila inapaswa kuepukwa: {t}"


# ---------------------------------------------------------------- 2. Sarufi haiharibu Kiswahili sahihi

def _kisa_cha_sarufi(v):
    if v.get("mzozo_wa_sarufi"):
        return pytest.param(v, id=v["id"], marks=pytest.mark.xfail(
            strict=True, reason="Mzozo uliotambuliwa, unasubiri mhakiki: " + v["mzozo_wa_sarufi"][:80]))
    return pytest.param(v, id=v["id"])


@pytest.mark.parametrize("kisa", [_kisa_cha_sarufi(v) for v in SETI])
def test_sarufi_haibadilishi_marejeleo_yenye_chanzo(sarufi, kisa):
    out = sarufi.rekebisha_tafsiri("Kiingereza", kisa["en"], kisa["sw"])["maandishi"]
    assert _sawazisha(out) == _sawazisha(kisa["sw"])


@pytest.mark.parametrize("kisa", [_kisa_cha_sarufi(v) for v in SETI])
def test_sarufi_haibadilishi_marejeleo_bila_chanzo(sarufi, kisa):
    out = sarufi.rekebisha_tafsiri("Kiswahili", "", kisa["sw"])["maandishi"]
    assert _sawazisha(out) == _sawazisha(kisa["sw"])


# ---------------------------------------------------------------- 3. Makosa yanayojulikana

def _kisa_cha_makosa(v):
    alama = [pytest.mark.xfail(strict=False, reason="Pengo la Sarufi: kosa hili halikamatwi bado")] if v["aina"] == "pengo" else []
    return pytest.param(v, id=v["id"], marks=alama)


@pytest.mark.parametrize("kisa", [_kisa_cha_makosa(v) for v in MAKOSA if v["aina"] in ("rekebisha", "pengo")])
def test_kosa_linarekebishwa_na_sarufi(sarufi, kisa):
    en = kisa.get("chanzo_en", "")
    out = sarufi.rekebisha_tafsiri("Kiingereza" if en else "Kiswahili", en, kisa["kosa"])["maandishi"]
    assert _sawazisha(out) == _sawazisha(kisa["sahihi"])


@pytest.mark.parametrize("kisa", [v for v in MAKOSA if v["aina"] == "gundua"], ids=lambda v: v["id"])
def test_kosa_linagunduliwa_na_kupendekezwa(sarufi, kisa):
    r = sarufi.kagua_sentensi_nzima(kisa["kosa"])
    mapendekezo = [s.lower() for m in r["makosa"] for s in m["mapendekezo"]]
    assert mapendekezo, "Sarufi haikugundua kosa lolote"
    assert any(s in kisa["sahihi"].lower() for s in mapendekezo), mapendekezo


# ---------------------------------------------------------------- 4. Maelekezo yanafika kwa mtafsiri mkuu

@pytest.fixture
def cerebral_halisi(stubs, monkeypatch):
    """cerebral_cortex.py ikiwa na kanuni_ya_sarufi HALISI (conftest kawaida huibadilisha na nakala bandia)."""
    spec = importlib.util.spec_from_file_location("kanuni_ya_sarufi", os.path.join(KIINI, "kanuni_ya_sarufi.py"))
    ks = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "kanuni_ya_sarufi", ks)
    spec.loader.exec_module(ks)
    spec2 = importlib.util.spec_from_file_location("t_cerebral_halisi", os.path.join(KIINI, "cerebral_cortex.py"))
    m = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(m)
    return m


def _nasa_maelekezo(m, chanzo, lengo, muktadha="Kawaida"):
    c = object.__new__(m.CerebralCortex)
    nasa = {"rasimu": [], "mhariri": []}
    c._jibu = lambda msgs, t: (nasa["rasimu"].append(msgs[0]["content"]) or "Tafsiri ya rasimu 25.")
    c._jibu_la_mhariri_mkuu = lambda msgs, t: (nasa["mhariri"].append(msgs[0]["content"]) or ("Tafsiri ya mwisho 25.", "mfano"))
    c._makosa_ya_kanuni = lambda j, l: (0, [])
    c._kasoro_ya_jibu = lambda *a: None
    c._tafsiri_kamili_ndani("The government shall pay 25 days.", chanzo, lengo, muktadha)
    return nasa


def test_kanuni_za_jozi_zinafika_kwa_rasimu_na_mhariri_mkuu(cerebral_halisi):
    nasa = _nasa_maelekezo(cerebral_halisi, "Kiingereza", "Kiswahili")
    assert nasa["rasimu"] and nasa["mhariri"]
    for p in nasa["rasimu"] + nasa["mhariri"]:
        assert "VERB AFFIXES, ADJECTIVES AND NUMBERS" in p
        assert "kuwaalika" in p


def test_kanuni_za_jozi_hazifiki_kwa_jozi_nyingine(cerebral_halisi):
    nasa = _nasa_maelekezo(cerebral_halisi, "Kiswahili", "Kiingereza")
    assert nasa["rasimu"]
    assert all("VERB AFFIXES, ADJECTIVES AND NUMBERS" not in p for p in nasa["rasimu"])


# ---------------------------------------------------------------- 5. Kanuni za jamii zinatumia seti kama kinga

def test_seti_ya_dhahabu_ni_sehemu_ya_kinga_ya_kanuni_za_jamii():
    import kanuni_za_jamii as kj
    salama = set(kj.SENTENSI_SALAMA)
    zinazotarajiwa = [v["sw"] for v in SETI if not v.get("mzozo_wa_sarufi")]
    assert all(s in salama for s in zinazotarajiwa)


def test_kanuni_hatari_ya_jamii_inakataliwa_kwa_sababu_ya_seti():
    import kanuni_za_jamii as kj
    hatari = {"kabla": "kupunguza gharama", "baada": "kufanya kazi kwa mkato", "hali": "inasubiri", "aina": "sarufi",
              "alama": 0.9, "wachangiaji": ["a", "b", "c"], "miktadha": [],
              "muktadha": {"kushoto": "", "kulia": ""}}
    assert kj.jaribio_la_urejeshi(hatari) is False


# ---------------------------------------------------------------- 6. Hati ya tathmini ya moja kwa moja (bila AI)

def test_tathmini_inagundua_namba_zilizopotea_na_lazima_na_epuka():
    import tathmini_seti_ya_dhahabu as t
    kisa = next(v for v in SETI if v["sw"].startswith("Lipa TZS 622,000"))
    sahihi = t.alama_ya_kisa(kisa, kisa["sw"])
    assert sahihi["namba_sawa"] and sahihi["ufanano"] == 1.0
    assert not t.alama_ya_kisa(kisa, kisa["sw"].replace("622,000", "600,000"))["namba_sawa"]
    kisa2 = next(v for v in SETI if v.get("lazima") and v.get("epuka"))
    assert not t.alama_ya_kisa(kisa2, "tafsiri isiyo na maneno ya lazima")["lazima_sawa"]
    ovu = t.alama_ya_kisa(kisa2, kisa2["sw"] + " " + kisa2["epuka"][0])
    assert not ovu["epuka_sawa"]


def test_tathmini_bandia_inafaulu_kikamilifu(tmp_path):
    import tathmini_seti_ya_dhahabu as t
    ripoti = tmp_path / "r.json"
    assert t.main(["--bandia", "--kikomo", "30", "--ripoti", str(ripoti)]) == 0
    jumla = json.loads(ripoti.read_text(encoding="utf-8"))["muhtasari"]["jumla"]
    assert jumla["idadi"] == 30 and jumla["namba_sawa_%"] == 100.0 and jumla["ufanano_wastani"] == 1.0
