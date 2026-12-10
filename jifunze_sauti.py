# jifunze_sauti.py — "Jifunze Lugha kwa Sauti" (AI Lingual Africa Sanifu)
# Njia kuu (B): Gemini inapokea sauti moja kwa moja -> JSON
# Kinga (C): kitufe "Nilikuwa nauliza swali" / "Nilikuwa nafanya mazoezi"
# Fallback: Groq Whisper + Llama (kwa lugha ambazo Whisper inazimudu)

import json
import re
import streamlit as st

LUGHA = ["Kiswahili", "English", "Français", "العربية", "中文", "Português",
         "isiZulu", "Setswana", "Kinyarwanda", "Luganda", "Lingala", "Chichewa"]

# Lugha ambazo Groq Whisper inazinakili kwa kiwango kinachokubalika
WHISPER_OK = {"Kiswahili", "English", "Français", "العربية", "中文", "Português", "Lingala"}

UWIANO = {
    "Mwanzo": "takriban 70% {l1} na 30% {l2}; sentensi fupi sana za {l2}",
    "Kati":   "takriban nusu kwa nusu; sentensi za kawaida za {l2}",
    "Juu":    "takriban 90% {l2}; tumia {l1} tu mwanafunzi akikwama au akiuliza",
}

GEMINI_MODEL = st.secrets.get("GEMINI_MODEL", "gemini-2.5-flash")
GROQ_STT = "whisper-large-v3"
GROQ_LLM = st.secrets.get("GROQ_MODEL", "llama-3.3-70b-versatile")


# ---------------------------------------------------------------- maagizo
def maagizo_ya_mfumo(l1, l2, kiwango, mandhari, tathmini, nia_lazimishwa=None):
    nia_kanuni = (
        f"Mwanafunzi amethibitisha kuwa nia yake ni '{nia_lazimishwa}'. Usiibahatishe."
        if nia_lazimishwa else
        f"Amua nia: akiongea zaidi {l1} au akiuliza maana/sarufi -> 'swali'; "
        f"akijaribu kuongea {l2} -> 'mazoezi'."
    )
    alama = (f'"alama_matamshi": namba 0-100 ya matamshi ya {l2} (au null kama ni swali),'
             if tathmini else '"alama_matamshi": null,')
    return f"""Wewe ni mwalimu mvumilivu wa {l2}. Mwanafunzi anaelewa {l1}.
Kiwango: {kiwango} ({UWIANO.get(kiwango, UWIANO['Mwanzo']).format(l1=l1, l2=l2)}).
Mandhari ya mazungumzo: {mandhari}.
Mwanafunzi anaweza kuongea {l1}, {l2}, au kuzichanganya.
{nia_kanuni}
- Nia 'swali': jibu maelezo kwa {l1}, kisha toa mfano mfupi kwa {l2}.
- Nia 'mazoezi': endeleza mazungumzo kwa {l2}; sahihisha makosa na ueleze sababu kwa {l1}.
- Maandishi yote ya {l2} yawe sahihi na ya asili; usibuni maneno.
Rudisha JSON TU, bila maelezo mengine:
{{"nakala": "maneno aliyosema mwanafunzi, neno kwa neno",
 "lugha_aliyotumia": "{l1}|{l2}|mchanganyiko",
 "nia": "swali|mazoezi",
 "jibu_l2": "sentensi za {l2} za kusemwa kwa sauti",
 "tafsiri_l1": "tafsiri ya jibu_l2 kwa {l1}",
 "maelezo_l1": "maelezo/masahihisho kwa {l1} (yanaweza kuwa tupu)",
 "masahihisho": [{{"kosa": "", "sahihi": "", "sababu_l1": ""}}],
 {alama}
 "swali_linalofuata_l2": "swali fupi la kuendeleza mazungumzo"}}"""


def historia_kwa_maandishi(historia, kikomo=6):
    mistari = []
    for z in historia[-kikomo:]:
        mistari.append(f"Mwanafunzi: {z.get('nakala', '')}")
        mistari.append(f"Mwalimu: {z.get('jibu_l2', '')}")
    return "\n".join(mistari) or "(mwanzo wa mazungumzo)"


