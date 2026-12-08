"""
Roboti wa Sauti wa Kufundisha Lugha (Voice Tutor) v3 - moduli ya Streamlit.

Mzunguko wa mazungumzo:
    1. Unaongea kwenye kipaza sauti (au unaandika)
    2. Sauti inageuzwa maandishi (Speech-to-Text)
    3. Mwalimu (AI) anajibu kwa lugha unayojifunza, anasahihisha makosa yako,
       anakupa tafsiri, maneno mapya na swali la kuendeleza mazungumzo
    4. Anachosema mwalimu (lugha moja tu, kwa matamshi mazuri) kinachezwa lenyewe

Mambo mapya katika v3:
    - Lugha 14: Kiswahili, Kiingereza, Kifaransa, Kiarabu, Kichina, Kihispania, Kijerumani, Kireno,
      Kizulu, Setswana, Kinyarwanda, Kiganda, Lingala, Kichewa
    - "Lugha ya maelezo": sahihisho, tafsiri, ushauri wa matamshi na muhtasari vinaandikwa kwa lugha
      unayochagua (awali ilikuwa Kiswahili tu, au Kiingereza ukijifunza Kiswahili)
    - Lugha zenye data chache (Kizulu, Setswana, Kinyarwanda, Kiganda, Lingala, Kichewa) zinaonyeshwa
      kama "majaribio", na mwalimu anaagizwa kutumia maneno rahisi na yenye uhakika tu

Mambo yaliyokuwepo katika v2:
    - Mandhari za mazungumzo: mgahawa, dukani, hospitali, uwanja wa ndege, mahojiano...
    - Sahihisho na somo fupi la kosa lako linaonekana (halisomwi kwa sauti)
    - Tafsiri ya kila jibu la mwalimu (unaweza kuzima)
    - "Nilichosikia": unaona kipaza sauti kimeelewa nini (kipimo cha matamshi yako)
    - Orodha ya maneno mapya, kusikiliza tena kila jibu
    - "Maliza somo": muhtasari wa somo, na kupakua mazungumzo
    - Vichwa vya kuunganisha na mfumo wa salio la maneno (allow_turn, usage_hook)

Mahitaji:
    pip install -U streamlit google-genai      (Streamlit 1.41 au zaidi)
    Ufunguo wa Gemini kwenye Streamlit Secrets: GEMINI_API_KEY (au GOOGLE_API_KEY),
    au pitisha moja kwa moja: render_voice_tutor(api_key="...")
    Hakuna OpenAI inayohitajika.

Muunganisho na app kubwa: gemini_client, text_model, chat_fn(system, user)->JSON str,
    transcribe_fn(wav_bytes, lugha)->str, speak_fn, voices, paces, languages

Matumizi:
    from voice_tutor import render_voice_tutor
    render_voice_tutor()

Kuunganisha na injini yako ya sauti, au salio la maneno:
    render_voice_tutor(
        speak_fn=kazi_yako_ya_tts,    # (text, language_name, voice, pace) -> bytes ya WAV au mp3
        allow_turn=lambda: salio() > 0,            # inarudisha True/False kabla ya kila zamu
        usage_hook=lambda user_text, reply: kata_maneno(user_text, reply),
    )
"""

import io
import json
import os
import re
import time
import wave

import streamlit as st
from google import genai
from google.genai import types

# ---------------------------------------------------------------- Mipangilio
def _setting(name, default):
    """Soma mpangilio kutoka Streamlit Secrets, kisha environment variable, kisha default."""
    try:
        v = st.secrets.get(name)
        if v:
            return str(v)
    except Exception:  # noqa: BLE001
        pass
    return os.getenv(name) or default


# Majina ya modeli yanaweza kubadilishwa kwenye Secrets bila kugusa msimbo
DEFAULT_TEXT_MODEL = "gemini-flash-latest"
_TEXT_OVERRIDE = _setting("VT_TEXT_MODEL", "")     # ukiweka kwenye Secrets, inashinda kila kitu
_STT_OVERRIDE = _setting("VT_STT_MODEL", "")
TTS_MODEL = _setting("VT_TTS_MODEL", "gemini-3.1-flash-tts-preview")


