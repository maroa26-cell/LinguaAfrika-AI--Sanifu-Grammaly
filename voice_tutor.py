"""
Roboti wa Sauti wa Kufundisha Lugha (Voice Tutor) v2 - moduli ya Streamlit.

Mzunguko wa mazungumzo:
    1. Unaongea kwenye kipaza sauti (au unaandika)
    2. Sauti inageuzwa maandishi (Speech-to-Text)
    3. Mwalimu (AI) anajibu kwa lugha unayojifunza, anasahihisha makosa yako,
       anakupa tafsiri, maneno mapya na swali la kuendeleza mazungumzo
    4. Anachosema mwalimu (lugha moja tu, kwa matamshi mazuri) kinachezwa lenyewe

Mambo mapya katika v2:
    - Mandhari za mazungumzo: mgahawa, dukani, hospitali, uwanja wa ndege, mahojiano...
    - Sahihisho na somo fupi la kosa lako, kwa Kiswahili, linaonekana (halisomwi kwa sauti)
    - Tafsiri ya kila jibu la mwalimu (unaweza kuzima)
    - "Nilichosikia": unaona kipaza sauti kimeelewa nini (kipimo cha matamshi yako)
    - Orodha ya maneno mapya, kusikiliza tena kila jibu
    - "Maliza somo": muhtasari wa somo, na kupakua mazungumzo
    - Vichwa vya kuunganisha na mfumo wa salio la maneno (allow_turn, usage_hook)

Mahitaji:
    pip install -U streamlit openai      (Streamlit 1.41 au zaidi)
    OPENAI_API_KEY kwenye .streamlit/secrets.toml au kama environment variable

Matumizi:
    from voice_tutor import render_voice_tutor
    render_voice_tutor()

Kuunganisha na injini yako ya sauti, au salio la maneno:
    render_voice_tutor(
        speak_fn=kazi_yako_ya_tts,    # (text, language_name, voice, pace) -> bytes ya mp3
        allow_turn=lambda: salio() > 0,            # inarudisha True/False kabla ya kila zamu
        usage_hook=lambda user_text, reply: kata_maneno(user_text, reply),
    )
"""

import json
import os
import time

import streamlit as st
from openai import OpenAI

# ---------------------------------------------------------------- Mipangilio
CHAT_MODEL = "gpt-4o-mini"
STT_MODEL = "gpt-4o-mini-transcribe"   # mbadala: "whisper-1"
TTS_MODEL = "gpt-4o-mini-tts"
SUMMARY_MODEL = "gpt-4o-mini"
VOICES = ["coral", "alloy", "ash", "echo", "fable", "nova", "onyx", "sage", "shimmer"]
KEEP_AUDIO_LAST = 6      # sauti za majibu ya hivi karibuni tu ndizo zinabaki kwenye kumbukumbu
HISTORY_WINDOW = 12      # ujumbe wa mwisho unaotumwa kwa AI

# Jina la lugha kwa Kiswahili -> jina la Kiingereza (kwa maelekezo ya AI)
LANGS = {
    "Kiingereza": "English",
    "Kiswahili": "Swahili",
    "Kifaransa": "French",
    "Kiarabu": "Arabic",
    "Kichina": "Mandarin Chinese",
    "Kihispania": "Spanish",
    "Kijerumani": "German",
}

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
@st.cache_resource
def _client():
    key = None
    try:
        key = st.secrets["OPENAI_API_KEY"]
    except Exception:
        key = os.getenv("OPENAI_API_KEY")
    if not key:
        st.error("OPENAI_API_KEY haipo. Iweke kwenye secrets.toml au environment variable.")
        st.stop()
    return OpenAI(api_key=key)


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


def _transcribe(audio_bytes: bytes, target_name: str) -> str:
    """Sauti -> maandishi. Lugha hutambuliwa yenyewe ili uweze kuchanganya Kiswahili na lugha unayojifunza."""
    def call():
        return _client().audio.transcriptions.create(
            model=STT_MODEL,
            file=("speech.wav", audio_bytes),
            prompt=f"A language-practice conversation in {LANGS[target_name]}, sometimes with Swahili.",
        )
    return (_retry(call).text or "").strip()


def _native_of(target_name: str) -> str:
    return "English" if LANGS[target_name] == "Swahili" else "Swahili"


