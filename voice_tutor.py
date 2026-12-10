"""
Roboti wa Sauti wa Kufundisha Lugha (Voice Tutor) v4 - moduli ya Streamlit.

Mzunguko wa mazungumzo:
    1. Unaongea kwenye kipaza sauti (au unaandika)
    2. Sauti inageuzwa maandishi (Speech-to-Text)
    3. Mwalimu (AI) anajibu kwa lugha unayojifunza, anasahihisha makosa yako,
       anakupa tafsiri, maneno mapya na swali la kuendeleza mazungumzo
    4. Anachosema mwalimu (lugha moja tu, kwa matamshi mazuri) kinachezwa lenyewe

Mambo mapya katika v4:
    - "Lugha yako": lugha unayoielewa. Unaitumia kuongea na kuuliza maswali, na mwalimu anaitumia
      kukujibu na kukueleza. Iko mstari wa kwanza, kando ya "Lugha unayojifunza", na sasa ina lugha zote 14.
    - Njia kuu: sauti yako inatumwa moja kwa moja kwa Gemini kwa ombi moja. Gemini inanakili,
      inatambua lugha uliyotumia na nia yako (swali au mazoezi), kisha inajibu.
      Hii inaondoa kosa la zamani: imla ililazimishwa kusikiliza lugha unayojifunza tu,
      kwa hiyo swali uliloliuliza kwa lugha yako lilinakiliwa vibaya.
    - Swali: mwalimu anakujibu kwa lugha yako (kwa maandishi na sauti), kisha anakupa mfano mfupi
      kwa lugha unayojifunza.
    - Kinga: kitufe "Nilikuwa nauliza swali" / "Nilikuwa nafanya mazoezi" kinarudia zamu ya mwisho
      kwa nia sahihi, pale Gemini inapobahatisha vibaya.
    - Akiba: Gemini ikishindwa, transcribe_fn + chat_fn (Gemini -> Groq -> OpenAI) zinatumika kama awali.
      Ukibonyeza "Nilikuwa nauliza swali", imla ya akiba inasikiliza lugha yako badala ya lugha unayojifunza.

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
INTENTS = ("question", "practice")


class _HakunaSauti(Exception):
    """Sauti haikuwa na maneno yanayoeleweka: mwanafunzi arudie (si sababu ya kutumia njia ya akiba)."""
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

# v4: lugha zote 14 zinaweza kuwa "Lugha yako". Lugha za majaribio zinaonyeshwa onyo.
LUGHA_ZA_MAELEZO = list(LANGS)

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


def _system_prompt(target_name: str, level_name: str, scenario_name: str, native_name: str = None,
                   forced_intent: str = None, from_audio: bool = False, rate_pron: bool = False) -> str:
    target = LANGS[target_name]
    native = _native_of(target_name, native_name)
    extra = ""
    if target_name in LUGHA_ZA_MAJARIBIO:
        extra += (f"\nNote: {target} is a lower-resource language. Use only simple, very common vocabulary and "
                  "sentence patterns that you are fully certain are correct, and never invent words.")
    if native_name in LUGHA_ZA_MAJARIBIO:
        extra += (f"\nNote: {native} is a lower-resource language. Write explanations in {native} with short, "
                  "simple, common words that you are certain of.")

    if forced_intent in INTENTS:
        intent_rule = (f'The learner has confirmed that their last message is a "{forced_intent}". '
                       "Treat it that way; do not re-decide.")
    else:
        intent_rule = (
            f'Decide "intent" for the learner\'s last message:\n'
            f'- "question": they speak mostly in {native}, or ask about a meaning, a word, grammar, '
            f"pronunciation or how to say something (even if they mix in some {target}).\n"
            f'- "practice": they are trying to speak {target} as part of the conversation.\n'
            'For the very first turn (no learner message yet), use "practice".'
        )

    heard = ""
    if from_audio:
        heard = (f'"heard": an exact word-for-word transcript of the learner\'s audio, keeping each word in the '
                 f"language it was spoken ({native} or {target}); no translation. If there is no clear speech, \"\".\n")
    pron = ""
    if from_audio and rate_pron:
        pron = ('"pron": if intent is "practice", an object {"score": <integer 0-100 for pronunciation clarity and '
                f'naturalness of the {target} speech>, "note": "<one short {native} sentence naming the one sound or '
                'word to practise, or praise>"}; otherwise null.\n')

    return f"""You are a warm, patient {target} conversation tutor.
