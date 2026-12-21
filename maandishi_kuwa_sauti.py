"""maandishi_kuwa_sauti.py - Mtumiaji anaandika maneno, mfumo unayageuza kuwa sauti (kichupo cha Sauti).

Inatumia injini iliyopo: CerebralCortex.zindua_jifunze_lugha_audio (Azure -> Gemini -> akiba), kwa hiyo
lugha, lahaja, sauti 8, kasi 3 na mtindo ni zile zile za "Sikiliza tafsiri". Hakuna injini mpya.

Matumizi kwenye app.py (ndani ya kichupo kipya cha menyu ya Sauti):
    import maandishi_kuwa_sauti
    t_imla, t_youtube, t_tts, t_jifunze = str_platform.tabs([..., maandishi_kuwa_sauti.jina_la_kichupo(), ...])
    with t_tts:
        maandishi_kuwa_sauti.onyesha(ubongo, list(MISIMBO_YA_IMLA.keys()), orodha_ya_lahaja, SAUTI_ZA_GEMINI,
                                     list(KASI_ZA_SAUTI.keys()), KIKOMO_CHA_HERUFI, hesabu_maneno, salio_la_bure,
                                     ni_premium, onyesha_hitilafu)

Salio: maneno yanakatwa mara moja tu, na tu sauti ikifanikiwa kutengenezwa (kama "Sikiliza tafsiri").
"""
import io
import re
import unicodedata
import wave

# true = kila mtu apakue sauti (WAV); false = wanaolipia pekee (sauti ya bure inasikilizwa tu)
PAKUA_KWA_WOTE = False
UPEO_WA_FAILI = 40

# (jina la kuonyeshwa, mtindo kwa Gemini TTS). None = sauti ya kawaida. Azure na OpenAI hazitumii mtindo.
STAILI = {
    "Kawaida": None,
    "Changamfu": "warm, friendly and welcoming",
    "Mtangazaji": "a clear, steady news announcer",
    "Mwalimu": "a patient, encouraging teacher",
    "Msimulizi wa hadithi": "an expressive storyteller with natural pauses",
    "Utulivu": "calm, soft and soothing",
}

_MANENO = {
    "sw": {
        "kichupo": "\U0001F5E3\uFE0F Maandishi kuwa Sauti",
        "maelezo": "Andika au bandika maneno, kisha mfumo uyageuze kuwa sauti. Chagua lugha, lahaja, sauti, kasi na mtindo.",
        "lugha": "Lugha ya sauti", "lahaja": "Lahaja", "sauti": "Sauti", "kasi": "Kasi", "mtindo": "Mtindo",
        "maandishi": "Maneno ya kusomwa", "weka": "Andika au bandika maneno hapa...",
        "tengeneza": "\U0001F50A Tengeneza sauti", "inatengeneza": "Inatengeneza sauti...",
        "imekatwa": "Maandishi yamezidi kikomo: yaliyosomwa ni herufi {n} za kwanza.",
        "hakuna": "Sauti haikuweza kutengenezwa. Jaribu tena au punguza maneno.",
        "tayari": "Sauti iko tayari.", "pakua": "\u2B07\uFE0F Pakua sauti (WAV)",
        "pakua_malipo": "Kupakua sauti ni kwa watumiaji wanaolipia. Unaweza kuisikiliza hapa.",
        "urefu": "Urefu: sekunde {s}", "hesabu": "Herufi {h}/{k} \u00b7 maneno {m}",
        "kosa": "kuzalisha sauti kutoka kwenye maandishi",
    },
    "en": {
        "kichupo": "\U0001F5E3\uFE0F Text to Speech",
        "maelezo": "Type or paste text and the system turns it into speech. Choose language, dialect, voice, speed and style.",
        "lugha": "Voice language", "lahaja": "Dialect", "sauti": "Voice", "kasi": "Speed", "mtindo": "Style",
        "maandishi": "Text to read aloud", "weka": "Type or paste your text here...",
        "tengeneza": "\U0001F50A Generate speech", "inatengeneza": "Generating speech...",
        "imekatwa": "The text is over the limit: only the first {n} characters were read.",
        "hakuna": "Speech could not be generated. Try again or shorten the text.",
        "tayari": "Your audio is ready.", "pakua": "\u2B07\uFE0F Download audio (WAV)",
        "pakua_malipo": "Downloading audio is for paying users. You can listen to it here.",
        "urefu": "Length: {s} seconds", "hesabu": "Characters {h}/{k} \u00b7 words {m}",
        "kosa": "generating speech from text",
    },
}


def _lugha_ya_ui():
    try:
        import i18n
        return "sw" if str(i18n.current_lang()).lower().startswith("sw") else "en"
    except Exception:
        return "sw"


