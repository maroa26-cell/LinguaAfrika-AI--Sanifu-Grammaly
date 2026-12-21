"""tests/test_maandishi_kuwa_sauti.py - Maandishi kuwa Sauti: kazi safi na kiolesura (injini ya sauti ni bandia, hakuna AI)."""
import io
import os
import sys
import wave

import pytest

KIINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIINI not in sys.path:
    sys.path.insert(0, KIINI)

import maandishi_kuwa_sauti as mks  # noqa: E402


def wav_ya_majaribio(sekunde=2, kasi=8000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(kasi)
        w.writeframes(b"\x00\x00" * kasi * sekunde)
    return b.getvalue()


def test_kata_maandishi_inakata_yaliyozidi_tu():
    assert mks.kata_maandishi("  habari  ", 100) == ("habari", False)
    t, imekatwa = mks.kata_maandishi("a" * 50, 10)
    assert t == "a" * 10 and imekatwa
    assert mks.kata_maandishi(None, 10) == ("", False)


def test_jina_la_faili_ni_salama():
    j = mks.jina_la_faili("Habari za asubuhi, Mtwara! Karibu sana", "Kiswahili")
    assert j == "sauti_kiswahili_habari-za-asubuhi-mtwara.wav"
    assert mks.jina_la_faili("../../etc/passwd; rm -rf", "Kiingereza (English)").endswith(".wav")
    assert "/" not in mks.jina_la_faili("a/b\\c", "x") and " " not in mks.jina_la_faili("a b c", "x y")
    assert mks.jina_la_faili("", "") == "sauti.wav"
    assert mks.jina_la_faili("日本語 テスト", "Kijapani") .endswith(".wav")


def test_urefu_wa_sekunde():
    assert mks.urefu_wa_sekunde(wav_ya_majaribio(2)) == 2.0
    assert mks.urefu_wa_sekunde(b"si wav") is None


def test_mitindo():
    assert mks.mtindo_wa("Kawaida") is None
    assert "teacher" in mks.mtindo_wa("Mwalimu")
    assert mks.mtindo_wa("haipo") is None


# ---------------------------------------------------------------- Kiolesura (Streamlit AppTest)

class UbongoBandia:
    injini_ya_sauti = "bandia"

    def __init__(self, wav, kosa=False):
        self.wav, self.kosa, self.simu = wav, kosa, []

    def zindua_jifunze_lugha_audio(self, maandishi, lugha="Kiswahili", lahaja=None, sauti="Kore", kasi="Polepole", mtindo=None):
        self.simu.append({"maandishi": maandishi, "lugha": lugha, "lahaja": lahaja, "sauti": sauti, "kasi": kasi, "mtindo": mtindo})
        if self.kosa:
            raise RuntimeError("injini imeshindwa")
        return self.wav


def _app():
    import os, sys
    sys.path.insert(0, os.environ["KIINI_YA_JARIBIO"])
    import streamlit as st
    import maandishi_kuwa_sauti as m

    class Salio:
        baki = 100
        matumizi = []

        @staticmethod
        def ruhusu(n=1):
            if st.session_state.get("salio_baki", 100) >= max(1, n):
                return True
            st.warning("Salio halitoshi")
            return False

        @staticmethod
        def ongeza(n):
            st.session_state["salio_baki"] = st.session_state.get("salio_baki", 100) - n

    ubongo = __import__("builtins").__dict__["_UBONGO_YA_JARIBIO"]
    lahaja = lambda l: ["Sanifu (Tanzania)", "Kenya (Nairobi)"] if l == "Kiswahili" else []
    m.onyesha(ubongo, ["Kiswahili", "Kiingereza (English)"], lahaja, ["Kore", "Puck"], ["Polepole", "Kawaida"], 50,
              lambda t: len((t or "").split()), Salio, ni_premium=bool(int(os.environ.get("NI_PREMIUM", "0"))),
              onyesha_hitilafu=lambda ctx, e: st.error(f"HITILAFU:{ctx}"))


def _endesha(ubongo, premium=False, salio=100):
    st_testing = pytest.importorskip("streamlit.testing.v1")    # kiolesura kinajaribiwa pale streamlit ipo tu
    import builtins
    builtins._UBONGO_YA_JARIBIO = ubongo
    os.environ["KIINI_YA_JARIBIO"] = KIINI
    os.environ["NI_PREMIUM"] = "1" if premium else "0"
    at = st_testing.AppTest.from_function(_app, default_timeout=30)
    at.session_state["salio_baki"] = salio
    return at.run()


def test_kitufe_kimezimwa_bila_maandishi_na_sauti_inatengenezwa_kwa_chaguo_sahihi():
    ub = UbongoBandia(wav_ya_majaribio(1))
    at = _endesha(ub)
    assert not at.exception
    assert at.button[0].disabled
    at.text_area[0].set_value("Habari za asubuhi Mtwara").run()
    at.selectbox(key="tts_sauti").select("Puck")
    at.selectbox(key="tts_mtindo").select("Mwalimu").run()
    at.button[0].click().run()
    assert not at.exception, at.exception
    assert len(ub.simu) == 1
    s = ub.simu[0]
    assert s["maandishi"] == "Habari za asubuhi Mtwara" and s["lugha"] == "Kiswahili" and s["sauti"] == "Puck"
    assert s["lahaja"] == "Sanifu (Tanzania)" and "teacher" in s["mtindo"]
    assert [m.value for m in at.success] and len(at.get("audio")) == 1
    assert at.session_state["salio_baki"] == 100 - 4            # maneno 4 yamekatwa mara moja


def test_mtumiaji_wa_bure_hapakui_na_wa_malipo_anapakua():
    bure = _endesha(UbongoBandia(wav_ya_majaribio(1)))
    bure.text_area[0].set_value("Habari").run()
    bure.button[0].click().run()
    assert len(bure.get("download_button")) == 0
    lipia = _endesha(UbongoBandia(wav_ya_majaribio(1)), premium=True)
    lipia.text_area[0].set_value("Habari").run()
    lipia.button[0].click().run()
    assert len(lipia.get("download_button")) == 1


def test_injini_ikishindwa_salio_halikatwi_na_hitilafu_inaonyeshwa():
    at = _endesha(UbongoBandia(None, kosa=True))
    at.text_area[0].set_value("Habari za leo").run()
    at.button[0].click().run()
    assert any("HITILAFU" in e.value for e in at.error)
    assert at.session_state["salio_baki"] == 100 and len(at.get("audio")) == 0


def test_sauti_tupu_haikati_salio():
    at = _endesha(UbongoBandia(None))
    at.text_area[0].set_value("Habari").run()
    at.button[0].click().run()
    assert [w.value for w in at.warning] and at.session_state["salio_baki"] == 100


def test_salio_lisipotosha_sauti_haitengenezwi():
    ub = UbongoBandia(wav_ya_majaribio(1))
    at = _endesha(ub, salio=1)
    at.text_area[0].set_value("Maneno matatu hapa").run()
    at.button[0].click().run()
    assert ub.simu == [] and any("Salio" in w.value for w in at.warning)
