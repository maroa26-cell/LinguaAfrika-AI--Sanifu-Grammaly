"""Mwalimu wa Sauti: maandishi kwanza na sauti baadaye (AppTest ya Streamlit halisi), tafsiri ikizimwa,
sauti ya polepole kwa wakati mmoja, na timeout za maombi. Zinaruka kama streamlit/google-genai hazipo."""
import json
import os
import sys
import time

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("google.genai")
from streamlit.testing.v1 import AppTest   # noqa: E402

KIINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAJARIBIO = os.path.dirname(os.path.abspath(__file__))
for njia in (KIINI, MAJARIBIO):
    if njia not in sys.path:
        sys.path.insert(0, njia)

import vt_probe  # noqa: E402


def script(kini, majaribio):
    import json as _json
    import sys as _sys
    import streamlit as _st
    for n in (kini, majaribio):
        if n not in _sys.path:
            _sys.path.insert(0, n)
    import vt_probe as _p
    import voice_tutor as _vt

    def sema(text, lugha, voice, kasi):
        h = _st.session_state.get("vt_history", [])
        mwisho = h[-1] if h else {}
        _p.SIMU_ZA_SAUTI.append((text, lugha, kasi, bool(mwisho.get("content")), bool(mwisho.get("sauti_inasubiri"))))
        return _p.wav_ndogo()

    def ongea(mfumo, mtumiaji):
        _p.MIFUMO.append(mfumo)
        return _json.dumps(_p.JIBU)

    _vt.render_voice_tutor(speak_fn=sema, chat_fn=ongea, api_key="x")


