"""Kamusi ya app.py: faharasa, Kiingereza, mapendekezo ya tahajia, kinga ya makosa na mtiririko wa AI.
Msimbo unachukuliwa kutoka app.py kwa exec (app.py yenyewe haiingizwi)."""
import difflib
import html
import inspect
import io
import itertools
import os
import random
import re
import time

import pandas as pd
import pytest
import requests

from conftest import StreamlitBandia, sehemu_ya_kamusi_ya_app

SAFU = ["swahili_term", "english_term", "category", "description_sw"]


def safu_za_majaribio():
    random.seed(3)

    def w():
        return "".join(random.choice("abdeikmnotuwz") for _ in range(random.randint(3, 8)))
    safu = [(w().capitalize() + random.choice(["", " "]), w(), "Sayansi", "maelezo") for _ in range(3000)]
    safu += [("Kitabu", "book", "Elimu", "chapisho"), ("kitabu cha shule", "textbook", "", ""),
             ("  KITABU ", "tome", "", ""), ("Maktaba", "library", "", ""), ("mkitabu", "x", "", "")]
    random.shuffle(safu)
    return safu


class UbongoBandia:
    def __init__(self, vipande=("Maana ", "ya neno"), kosa=None):
        self.vipande, self.kosa, self.simu = vipande, kosa, 0

    def chakata_kamusi_kuu_mtiririko(self, neno, database):
        self.simu += 1
        for v in self.vipande:
            yield v
        if self.kosa:
            raise self.kosa


@pytest.fixture
def kamusi(tmp_path, monkeypatch):
    pd.DataFrame(safu_za_majaribio(), columns=SAFU).to_csv(tmp_path / "kamusi.csv", index=False)
    st = StreamlitBandia()
    env = dict(os=os, io=io, re=re, time=time, itertools=itertools, difflib=difflib, html=html, inspect=inspect, pd=pd,
               requests=requests, str_platform=st, _secret=lambda n: None, tr=lambda k, **kw: k,
               __file__=str(tmp_path / "app.py"), ubongo=UbongoBandia(), database=object(),
               onyesha_jibu=lambda *a, **k: st.miito.append(("onyesha_jibu", a, k)),
               onyesha_hitilafu=lambda *a, **k: st.miito.append(("hitilafu", a, k)),
               _jibu_html=lambda r, **k: str(r))
    exec(sehemu_ya_kamusi_ya_app(), env)
    env["st"] = st
    return env


def zamani(df, neno, kikomo=20):
    """Utafutaji wa asili (kabla ya faharasa): matokeo mapya lazima yawe yaleyale."""
    q = str(neno).strip().lower()
    i = df["swahili_term"].str.lower().str.strip()
    return pd.concat([df[i == q], df[i.str.contains(q, regex=False) & (i != q)]]).head(kikomo)


@pytest.mark.parametrize("q", ["kitabu", "  KITABU ", "kita", "a", "ki", "maktaba", "zzzzzz", "mk", "e"])
def test_utafutaji_ni_sawa_na_wa_zamani(kamusi, q):
    df, kosa = kamusi["pakia_kamusi_csv"]()
    assert kosa is None
    mpya, _ = kamusi["tafuta_kwenye_kamusi_csv"](q)
    assert mpya.equals(zamani(df, q)) and list(mpya.index) == list(zamani(df, q).index)


@pytest.mark.parametrize("kikomo", [1, 3, 50])
def test_kikomo(kamusi, kikomo):
    df, _ = kamusi["pakia_kamusi_csv"]()
    assert kamusi["tafuta_kwenye_kamusi_csv"]("a", kikomo)[0].equals(zamani(df, "a", kikomo))


def test_kiingereza(kamusi):
    r, kosa = kamusi["tafuta_kiingereza_kwenye_kamusi"]("BOOK ")
    assert kosa is None and r.iloc[0]["swahili_term"] == "Kitabu"
    assert kamusi["tafuta_kiingereza_kwenye_kamusi"]("")[0].empty


def test_mapendekezo_ya_tahajia(kamusi):
    pend = kamusi["pendekeza_maneno_ya_kamusi"]
    assert "Kitabu" in pend("kitbu") and "Kitabu" in pend("kitabuu") and "Maktaba" in pend("maktba")
    assert pend("kitabu") == []          # neno lipo: hakuna pendekezo
    assert pend("ki") == []              # fupi mno
    assert pend("qqqqqq") == []


