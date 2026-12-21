"""tests/test_studio_ya_podcast.py - Studio ya Podcast: sauti safi (numpy), hati, kashe, na kiolesura chenye wazungumzaji wengi."""
import io
import os
import sys
import wave

import numpy as np
import pytest

KIINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIINI not in sys.path:
    sys.path.insert(0, KIINI)

import studio_ya_podcast as sp  # noqa: E402

R = sp.KASI_YA_SAMPULI


def sine(hz=220, sekunde=1.0, amp=0.1, rate=R):
    t = np.arange(int(rate * sekunde)) / rate
    return (amp * np.sin(2 * np.pi * hz * t)).astype(np.float32)


def wav_ya(a, rate=R, ch=1, sw=2):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(ch); w.setsampwidth(sw); w.setframerate(rate)
        if sw == 2:
            w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())
        elif sw == 1:
            w.writeframes(((np.clip(a, -1, 1) * 127) + 128).astype("u1").tobytes())
        elif sw == 4:
            w.writeframes((np.clip(a, -1, 1) * 2147483647).astype("<i4").tobytes())
    return b.getvalue()


# ---------------------------------------------------------------- WAV na kasi

@pytest.mark.parametrize("sw", [1, 2, 4])
def test_wav_inasomwa_na_kuandikwa_bila_kupoteza_umbo(sw):
    a, r = sp.soma_wav(wav_ya(sine(amp=0.5), sw=sw))
    assert r == R and abs(float(np.max(np.abs(a))) - 0.5) < 0.02
    a2, r2 = sp.soma_wav(sp.andika_wav(a, r))
    assert r2 == R and a2.size == a.size


def test_stereo_inakuwa_mono_na_kasi_inabadilishwa():
    st = np.stack([sine(amp=0.4), sine(amp=0.2)], axis=1).reshape(-1)
    a, r = sp.soma_wav(wav_ya(st, ch=2))
    assert a.size == R and abs(float(np.max(np.abs(a))) - 0.3) < 0.02
    b = sp.badilisha_kasi(sine(sekunde=1.0, rate=48000), 48000, R)
    assert abs(b.size - R) <= 2
    c = sp.badilisha_kasi(sine(sekunde=1.0, rate=16000), 16000, R)
    assert abs(c.size - R) <= 2


# ---------------------------------------------------------------- Kusafisha rekodi