def _text_model():
    """Modeli ya maandishi: Secret VT_TEXT_MODEL, kisha ile ya app mwenyeji (text_model=), kisha chaguo-msingi."""
    return _TEXT_OVERRIDE or st.session_state.get("vt_text_model") or DEFAULT_TEXT_MODEL


def _stt_model():
    return _STT_OVERRIDE or _text_model()


VOICES = ["Kore", "Puck", "Zephyr", "Charon", "Leda", "Aoede", "Fenrir", "Orus", "Callirrhoe", "Achird"]
KEEP_AUDIO_LAST = 6      # sauti za majibu ya hivi karibuni tu ndizo zinabaki kwenye kumbukumbu
HISTORY_WINDOW = 12      # ujumbe wa mwisho unaotumwa kwa AI

# Jina la lugha kwa Kiswahili -> jina la Kiingereza (kwa maelekezo ya AI).
# Majina ya funguo lazima yalingane na yale yanayopitishwa kutoka app.py (languages=...).
LANGS = {
    "Kiingereza": "English",
    "Kiswahili": "Swahili",
    "Kifaransa": "French",
    "Kiarabu": "Arabic",
    "Kichina": "Mandarin Chinese",
    "Kihispania": "Spanish",
    "Kijerumani": "German",
    "Kireno": "Portuguese",
    "Kizulu (isiZulu)": "isiZulu (Zulu)",
    "Setswana (Botswana)": "Setswana (Tswana)",
    "Kinyarwanda": "Kinyarwanda",
    "Kiganda (Luganda)": "Luganda",
    "Lingala": "Lingala",
    "Kichewa": "Chichewa (Nyanja)",
}

# Lugha ambazo AI inaweza kuandikia maelezo vizuri (sahihisho, tafsiri, ushauri, muhtasari)
LUGHA_ZA_MAELEZO = ["Kiswahili", "Kiingereza", "Kifaransa", "Kiarabu", "Kichina",
                    "Kihispania", "Kijerumani", "Kireno"]

# Lugha zenye data chache: AI inaweza kukosea zaidi, kwa hiyo tunaonya na kuagiza maneno rahisi
LUGHA_ZA_MAJARIBIO = {"Kizulu (isiZulu)", "Setswana (Botswana)", "Kinyarwanda",
                      "Kiganda (Luganda)", "Lingala", "Kichewa"}

LEVELS = {
    "Mwanzo": "beginner (very simple words, very short sentences)",
    "Kati": "intermediate (everyday vocabulary, normal sentences)",
    "Juu": "advanced (natural speech, richer vocabulary and idioms)",
}

SCENARIOS = {
    "Mazungumzo huru": "Free everyday conversation. Pick friendly topics such as family, food, work and hobbies.",
    "Kujitambulisha": "Role-play meeting someone new: names, where they are from, jobs, family.",
    "Mgahawa": "Role-play: you are a waiter or waitress; the learner is a customer ordering food and paying.",
    "Dukani au sokoni": "Role-play: you are a shopkeeper; the learner buys items, asks prices and bargains politely.",
    "Hospitali": "Role-play: you are a nurse at a clinic; the learner describes simple symptoms. Keep it calm, simple, and give no real medical advice.",
    "Uwanja wa ndege na safari": "Role-play: airport check-in, asking for directions, booking a hotel.",
    "Mahojiano ya kazi": "Role-play: you are an interviewer asking simple job interview questions.",
}

PACE = {
    "Polepole": "Speak slowly and very clearly, like a patient teacher.",
    "Kawaida": "Speak at a natural, relaxed pace.",
    "Haraka": "Speak at a brisk, natural native pace.",
}


# ---------------------------------------------------------------- Huduma za AI
def _find_key(explicit=None):
    if explicit:
        return explicit
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_KEY"):
        v = _setting(name, "")
        if v:
            return v
    return ""


@st.cache_resource
def _client_for(key: str):
    return genai.Client(api_key=key)