def soma_json(maandishi):
    safi = re.sub(r"```(?:json)?|```", "", maandishi or "").strip()
    mwanzo, mwisho = safi.find("{"), safi.rfind("}")
    if mwanzo == -1 or mwisho == -1:
        raise ValueError("AI haikurudisha JSON")
    return json.loads(safi[mwanzo:mwisho + 1])


# ---------------------------------------------------------------- Gemini (njia kuu)
def uliza_gemini(maagizo, historia_txt, sauti=None, mime="audio/wav", maandishi=None):
    from google import genai
    from google.genai import types

    mteja = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    sehemu = [f"Historia ya karibuni:\n{historia_txt}\n\nUjumbe mpya wa mwanafunzi:"]
    if sauti:
        sehemu.append(types.Part.from_bytes(data=sauti, mime_type=mime))
    if maandishi:
        sehemu.append(maandishi)

    jibu = mteja.models.generate_content(
        model=GEMINI_MODEL,
        contents=sehemu,
        config=types.GenerateContentConfig(
            system_instruction=maagizo,
            response_mime_type="application/json",
            temperature=0.4,
        ),
    )
    return soma_json(jibu.text)


# ---------------------------------------------------------------- Groq (fallback)
def uliza_groq(maagizo, historia_txt, sauti=None, maandishi=None):
    from groq import Groq

    mteja = Groq(api_key=st.secrets["GROQ_API_KEY"])
    if sauti and not maandishi:
        stt = mteja.audio.transcriptions.create(
            file=("sauti.wav", sauti), model=GROQ_STT)
        maandishi = stt.text

    jibu = mteja.chat.completions.create(
        model=GROQ_LLM,
        temperature=0.4,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": maagizo},
            {"role": "user", "content":
                f"Historia ya karibuni:\n{historia_txt}\n\nUjumbe mpya wa mwanafunzi: {maandishi}"},
        ],
    )
    data = soma_json(jibu.choices[0].message.content)
    data.setdefault("nakala", maandishi)
    data["alama_matamshi"] = None  # haiwezekani bila sauti halisi
    return data


# ---------------------------------------------------------------- kazi kuu
def fundisha_kwa_sauti(l1, l2, kiwango, mandhari, tathmini=False,
                       sauti=None, mime="audio/wav", maandishi=None,
                       nia_lazimishwa=None, historia=None):
    """Inarudisha (data, chanzo) au inainua RuntimeError yenye ujumbe kwa mtumiaji."""
    historia_txt = historia_kwa_maandishi(historia or [])
    maagizo = maagizo_ya_mfumo(l1, l2, kiwango, mandhari, tathmini, nia_lazimishwa)

    try:
        return uliza_gemini(maagizo, historia_txt, sauti, mime, maandishi), "gemini"
    except Exception as kosa_gemini:
        whisper_inaweza = l1 in WHISPER_OK and l2 in WHISPER_OK
        if maandishi or whisper_inaweza:
            try:
                return uliza_groq(maagizo, historia_txt, sauti, maandishi), "groq"
            except Exception as kosa_groq:
                raise RuntimeError(f"Huduma haipatikani kwa sasa ({kosa_groq}).")
        raise RuntimeError(
            f"Kwa sasa sauti ya {l1}/{l2} haiwezi kunakiliwa kwa uhakika. "
            "Tafadhali andika ujumbe wako kwenye kisanduku cha 'Au andika hapa'."
        ) from kosa_gemini


# ---------------------------------------------------------------- UI
def ufunguo_wa_kipindi(l1, l2):
    return f"jifunze_historia::{l1}->{l2}"