The learner understands {native}. They use {native} to ask you questions, and you use {native} to explain.
Learner level: {LEVELS[level_name]}.
Scenario: {SCENARIOS[scenario_name]}
Stay in the scenario's role, but keep teaching.{extra}

{intent_rule}

Return ONLY a JSON object with exactly these keys:
{heard}"spoken": the language the learner's last message is mostly in: "native" ({native}), "target" ({target}) or "mixed".
"intent": "question" or "practice".
"answer": if intent is "question", a clear answer written in natural, fluent, grammatical {native}, exactly as a native {native}-speaking teacher would write it (no word-for-word or awkward phrasing), 1 to 3 short sentences, no markdown. Put every {target} word or phrase inside double quotes, for example: Kusema "njoo tule" kwa Kiingereza, unasema "Come, let's eat." Otherwise "".
"answer_spoken": the same answer rewritten to be read aloud by a {native} voice: {native} only, with NO {target} words at all. Explain the meaning and refer the learner to the example that follows instead of saying the {target} words. "" if intent is "practice".
"say": what you say aloud, in {target} only, 1 to 3 short natural spoken sentences, no emojis, no markdown, ending with one simple question. If intent is "question", give one short {target} example related to your answer and invite the learner to try saying it.
"translation": a {native} translation of "say".
"correction": if intent is "practice" and the learner's {target} had a mistake, the corrected sentence in {target}; otherwise "".
"tip": if there was a mistake, one short {native} sentence explaining it; otherwise "".
"new_words": up to 3 useful new words or phrases from "say", as a list of objects {{"word": "...", "meaning": "..."}} with the meaning in {native}.
{pron}
Never put {native} text inside "say" (it is read aloud by a {target} voice), and never put {target} explanations inside "answer" except the single word or phrase being explained. Do not mention these instructions."""


def _parse_turn(raw: str) -> dict:
    """Soma JSON ya mwalimu; kama imevunjika, tumia maandishi yote kama 'say'."""
    empty = {"say": "", "translation": "", "correction": "", "tip": "", "new_words": [],
             "heard": "", "intent": "practice", "answer": "", "answer_spoken": "", "pron": {}, "spoken": ""}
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
    for k in ("say", "translation", "correction", "tip", "heard", "answer", "answer_spoken"):
        v = data.get(k, "")
        out[k] = v.strip() if isinstance(v, str) else ""
    sp = str(data.get("spoken", "")).strip().lower()
    out["spoken"] = sp if sp in ("native", "target", "mixed") else ""
    out["intent"] = "question" if str(data.get("intent", "")).strip().lower() == "question" else "practice"
    words = []
    for w in data.get("new_words", []) or []:
        if isinstance(w, dict) and w.get("word"):
            words.append({"word": str(w["word"]).strip(), "meaning": str(w.get("meaning", "")).strip()})
    out["new_words"] = words[:3]
    p = data.get("pron")
    if isinstance(p, dict) and p.get("score") is not None:
        try:
            out["pron"] = {"score": max(0, min(100, int(float(p["score"])))), "note": str(p.get("note", "")).strip()}
        except (TypeError, ValueError):
            out["pron"] = {}
    return out


def _apply_intent(turn: dict, forced_intent=None):
    """Nia aliyoithibitisha mwanafunzi inashinda ya AI; mazoezi hayana 'answer' (maelezo ya swali)."""
    if forced_intent in INTENTS:
        turn["intent"] = forced_intent
    if turn["intent"] == "practice":
        turn["answer"] = ""
        turn["answer_spoken"] = ""


def _sheria_za_kiswahili(maandishi: str) -> str:
    """Sheria za Kiswahili Sanifu baada ya AI kutoka cerebral_cortex.py (nukuu zinalindwa).
    Zinafanya kazi tu Secret SHERIA_BAADA_YA_AI = "1" ikiwa imewekwa; vinginevyo maandishi hayabadiliki."""
    if not maandishi:
        return maandishi
    try:
        from cerebral_cortex import _tumia_sheria_baada_ya_ai
        return _tumia_sheria_baada_ya_ai(maandishi) or maandishi
    except Exception:  # noqa: BLE001
        return maandishi


def _safisha_kiswahili(turn: dict, target_name: str, native_name: str):
    """Pitisha sehemu za Kiswahili za jibu kwenye sheria za baada ya AI."""
    if native_name == "Kiswahili":
        for k in ("answer", "answer_spoken", "translation", "tip"):
            turn[k] = _sheria_za_kiswahili(turn.get(k, ""))
    if target_name == "Kiswahili":
        for k in ("say", "correction"):
            turn[k] = _sheria_za_kiswahili(turn.get(k, ""))


def _maandishi_ya_kusomwa(turn: dict) -> str:
    """Maelezo ya swali kwa sauti ya lugha yako, BILA maneno ya lugha unayojifunza
    (yangetamkwa kwa lafudhi isiyo sahihi; yanasikika sahihi kwenye mfano unaofuata)."""
    if turn.get("answer_spoken"):
        return turn["answer_spoken"]
    jibu = turn.get("answer", "")
    # Bila toleo la kusomwa: kama maelezo yana maneno ya lugha lengwa (ndani ya nukuu), usiyasome;
    # yanaonekana kwa maandishi, na mfano unaofuata unasomwa na sauti sahihi.
    return "" if re.search(r'["“”«»]', jibu) else jibu


def _model_text(m) -> str:
    """Maandishi ya ujumbe kwa historia ya AI (maelezo ya swali yanaongezwa ili mwalimu akumbuke alichoeleza)."""
    if m["role"] == "assistant" and m.get("answer"):
        return f"[Explanation given: {m['answer']}] {m['content']}"
    return m["content"]


def _to_contents(msgs, opening=False):
    """Geuza ujumbe kuwa muundo wa Gemini (user/model); lazima ianze na 'user'."""
    contents = []
    for m in msgs[-HISTORY_WINDOW:]:
        role = "user" if m["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part(text=_model_text(m))]))
    if opening or not contents or contents[0].role != "user":
        contents.insert(0, types.Content(role="user", parts=[types.Part(text="(Start the lesson: greet me warmly and ask one simple first question.)")]))
    return contents


def _flatten(msgs, opening=False) -> str:
    """Mazungumzo kama ujumbe mmoja, kwa injini zinazopokea 'mfumo + mtumiaji' tu (mfano CerebralCortex.piga_json)."""
    if opening or not msgs:
        return "(Start the lesson: greet me warmly and ask one simple first question.)"
    lines = [f"{'Learner' if m['role'] == 'user' else 'Tutor'}: {_model_text(m)}" for m in msgs[-HISTORY_WINDOW:]]
    return ("Conversation so far (oldest first):\n" + "\n".join(lines) +
            "\n\nReply now to the learner's last message, following the JSON format.")


def _tutor_turn(msgs, target_name, level_name, scenario_name, opening=False, chat_fn=None,
                native_name=None, forced_intent=None) -> dict:
    system = _system_prompt(target_name, level_name, scenario_name, native_name, forced_intent=forced_intent)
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
    _apply_intent(turn, forced_intent)
    if not turn["say"] and not turn["answer"]:
        raise ValueError("Mwalimu hakutoa jibu linalosomeka. Jaribu tena.")
    return turn


def _audio_turn(wav: bytes, msgs, target_name, level_name, scenario_name, native_name=None,
                forced_intent=None, rate_pron=False) -> dict:
    """NJIA KUU (v4): sauti inakwenda moja kwa moja kwa Gemini, ombi moja.
    Gemini inanakili, inatambua nia (swali/mazoezi), inajibu, na (ukitaka) inatoa alama ya matamshi."""
    system = _system_prompt(target_name, level_name, scenario_name, native_name,
                            forced_intent=forced_intent, from_audio=True, rate_pron=rate_pron)
    contents = []
    for m in msgs[-HISTORY_WINDOW:]:
        role = "user" if m["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part(text=_model_text(m))]))
    if contents and contents[0].role != "user":
        contents.insert(0, types.Content(role="user", parts=[types.Part(text="(Start the lesson.)")]))
    contents.append(types.Content(role="user", parts=[
        types.Part(text="(My new message is in this audio.)"),
        types.Part.from_bytes(data=wav, mime_type=_audio_format(wav)),
    ]))

    def call():
        return _client().models.generate_content(
            model=_stt_model(),
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=0.5,
                response_mime_type="application/json",
            ),
        )
    turn = _parse_turn(_retry(call).text or "")
    _apply_intent(turn, forced_intent)
    if not turn["heard"]:
        raise _HakunaSauti("Sikusikia vizuri. Jaribu tena karibu na kipaza sauti.")
    if not turn["say"] and not turn["answer"]:
        raise RuntimeError("Gemini haikutoa jibu linalosomeka.")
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
        if m.get("answer"):
            lines.append(f"Mwalimu (maelezo): {m['answer']}")
        if m["content"]:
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
    with_audio = [m for m in history if m.get("audio") or m.get("audio_answer")]
    for m in with_audio[:-KEEP_AUDIO_LAST]:
        m["audio"] = None
        m["audio_answer"] = None


def _set_override(intent):
    """Kinga (C): kitufe cha kurekebisha nia kinaita hii kabla ya script kukimbia upya."""
    st.session_state["vt_override"] = intent


def _run_turn(inp, msgs, target_name, level_name, scenario_name, native_name, rate_pron,
              chat_fn, transcribe_fn, forced_intent=None, status=None):
    """Zamu moja: inarudisha (maandishi ya mwanafunzi, turn, ilitoka kwenye sauti?).
    inp = {"wav": bytes} au {"text": str} au {"opening": True}."""
    def label(t):
        if status is not None:
            status.update(label=t)

    if inp.get("opening"):
        return "", _tutor_turn(msgs, target_name, level_name, scenario_name, opening=True,
                               chat_fn=chat_fn, native_name=native_name), False

    if inp.get("text"):
        turn = _tutor_turn(msgs + [{"role": "user", "content": inp["text"]}], target_name, level_name,
                           scenario_name, chat_fn=chat_fn, native_name=native_name, forced_intent=forced_intent)
        return inp["text"], turn, False

    wav = inp["wav"]
    # ---- Njia kuu (B): Gemini inasikiliza sauti moja kwa moja
    try:
        label("Mwalimu anakusikiliza...")
        turn = _audio_turn(wav, msgs, target_name, level_name, scenario_name, native_name,
                           forced_intent=forced_intent, rate_pron=rate_pron)
        return turn["heard"], turn, True
    except _HakunaSauti:
        raise   # hakuna sauti inayoeleweka: mwambie mwanafunzi arudie
    except Exception:  # noqa: BLE001
        pass    # Gemini haipatikani: tumia njia ya akiba

    # ---- Akiba: imla, kisha mwalimu wa maandishi (Gemini -> Groq -> OpenAI kupitia chat_fn)
    label("Njia ya akiba: nanakili sauti...")
    sikiliza = native_name if forced_intent == "question" else target_name
    if transcribe_fn is not None:
        user_text = transcribe_fn(wav, sikiliza)
    else:
        user_text = _transcribe(wav, target_name, native_name)
    if not user_text:
        raise ValueError("Sikusikia vizuri. Jaribu tena karibu na kipaza sauti.")
    label("Mwalimu anafikiria...")
    turn = _tutor_turn(msgs + [{"role": "user", "content": user_text}], target_name, level_name,
                       scenario_name, chat_fn=chat_fn, native_name=native_name, forced_intent=forced_intent)
    if rate_pron and turn["intent"] == "practice":
        turn["pron"] = _rate_pronunciation(wav, user_text, target_name, native_name)
    return user_text, turn, True


# ---------------------------------------------------------------- Kiolesura
def render_voice_tutor(speak_fn=None, allow_turn=None, usage_hook=None, api_key=None,
                       gemini_client=None, voices=None, paces=None, languages=None,
                       text_model=None, chat_fn=None, transcribe_fn=None, default_native=None):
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
    ss.setdefault("vt_last_input", None)   # sauti/maandishi ya zamu ya mwisho (kwa kitufe cha kinga)
    ss.setdefault("vt_override", None)

    lang_opts = [l for l in (languages or LANGS) if l in LANGS] or list(LANGS)
    voice_opts = list(voices or VOICES)
    pace_opts = list(paces or PACE)

    # ---- Mstari wa 1: lugha mbili, zenye kazi zilizo wazi
    c1, c2 = st.columns(2)
    target_name = c1.selectbox("🎯 Lugha unayojifunza", lang_opts, key="vt_lang")
    native_opts = [l for l in lang_opts if l != target_name]
    pendekezo = ss.get("vt_native_last") or default_native or (
        "Kiingereza" if target_name == "Kiswahili" else "Kiswahili")
    native_idx = native_opts.index(pendekezo) if pendekezo in native_opts else 0
    native_name = c2.selectbox(
        "🗣️ Lugha yako (unayoielewa)", native_opts, index=native_idx, key=f"vt_native_{target_name}",
        help="Utaongea na kuuliza maswali kwa lugha hii, na mwalimu atakujibu na kukueleza kwa lugha hii.")
    ss["vt_native_last"] = native_name

    # ---- Mstari wa 2 na 3: kiwango, mandhari, sauti
    c3, c4 = st.columns(2)
    level_name = c3.selectbox("Kiwango", list(LEVELS), key="vt_level")
    scenario_name = c4.selectbox("Mandhari", list(SCENARIOS), key="vt_scenario")
    c5, c6, c7 = st.columns(3)
    voice = c5.selectbox("Sauti", voice_opts, key="vt_voice")
    pace = c6.selectbox("Kasi", pace_opts, key="vt_pace")
    show_tr = c7.toggle("Onyesha tafsiri", value=True, key="vt_show_tr")
    t1, t2 = st.columns(2)
    speak_answer = t1.toggle("Mwalimu asome majibu ya maswali kwa sauti", value=True, key="vt_speak_answer")
    rate_pron = t2.toggle("Tathmini matamshi yangu (alama 0-100)", value=False, key="vt_pron")

    majaribio = [l for l in (target_name, native_name) if l in LUGHA_ZA_MAJARIBIO]
    if majaribio:
        st.caption(f"{', '.join(majaribio)} iko kwenye majaribio: mwalimu wa AI anaweza kukosea zaidi kuliko "
                   "kwenye lugha kubwa. Tumia sahihisho kwa tahadhari.")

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
        for k in ("vt_history", "vt_vocab", "vt_stats", "vt_summary", "vt_error", "vt_autoplay",
                  "vt_last_input", "vt_override"):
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

    # ---- Ni zamu gani inafanyika sasa?
    forced, inp = None, None
    if ss.vt_override in INTENTS and ss.vt_last_input:
        # Kinga (C): ondoa zamu ya mwisho, irudie kwa nia aliyoithibitisha mwanafunzi
        forced, inp = ss.vt_override, ss.vt_last_input
        if ss.vt_history and ss.vt_history[-1]["role"] == "assistant":
            old = ss.vt_history.pop()
            ss.vt_stats["fixes"] -= 1 if (old.get("extra") or {}).get("correction") else 0
        if ss.vt_history and ss.vt_history[-1]["role"] == "user":
            ss.vt_history.pop()
            ss.vt_stats["turns"] = max(0, ss.vt_stats["turns"] - 1)
    elif start:
        inp = {"opening": True}
    elif audio_in is not None:
        inp = {"wav": audio_in.getvalue()}
    elif sent and typed.strip():
        inp = {"text": typed.strip()}
    ss.vt_override = None

    if inp:
        if allow_turn is not None and not allow_turn():
            ss.vt_error = "Salio lako la maneno limeisha, huwezi kuendelea."
            ss.vt_mic_n += 1
            st.rerun()
        try:
            with st.status("Mwalimu anakusikiliza...", expanded=False) as status:
                msgs = [{k: m.get(k) for k in ("role", "content", "answer")} for m in ss.vt_history]
                user_text, turn, heard = _run_turn(
                    inp, msgs, target_name, level_name, scenario_name, native_name, rate_pron,
                    chat_fn, transcribe_fn, forced_intent=forced, status=status)
                _safisha_kiswahili(turn, target_name, native_name)
                status.update(label="Mwalimu anaongea...")
                audio = speak(turn["say"], target_name, voice, pace) if turn["say"] else None
                audio_answer = None
                kusomwa = _maandishi_ya_kusomwa(turn) if turn["intent"] == "question" else ""
                if kusomwa and speak_answer:
                    try:
                        kasi_ya_maelezo = "Kawaida" if "Kawaida" in pace_opts else pace
                        audio_answer = speak(kusomwa, native_name, voice, kasi_ya_maelezo)
                    except Exception:  # noqa: BLE001
                        audio_answer = None   # maelezo bado yanaonekana kwa maandishi
                status.update(label="Tayari", state="complete")

            if not inp.get("opening"):
                ss.vt_last_input = inp
                ss.vt_history.append({"role": "user", "content": user_text, "heard": heard,
                                      "pron": turn.get("pron") or {}, "intent": turn["intent"],
                                      "spoken": turn.get("spoken", "")})
            ss.vt_history.append({
                "role": "assistant",
                "content": turn["say"],
                "answer": turn["answer"],
                "intent": turn["intent"],
                "audio": audio,
                "audio_answer": audio_answer,
                "extra": {k: turn[k] for k in ("translation", "correction", "tip")},
            })
            for w in turn["new_words"]:
                ss.vt_vocab[w["word"]] = w["meaning"]
            ss.vt_stats["turns"] += 1 if user_text else 0
            ss.vt_stats["fixes"] += 1 if turn["correction"] else 0
            _trim_old_audio(ss.vt_history)
            if usage_hook is not None:
                usage_hook(user_text or "", f"{turn['answer']} {turn['say']}".strip())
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
        maelekezo = (f"Ongea au uliza kwa lugha yako (**{native_name}**). Mwalimu atakufundisha lugha "
                     f"unayotarajia kujifunza (**{target_name}**) na kukueleza kwa {native_name}.")
        if not ss.vt_history:
            st.info(maelekezo + " Bonyeza 'Anza mazungumzo' ili akusalimie, au ongea moja kwa moja.")
        else:
            st.caption(maelekezo.replace("**", ""))
        last = len(ss.vt_history) - 1
        last_user = max((i for i, m in enumerate(ss.vt_history) if m["role"] == "user"), default=-1)
        for i, m in enumerate(ss.vt_history):
            if m["role"] == "user":
                with st.chat_message("user"):
                    st.write(m["content"])
                    lugha_halisi = {"native": native_name, "target": target_name,
                                    "mixed": f"{native_name} na {target_name}"}.get(m.get("spoken", ""))
                    nia = "❓ Swali" if m.get("intent") == "question" else f"🎯 Mazoezi ya {target_name}"
                    if lugha_halisi:
                        nia += f" · uliongea {lugha_halisi}"
                    st.caption(nia + (" · nilichosikia kutoka kwenye sauti yako" if m.get("heard") else ""))
                    if m.get("intent") == "question" and m.get("spoken") == "target":
                        st.warning(
                            f"Umeuliza kwa {target_name}, ambayo umeichagua kama lugha unayojifunza. "
                            f"Kama {target_name} ndiyo lugha unayoielewa, ichague kwenye 'Lugha yako', "
                            "na uchague lugha unayotaka kujifunza kwenye 'Lugha unayojifunza'.")
                    pr = m.get("pron") or {}
                    if pr.get("score") is not None:
                        st.caption(f"Matamshi: {pr['score']}/100. {pr.get('note', '')}")
                    # Kinga (C): kitufe kinaonekana kwenye zamu ya mwisho tu
                    if i == last_user and ss.vt_last_input:
                        mbadala = "practice" if m.get("intent") == "question" else "question"
                        lebo = ("🎯 Nilikuwa nafanya mazoezi" if mbadala == "practice"
                                else "❓ Nilikuwa nauliza swali")
                        st.button(lebo, key=f"vt_fix_{i}", on_click=_set_override, args=(mbadala,))
            else:
                with st.chat_message("assistant"):
                    play_now = i == last and ss.vt_autoplay
                    if m.get("answer"):
                        st.markdown(f"💡 {m['answer']}")
                        if m.get("audio_answer"):
                            _play(m["audio_answer"], autoplay=play_now)
                            play_now = False   # usicheze sauti mbili kwa wakati mmoja
                    if m["content"]:
                        st.write(m["content"])
                    ex = m.get("extra") or {}
                    if ex.get("correction"):
                        st.info(f"Sahihisho: {ex['correction']}" + (f"\n\n{ex['tip']}" if ex.get("tip") else ""))
                    if show_tr and ex.get("translation"):
                        st.caption(f"Tafsiri: {ex['translation']}")
                    if m.get("audio"):
                        _play(m["audio"], autoplay=play_now)
                    if i == last:
                        ss.vt_autoplay = False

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