def _client():
    shared = st.session_state.get("vt_gemini_client")
    if shared is not None:
        return shared
    key = _find_key(st.session_state.get("vt_api_key"))
    if not key:
        raise RuntimeError("Ufunguo wa Gemini haupo. Weka GEMINI_API_KEY kwenye Streamlit Secrets.")
    return _client_for(key)


def _retry(fn, tries=2, wait=0.8):
    """Jaribu tena mara moja kama mtandao au API imekwama kwa muda mfupi."""
    last = None
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            last = e
            if i < tries - 1:
                time.sleep(wait)
    raise last


def _native_of(target_name: str, native_name: str = None) -> str:
    """Lugha ya maelezo (sahihisho, tafsiri, ushauri, muhtasari), kwa jina la Kiingereza.
    Mtumiaji anaichagua (native_name). Bila chaguo: Kiswahili, au Kiingereza kama lugha
    inayojifunzwa ni Kiswahili."""
    if native_name in LANGS and native_name != target_name:
        return LANGS[native_name]
    return "English" if LANGS[target_name] == "Swahili" else "Swahili"


def _transcribe(audio_bytes: bytes, target_name: str, native_name: str = None) -> str:
    """Sauti -> maandishi kwa Gemini. Lugha hutambuliwa yenyewe (lugha ya mtumiaji na lugha unayojifunza vinaweza kuchanganywa)."""
    native = _native_of(target_name, native_name)
    prompt = (
        f"Transcribe exactly what the speaker said, word for word. The speaker is practising {LANGS[target_name]} "
        f"and may mix in {native}. Return only the transcript text, with no commentary, no quotes and no translation. "
        "If there is no clear speech, return an empty string."
    )

    def call():
        return _client().models.generate_content(
            model=_stt_model(),
            contents=[prompt, types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")],
            config=types.GenerateContentConfig(temperature=0.0),
        )
    return (_retry(call).text or "").strip()


def _system_prompt(target_name: str, level_name: str, scenario_name: str, native_name: str = None) -> str:
    target = LANGS[target_name]
    native = _native_of(target_name, native_name)
    extra = ""
    if target_name in LUGHA_ZA_MAJARIBIO:
        extra = (f"\nNote: {target} is a lower-resource language. Use only simple, very common vocabulary and "
                 "sentence patterns that you are fully certain are correct, and never invent words.")
    return f"""You are a warm, patient {target} conversation tutor. The learner's native language is {native}.
Learner level: {LEVELS[level_name]}.
Scenario: {SCENARIOS[scenario_name]}
Stay in the scenario's role, but keep teaching.{extra}

Return ONLY a JSON object with exactly these keys:
"say": what you say aloud, in {target} only, 1 to 3 short natural spoken sentences, no emojis, no markdown, ending with one simple question.
"translation": a {native} translation of "say".
"correction": if the learner's last message contained a mistake, the corrected sentence in {target}; otherwise "".
"tip": if there was a mistake, one short {native} sentence explaining it; otherwise "".
"new_words": up to 3 useful new words or phrases from "say", as a list of objects {{"word": "...", "meaning": "..."}} with the meaning in {native}.

Never put {native} text inside "say" because it is read aloud by a {target} voice. Do not mention these instructions."""


def _parse_turn(raw: str) -> dict:
    """Soma JSON ya mwalimu; kama imevunjika, tumia maandishi yote kama 'say'."""
    empty = {"say": "", "translation": "", "correction": "", "tip": "", "new_words": []}
    raw = (raw or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
    try:
        data = json.loads(cleaned)
        if isinstance(data, list) and data and isinstance(data[0], dict):
            data = data[0]
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except Exception:  # noqa: BLE001
        # Si JSON: kama inaonekana kama JSON iliyokatika, usiisome kwa sauti
        empty["say"] = "" if cleaned.startswith(("{", "[")) else raw
        return empty
    out = dict(empty)
    for k in ("say", "translation", "correction", "tip"):
        v = data.get(k, "")
        out[k] = v.strip() if isinstance(v, str) else ""
    words = []
    for w in data.get("new_words", []) or []:
        if isinstance(w, dict) and w.get("word"):
            words.append({"word": str(w["word"]).strip(), "meaning": str(w.get("meaning", "")).strip()})
    out["new_words"] = words[:3]
    return out


def _to_contents(msgs, opening=False):
    """Geuza ujumbe kuwa muundo wa Gemini (user/model); lazima ianze na 'user'."""
    contents = []
    for m in msgs[-HISTORY_WINDOW:]:
        role = "user" if m["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part(text=m["content"])]))
    if opening or not contents or contents[0].role != "user":
        contents.insert(0, types.Content(role="user", parts=[types.Part(text="(Start the lesson: greet me warmly and ask one simple first question.)")]))
    return contents


def _flatten(msgs, opening=False) -> str:
    """Mazungumzo kama ujumbe mmoja, kwa injini zinazopokea 'mfumo + mtumiaji' tu (mfano CerebralCortex.piga_json)."""
    if opening or not msgs:
        return "(Start the lesson: greet me warmly and ask one simple first question.)"
    lines = [f"{'Learner' if m['role'] == 'user' else 'Tutor'}: {m['content']}" for m in msgs[-HISTORY_WINDOW:]]
    return ("Conversation so far (oldest first):\n" + "\n".join(lines) +
            "\n\nReply now to the learner's last message, following the JSON format.")


def _tutor_turn(msgs, target_name, level_name, scenario_name, opening=False, chat_fn=None,
                native_name=None) -> dict:
    system = _system_prompt(target_name, level_name, scenario_name, native_name)
    if chat_fn is not None:
        raw = chat_fn(system, _flatten(msgs, opening=opening))
    else:
        contents = _to_contents(msgs, opening=opening)

        def call():
            return _client().models.generate_content(
                model=_text_model(),
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.7,
                    response_mime_type="application/json",
                ),
            )
        raw = _retry(call).text or ""
    turn = _parse_turn(raw)
    if not turn["say"]:
        raise ValueError("Mwalimu hakutoa jibu linalosomeka. Jaribu tena.")
    return turn


def _to_wav(data: bytes, mime: str = "") -> bytes:
    """Gemini TTS hurudisha WAV kamili au PCM ghafi (16-bit, mono). Hapa tunahakikisha ni WAV inayochezeka."""
    if data[:4] == b"RIFF":
        return data
    m = re.search(r"rate=(\d+)", mime or "")
    rate = int(m.group(1)) if m else 24000
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data)
    return buf.getvalue()


def _default_speak(text: str, language_name: str, voice: str, pace: str) -> bytes:
    """Maandishi -> sauti (WAV) kwa Gemini TTS. Badilisha na injini yako kupitia speak_fn."""
    accent = "Tanzanian Swahili" if LANGS[language_name] == "Swahili" else LANGS[language_name]
    style = {"Polepole": "slowly and clearly", "Haraka": "briskly"}.get(pace, "in a natural, relaxed way")

    def call():
        return _client().models.generate_content(
            model=TTS_MODEL,
            contents=f"Say {style} in {accent}: {text}",
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                    )
                ),
            ),
        )
    resp = _retry(call)
    part = resp.candidates[0].content.parts[0]
    return _to_wav(part.inline_data.data, getattr(part.inline_data, "mime_type", ""))