@pytest.fixture
def app():
    vt_probe.weka_upya()
    vt_probe.JIBU.update({
        "spoken": "native", "intent": "practice", "answer": "", "answer_spoken": "",
        "say": "Habari! Mimi ni Amani. Jina lako nani?", "translation": "Hello! I am Amani. What is your name?",
        "correction": "", "tip": "", "repeat_target": "", "repeat_meaning": "", "drill_result": "",
        "word_only": False, "new_words": []})
    at = AppTest.from_function(script, kwargs={"kini": KIINI, "majaribio": MAJARIBIO}, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


def andika(at, maandishi):
    kisanduku = [t for t in at.text_input if t.label.startswith("Au andika")]
    assert kisanduku, [t.label for t in at.text_input]
    kisanduku[0].input(maandishi)


def bonyeza(at, lebo):
    kitufe = [b for b in at.button if b.label == lebo]
    assert kitufe, [b.label for b in at.button]
    kitufe[0].click().run()
    assert not at.exception, at.exception


def test_maandishi_yanakuwa_tayari_kabla_ya_sauti_kuombwa(app):
    bonyeza(app, "Anza mazungumzo")
    historia = app.session_state["vt_history"]
    assert len(historia) == 1 and historia[0]["content"].startswith("Habari")
    simu = vt_probe.SIMU_ZA_SAUTI
    assert simu, "sauti haikutengenezwa"
    # Wakati sauti ya kwanza inaombwa, ujumbe wa mwalimu tayari upo kwenye historia na unasubiri sauti
    assert all(ina_maandishi and inasubiri for _, _, _, ina_maandishi, inasubiri in simu)
    assert historia[0]["audio"] and historia[0]["sauti_inasubiri"] is False and historia[0]["sauti_imeshindwa"] is False
    assert app.session_state["vt_autoplay"] is False       # imeshachezwa kwenye rerun ya mwisho


def test_swali_lisilo_na_nukuu_linasomwa_bila_kurudiwa_na_AI(app):
    vt_probe.JIBU.update({"intent": "question", "spoken": "native",
                          "answer": "Neno hilo linamaanisha kitabu.", "answer_spoken": "",
                          "say": "Book. Say it with me: book.", "repeat_target": "book", "repeat_meaning": "kitabu"})
    andika(app, "Kitabu ni nini kwa Kiingereza?")
    bonyeza(app, "Tuma")
    simu = [s[0] for s in vt_probe.SIMU_ZA_SAUTI]
    assert "Neno hilo linamaanisha kitabu." in simu and "Book. Say it with me: book." in simu


def test_tafsiri_ikizimwa_AI_haiombwi_kuiandika(app):
    bonyeza(app, "Anza mazungumzo")
    assert "a full" in vt_probe.MIFUMO[-1] and "translation of" in vt_probe.MIFUMO[-1]
    app.toggle(key="vt_show_tr").set_value(False).run()
    vt_probe.JIBU["translation"] = ""
    andika(app, "Jina langu ni Ali")
    bonyeza(app, "Tuma")
    assert 'always ""' in vt_probe.MIFUMO[-1] and "a full" not in vt_probe.MIFUMO[-1].split('"translation"')[1][:80]


def test_maelekezo_yanazuia_jibu_kuandikwa_mara_mbili():
    import voice_tutor as vt
    p = vt._system_prompt("Kiingereza", "Mwanzo", "Mazungumzo huru", "Kiswahili")
    assert "never repeat it here" in p and "read aloud exactly as it is" in p


def test_sauti_ya_polepole_inatengenezwa_pamoja(monkeypatch):
    import voice_tutor as vt
    simu = []

    def polepole(text, lugha, voice, kasi):
        simu.append(kasi)
        time.sleep(0.3)
        return vt_probe.wav_ndogo()
    s = time.perf_counter()
    audio, jibu, imeshindwa = vt._tengeneza_sauti(polepole, "book", "", "Kiingereza", "Kiswahili", "Kore",
                                                  "Kawaida", ["Polepole", "Kawaida", "Haraka"], True)
    muda = time.perf_counter() - s
    assert audio and not imeshindwa and sorted(simu) == ["Kawaida", "Polepole"]
    assert muda < 0.55, f"sauti mbili zinapaswa kuwa sambamba (~0.3s), ilikuwa {muda:.2f}s"


def test_timeout_ya_ombi_inapitishwa(monkeypatch):
    import voice_tutor as vt
    vigezo = {}

    class Mteja:
        models = None

        def generate_content(self, model, contents, config):
            vigezo["config"] = config
            return type("R", (), {"text": "{}"})()
    m = Mteja()
    m.models = m
    monkeypatch.setattr(vt, "_client", lambda: m)
    vt._piga_gemini_haraka("gemini-3.8-flash", "x", muda_s=30, temperature=0.1)
    assert vigezo["config"].http_options.timeout == 30000


def test_sauti_ikishindwa_maandishi_yanabaki_na_kitufe_cha_kujaribu_tena(monkeypatch):
    vt_probe.weka_upya()
    vt_probe.JIBU.update({"spoken": "native", "intent": "practice", "say": "Hello! What is your name?",
                          "translation": "", "correction": "", "tip": "", "repeat_target": "", "repeat_meaning": "",
                          "drill_result": "", "word_only": False, "new_words": [], "answer": "", "answer_spoken": ""})

    def script_mbovu(kini, majaribio):
        import json as _json
        import sys as _sys
        for n in (kini, majaribio):
            if n not in _sys.path:
                _sys.path.insert(0, n)
        import vt_probe as _p
        import voice_tutor as _vt

        def sema(*a):
            raise RuntimeError("TTS imekufa")
        _vt.render_voice_tutor(speak_fn=sema, chat_fn=lambda s, u: _json.dumps(_p.JIBU), api_key="x")
    at = AppTest.from_function(script_mbovu, kwargs={"kini": KIINI, "majaribio": MAJARIBIO}, default_timeout=30).run()
    bonyeza(at, "Anza mazungumzo")
    ujumbe = at.session_state["vt_history"][0]
    assert ujumbe["content"].startswith("Hello") and ujumbe["sauti_imeshindwa"] is True
    assert ujumbe["sauti_inasubiri"] is False and ujumbe["audio"] is None
    assert any(b.label == "🔊 Jaribu sauti tena" for b in at.button)


def test_kipimo_cha_muda_kinawashwa_kwa_VT_PIMA_na_hakivuji_maandishi(monkeypatch, capfd):
    vt_probe.weka_upya()
    vt_probe.JIBU.update({"spoken": "native", "intent": "practice", "say": "Siri kubwa ya mwanafunzi?",
                          "translation": "", "correction": "", "tip": "", "repeat_target": "", "repeat_meaning": "",
                          "drill_result": "", "word_only": False, "new_words": [], "answer": "", "answer_spoken": ""})
    # kimezimwa: hakuna chochote kwenye logi
    at = AppTest.from_function(script, kwargs={"kini": KIINI, "majaribio": MAJARIBIO}, default_timeout=30).run()
    bonyeza(at, "Anza mazungumzo")
    assert "[muda]" not in capfd.readouterr().out
    # kimewashwa
    monkeypatch.setenv("VT_PIMA", "1")
    at = AppTest.from_function(script, kwargs={"kini": KIINI, "majaribio": MAJARIBIO}, default_timeout=30).run()
    bonyeza(at, "Anza mazungumzo")
    nje = capfd.readouterr().out
    assert "[muda] mwalimu (maandishi tayari):" in nje and "njia=maandishi" in nje
    assert "[muda] sauti (zote):" in nje and "klipu=1" in nje
    assert "Siri kubwa" not in nje and "Amani" not in nje          # hakuna maandishi ya mazungumzo


def test_kipimo_cha_tts_kinaandika_herufi_na_lugha_bila_maandishi(monkeypatch, capfd):
    import voice_tutor as vt
    monkeypatch.setenv("VT_PIMA", "1")
    sehemu = type("P", (), {"inline_data": type("D", (), {"data": vt_probe.wav_ndogo(), "mime_type": "audio/wav"})()})()
    jibu = type("R", (), {"candidates": [type("C", (), {"content": type("T", (), {"parts": [sehemu]})()})()]})()

    class Mteja:
        models = None

        def generate_content(self, **k):
            return jibu
    m = Mteja()
    m.models = m
    monkeypatch.setattr(vt, "_client", lambda: m)
    assert vt._default_speak("neno la siri", "Kiingereza", "Kore", "Kawaida")[:4] == b"RIFF"
    nje = capfd.readouterr().out
    assert "[muda] tts:" in nje and "herufi=12" in nje and "lugha=English" in nje and "siri" not in nje
