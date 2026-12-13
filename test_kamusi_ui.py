"""Kiolesura cha kamusi kwa Streamlit HALISI (AppTest). Muhimu: script kuu inaendeshwa upya kila rerun, kwa hiyo
hali ya kiwango cha moduli HAIDUMU; majaribio haya yanaiga hilo, tofauti na exec ya mara moja."""
import os
import sys

import pandas as pd
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest   # noqa: E402

from conftest import KIINI, sehemu_ya_kamusi_ya_app   # noqa: E402

MAJARIBIO = os.path.dirname(os.path.abspath(__file__))
if MAJARIBIO not in sys.path:
    sys.path.insert(0, MAJARIBIO)
import kamusi_probe  # noqa: E402

SAFU = ["swahili_term", "english_term", "category", "description_sw"]


def kizuizi_cha_fomu():
    s = open(os.path.join(KIINI, "app.py"), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    a = s.index('    with str_platform.form("kamusi_fomu"')
    b = s.index('elif "sauti" in chaguo_menyu:')
    return "\n".join(l[4:] if l.startswith("    ") else l for l in s[a:b].split("\n"))


def script(majaribio, njia, sehemu, fomu):
    import difflib, html, inspect, io, itertools, os, re, sys, time   # noqa: E401
    import pandas as pd
    import requests
    import streamlit as st
    if majaribio not in sys.path:
        sys.path.insert(0, majaribio)
    import kamusi_probe as p

    class Ubongo:
        def chakata_kamusi_kuu_mtiririko(self, neno, db):
            p.SIMU_ZA_AI.append(neno)
            yield "Maana "
            if p.HALI["kosa"]:
                raise RuntimeError(p.HALI["kosa"])
            yield "ya neno"

    env = dict(os=os, io=io, re=re, time=time, itertools=itertools, difflib=difflib, html=html, inspect=inspect,
               pd=pd, requests=requests, str_platform=st, _secret=lambda n: None, tr=lambda k, **kw: k,
               __file__=os.path.join(njia, "app.py"), ubongo=Ubongo(), database=object(),
               onyesha_jibu=lambda res, **k: st.markdown("JIBU:" + str(res)),
               onyesha_hitilafu=lambda *a, **k: st.error("HITILAFU"),
               _jibu_html=lambda r, **k: "JIBU:" + str(r))
    exec(sehemu, env)
    exec(fomu, env)


@pytest.fixture
def app(tmp_path):
    kamusi_probe.weka_upya()
    pd.DataFrame([("Kitabu", "book", "Elimu", "chapisho"), ("Maktaba", "library", "", "")], columns=SAFU) \
        .to_csv(tmp_path / "kamusi.csv", index=False)
    at = AppTest.from_function(script, kwargs={"majaribio": MAJARIBIO, "njia": str(tmp_path),
                                               "sehemu": sehemu_ya_kamusi_ya_app(), "fomu": kizuizi_cha_fomu()},
                               default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


def tafuta(at, neno):
    at.text_input(key="kamusi_input_v14_clean").input(neno)
    [b for b in at.button if b.label == "dict_search_btn"][0].click().run()
    assert not at.exception, at.exception


def maandishi(at):
    return " ".join(str(m.value) for m in at.markdown)


def test_neno_la_kawaida_linaonyesha_matokeo_bila_AI(app):
    tafuta(app, "kitabu")
    assert not kamusi_probe.SIMU_ZA_AI and any(b for b in app.get("caption"))


def test_pendekezo_linabadilisha_kisanduku_na_kutafuta(app):
    tafuta(app, "kitbu")
    assert [b.key for b in app.button if b.key and b.key.startswith("kam_")] == ["kam_pend_0", "kam_uliza_ai"]
    app.button(key="kam_pend_0").click().run()
    assert not app.exception, app.exception
    assert app.text_input(key="kamusi_input_v14_clean").value == "Kitabu"
    assert app.session_state["kamusi_neno"] == "Kitabu" and not kamusi_probe.SIMU_ZA_AI


def test_jibu_la_AI_halirudiwi_kila_rerun(app):
    tafuta(app, "kitbu")
    app.button(key="kam_uliza_ai").click().run()
    assert "Maana ya neno" in maandishi(app) and kamusi_probe.SIMU_ZA_AI == ["kitbu"]
    app.run()                                              # rerun yoyote (mfano kubonyeza kitu kingine)
    app.run()
    assert kamusi_probe.SIMU_ZA_AI == ["kitbu"], "AI imeombwa tena kwenye rerun: cache ya kiwango cha moduli inapotea"
    assert "JIBU:Maana ya neno" in maandishi(app)         # jibu linaonekana kutoka cache


def test_AI_ikishindwa_haijirudii_kila_rerun(app):
    kamusi_probe.HALI["kosa"] = "503"
    tafuta(app, "qqqqqq")                                  # hakuna pendekezo: AI moja kwa moja
    assert len(kamusi_probe.SIMU_ZA_AI) == 1 and [e.value for e in app.error] == ["HITILAFU"]
    app.run()
    app.run()
    assert len(kamusi_probe.SIMU_ZA_AI) == 1
    assert any(b.key == "kam_jaribu_tena" for b in app.button)