def _rate_pronunciation(audio_bytes: bytes, user_text: str, target_name: str, native_name: str = None) -> dict:
    """Gemini anasikiliza sauti halisi na kutoa alama ya matamshi (0-100) na ushauri mfupi."""
    native = _native_of(target_name, native_name)
    prompt = (
        f"A learner of {LANGS[target_name]} (native language: {native}) recorded this sentence. "
        f'Transcript: "{user_text}". Listen to the audio and rate the pronunciation clarity and naturalness. '
        'Return ONLY JSON: {"score": <integer 0-100>, "note": "<one short sentence in '
        f'{native} naming the one sound or word to practise, or praise if it was good>"}}'
    )

    def call():
        return _client().models.generate_content(
            model=_stt_model(),
            contents=[prompt, types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")],
            config=types.GenerateContentConfig(temperature=0.2, response_mime_type="application/json"),
        )
    try:
        data = json.loads(_retry(call).text or "{}")
        score = int(float(data.get("score")))
        return {"score": max(0, min(100, score)), "note": str(data.get("note", "")).strip()}
    except Exception:  # noqa: BLE001
        return {}


def _summarize(history, target_name, level_name, native_name=None) -> str:
    native = _native_of(target_name, native_name)
    transcript = "\n".join(
        f"{'Learner' if m['role'] == 'user' else 'Tutor'}: {m['content']}" for m in history
    )
    prompt = (
        f"Below is a {LANGS[target_name]} practice conversation with a {level_name} level learner "
        f"whose native language is {native}. Write a short lesson summary in {native}, under 150 words, "
        "plain text with short numbered points: 1) what went well, 2) the most important mistakes with "
        "corrections, 3) five phrases to practice, 4) one goal for next time.\n\n" + transcript
    )

    def call():
        return _client().models.generate_content(
            model=_text_model(),
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.4),
        )
    return (_retry(call).text or "").strip()