def test_rekodi_inakatwa_kimya_na_kusawazishwa():
    kimya = np.zeros(R, np.float32)
    a = np.concatenate([kimya, sine(300, 2.0, 0.02), kimya])        # sauti ndogo katikati ya kimya cha sekunde 1 kila upande
    safi, r = sp.safisha_rekodi(a, R)
    assert 2.0 <= safi.size / R <= 2.5                                # kimya kimekatwa (pedi ya 0.15s kila upande)
    assert r["kimya_kilichokatwa"] > 1.5
    assert abs(sp._db(sp._rms(safi[R // 4: -R // 4])) - sp.LENGO_RMS_DB) < 1.5      # sauti imesawazishwa hadi karibu -20 dB
    assert float(np.max(np.abs(safi))) <= sp.KILELE_JUU + 1e-6


def test_rekodi_ya_kimya_au_fupi_inakataliwa_na_inatoa_onyo():
    s, r = sp.safisha_rekodi(np.zeros(R * 2, np.float32), R)
    assert s.size == 0 and "kimya" in r["onyo"]
    s, r = sp.safisha_rekodi(sine(sekunde=0.05), R)
    assert s.size == 0 and "fupi" in r["onyo"]


def test_sauti_iliyokatika_na_ndogo_zinaonywa():
    kubwa = np.clip(sine(200, 1.0, 3.0), -1, 1)                       # imekatika (clipping)
    _, r = sp.safisha_rekodi(kubwa, R)
    assert "kukatika" in r["onyo"]
    _, r2 = sp.safisha_rekodi(sine(200, 1.0, 0.002), R)               # ndogo mno (~ -57 dB)
    assert "ndogo" in r2["onyo"]


def test_dc_offset_inaondolewa():
    a = sine(250, 1.0, 0.1) + 0.3
    safi, _ = sp.safisha_rekodi(a, R)
    assert abs(float(np.mean(safi))) < 0.01


def test_ongeza_rekodi_inaweka_kwenye_hali_na_inakataa_data_mbovu():
    hali = {}
    r, kosa = sp.ongeza_rekodi(hali, "Utangulizi", wav_ya(np.concatenate([np.zeros(R // 2, np.float32), sine(300, 1.5, 0.05)]), rate=R))
    assert kosa is None and "Utangulizi" in hali and sp.soma_wav(hali["Utangulizi"]["wav"])[1] == R
    assert sp.ongeza_rekodi(hali, "utangulizi", wav_ya(sine()))[1]           # jina linalorudiwa (bila kujali herufi kubwa)
    assert sp.ongeza_rekodi(hali, "A[1]", wav_ya(sine()))[1]                 # herufi zisizoruhusiwa
    assert sp.ongeza_rekodi(hali, "Mbovu", b"si wav")[1]
    assert sp.ongeza_rekodi(hali, "Kimya", wav_ya(np.zeros(R, np.float32)))[1]
    assert list(hali) == ["Utangulizi"]
    # rekodi ya 48 kHz inabadilishwa kuwa 24 kHz
    hali2 = {}
    sp.ongeza_rekodi(hali2, "Mchanganyiko", wav_ya(sine(300, 1.5, 0.05, rate=48000), rate=48000))
    assert sp.soma_wav(hali2["Mchanganyiko"]["wav"])[1] == R


# ---------------------------------------------------------------- Hati

WAZ = ["Mwenyeji", "Mgeni", "Mgeni 2"]


def test_hati_yenye_wazungumzaji_wengi_inachanganuliwa():
    hati = ("# maelezo\nMwenyeji: Karibuni sote.\nMgeni: Asante sana.\n[pumziko: 1,5]\n[rekodi: Utangulizi]\n"
            "mgeni 2: Nami nimefurahi\nkuwa hapa.\n")
    vitu, makosa = sp.changanua_hati(hati, WAZ, ["Utangulizi"])
    assert makosa == []
    assert [v["aina"] for v in vitu] == ["hotuba", "hotuba", "pumziko", "rekodi", "hotuba"]
    assert [v.get("mzungumzaji") for v in vitu if v["aina"] == "hotuba"] == ["Mwenyeji", "Mgeni", "Mgeni 2"]
    assert vitu[2]["sekunde"] == 1.5 and vitu[3]["jina"] == "Utangulizi"
    assert vitu[4]["maandishi"] == "Nami nimefurahi kuwa hapa."             # mstari unaoendelea unaunganishwa


def test_makosa_ya_hati_yanaeleza_mstari_na_kupendekeza():
    vitu, makosa = sp.changanua_hati("Mwenyeji: Habari\nMwenyji: Kosa la jina\n[rekodi: Utangulzi]\nMgeni:\nhakuna jina", WAZ, ["Utangulizi"])
    t = " | ".join(makosa)
    assert "Mstari 2" in t and "Mwenyeji" in t                              # pendekezo la jina
    assert "Mstari 3" in t and "Utangulizi" in t                            # pendekezo la kipande
    assert "Mstari 4" in t and "hana maneno" in t
    sp_ = sp.changanua_hati("Maneno bila jina", WAZ)[1]
    assert sp_ and "anza na jina" in sp_[0]


def test_koloni_ndani_ya_mstari_si_mzungumzaji_mpya():
    vitu, makosa = sp.changanua_hati("Mwenyeji: Tuanze.\nTazama hii: ni muhimu sana.", WAZ)
    assert not makosa and vitu[0]["maandishi"] == "Tuanze. Tazama hii: ni muhimu sana."


def test_vikomo_vya_hati():
    mistari = "\n".join(f"Mwenyeji: mstari {i}" for i in range(sp.UPEO_WA_MISTARI + 1))
    assert any("kikomo" in m for m in sp.changanua_hati(mistari, WAZ)[1])
    assert any("ni mrefu mno" in m for m in sp.changanua_hati("Mwenyeji: " + "a" * (sp.UPEO_WA_HERUFI_KWA_MSTARI + 1), WAZ)[1])


# ---------------------------------------------------------------- Kashe na ujenzi

MZ = {"Mwenyeji": {"sauti": "Kore", "kasi": "Kawaida", "lahaja": None, "mtindo": None},
      "Mgeni": {"sauti": "Puck", "kasi": "Kawaida", "lahaja": None, "mtindo": None}}


def test_kashe_inategemea_sauti_na_maandishi():
    f1 = sp.funguo_la_mstari("Kiswahili", "Habari", MZ["Mwenyeji"])
    assert f1 == sp.funguo_la_mstari("Kiswahili", "Habari", dict(MZ["Mwenyeji"]))
    assert f1 != sp.funguo_la_mstari("Kiswahili", "Habari", MZ["Mgeni"])               # sauti tofauti
    assert f1 != sp.funguo_la_mstari("Kiswahili", "Habari!", MZ["Mwenyeji"])           # maandishi tofauti
    assert f1 != sp.funguo_la_mstari("Kiingereza", "Habari", MZ["Mwenyeji"])           # lugha tofauti


def test_mistari_isiyobadilika_haitengenezwi_upya():
    vitu, _ = sp.changanua_hati("Mwenyeji: Habari\nMgeni: Salama\nMwenyeji: Habari", MZ)
    kashe = {}
    kazi = sp.kazi_zinazohitajika(vitu, MZ, "Kiswahili", kashe)
    assert len(kazi) == 3 - 1 and {k["mzungumzaji"] for k in kazi} == {"Mwenyeji", "Mgeni"}   # mstari unaorudiwa mara moja tu
    for k in kazi:
        kashe[k["funguo"]] = wav_ya(sine())
    assert sp.kazi_zinazohitajika(vitu, MZ, "Kiswahili", kashe) == []
    vitu2, _ = sp.changanua_hati("Mwenyeji: Habari\nMgeni: Salama sana\nMwenyeji: Habari", MZ)
    assert [k["maandishi"] for k in sp.kazi_zinazohitajika(vitu2, MZ, "Kiswahili", kashe)] == ["Salama sana"]


def test_podcast_inaunganisha_wazungumzaji_na_rekodi_na_ratiba():
    hati = "Mwenyeji: Habari\n[rekodi: Utangulizi]\nMgeni: Salama\n[pumziko: 2]\nMwenyeji: Kwaheri"
    hali = {}
    sp.ongeza_rekodi(hali, "Utangulizi", wav_ya(np.concatenate([np.zeros(R // 4, np.float32), sine(300, 1.0, 0.05)])))
    vitu, makosa = sp.changanua_hati(hati, MZ, list(hali))
    assert not makosa
    kashe = {sp.funguo_la_mstari("Kiswahili", v["maandishi"], MZ[v["mzungumzaji"]]): wav_ya(sine(180 if v["mzungumzaji"] == "Mwenyeji" else 330, 1.0, 0.05))
             for v in vitu if v["aina"] == "hotuba"}
    p = sp.jenga_podcast(vitu, MZ, "Kiswahili", kashe, hali, pumziko_msingi=0.5)
    a, r = sp.soma_wav(p["wav"])
    assert r == R and p["muda"] == round(a.size / R, 1)
    assert 5.5 < p["muda"] < 8.5                                           # ~4 sekunde za sauti + pumziko 0.5+0.5+2
    assert [x["lebo"] for x in p["ratiba"]] == ["Mwenyeji: Habari", "[Rekodi: Utangulizi]", "Mgeni: Salama", "Mwenyeji: Kwaheri"]
    assert all(x["mwisho"] > x["mwanzo"] for x in p["ratiba"]) and p["ratiba"] == sorted(p["ratiba"], key=lambda x: x["mwanzo"])
    assert p["maandishi_ya_ratiba"].startswith("[00:00:00] Mwenyeji: Habari")
    assert float(np.max(np.abs(a))) <= sp.KILELE_JUU + 1e-3
    # sauti ya mwenyeji (180 Hz) na ya mgeni (330 Hz) zote zipo kwenye mchanganyiko
    spec = np.abs(np.fft.rfft(a)); f = np.fft.rfftfreq(a.size, 1 / R)
    assert spec[(abs(f - 180) < 5)].max() > spec.max() * 0.1 and spec[(abs(f - 330) < 5)].max() > spec.max() * 0.1


def test_wazungumzaji_wa_sauti_tofauti_wanasawazishwa_kiwango():
    kimya_kidogo = wav_ya(sine(200, 1.0, 0.02))
    kubwa = wav_ya(sine(200, 1.0, 0.4))
    a1 = sp.linganisha_kiwango(sp.soma_wav(kimya_kidogo)[0])
    a2 = sp.linganisha_kiwango(sp.soma_wav(kubwa)[0])
    assert abs(sp._db(sp._rms(a1)) - sp._db(sp._rms(a2))) < 1.0


def test_pumziko_la_mwanzo_na_hati_tupu():
    vitu, _ = sp.changanua_hati("[pumziko: 2]\nMwenyeji: Habari", MZ)
    kashe = {sp.funguo_la_mstari("Kiswahili", "Habari", MZ["Mwenyeji"]): wav_ya(sine(1.0))}
    p = sp.jenga_podcast(vitu, MZ, "Kiswahili", {k: wav_ya(sine()) for k in kashe}, {})
    assert p["ratiba"][0]["mwanzo"] >= 2.0
    with pytest.raises(ValueError):
        sp.jenga_podcast([], MZ, "Kiswahili", {}, {})


# ---------------------------------------------------------------- Kiolesura (Streamlit AppTest)

class UbongoBandia:
    injini_ya_sauti = "bandia"

    def __init__(self, kosa_kwa=None):
        self.simu, self.kosa_kwa = [], kosa_kwa

    def zindua_jifunze_lugha_audio(self, maandishi, lugha="Kiswahili", lahaja=None, sauti="Kore", kasi="Kawaida", mtindo=None):
        self.simu.append({"maandishi": maandishi, "lugha": lugha, "sauti": sauti, "lahaja": lahaja, "kasi": kasi, "mtindo": mtindo})
        if self.kosa_kwa and self.kosa_kwa in maandishi:
            raise RuntimeError("injini imeshindwa")
        return wav_ya(sine(150 + 40 * len(self.simu), 0.6, 0.05))


def _app():
    import builtins, os, sys
    sys.path.insert(0, os.environ["KIINI_YA_JARIBIO"])
    import streamlit as st
    import studio_ya_podcast as s

    class Salio:
        @staticmethod
        def ruhusu(n=1):
            if st.session_state.get("salio_baki", 1000) >= max(1, n):
                return True
            st.warning("Salio halitoshi")
            return False

        @staticmethod
        def ongeza(n):
            st.session_state["salio_baki"] = st.session_state.get("salio_baki", 1000) - n

    s.onyesha(builtins._UBONGO_YA_JARIBIO, ["Kiswahili", "Kiingereza (English)"],
              lambda l: ["Sanifu (Tanzania)", "Kenya (Nairobi)"] if l == "Kiswahili" else [],
              ["Kore", "Puck", "Charon", "Aoede"], ["Polepole", "Kawaida"], {"Kawaida": None, "Mwalimu": "a patient teacher"},
              {"Kore": "k", "Puck": "m", "Charon": "m", "Aoede": "k"},
              lambda t: len((t or "").split()), Salio, ni_premium=bool(int(os.environ.get("NI_PREMIUM", "0"))),
              onyesha_hitilafu=lambda c, e: st.error(f"HITILAFU:{c}"))


def _endesha(ubongo, premium=False):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    import builtins
    builtins._UBONGO_YA_JARIBIO = ubongo
    os.environ["KIINI_YA_JARIBIO"] = KIINI
    os.environ["NI_PREMIUM"] = "1" if premium else "0"
    return st_testing.AppTest.from_function(_app, default_timeout=60).run()


HATI = "Mwenyeji: Karibuni sote kwenye kipindi.\nMgeni: Asante sana kwa kunikaribisha.\nMwenyeji: Tuanze sasa."


def test_wazungumzaji_wawili_kila_mmoja_na_sauti_yake_na_kashe_inafanya_kazi():
    ub = UbongoBandia()
    at = _endesha(ub)
    assert not at.exception, at.exception
    at.selectbox(key="pod_sauti_0").select("Kore")
    at.selectbox(key="pod_sauti_1").select("Charon")
    at.selectbox(key="pod_mtindo_1").select("Mwalimu")
    at.text_area(key="pod_hati").set_value(HATI).run()
    assert not at.exception and not list(at.error)
    at.button(key="pod_btn").click().run()
    assert not at.exception, at.exception
    sauti_kwa_maandishi = {s["maandishi"]: (s["sauti"], s["mtindo"]) for s in ub.simu}
    assert sauti_kwa_maandishi["Karibuni sote kwenye kipindi."] == ("Kore", None)
    assert sauti_kwa_maandishi["Asante sana kwa kunikaribisha."] == ("Charon", "a patient teacher")
    assert len(ub.simu) == 3 and at.session_state["salio_baki"] == 1000 - 10          # maneno 4 + 4 + 2 yamekatwa mara moja
    assert list(at.success) and len(at.get("audio")) == 1
    # kurekebisha mstari mmoja tu: ni mstari mmoja unaotengenezwa upya na salio linakatwa kwa mstari huo tu
    at.text_area(key="pod_hati").set_value(HATI.replace("Tuanze sasa.", "Tuanze sasa hivi.")).run()
    at.button(key="pod_btn").click().run()
    assert len(ub.simu) == 4 and ub.simu[-1]["maandishi"] == "Tuanze sasa hivi."
    assert at.session_state["salio_baki"] == 1000 - 10 - 3


def test_makosa_ya_hati_yanaonyeshwa_na_kitufe_hakionekani():
    at = _endesha(UbongoBandia())
    at.text_area(key="pod_hati").set_value("Mwenyeji: Habari\nMwengine: Kosa").run()
    assert any("Mstari 2" in e.value for e in at.error)
    assert len([b for b in at.button if b.key == "pod_btn"]) == 0


def test_mstari_ukishindwa_hakuna_podcast_na_salio_la_mstari_ulioshindwa_halikatwi():
    ub = UbongoBandia(kosa_kwa="Asante")
    at = _endesha(ub)
    at.text_area(key="pod_hati").set_value(HATI).run()
    at.button(key="pod_btn").click().run()
    assert any("Asante" in w.value for w in at.warning)
    assert len(at.get("audio")) == 0
    assert at.session_state["salio_baki"] == 1000 - 6                  # maneno 4 ("Karibuni sote kwenye kipindi.") + 2 ("Tuanze sasa."); mstari ulioshindwa haukatwi


def test_kuchagua_wazungumzaji_wanne_na_majina_yanayorudiwa_yanakataliwa():
    at = _endesha(UbongoBandia())
    at.number_input(key="pod_idadi").set_value(4).run()
    assert not at.exception and len([s for s in at.selectbox if s.key.startswith("pod_sauti_")]) == 4
    at.text_input(key="pod_jina_1").set_value("mwenyeji").run()
    assert any("kipekee" in e.value for e in at.error)


def test_mtumiaji_wa_bure_hapakui_na_wa_malipo_anapakua():
    bure = _endesha(UbongoBandia())
    bure.text_area(key="pod_hati").set_value(HATI).run()
    bure.button(key="pod_btn").click().run()
    assert len(bure.get("download_button")) == 0
    lipia = _endesha(UbongoBandia(), premium=True)
    lipia.text_area(key="pod_hati").set_value(HATI).run()
    lipia.button(key="pod_btn").click().run()
    assert len(lipia.get("download_button")) == 2