def onyesha_jibu(data, onyesha_tafsiri, l1, l2, sauti_jina, kasi, tts_fn=None):
    nia = data.get("nia", "mazoezi")
    st.caption(f"🎧 Ulisema ({data.get('lugha_aliyotumia', '?')}): {data.get('nakala', '')}")

    if data.get("jibu_l2"):
        st.markdown(f"**🗣️ {data['jibu_l2']}**")
        if onyesha_tafsiri and data.get("tafsiri_l1"):
            st.markdown(f"_{data['tafsiri_l1']}_")
        if tts_fn:
            st.audio(tts_fn(data["jibu_l2"], l2, sauti_jina, kasi), autoplay=True)

    if data.get("maelezo_l1"):
        st.info(data["maelezo_l1"])
        if tts_fn and nia == "swali":
            st.audio(tts_fn(data["maelezo_l1"], l1, sauti_jina, "Kawaida"))

    for m in data.get("masahihisho") or []:
        if m.get("kosa"):
            st.markdown(f"❌ ~~{m['kosa']}~~ → ✅ **{m.get('sahihi', '')}** — {m.get('sababu_l1', '')}")

    if data.get("alama_matamshi") is not None:
        st.metric("Alama ya matamshi", f"{data['alama_matamshi']}/100")
    if data.get("swali_linalofuata_l2"):
        st.markdown(f"➡️ {data['swali_linalofuata_l2']}")


def ukurasa_jifunze(l1, l2, kiwango, mandhari, sauti_jina, kasi,
                    onyesha_tafsiri, tathmini, tts_fn=None):
    """Ita hii ndani ya tab ya 'Jifunze Lugha kwa Sauti'.
    tts_fn(maandishi, lugha, sauti, kasi) -> bytes za sauti (tumia TTS yako iliyopo)."""
    if l1 == l2:
        st.warning("Lugha yako na lugha unayojifunza haziwezi kuwa moja.")
        return

    ufunguo = ufunguo_wa_kipindi(l1, l2)
    historia = st.session_state.setdefault(ufunguo, [])

    rekodi = st.audio_input("Bonyeza kipaza sauti, ongea, kisha bonyeza kusimamisha",
                            key=f"rekodi::{ufunguo}")
    maandishi = st.text_input("Au andika hapa kama huwezi kuongea", key=f"andika::{ufunguo}")
    tuma = st.button("Tuma", key=f"tuma::{ufunguo}")

    ombi = None
    if rekodi is not None and st.session_state.get("rekodi_ya_mwisho") != rekodi.file_id:
        st.session_state["rekodi_ya_mwisho"] = rekodi.file_id
        ombi = {"sauti": rekodi.getvalue(), "mime": rekodi.type or "audio/wav"}
    elif tuma and maandishi.strip():
        ombi = {"maandishi": maandishi.strip()}

    if ombi:
        st.session_state["ombi_la_mwisho"] = ombi
        tekeleza(ombi, l1, l2, kiwango, mandhari, tathmini, historia)

    # ---- Kinga (C): mwanafunzi arekebishe nia iliyobahatishwa vibaya
    if historia and st.session_state.get("ombi_la_mwisho"):
        mwisho = historia[-1]
        onyesha_jibu(mwisho, onyesha_tafsiri, l1, l2, sauti_jina, kasi, tts_fn)
        nia_mbadala = "mazoezi" if mwisho.get("nia") == "swali" else "swali"
        lebo = "🎯 Nilikuwa nafanya mazoezi" if nia_mbadala == "mazoezi" else "❓ Nilikuwa nauliza swali"
        if st.button(lebo, key=f"rekebisha::{ufunguo}::{len(historia)}"):
            historia.pop()
            tekeleza(st.session_state["ombi_la_mwisho"], l1, l2, kiwango, mandhari,
                     tathmini, historia, nia_lazimishwa=nia_mbadala)
            st.rerun()


def tekeleza(ombi, l1, l2, kiwango, mandhari, tathmini, historia, nia_lazimishwa=None):
    with st.spinner("Mwalimu anasikiliza..."):
        try:
            data, chanzo = fundisha_kwa_sauti(
                l1, l2, kiwango, mandhari, tathmini,
                sauti=ombi.get("sauti"), mime=ombi.get("mime", "audio/wav"),
                maandishi=ombi.get("maandishi"),
                nia_lazimishwa=nia_lazimishwa, historia=historia,
            )
        except RuntimeError as e:
            st.error(str(e))
            return
    data["chanzo"] = chanzo
    historia.append(data)
    # Hapa ndipo pa kukata salio: tumia kizidishi cha L2 (si L1) kwenye pricing.py