def _system_prompt(target_name: str, level_name: str, scenario_name: str) -> str:
    target = LANGS[target_name]
    native = _native_of(target_name)
    return f"""You are a warm, patient {target} conversation tutor. The learner's native language is {native}.
Learner level: {LEVELS[level_name]}.
Scenario: {SCENARIOS[scenario_name]}
Stay in the scenario's role, but keep teaching.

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
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except Exception:  # noqa: BLE001
        empty["say"] = (raw or "").strip()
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
    if not out["say"]:
        out["say"] = (raw or "").strip()
    return out


def _tutor_turn(msgs, target_name, level_name, scenario_name, opening=False) -> dict:
    messages = [{"role": "system", "content": _system_prompt(target_name, level_name, scenario_name)}]
    messages += msgs[-HISTORY_WINDOW:]
    if opening:
        messages.append({"role": "user", "content": "(Start the lesson: greet me warmly and ask one simple first question.)"})

    def call():
        return _client().chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=350,
            response_format={"type": "json_object"},
        )
    resp = _retry(call)
    return _parse_turn(resp.choices[0].message.content)


def _default_speak(text: str, language_name: str, voice: str, pace: str) -> bytes:
    """Maandishi -> sauti (mp3) kwa OpenAI. Badilisha na injini yako kupitia speak_fn."""
    def call():
        return _client().audio.speech.create(
            model=TTS_MODEL,
            voice=voice,
            input=text,
            instructions=f"{PACE[pace]} Pronounce the text as a native {LANGS[language_name]} speaker would.",
            response_format="mp3",
        )
    return _retry(call).content


def _summarize(history, target_name, level_name) -> str:
    native = _native_of(target_name)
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
        return _client().chat.completions.create(
            model=SUMMARY_MODEL, messages=[{"role": "user", "content": prompt}], temperature=0.4, max_tokens=400
        )
    return _retry(call).choices[0].message.content.strip()


# ---------------------------------------------------------------- Vifaa vidogo
def _play(audio_bytes: bytes, autoplay: bool = False):
    if autoplay:
        try:
            st.audio(audio_bytes, format="audio/mpeg", autoplay=True)
            return
        except TypeError:  # Streamlit ya zamani haina autoplay
            pass
    st.audio(audio_bytes, format="audio/mpeg")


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
def render_voice_tutor(speak_fn=None, allow_turn=None, usage_hook=None):
    speak = speak_fn or _default_speak
    ss = st.session_state
    ss.setdefault("vt_history", [])    # mazungumzo yote
    ss.setdefault("vt_vocab", {})      # maneno mapya
    ss.setdefault("vt_stats", {"turns": 0, "fixes": 0})
    ss.setdefault("vt_mic_n", 0)       # kubadilisha key ili kipaza sauti kijisafishe
    ss.setdefault("vt_autoplay", False)
    ss.setdefault("vt_summary", "")
    ss.setdefault("vt_error", "")

    c1, c2, c3 = st.columns(3)
    target_name = c1.selectbox("Lugha unayojifunza", list(LANGS), key="vt_lang")
    level_name = c2.selectbox("Kiwango", list(LEVELS), key="vt_level")
    scenario_name = c3.selectbox("Mandhari", list(SCENARIOS), key="vt_scenario")
    c4, c5, c6 = st.columns(3)
    voice = c4.selectbox("Sauti", VOICES, key="vt_voice")
    pace = c5.selectbox("Kasi", list(PACE), key="vt_pace")
    show_tr = c6.toggle("Onyesha tafsiri", value=True, key="vt_show_tr")

    chat_box = st.container()

    audio_in = st.audio_input(
        "Bonyeza kipaza sauti, ongea, kisha bonyeza kusimamisha",
        key=f"vt_mic_{ss.vt_mic_n}",
    )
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
                ss.vt_summary = _summarize(ss.vt_history, target_name, level_name)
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
                if heard:
                    user_text = _transcribe(audio_in.getvalue(), target_name)
                    if not user_text:
                        raise ValueError("Sikusikia vizuri. Jaribu tena karibu na kipaza sauti.")
                msgs = [{"role": m["role"], "content": m["content"]} for m in ss.vt_history]
                if user_text:
                    msgs.append({"role": "user", "content": user_text})
                status.update(label="Mwalimu anafikiria...")
                turn = _tutor_turn(msgs, target_name, level_name, scenario_name, opening=opening)
                status.update(label="Mwalimu anaongea...")
                audio = speak(turn["say"], target_name, voice, pace)
                status.update(label="Tayari", state="complete")

            if user_text:
                ss.vt_history.append({"role": "user", "content": user_text, "heard": heard})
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