def test_kupakia_kukishindwa_hakurudiwi_ndani_ya_sekunde_60(kamusi, tmp_path):
    os.remove(tmp_path / "kamusi.csv")
    kamusi["_kielelezo_cha_kamusi"].clear()
    simu = {"n": 0}
    asili = kamusi["_soma_kamusi_csv"]

    def hesabu():
        simu["n"] += 1
        return asili()
    kamusi["_soma_kamusi_csv"] = hesabu
    kamusi["_hifadhi_ya_kamusi"]()["kosa"].update(wakati=0.0, ujumbe=None)
    for _ in range(5):
        r, kosa = kamusi["tafuta_kwenye_kamusi_csv"]("kitabu")
        assert r is None and kosa
    assert simu["n"] == 1
    kamusi["_hifadhi_ya_kamusi"]()["kosa"]["wakati"] -= 61
    kamusi["tafuta_kwenye_kamusi_csv"]("kitabu")
    assert simu["n"] == 2


# ----------------------------------------------------------------- kiolesura
def kuna(st, jina, maandishi=None):
    return any(j == jina and (maandishi is None or (a and maandishi in str(a[0]))) for j, a, k in st.miito)


def test_neno_lililopo_halileti_vitufe_wala_AI(kamusi):
    kamusi["_onyesha_utafutaji_wa_kamusi"]("kitabu")
    assert kamusi["st"].vitufe() == [] and kamusi["ubongo"].simu == 0


def test_neno_la_kiingereza(kamusi):
    kamusi["_onyesha_utafutaji_wa_kamusi"]("book")
    assert kuna(kamusi["st"], "caption", "Imepatikana kwa Kiingereza") and kamusi["ubongo"].simu == 0


def test_tahajia_inaonyesha_mapendekezo_na_haipigi_AI(kamusi):
    st = kamusi["st"]
    kamusi["_onyesha_utafutaji_wa_kamusi"]("kitbu")
    assert ("Kitabu", ) in [(l,) for l, k in st.vitufe()] and kamusi["ubongo"].simu == 0
    assert "kam_uliza_ai" in [k["key"] for _, k in st.vitufe()]
    st.bonyeza("kam_pend_0")
    assert st.session_state["kamusi_neno"] == st.session_state["kamusi_input_v14_clean"] != "kitbu"


def test_kitufe_cha_AI_kinatiririsha_na_kuhifadhi(kamusi):
    st, ub = kamusi["st"], kamusi["ubongo"]
    kamusi["_onyesha_utafutaji_wa_kamusi"]("kitbu")
    st.bonyeza("kam_uliza_ai")
    assert st.session_state["kamusi_ai_kwa"] == "kitbu"
    kamusi["_onyesha_utafutaji_wa_kamusi"]("kitbu")                    # rerun baada ya kubonyeza
    assert ub.simu == 1 and len(st.nafasi[-1].markdown.call_args_list) == 2   # kipande cha kwanza + cha pili
    assert kamusi["_hifadhi_ya_kamusi"]()["ai"]["kitbu"][1] == "Maana ya neno"
    kamusi["_onyesha_utafutaji_wa_kamusi"]("kitbu")                    # rerun nyingine: kutoka cache
    assert ub.simu == 1 and kuna(st, "onyesha_jibu")


def test_neno_bila_mapendekezo_linaenda_moja_kwa_moja_kwa_AI(kamusi):
    kamusi["_onyesha_utafutaji_wa_kamusi"]("qqqqqq")
    assert kamusi["ubongo"].simu == 1 and kamusi["st"].vitufe() == []


def test_AI_ikishindwa_haijirudii_kila_rerun(kamusi):
    st = kamusi["st"]
    kamusi["ubongo"].kosa = RuntimeError("503")
    kamusi["_onyesha_utafutaji_wa_kamusi"]("qqqqqq")
    assert st.session_state["kamusi_ai_imeshindwa"] == "qqqqqq" and kuna(st, "hitilafu")
    assert "qqqqqq" not in kamusi["_hifadhi_ya_kamusi"]()["ai"]                       # kosa halihifadhiwi
    kamusi["_onyesha_utafutaji_wa_kamusi"]("qqqqqq")                   # rerun: hakuna simu mpya
    assert kamusi["ubongo"].simu == 1 and "kam_jaribu_tena" in [k["key"] for _, k in st.vitufe()]
    st.bonyeza("kam_jaribu_tena")
    assert st.session_state["kamusi_ai_imeshindwa"] is None