# ---------------------------------------------------------------- Vifaa vidogo
def _audio_format(b: bytes) -> str:
    if b[:4] == b"RIFF":
        return "audio/wav"
    if b[:3] == b"ID3" or b[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    return "audio/wav"


def _play(audio_bytes: bytes, autoplay: bool = False):
    fmt = _audio_format(audio_bytes)
    if autoplay:
        try:
            st.audio(audio_bytes, format=fmt, autoplay=True)
            return
        except TypeError:  # Streamlit ya zamani haina autoplay
            pass
    st.audio(audio_bytes, format=fmt)


def _transcript_text(history, vocab, summary) -> str:
    lines = ["MAZUNGUMZO YA SOMO", ""]
    for m in history:
        who = "Mimi" if m["role"] == "user" else "Mwalimu"
        lines.append(f"{who}: {m['content']}")
        ex = m.get("extra") or {}
        if ex.get("translation"):
            lines.append(f"   Tafsiri: {ex['translation']}")
        if ex.get("correction"):
            lines.append(f"   Sahihisho: {ex['correction']}")
        if ex.get("tip"):
            lines.append(f"   Somo: {ex['tip']}")
        pr = m.get("pron") or {}
        if pr.get("score") is not None:
            lines.append(f"   Matamshi: {pr['score']}/100 {pr.get('note', '')}".rstrip())
    if vocab:
        lines += ["", "MANENO MAPYA"]
        lines += [f"- {w}: {mn}" for w, mn in vocab.items()]
    if summary:
        lines += ["", "MUHTASARI", summary]
    return "\n".join(lines)


def _trim_old_audio(history):
    with_audio = [m for m in history if m.get("audio")]
    for m in with_audio[:-KEEP_AUDIO_LAST]:
        m["audio"] = None


# ---------------------------------------------------------------- Kiolesura
def render_voice_tutor(speak_fn=None, allow_turn=None, usage_hook=None, api_key=None,
                       gemini_client=None, voices=None, paces=None, languages=None,
                       text_model=None, chat_fn=None, transcribe_fn=None):
    speak = speak_fn or _default_speak
    ss = st.session_state
    if api_key:
        ss["vt_api_key"] = api_key
    if text_model:
        ss["vt_text_model"] = text_model
    if gemini_client is not None and hasattr(getattr(gemini_client, "models", None), "generate_content"):
        ss["vt_gemini_client"] = gemini_client
    ss.setdefault("vt_history", [])    # mazungumzo yote
    ss.setdefault("vt_vocab", {})      # maneno mapya
    ss.setdefault("vt_stats", {"turns": 0, "fixes": 0})
    ss.setdefault("vt_mic_n", 0)       # kubadilisha key ili kipaza sauti kijisafishe
    ss.setdefault("vt_autoplay", False)
    ss.setdefault("vt_summary", "")
    ss.setdefault("vt_error", "")

    lang_opts = [l for l in (languages or LANGS) if l in LANGS] or list(LANGS)
    voice_opts = list(voices or VOICES)
    pace_opts = list(paces or PACE)

    c1, c2, c3 = st.columns(3)
    target_name = c1.selectbox("Lugha unayojifunza", lang_opts, key="vt_lang")
    level_name = c2.selectbox("Kiwango", list(LEVELS), key="vt_level")
    scenario_name = c3.selectbox("Mandhari", list(SCENARIOS), key="vt_scenario")
    c4, c5, c6, c7 = st.columns(4)
    voice = c4.selectbox("Sauti", voice_opts, key="vt_voice")
    pace = c5.selectbox("Kasi", pace_opts, key="vt_pace")
    # Lugha ya maelezo (sahihisho, tafsiri, ushauri, muhtasari). Key hubadilika kila lugha
    # inayojifunzwa ikibadilika, ili chaguo-msingi lipangwe upya.
    native_opts = [l for l in LUGHA_ZA_MAELEZO if l != target_name]
    native_default = "Kiingereza" if target_name == "Kiswahili" else "Kiswahili"
    native_idx = native_opts.index(native_default) if native_default in native_opts else 0
    native_name = c6.selectbox("Lugha ya maelezo", native_opts, index=native_idx,
                               key=f"vt_native_{target_name}")
    show_tr = c7.toggle("Onyesha tafsiri", value=True, key="vt_show_tr")
    if target_name in LUGHA_ZA_MAJARIBIO:
        st.caption("Lugha hii iko kwenye majaribio: mwalimu wa AI anaweza kukosea zaidi kuliko kwenye "
                   "lugha kubwa. Tumia sahihisho kwa tahadhari.")
    rate_pron = st.toggle("Tathmini matamshi yangu (alama 0-100, inatumia ombi la ziada la AI)",
                          value=False, key="vt_pron")

    chat_box = st.container()

    if hasattr(st, "audio_input"):
        audio_in = st.audio_input(
            "Bonyeza kipaza sauti, ongea, kisha bonyeza kusimamisha",
            key=f"vt_mic_{ss.vt_mic_n}",
        )
    else:
        audio_in = None
        st.warning("Toleo la Streamlit ni la zamani, kipaza sauti hakipatikani. Unaweza kuandika.")
    with st.form("vt_text_form", clear_on_submit=True):
        typed = st.text_input("Au andika hapa kama huwezi kuongea")
        sent = st.form_submit_button("Tuma")

    b1, b2, b3 = st.columns(3)
    start = (not ss.vt_history) and b1.button("Anza mazungumzo", type="primary")
    finish = b2.button("Maliza somo") if len(ss.vt_history) >= 2 else False
    reset = b3.button("Anza upya") if ss.vt_history else False

    # ---- Anza upya
    if reset:
        for k in ("vt_history", "vt_vocab", "vt_stats", "vt_summary", "vt_error", "vt_autoplay"):
            ss.pop(k, None)
        ss.vt_mic_n += 1
        st.rerun()

    # ---- Maliza somo (muhtasari)
    if finish:
        try:
            with st.spinner("Natayarisha muhtasari wa somo..."):
                ss.vt_summary = _summarize(ss.vt_history, target_name, level_name, native_name)
        except Exception as e:  # noqa: BLE001
            ss.vt_error = f"Imeshindwa kutengeneza muhtasari: {e}"

    # ---- Zamu mpya ya mazungumzo
    user_text, opening, heard = None, False, False
    if start:
        opening = True
    elif audio_in is not None:
        heard = True
    elif sent and typed.strip():
        user_text = typed.strip()

    if opening or heard or user_text:
        if allow_turn is not None and not allow_turn():
            ss.vt_error = "Salio lako la maneno limeisha, huwezi kuendelea."
            ss.vt_mic_n += 1
            st.rerun()
        try:
            with st.status("Mwalimu anakusikiliza...", expanded=False) as status:
                pron = {}
                if heard:
                    wav = audio_in.getvalue()
                    if transcribe_fn is not None:
                        user_text = transcribe_fn(wav, target_name)
                    else:
                        user_text = _transcribe(wav, target_name, native_name)
                    if not user_text:
                        raise ValueError("Sikusikia vizuri. Jaribu tena karibu na kipaza sauti.")
                    if rate_pron:
                        status.update(label="Mwalimu anasikiliza matamshi...")
                        pron = _rate_pronunciation(wav, user_text, target_name, native_name)
                msgs = [{"role": m["role"], "content": m["content"]} for m in ss.vt_history]
                if user_text:
                    msgs.append({"role": "user", "content": user_text})
                status.update(label="Mwalimu anafikiria...")
                turn = _tutor_turn(msgs, target_name, level_name, scenario_name, opening=opening,
                                   chat_fn=chat_fn, native_name=native_name)
                status.update(label="Mwalimu anaongea...")
                audio = speak(turn["say"], target_name, voice, pace)
                status.update(label="Tayari", state="complete")

            if user_text:
                ss.vt_history.append({"role": "user", "content": user_text, "heard": heard, "pron": pron})
            ss.vt_history.append({
                "role": "assistant",
                "content": turn["say"],
                "audio": audio,
                "extra": {k: turn[k] for k in ("translation", "correction", "tip")},
            })
            for w in turn["new_words"]:
                ss.vt_vocab[w["word"]] = w["meaning"]
            ss.vt_stats["turns"] += 1 if user_text else 0
            ss.vt_stats["fixes"] += 1 if turn["correction"] else 0
            _trim_old_audio(ss.vt_history)
            if usage_hook is not None:
                usage_hook(user_text or "", turn["say"])
            ss.vt_summary = ""
            ss.vt_autoplay = True
        except Exception as e:  # noqa: BLE001
            ss.vt_error = str(e)
        ss.vt_mic_n += 1
        st.rerun()

    # ---- Kuonyesha mazungumzo
    with chat_box:
        if ss.vt_error:
            st.warning(ss.vt_error)
            ss.vt_error = ""
        if not ss.vt_history:
            st.info("Chagua lugha na mandhari, kisha bonyeza 'Anza mazungumzo'. Mwalimu atakusalimia kwa sauti.")
        last = len(ss.vt_history) - 1
        for i, m in enumerate(ss.vt_history):
            if m["role"] == "user":
                with st.chat_message("user"):
                    st.write(m["content"])
                    if m.get("heard"):
                        st.caption("Nilichosikia kutoka kwenye sauti yako. Kama si ulichosema, rudia kwa matamshi wazi zaidi.")
                    pr = m.get("pron") or {}
                    if pr.get("score") is not None:
                        st.caption(f"Matamshi: {pr['score']}/100. {pr.get('note', '')}")
            else:
                with st.chat_message("assistant"):
                    st.write(m["content"])
                    ex = m.get("extra") or {}
                    if ex.get("correction"):
                        st.info(f"Sahihisho: {ex['correction']}" + (f"\n\n{ex['tip']}" if ex.get("tip") else ""))
                    if show_tr and ex.get("translation"):
                        st.caption(f"Tafsiri: {ex['translation']}")
                    if m.get("audio"):
                        if i == last and ss.vt_autoplay:
                            _play(m["audio"], autoplay=True)
                            ss.vt_autoplay = False
                        else:
                            _play(m["audio"])

        if ss.vt_summary:
            st.success(ss.vt_summary)

    # ---- Takwimu, maneno mapya na kupakua
    if ss.vt_history:
        st.caption(
            f"Zamu zako: {ss.vt_stats['turns']}  |  Marekebisho: {ss.vt_stats['fixes']}  |  "
            f"Maneno mapya: {len(ss.vt_vocab)}"
        )
        if ss.vt_vocab:
            with st.expander(f"Maneno mapya ({len(ss.vt_vocab)})"):
                for w, mn in ss.vt_vocab.items():
                    st.write(f"**{w}**: {mn}")
        st.download_button(
            "Pakua mazungumzo",
            data=_transcript_text(ss.vt_history, ss.vt_vocab, ss.vt_summary),
            file_name="somo_la_lugha.txt",
            mime="text/plain",
        )


if __name__ == "__main__":
    st.set_page_config(page_title="Roboti wa Sauti", page_icon="🎙️")
    st.title("🎙️ Roboti wa Sauti: Jifunze Lugha")
    render_voice_tutor()