def L(ufunguo, **kw):
    m = _MANENO[_lugha_ya_ui()].get(ufunguo) or _MANENO["sw"][ufunguo]
    return m.format(**kw) if kw else m


def jina_la_kichupo():
    return L("kichupo")


# ---------------------------------------------------------------- Kazi safi (zinajaribiwa bila Streamlit)

def kata_maandishi(t, kikomo):
    """(maandishi yaliyokatwa, imekatwa?). Hupunguza nafasi zilizozidi mwanzo/mwisho; haigusi maneno ya katikati."""
    t = (t or "").strip()
    return (t[:kikomo], True) if len(t) > kikomo else (t, False)


def jina_la_faili(maandishi, lugha):
    """Jina salama la faili, mf. 'sauti_kiswahili_habari-za-asubuhi.wav'."""
    def slug(x, n):
        x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode("ascii").lower()
        return re.sub(r"[^a-z0-9]+", "-", x).strip("-")[:n]
    sehemu = [p for p in (slug(str(lugha).split("(")[0], 12), slug(" ".join((maandishi or "").split()[:4]), 28)) if p]
    return "_".join(["sauti"] + sehemu)[:UPEO_WA_FAILI + 20] + ".wav"


def urefu_wa_sekunde(wav):
    """Urefu wa sauti ya WAV kwa sekunde, au None kama si WAV halali."""
    try:
        with wave.open(io.BytesIO(wav)) as w:
            return round(w.getnframes() / float(w.getframerate()), 1)
    except Exception:
        return None


def mtindo_wa(jina):
    return STAILI.get(jina)


# ---------------------------------------------------------------- Kiolesura

def onyesha(ubongo, orodha_ya_lugha, orodha_ya_lahaja, orodha_ya_sauti, orodha_ya_kasi, kikomo_herufi,
            hesabu_maneno, salio_la_bure, ni_premium=False, onyesha_hitilafu=None, ufunguo="tts"):
    import streamlit as st

    st.caption(L("maelezo"))
    k = lambda x: f"{ufunguo}_{x}"
    lugha = st.selectbox(L("lugha"), orodha_ya_lugha, key=k("lugha"))
    lahaja_orodha = orodha_ya_lahaja(lugha) or []
    lahaja = st.selectbox(L("lahaja"), lahaja_orodha, key=f"{k('lahaja')}_{lugha}") if len(lahaja_orodha) > 1 else None
    c1, c2, c3 = st.columns(3)
    sauti = c1.selectbox(L("sauti"), orodha_ya_sauti, key=k("sauti"))
    kasi = c2.selectbox(L("kasi"), orodha_ya_kasi, index=min(1, len(orodha_ya_kasi) - 1), key=k("kasi"))
    staili = c3.selectbox(L("mtindo"), list(STAILI), key=k("mtindo"))

    maandishi = st.text_area(L("maandishi"), height=200, max_chars=kikomo_herufi, placeholder=L("weka"), key=k("maandishi"))
    maneno = hesabu_maneno(maandishi)
    st.caption(L("hesabu", h=len(maandishi or ""), k=kikomo_herufi, m=maneno))

    if st.button(L("tengeneza"), key=k("btn"), type="primary", disabled=not (maandishi or "").strip()):
        t, imekatwa = kata_maandishi(maandishi, kikomo_herufi)
        n = hesabu_maneno(t)
        if salio_la_bure.ruhusu(n):
            with st.spinner(L("inatengeneza")):
                try:
                    wav = ubongo.zindua_jifunze_lugha_audio(t, lugha, lahaja=lahaja, sauti=sauti, kasi=kasi, mtindo=mtindo_wa(staili))
                except Exception as e:
                    wav = None
                    if onyesha_hitilafu:
                        onyesha_hitilafu(L("kosa"), e)
            if wav:
                salio_la_bure.ongeza(n)
                st.session_state[k("matokeo")] = {"wav": wav, "maandishi": t, "lugha": lugha, "imekatwa": imekatwa,
                                                  "injini": getattr(ubongo, "injini_ya_sauti", None)}
            else:
                st.session_state.pop(k("matokeo"), None)
                st.warning(L("hakuna"))

    r = st.session_state.get(k("matokeo"))
    if not r:
        return None
    st.success(L("tayari"))
    if r["imekatwa"]:
        st.caption(L("imekatwa", n=len(r["maandishi"])))
    st.audio(r["wav"], format="audio/wav")
    s = urefu_wa_sekunde(r["wav"])
    if s is not None:
        st.caption(L("urefu", s=s))
    if PAKUA_KWA_WOTE or ni_premium:
        st.download_button(L("pakua"), r["wav"], file_name=jina_la_faili(r["maandishi"], r["lugha"]),
                           mime="audio/wav", key=k("pakua"))
    else:
        st.caption(L("pakua_malipo"))
    return r["wav"]
