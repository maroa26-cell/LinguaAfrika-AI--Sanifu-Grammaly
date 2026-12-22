import streamlit as str_platform
import os
import time
import difflib
import inspect
import itertools
import io
import wave
import numpy as np
import re
import collections
import json
import html
import pandas as pd
import requests
try:  # Streamlit inaondoa components.v1; usiruhusu app ianguke wakati wa import
    import streamlit.components.v1 as components
except Exception:
    components = None
from openai import OpenAI
import database
import salio_la_bure
import auth_2fa
import mhariri
import mhariri_pro_ui
import muhtasari
import muhtasari_sauti
import sarufi_bridge
import skin_appearance
import kanuni_za_jamii
import maandishi_kuwa_sauti
import marekebisho_ya_ukaguzi
import studio_ya_podcast
import Mkarimani
import marekebisho_ya_mtumiaji_ui
import tafsiri_hati
import ukaguzi_wa_pili
import ukaguzi_wa_tafsiri
import voice_tutor
import youtube_imla
import i18n
from i18n import language_selector, ensure_ready, tr
from cerebral_cortex import (CerebralCortex, orodha_ya_lahaja, SAUTI_ZA_GEMINI, KASI_ZA_SAUTI, KIKOMO_CHA_HERUFI_ZA_SAUTI,
                             JINSIA_YA_SAUTI_ZA_GEMINI)

muda_mwanzo = time.time()
self_healing_status = "\U0001F7E2 autonomous shield: active & healthy"
str_platform.set_page_config(page_title="Lingual Africa Sanifu", page_icon="\U0001F9E0",
                             layout="wide", initial_sidebar_state="expanded")

# --- Kibadilisha lugha ya kiolesura (sidebar). Lazima kiitwe mara moja, mwanzoni. ---
language_selector()
# Kiarabu: herufi zilizounganishwa huharibika kukiwa na letter-spacing, kwa hiyo tunaiondoa
_LS3 = "0" if i18n.is_rtl() else "3px"
_LS1 = "0" if i18n.is_rtl() else "1px"

_APP_URL_MSINGI = "https://linguaafrika-ai--sanifu-grammaly-m5xtj9pydnpe2qibp2jezc.streamlit.app"
MAX_CHARS = 5000

MISIMBO_YA_IMLA = {
    "Kiswahili": "sw", "Kiingereza (English)": "en", "Kifaransa": "fr", "Kiarabu": "ar",
    "Kichina (Mandarin)": "zh", "Kireno (Portugu\u00eas)": "pt", "Kizulu (isiZulu)": "zu",
    "Setswana (Botswana)": "tn", "Kinyarwanda": "rw", "Kiganda (Luganda)": "lg",
    "Lingala": "ln", "Kichewa": "ny",
    "Kiyunani (Greek)": "el", "Kilatini (Latin)": "la", "Kiebrania (Hebrew)": "he",
}


def _secret(jina):
    try:
        return str_platform.secrets.get(jina)
    except Exception:
        return None


APP_URL = str(_secret("APP_URL") or _APP_URL_MSINGI).strip().rstrip("/")


def weka_seo_schema():
    data = {
        "@context": "https://schema.org", "@type": "DefinedTermSet",
        "@id": f"{APP_URL}/#kamusi", "url": APP_URL,
        "name": "Kamusi Kuu ya Lingual Africa Sanifu",
        "description": "Kamusi ya kidijitali ya istilahi za Kiswahili na Kiingereza.",
        "inLanguage": ["sw", "en"],
        "provider": {"@type": "Organization", "name": "Lingual Africa Sanifu"},
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    js_literal = json.dumps(payload)
    kodi_html = (
        "<script>(function(){try{var d=window.parent.document;"
        "if(d.getElementById('seo-jsonld'))return;"
        "var s=d.createElement('script');s.type='application/ld+json';s.id='seo-jsonld';"
        f"s.text={js_literal};d.head.appendChild(s);}}catch(e){{}}}})();</script>"
    )
    try:
        # Streamlit mpya: st.iframe (components.v1.html imepitwa na wakati). Ikishindwa, tumia ya zamani.
        _imewekwa = False
        if hasattr(str_platform, "iframe"):
            try:
                str_platform.iframe(kodi_html, height=1)  # height=0 haikubaliki (StreamlitInvalidHeightError)
                _imewekwa = True
            except Exception as e:
                print(f"[seo] st.iframe imeshindwa ({type(e).__name__}); najaribu components.html")
        if not _imewekwa and components is not None:
            components.html(kodi_html, height=0)
    except Exception as e:
        print(f"[seo] imeshindwa kuweka JSON-LD: {type(e).__name__}: {e}")


class _FailiLaSauti(io.BytesIO):
    def __init__(self, data, name="sauti.wav", type_="audio/wav"):
        super().__init__(data)
        self.name = name
        self.type = type_


def boresha_sauti_wav(data, lengo_rms=0.12, kikomo_cha_kuongeza=6.0):  # 6x ~ 15 dB; zaidi huongeza kelele na kupotosha
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            raw = w.readframes(n)
        if sw != 2 or n == 0:
            return data, 0.0
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
        x = x - x.mean()
        fr = max(int(sr * 0.05) * ch, 1)
        k = len(x) // fr
        if k == 0:
            return data, 0.0
        rms_fr = np.sqrt((x[:k * fr].reshape(k, fr) ** 2).mean(axis=1))
        if rms_fr.max() < 0.002:
            return data, 0.0
        hai = rms_fr[rms_fr > rms_fr.max() * 0.1]
        rms_hai = float(np.sqrt((hai ** 2).mean()))
        gain = min(max(lengo_rms / max(rms_hai, 1e-6), 1.0), kikomo_cha_kuongeza)
        if gain < 1.1:
            return data, 0.0
        y = np.tanh(x * gain)
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((y * 32767).astype("<i2").tobytes())
        return out.getvalue(), float(20 * np.log10(gain))
    except Exception:
        return data, 0.0


def gawa_wav_vipande(data, sekunde=300):
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            raw = w.readframes(n)
        if sw != 2 or n <= sr * sekunde * 1.2:
            return [data]
        x = np.frombuffer(raw, dtype="<i2").reshape(-1, ch)
        blok = int(sr * 0.1)
        mipaka, mwanzo = [], 0
        while len(x) - mwanzo > sr * sekunde * 1.2:
            lengo = mwanzo + sr * sekunde
            dirisha = x[lengo - sr * 8: lengo].astype(np.float32)
            kb = len(dirisha) // blok
            nishati = np.abs(dirisha[:kb * blok]).reshape(kb, blok * ch).mean(axis=1)
            kata = lengo - sr * 8 + int(nishati.argmin()) * blok
            mipaka.append((mwanzo, kata)); mwanzo = kata
        mipaka.append((mwanzo, len(x)))
        vipande = []
        for a, b in mipaka:
            out = io.BytesIO()
            with wave.open(out, "wb") as w:
                w.setnchannels(ch); w.setsampwidth(2); w.setframerate(sr)
                w.writeframes(x[a:b].tobytes())
            vipande.append(out.getvalue())
        return vipande
    except Exception:
        return [data]


def _jibu_html(res, border_color="#10B981", bg="rgba(16,185,129,0.1)"):
    salama = html.escape(str(res or ""))
    return (f"<div style='background:{bg}; border:1px solid {border_color}; padding:20px; "
            f"border-radius:10px; margin-top:15px; white-space:pre-wrap;'>{salama}</div>")


def onyesha_jibu(res, border_color="#10B981", bg="rgba(16,185,129,0.1)"):
    str_platform.markdown(_jibu_html(res, border_color, bg), unsafe_allow_html=True)


def _ai_debug_imewashwa():
    return str(_secret("AI_DEBUG") or "").strip().lower() in ("1", "true", "yes", "ndiyo")


def onyesha_hitilafu(muktadha, e):
    print(f"[hitilafu] {muktadha}: {type(e).__name__}: {e}")
    if isinstance(e, ValueError):
        str_platform.error(str(e))
        return
    ujumbe = str(e).lower()
    if _ai_debug_imewashwa():
        str_platform.error(f"❌ Kosa la AI ({muktadha}): {type(e).__name__} - {str(e)}")
        return
    if any(k in ujumbe for k in ("billing", "quota", "429", "rate limit", "insufficient")):
        str_platform.error(tr("ai_unavailable"))
    else:
        str_platform.error(tr("op_failed"))


_HERUFI_ZA_CJK = r"[\u3400-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]"


def hesabu_maneno(t):
    t = str(t or "")
    cjk = len(re.findall(_HERUFI_ZA_CJK, t))
    bila_cjk = re.sub(_HERUFI_ZA_CJK, " ", t)
    return len(bila_cjk.split()) + (cjk + 1) // 2


def _ep_md(t):
    return re.sub(r"([\\`*_{}\[\]()#+\-.!~|>$])", r"\\\1", str(t))


KAMUSI_CSV_FILE = "kamusi.csv"
KAMUSI_CSV_URL = str(_secret("KAMUSI_CSV_URL") or "").strip()
KAMUSI_GITHUB_TOKEN = str(_secret("KAMUSI_GITHUB_TOKEN") or "").strip()
KAMUSI_SAFU = ["swahili_term", "english_term", "category", "description_sw"]


def _kiungo_cha_api_cha_github(url):
    m = re.match(r"^https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+?)(?:\?.*)?$", url)
    if not m:
        return None
    owner, repo, ref, path = m.groups()
    return f"https://api.github.com/repos/{owner}/{repo}/contents/{path}", ref


try:
    KAMUSI_TTL_S = max(60, int(str(_secret("KAMUSI_TTL_S") or "1800").strip()))   # kamusi mpya inaonekana baada ya muda huu
except ValueError:
    KAMUSI_TTL_S = 1800
KAMUSI_SUBIRI_BAADA_YA_KOSA_S = 60   # kamusi ikishindwa kupakiwa, usijaribu tena kila utafutaji (kila jaribio linaweza kuchukua sekunde 10)


@str_platform.cache_resource(show_spinner=False)
def _hifadhi_ya_kamusi():
    """Hali inayodumu kati ya rerun na kati ya watumiaji. app.py ni script KUU ya Streamlit: inaendeshwa upya
    kila rerun, kwa hiyo dict za kiwango cha moduli zingeanza tupu kila mara. cache_resource inarudisha kitu kilekile."""
    return {"ai": {}, "kosa": {"wakati": 0.0, "ujumbe": None}}


class _KielelezoChaKamusi:
    """Kamusi iliyopakiwa mara moja pamoja na faharasa: maneno yaliyosafishwa yanahesabiwa mara moja tu
    (si kila utafutaji), na neno kamili linapatikana papo hapo."""

    def __init__(self, df):
        self.df = df
        self.istilahi = [str(s).strip().lower() for s in df["swahili_term"]]
        self.kamili = {}
        for i, s in enumerate(self.istilahi):
            self.kamili.setdefault(s, []).append(i)
        self.kiingereza = [str(s).strip().lower() for s in df["english_term"]]
        self.kamili_en = {}
        for i, s in enumerate(self.kiingereza):
            self.kamili_en.setdefault(s, []).append(i)
        # Kwa mapendekezo ya tahajia: maneno ya kipekee yaliyopangwa kwa (herufi ya kwanza, urefu)
        self.asili = {}
        self.kwa_herufi_na_urefu = {}
        for s, neno in zip(self.istilahi, df["swahili_term"]):
            if s and s not in self.asili:
                self.asili[s] = str(neno).strip()
                self.kwa_herufi_na_urefu.setdefault((s[:1], len(s)), []).append(s)

    @staticmethod
    def _nafasi(orodha, kamili, q, kikomo):
        nafasi = kamili.get(q, [])[:kikomo]
        if len(nafasi) < kikomo:
            sehemu = (i for i, s in enumerate(orodha) if q in s and s != q)
            nafasi = nafasi + list(itertools.islice(sehemu, kikomo - len(nafasi)))
        return nafasi

    def tafuta(self, neno, kikomo=20):
        """Kamili kwanza, kisha yenye sehemu ya neno; mpangilio wa faili; kikomo cha matokeo."""
        q = str(neno).strip().lower()
        return self.df.iloc[self._nafasi(self.istilahi, self.kamili, q, kikomo)]

    def tafuta_kiingereza(self, neno, kikomo=20):
        """Sawa na tafuta(), lakini kwenye safu ya english_term."""
        q = str(neno).strip().lower()
        if not q:
            return self.df.iloc[[]]
        return self.df.iloc[self._nafasi(self.kiingereza, self.kamili_en, q, kikomo)]

    def pendekeza(self, neno, idadi=3, kiwango=0.75):
        """Maneno yanayofanana na neno lililoandikwa kimakosa (mf. 'kitbu' -> 'kitabu'). Hulinganisha tu maneno
        yanayoanza na herufi ileile na yenye urefu wa ±1, ili iwe haraka hata kwa kamusi kubwa."""
        q = str(neno).strip().lower()
        if len(q) < 3 or q in self.kamili:
            return []
        wagombea = []
        for urefu in (len(q) - 1, len(q), len(q) + 1):
            wagombea += self.kwa_herufi_na_urefu.get((q[:1], urefu), [])
        return [self.asili[w] for w in difflib.get_close_matches(q, wagombea, n=idadi, cutoff=kiwango)]


@str_platform.cache_resource(ttl=KAMUSI_TTL_S, show_spinner=False)
def _kielelezo_cha_kamusi():
    df, kosa = _soma_kamusi_csv()
    if kosa:
        raise RuntimeError(kosa)   # makosa hayahifadhiwi kwenye cache
    return _KielelezoChaKamusi(df)


def _pata_kielelezo():
    """(kielelezo, None) au (None, kosa). Baada ya kosa, jibu la kosa linarudiwa kwa sekunde chache bila kupiga mtandao."""
    kosa_la_awali = _hifadhi_ya_kamusi()["kosa"]
    if kosa_la_awali["ujumbe"] and time.monotonic() - kosa_la_awali["wakati"] < KAMUSI_SUBIRI_BAADA_YA_KOSA_S:
        return None, kosa_la_awali["ujumbe"]
    try:
        k = _kielelezo_cha_kamusi()
    except RuntimeError as e:
        kosa_la_awali.update(wakati=time.monotonic(), ujumbe=str(e))
        return None, str(e)
    kosa_la_awali["ujumbe"] = None
    return k, None


def pakia_kamusi_csv():
    k, kosa = _pata_kielelezo()
    if kosa:
        return pd.DataFrame(columns=KAMUSI_SAFU), kosa
    return k.df, None   # ni DataFrame ile ile (si nakala): isibadilishwe


def _soma_kamusi_csv():
    tupu = pd.DataFrame(columns=KAMUSI_SAFU)
    njia = os.path.join(os.path.dirname(os.path.abspath(__file__)), KAMUSI_CSV_FILE)
    chanzo = njia if os.path.exists(njia) else (KAMUSI_CSV_URL or None)
    if not chanzo:
        print(f"[kamusi] hakuna chanzo: weka {KAMUSI_CSV_FILE} kwenye repo au KAMUSI_CSV_URL kwenye Secrets")
        return tupu, "no_source"
    try:
        if chanzo == KAMUSI_CSV_URL and KAMUSI_GITHUB_TOKEN:
            vichwa = {"Authorization": f"Bearer {KAMUSI_GITHUB_TOKEN}"}
            api = _kiungo_cha_api_cha_github(chanzo)
            if api:
                vichwa.update({"Accept": "application/vnd.github.raw+json",
                               "X-GitHub-Api-Version": "2022-11-28"})
                r = requests.get(api[0], params={"ref": api[1]}, headers=vichwa, timeout=10)
            else:
                r = requests.get(chanzo, headers=vichwa, timeout=10)
            if r.status_code != 200:
                print(f"[kamusi] GitHub ilijibu {r.status_code}: {r.text[:200]}")
                return tupu, f"read_error:HTTP_{r.status_code}"
            df = pd.read_csv(io.StringIO(r.content.decode("utf-8-sig")), dtype=str).fillna("")
        else:
            df = pd.read_csv(chanzo, dtype=str, encoding="utf-8-sig").fillna("")
    except Exception as e:
        print(f"[kamusi] imeshindwa kusoma CSV: {type(e).__name__}: {e}")
        return tupu, f"read_error:{type(e).__name__}"
    if "swahili_term" not in df.columns:
        print(f"[kamusi] safu 'swahili_term' haipo. Safu zilizopo: {list(df.columns)}")
        return tupu, "bad_columns"
    for safu in KAMUSI_SAFU:
        if safu not in df.columns:
            df[safu] = ""
    return df, None


def _pata_kamusi_set():
    """Seti ya swahili_term kwa utatuzi wa anagram. Huhifadhiwa kwenye session_state."""
    if "_kamusi_set_cache" not in str_platform.session_state:
        try:
            df, _ = pakia_kamusi_csv()
            str_platform.session_state["_kamusi_set_cache"] = (
                set(df["swahili_term"].str.lower().str.strip()) if not df.empty else set()
            )
        except Exception:
            str_platform.session_state["_kamusi_set_cache"] = set()
    return str_platform.session_state["_kamusi_set_cache"]


def tafuta_kwenye_kamusi_csv(neno, kikomo=20):
    k, kosa = _pata_kielelezo()
    if kosa:
        return None, kosa
    return k.tafuta(neno, kikomo), None


def tafuta_kiingereza_kwenye_kamusi(neno, kikomo=20):
    k, kosa = _pata_kielelezo()
    if kosa:
        return None, kosa
    return k.tafuta_kiingereza(neno, kikomo), None


def pendekeza_maneno_ya_kamusi(neno, idadi=3):
    k, kosa = _pata_kielelezo()
    return [] if kosa else k.pendekeza(neno, idadi)


try:
    # 'border' ipo kwenye st.form ya matoleo mapya tu; toleo la zamani likiikosa, tunaacha mpaka wa kawaida
    _ARG_ZA_FOMU = {"border": False} if "border" in inspect.signature(str_platform.form).parameters else {}
except (TypeError, ValueError):
    _ARG_ZA_FOMU = {}


def _tr_au(kitufe, kawaida):
    """tr(kitufe), au maandishi ya Kiswahili kama ufunguo bado haupo kwenye faili za lugha."""
    try:
        t = tr(kitufe)
        return t if t and t != kitufe else kawaida
    except Exception:
        return kawaida


def _kamusi_pima_imewashwa():
    return str(_secret("KAMUSI_PIMA") or "").strip().lower() in ("1", "true", "yes", "ndiyo")


def _andika_muda(hatua, mwanzo):
    if _kamusi_pima_imewashwa():
        print(f"[muda] {hatua}: {(time.perf_counter() - mwanzo) * 1000:.0f} ms")


KAMUSI_AI_TTL_S = 3600
KAMUSI_AI_MAX = 500
# Majibu ya AI: _hifadhi_ya_kamusi()["ai"] = {neno: (wakati, jibu)}, yanashirikiwa na watumiaji wote. Makosa hayahifadhiwi.


def _chagua_pendekezo(neno):
    ss = str_platform.session_state
    ss["kamusi_neno"] = neno
    ss["kamusi_input_v14_clean"] = neno   # kisanduku kinaonyesha neno lililochaguliwa
    ss["kamusi_ai_kwa"] = None
    ss["kamusi_ai_imeshindwa"] = None


def _omba_ai_ya_kamusi(neno):
    str_platform.session_state["kamusi_ai_kwa"] = neno
    str_platform.session_state["kamusi_ai_imeshindwa"] = None


def _jaribu_tena_ai_ya_kamusi(neno):
    str_platform.session_state["kamusi_ai_imeshindwa"] = None


def _jibu_la_ai_la_kamusi(neno):
    """Jibu la AI kwa neno lisilo kwenye CSV: kutoka cache (papo hapo), au kwa mtiririko (maneno yanaonekana
    yanapofika). Kosa linaonyeshwa mara moja na kitufe cha kujaribu tena; si kila rerun."""
    ss = str_platform.session_state
    rangi = {"border_color": "#D97706", "bg": "rgba(255,255,255,0.02)"}
    if ss.get("kamusi_ai_imeshindwa") == neno:
        str_platform.error(tr("op_failed"))
        str_platform.button(_tr_au("dict_retry", "Jaribu tena"), key="kam_jaribu_tena",
                            on_click=_jaribu_tena_ai_ya_kamusi, args=(neno,))
        return
    hifadhi_ya_ai = _hifadhi_ya_kamusi()["ai"]
    hit = hifadhi_ya_ai.get(neno)
    if hit and time.monotonic() - hit[0] < KAMUSI_AI_TTL_S:
        onyesha_jibu(hit[1], **rangi)
        return
    if not salio_la_bure.ruhusu():
        return
    nafasi = str_platform.empty()
    maandishi, kamili = "", False
    mwanzo = time.perf_counter()
    try:
        mtiririko = ubongo.chakata_kamusi_kuu_mtiririko(neno, database)
        with str_platform.spinner(tr("searching")):
            maandishi = next(mtiririko, "")
        _andika_muda("kamusi: maneno ya kwanza yamefika", mwanzo)
        nafasi.markdown(_jibu_html(maandishi, **rangi), unsafe_allow_html=True)
        for sehemu in mtiririko:
            maandishi += sehemu
            nafasi.markdown(_jibu_html(maandishi, **rangi), unsafe_allow_html=True)
        kamili = True
    except Exception as e:
        ss["kamusi_ai_imeshindwa"] = neno
        onyesha_hitilafu("kutafuta kwenye kamusi", e)
    if kamili and maandishi.strip():
        hifadhi_ya_ai[neno] = (time.monotonic(), maandishi)
        salio_la_bure.ongeza(len(maandishi.split()))
        while len(hifadhi_ya_ai) > KAMUSI_AI_MAX:
            hifadhi_ya_ai.pop(next(iter(hifadhi_ya_ai)))
    _andika_muda("kamusi: AI hadi mwisho", mwanzo)


def _onyesha_utafutaji_wa_kamusi(neno):
    """CSV (Kiswahili) -> CSV (Kiingereza) -> mapendekezo ya tahajia + kitufe cha AI. Neno lisilo na mapendekezo
    (au kamusi ikishindwa kupakiwa) linaenda moja kwa moja kwa AI kama zamani."""
    ss = str_platform.session_state
    mwanzo = time.perf_counter()
    matokeo_csv, kosa_csv = tafuta_kwenye_kamusi_csv(neno)
    if kosa_csv and str(_secret("KAMUSI_DEBUG") or "").strip().lower() in ("1", "true", "yes", "ndiyo"):
        _njia = os.path.join(os.path.dirname(os.path.abspath(__file__)), KAMUSI_CSV_FILE)
        str_platform.warning(
            f"[uchunguzi] kosa: {kosa_csv} | KAMUSI_CSV_URL imewekwa: {bool(KAMUSI_CSV_URL)} | "
            f"token imewekwa: {bool(KAMUSI_GITHUB_TOKEN)} (urefu: {len(KAMUSI_GITHUB_TOKEN)}, "
            f"inaanza na github_pat_: {KAMUSI_GITHUB_TOKEN.startswith('github_pat_')}) | "
            f"faili {KAMUSI_CSV_FILE} kwenye repo: {os.path.exists(_njia)}")
    if matokeo_csv is not None and not matokeo_csv.empty:
        _andika_muda("kamusi: CSV", mwanzo)
        str_platform.caption(tr("dict_source"))
        onyesha_matokeo_ya_kamusi(matokeo_csv)
        return
    pendekezo = []
    if kosa_csv:
        str_platform.info(tr("dict_unavailable"))
    else:
        kiingereza, _ = tafuta_kiingereza_kwenye_kamusi(neno)
        if kiingereza is not None and not kiingereza.empty:
            _andika_muda("kamusi: CSV (Kiingereza)", mwanzo)
            str_platform.caption(_tr_au("dict_english_match", "Imepatikana kwa Kiingereza"))
            str_platform.caption(tr("dict_source"))
            onyesha_matokeo_ya_kamusi(kiingereza)
            return
        pendekezo = pendekeza_maneno_ya_kamusi(neno)
        str_platform.warning(tr("dict_not_found"))
    _andika_muda("kamusi: CSV (haikupatikana)", mwanzo)
    if pendekezo and ss.get("kamusi_ai_kwa") != neno:
        str_platform.write(_tr_au("dict_did_you_mean", "Je, ulimaanisha:"))
        safu = str_platform.columns(len(pendekezo))
        for i, (s, p) in enumerate(zip(safu, pendekezo)):
            s.button(p, key=f"kam_pend_{i}", on_click=_chagua_pendekezo, args=(p,))
        str_platform.button(_tr_au("dict_ask_ai", "Uliza AI (inachukua sekunde chache)"), key="kam_uliza_ai",
                            on_click=_omba_ai_ya_kamusi, args=(neno,))
        return
    _jibu_la_ai_la_kamusi(neno)


def onyesha_matokeo_ya_kamusi(matokeo):
    for _, r in matokeo.iterrows():
        str_platform.success(tr("dict_swahili_word", neno=r["swahili_term"]))
        str_platform.write(tr("dict_english_translation", neno=r["english_term"]))
        if r["category"]:
            str_platform.write(tr("dict_category", neno=r["category"]))
        if r["description_sw"]:
            str_platform.info(tr("dict_description", neno=r["description_sw"]))
        str_platform.markdown("---")


# --- Hifadhidata: inaanzishwa MARA MOJA kwa kila mchakato wa seva (si kila bonyezo) ---
@str_platform.cache_resource(show_spinner=False)
def _anzisha_db():
    database.anzisha_hifadhidata_ya_chuma()
    return True


try:
    _anzisha_db()
except Exception as exc:
    str_platform.error(tr("db_error"))
    print(f"Database initialization failed: {type(exc).__name__}: {exc}")
    str_platform.stop()

skin_appearance.inject_premium_glassmorphic_skin()

# --- CerebralCortex: inaundwa MARA MOJA kwa kila kipindi cha mtumiaji (si kila bonyezo) ---
if "_ubongo_kipindi" not in str_platform.session_state:
    api_key_source = os.environ.get("OPENAI_API_KEY") or _secret("OPENAI_API_KEY")
    client = None
    if isinstance(api_key_source, str) and api_key_source.strip():
        client = OpenAI(api_key=api_key_source.strip())
    str_platform.session_state["_ubongo_kipindi"] = CerebralCortex(client)
ubongo = str_platform.session_state["_ubongo_kipindi"]

if not (ubongo.gemini_client or ubongo.groq_client or ubongo.openai_client):
    # Usihifadhi ubongo usio na funguo: mtumiaji akiongeza Secrets ajaribu tena upya
    str_platform.session_state.pop("_ubongo_kipindi", None)
    str_platform.error(tr("secrets_error"))
    str_platform.stop()


def _piga_ai(mfumo, mtumiaji):
    return ubongo.piga_json(mfumo, mtumiaji)


def _piga_ai_kina(mfumo, mtumiaji):
    return ubongo.piga_json_kina(mfumo, mtumiaji)


_UTHIBITISHO_WA_PRO = bool(getattr(ubongo, "gemini_pro_modeli", ""))

# Tafsiri ya maandishi ya ziada ya kiolesura kwa lugha iliyochaguliwa (mara moja kwa kila lugha)
ensure_ready(_piga_ai)

weka_seo_schema()

str_platform.markdown(
    "<h1 style='text-align: center; color: #D97706; font-size: 46px; margin-bottom: 0; "
    "font-weight: 900; text-shadow: 0 0 40px rgba(217,119,6,0.3);'>\U0001F451 Lingual Africa Sanifu</h1>",
    unsafe_allow_html=True)
str_platform.markdown(
    f"<p style='text-align: center; color: #94A3B8; font-size: 14px; font-weight: 700; "
    f"margin-top: 5px; letter-spacing: {_LS3};'>{html.escape(tr('tagline_service'))}</p>",
    unsafe_allow_html=True)
str_platform.write("---")

salio_la_bure.pakia()

maneno_yaliyotumika = str_platform.session_state["freemium_words_used"]

# --- Premium: mteja aliyelipa (na ameingia) hana kikomo cha maneno ---
PREMIUM_KIKOMO_MANENO = 10 ** 9   # kwa vitendo, hakuna kikomo
_PREMIUM_CACHE_SEKUNDE = 60       # hifadhidata inaulizwa mara moja kwa dakika, si kila bonyezo


def _premium_hadi():
    """Tarehe Premium inaisha kwa mtumiaji aliyeingia kwenye app hii, au None."""
    u = str_platform.session_state.get("premium_user")
    if not u:
        return None
    c = str_platform.session_state.get("_premium_cache")
    if c and c[0] == u and time.time() - c[1] < _PREMIUM_CACHE_SEKUNDE:
        return c[2]
    try:
        mwisho = database.premium_hadi_lini(u)
    except Exception as exc:
        print(f"premium_hadi_lini failed: {type(exc).__name__}: {exc}")
        return None   # hitilafu ya hifadhidata: tendea kama mtumiaji wa bure (salama)
    str_platform.session_state["_premium_cache"] = (u, time.time(), mwisho)
    return mwisho


_premium_mwisho = _premium_hadi()
ni_premium = _premium_mwisho is not None
str_platform.session_state["_ni_premium"] = ni_premium

# === ALAMA YA CHANZO (watumiaji wa bure tu) ===
# Maandishi yanayopakuliwa au kunakiliwa na mtumiaji wa bure yanaishia na jina la app na kiungo chake.
# Wateja waliolipia (ni_premium) hawapati alama yoyote. Badilisha kiungo kwa Secret APP_URL.
APP_URL = str(_secret("APP_URL") or
              "https://linguaafrika-ai--sanifu-grammaly-m5xtj9pydnpe2qibp2jezc.streamlit.app").strip()
ALAMA_YA_CHANZO = f"— Imetengenezwa na Lingual Africa Sanifu (AI) · {APP_URL}"


def weka_alama(maandishi):
    """Ongeza alama ya chanzo mwishoni kwa watumiaji wa bure; waliolipia wanapata maandishi kama yalivyo."""
    if ni_premium or not maandishi:
        return maandishi
    return f"{str(maandishi).rstrip()}\n\n{ALAMA_YA_CHANZO}\n"


def _alama_ya_kunakili():
    """Mtumiaji wa bure akinakili maandishi (Ctrl+C / Copy) kutoka kwenye majibu ya app, alama inaongezwa.
    Haigusi maandishi anayonakili kutoka kwenye visanduku vyake mwenyewe vya kuandika."""
    import streamlit.components.v1 as components
    components.html(f"""<script>
(function() {{
  var d;
  try {{ d = window.parent.document; }} catch (e) {{ return; }}
  d.__alamaSanifuHai = {"false" if ni_premium else "true"};
  d.__alamaSanifu = {json.dumps(ALAMA_YA_CHANZO)};
  if (d.__alamaSanifuImewekwa) return;
  d.__alamaSanifuImewekwa = true;
  d.addEventListener("copy", function(e) {{
    if (!d.__alamaSanifuHai) return;
    var t = e.target && e.target.closest ? e.target : (e.target && e.target.parentElement);
    if (t && t.closest && t.closest("textarea, input, [contenteditable='true']")) return;
    var sel = window.parent.getSelection ? window.parent.getSelection().toString() : "";
    if (!sel || sel.trim().length < 20) return;
    e.clipboardData.setData("text/plain", sel.replace(/\\s+$/, "") + "\\n\\n" + d.__alamaSanifu);
    e.preventDefault();
  }}, true);
}})();
</script>""", height=0)


_alama_ya_kunakili()

# Tangazo la juu (chini ya kichwa cha app). Premium haoni matangazo.
skin_appearance.render_top_revenue_banner(ni_premium=ni_premium)


def _salio_la_maneno():
    if ni_premium:
        return PREMIUM_KIKOMO_MANENO
    return max(0, 700 - str_platform.session_state["freemium_words_used"])


maneno_yaliyobaki = _salio_la_maneno()
rada_nafasi = str_platform.sidebar.empty()


def onyesha_salio():
    if ni_premium:
        kodi = f"""
        <div style='background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%); border: 2px solid #D97706; padding: 14px 18px; border-radius: 14px; margin-bottom: 20px; box-shadow: 0 10px 25px rgba(217,119,6,0.15);'>
            <p style='color: #F59E0B; font-size: 14px; margin: 0; text-align: center;'>\U0001F48E <b>Premium</b> \u2014 maneno bila kikomo</p>
            <p style='color: #94A3B8; font-size: 11px; margin: 4px 0 0 0; text-align: center;'>hadi {_premium_mwisho.strftime('%d/%m/%Y')}</p>
        </div>
        """
    else:
        baki = _salio_la_maneno()
        salio = html.escape(tr("free_left", baki=baki))
        kodi = f"""
        <div style='background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%); border: 2px solid #D97706; padding: 14px 18px; border-radius: 14px; margin-bottom: 20px; box-shadow: 0 10px 25px rgba(217,119,6,0.15);'>
            <p style='color: #F59E0B; font-size: 14px; margin: 0; text-align: center;'>\U0001F381 <b>{salio}</b></p>
        </div>
        """
    rada_nafasi.markdown("".join(l.strip() for l in kodi.splitlines()), unsafe_allow_html=True)


onyesha_salio()

str_platform.sidebar.markdown(
    f"<p style='color: #94A3B8; font-size: 12px; font-weight: 800; letter-spacing: {_LS1}; "
    f"margin-bottom: 5px;'>{html.escape(tr('services_heading'))}</p>",
    unsafe_allow_html=True)

# Huduma zinatambuliwa kwa majina ya ndani yasiyobadilika (mhariri, mtafsiri, kamusi, sauti);
# lebo inayoonekana inatafsiriwa kwa lugha iliyochaguliwa.
MENYU_IDS = ["mhariri", "mtafsiri", "kamusi", "sauti"]
MENYU_EMOJI = {
    "mhariri": "\U0001F4DD", "mtafsiri": "\U0001F500",
    "kamusi": "\U0001F4DA", "sauti": "\U0001F399\uFE0F",
}

chaguo_id = str_platform.sidebar.radio(
    label=tr("choose_service"),
    options=MENYU_IDS,
    format_func=lambda k: f"{MENYU_EMOJI[k]} {tr('svc_' + k)}",
    key="portal_radio_v2",
    label_visibility="collapsed",
)
chaguo_menyu = [chaguo_id]

str_platform.sidebar.write("---")
str_platform.sidebar.link_button(
    label=tr("pay_btn"),
    url=f"{APP_URL}/dashboard", type="primary",
    use_container_width=True, key="client_dashboard_btn_v4")
str_platform.sidebar.markdown(
    f"<p style='text-align: center; color: #64748B; font-size: 11px; margin-top: 6px;'>"
    f"{tr('pay_note')}</p>",
    unsafe_allow_html=True)


def _ingia_premium(jina, siri):
    """Hurejesha ujumbe wa kosa (str), au None kama umeingia vizuri."""
    u = (jina or "").strip()
    p = (siri or "").strip()
    if not u or not p:
        return "Weka username na password."
    if auth_2fa.login_imefungwa(u):
        return "Majaribio mengi yameshindikana. Subiri dakika 15 kisha jaribu tena."
    if not database.thibitisha_utambulisho_wa_siri(u, p, "premium user"):
        auth_2fa.rekodi_kosa(u)
        return "Username au password si sahihi."
    if database.premium_hadi_lini(u) is None:
        return "Akaunti hii haina Premium hai. Tumia kitufe cha malipo hapo juu."
    str_platform.session_state["premium_user"] = u.lower()
    str_platform.session_state.pop("_premium_cache", None)
    return None


if ni_premium:
    str_platform.sidebar.caption(f"\U0001F48E {str_platform.session_state['premium_user']}")
    if str_platform.sidebar.button("Toka (Log out)", key="premium_toka"):
        str_platform.session_state.pop("premium_user", None)
        str_platform.session_state.pop("_premium_cache", None)
        str_platform.rerun()
else:
    with str_platform.sidebar.expander(tr("login_box")):
        with str_platform.form("premium_login_form", clear_on_submit=False):
            _pu = str_platform.text_input(tr("login_user"), key="premium_login_u")
            _pp = str_platform.text_input(tr("login_pass"), type="password", key="premium_login_p")
            _tuma = str_platform.form_submit_button(tr("login_btn"))
        if _tuma:
            _kosa = _ingia_premium(_pu, _pp)
            if _kosa:
                str_platform.error(_kosa)
            else:
                str_platform.rerun()


# --- Kushiriki app: WhatsApp, Facebook, Instagram, TikTok ---
with str_platform.sidebar.expander("\U0001F4E3 Mshirikishe rafiki"):
    _kiungo = "https://linguaafrika-ai--sanifu-grammaly-m5xtj9pydnpe2qibp2jezc.streamlit.app"
    str_platform.caption("Nakili ujumbe huu, kisha ubandike Facebook, Instagram au TikTok. WhatsApp inaujaza wenyewe.")
    str_platform.code("Ninatumia Lingual Africa Sanifu kuhariri na kutafsiri Kiswahili. "
                      f"Jaribu hapa: {_kiungo}", language=None, wrap_lines=True)
    _ujumbe_wa = requests.utils.quote(f"Ninatumia Lingual Africa Sanifu kuhariri na kutafsiri Kiswahili. Jaribu hapa: {_kiungo}", safe="")
    str_platform.link_button("WhatsApp", f"https://wa.me/?text={_ujumbe_wa}",
                             use_container_width=True)
    str_platform.link_button("Facebook", f"https://www.facebook.com/sharer/sharer.php?u={_kiungo}",
                             use_container_width=True)
    str_platform.link_button("Instagram", "https://www.instagram.com/", use_container_width=True)
    str_platform.link_button("TikTok", "https://www.tiktok.com/", use_container_width=True)


def _futa_pc():
    for k in [k for k in list(str_platform.session_state.keys()) if str(k).startswith("pc_")]:
        del str_platform.session_state[k]


def _tafsiri_ya_video(maandishi, kutoka, kwenda):
    """Tafsiri ya matini ya video ya YouTube kutoka kwenye sehemu ya Muhtasari. Inakata salio la maneno."""
    maneno = hesabu_maneno(maandishi)
    baki = _salio_la_maneno()
    if maneno > baki:
        raise ValueError(tr("video_balance_error", maneno=maneno, baki=baki))
    vipande = muhtasari.gawa_kwa_maneno(maandishi, 400)
    matokeo = [ubongo.chakata_tafsiri_pacha(v, kutoka, kwenda, "Kawaida") for v in vipande]
    salio_la_bure.ongeza(maneno)
    onyesha_salio()
    return "\n\n".join(matokeo)


def _gawa_kwa_tafsiri(maandishi, kikomo=250):
    """Unganisha aya hadi maneno ~250 kwa kipande (maandishi mafupi = ombi moja la AI)."""
    vipande, sasa, n = [], [], 0
    for aya in re.split(r"\n\s*\n", maandishi.strip()):
        sehemu = [aya]
        if len(aya.split()) > kikomo:   # aya ndefu sana: gawa kwa sentensi
            sehemu = re.split(r"(?<=[.!?\u061f\u3002])\s+", aya)
        for x in sehemu:
            m = len(x.split())
            if sasa and n + m > kikomo:
                vipande.append("\n\n".join(sasa))
                sasa, n = [], 0
            sasa.append(x.strip())
            n += m
    if sasa:
        vipande.append("\n\n".join(sasa))
    return vipande


def _fanya_tafsiri(maandishi_t, lugha_chanzo, lugha_lengwa, muktadha_chaguo):
    maneno = hesabu_maneno(maandishi_t)
    baki = _salio_la_maneno()
    if maneno > baki:
        str_platform.warning(tr("words_exceed", maneno=maneno, baki=baki))
        return
    with str_platform.spinner(tr("processing")):
        try:
            # vipande vinatafsiriwa kwa wakati mmoja ili kuokoa muda
            majibu = muhtasari._endesha_sambamba(
                lambda v: ubongo.chakata_tafsiri_pacha(v, lugha_chanzo, lugha_lengwa, muktadha_chaguo),
                _gawa_kwa_tafsiri(maandishi_t))
            if not all((x or "").strip() for x in majibu):
                raise RuntimeError("Sehemu moja haikutafsiriwa; jaribu tena.")
            res = "\n\n".join(x.strip() for x in majibu)
        except Exception as e:
            res = None
            onyesha_hitilafu("kutafsiri", e)
    if res:
        salio_la_bure.ongeza(maneno)
        str_platform.session_state["tafsiri_ya_mwisho"] = {
            "chanzo": lugha_chanzo, "lengo": lugha_lengwa,
            "asili": maandishi_t, "tafsiri": res,
        }
        str_platform.session_state.pop("tafsiri_sauti_lengo", None)
        str_platform.session_state.pop("tafsiri_sauti_asili", None)
        onyesha_salio()


def _pc_endelea(sahihisha):
    pc = str_platform.session_state.pop("tafsiri_precheck", None)
    if not pc:
        return
    text = pc["text"]
    if sahihisha:
        chaguliwa = {x["id"] for x in pc["issues"]
                     if str_platform.session_state.get(f"pc_{x['id']}", True)}
        text = mhariri.tumia_marekebisho(text, pc["issues"], chaguliwa)[:MAX_CHARS]
        str_platform.session_state["trans_v14_clean_box"] = text
    str_platform.session_state["tafsiri_inasubiri"] = {
        "text": text, "chanzo": pc["chanzo"], "lengo": pc["lengo"], "muktadha": pc["muktadha"]}
    _futa_pc()


def _pc_ghairi():
    str_platform.session_state.pop("tafsiri_precheck", None)
    _futa_pc()


def _onyesha_precheck(pc):
    str_platform.markdown("---")
    str_platform.warning(tr("pc_found", n=len(pc["issues"]), lugha=pc["chanzo"]))
    if pc.get("onyo"):
        str_platform.caption(f"\u26A0\uFE0F {pc['onyo']}")
    if not pc["ai"]:
        str_platform.info(tr("pc_basic_only"))
    str_platform.markdown(
        mhariri.html_ya_kuonyesha(pc["text"], pc["issues"], rtl=(pc.get("mwelekeo") == "rtl")),
        unsafe_allow_html=True)
    str_platform.markdown(tr("pc_choose"))
    for x in pc["issues"]:
        jina = mhariri.KATEGORIA.get(x["category"], ("Mengineyo", ""))[0]
        lebo = (f'{jina}: "{_ep_md(x["original"])}" \u2192 "{_ep_md(x["suggestion"])}". '
                f'{_ep_md(x["explanation"])}')
        str_platform.checkbox(lebo, value=True, key=f"pc_{x['id']}")
    c1, c2, c3 = str_platform.columns(3)
    c1.button(tr("pc_fix_translate"), type="primary",
              on_click=_pc_endelea, args=(True,), key="pc_btn_sahihisha")
    c2.button(tr("pc_translate_anyway"), on_click=_pc_endelea, args=(False,), key="pc_btn_bila")
    c3.button(tr("pc_cancel"), on_click=_pc_ghairi, key="pc_btn_ghairi")


def _salio_limeisha():
    str_platform.error(tr("balance_over"))
    str_platform.link_button(tr("pay_btn"), url=f"{APP_URL}/dashboard", type="primary",
                             use_container_width=True)


if "mhariri" in chaguo_menyu:
    str_platform.markdown(
        f"<h3 style='color: #D97706;'>{html.escape(tr('title_mhariri'))}</h3>",
        unsafe_allow_html=True)

    if maneno_yaliyobaki <= 0:
        _salio_limeisha()
    if maneno_yaliyobaki > 0 or str_platform.session_state.get("pro_matokeo"):
        try:
            # Ukaguzi wa pili (kabla ya kunakili) umo ndani ya mhariri_pro_ui (hautozwi salio)
            matokeo_pro = mhariri_pro_ui.onyesha_mhariri_pro(
                kamusi=_pata_kamusi_set(),
                piga_ai=_piga_ai,
                piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
                max_chars=MAX_CHARS,
                kikomo_maneno=maneno_yaliyobaki,
            )
            if (matokeo_pro and matokeo_pro.get("text_hash")
                    and matokeo_pro.get("ai_imetumika")):
                h = matokeo_pro["text_hash"]
                if h != str_platform.session_state.get("mhariri_billed_hash"):
                    salio_la_bure.ongeza(matokeo_pro["maneno"])
                    str_platform.session_state["mhariri_billed_hash"] = h
                    onyesha_salio()
        except Exception as e:
            onyesha_hitilafu("kuendesha Mhariri Pro", e)
        _mhariri_wa_mwisho = str_platform.session_state.get("pro_maandishi_ya_mwisho")
        if _mhariri_wa_mwisho:
            marekebisho_ya_mtumiaji_ui.onyesha(_mhariri_wa_mwisho, "mhariri", piga_ai=_piga_ai)

        # Muhtasari wa maandishi ya mwisho (yaliyosahihishwa/kuhaririwa); kama hayapo bado, wa yaliyoandikwa (hautozwi salio)
        muhtasari.onyesha_muhtasari(
            str_platform.session_state.get("pro_maandishi_ya_mwisho")
            or str_platform.session_state.get("pro_maandishi", ""),
            piga_ai=_piga_ai,
            piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
            ufunguo="mhariri",
            tafsiri_fn=_tafsiri_ya_video)


elif "mtafsiri" in chaguo_menyu:
    str_platform.markdown(
        f"<h3 style='color: #D97706;'>{html.escape(tr('title_mtafsiri'))}</h3>",
        unsafe_allow_html=True)

    orodha_lugha = [
        "Kiswahili", "Kiingereza (English)", "Kifaransa", "Kiarabu",
        "Kichina (Mandarin)", "Kireno (Portugu\u00eas)", "Kizulu (isiZulu)", "Setswana (Botswana)",
        "Kinyarwanda", "Kiganda (Luganda)", "Lingala", "Kichewa",
        "Kiyunani (Greek)", "Kilatini (Latin)", "Kiebrania (Hebrew)",
    ]
    lugha_za_majaribio = {"Kizulu (isiZulu)", "Setswana (Botswana)", "Kinyarwanda",
                          "Kiganda (Luganda)", "Lingala", "Kichewa",
                          "Kiyunani (Greek)", "Kilatini (Latin)", "Kiebrania (Hebrew)"}

    col1, col2 = str_platform.columns(2)
    with col1:
        lugha_chanzo = str_platform.selectbox(tr("source_language"), orodha_lugha, index=1,
                                              key="src_v14_clean")
    with col2:
        lugha_lengwa = str_platform.selectbox(tr("target_language"), orodha_lugha, index=0,
                                              key="trg_v14_clean")
    if lugha_chanzo in lugha_za_majaribio or lugha_lengwa in lugha_za_majaribio:
        str_platform.caption(tr("beta_caption"))
    # Thamani za muktadha zinabaki za Kiswahili (zinatumika na injini); lebo pekee ndiyo inatafsiriwa
    muktadha_chaguo = str_platform.selectbox(
        tr("context_label"),
        ["Kawaida", "Kibiashara", "Kisheria", "Kitiba", "Kielimu", "Kidini", "Kilimo"],
        format_func=lambda c: tr("ctx_" + c),
        key="context_v14_clean")

    with str_platform.expander(tr("dictation_expander")):
        str_platform.caption(tr("speak_in", lugha=lugha_chanzo))
        if hasattr(str_platform, "audio_input"):
            sauti_imla = str_platform.audio_input(tr("record_prompt"), key="imla_rekodi_v14")
        else:
            sauti_imla = str_platform.file_uploader(tr("upload_audio_label"),
                                                   type=["mp3", "wav", "m4a"], key="imla_pakia_v14")
        _orodha_lahaja_imla = orodha_ya_lahaja(lugha_chanzo)
        lahaja_imla = None
        if len(_orodha_lahaja_imla) > 1:
            lahaja_imla = str_platform.selectbox(tr("dialect_label"), _orodha_lahaja_imla,
                                                key=f"imla_lahaja_v14_{lugha_chanzo}")
        sanifisha_imla = False
        if lugha_chanzo == "Kiswahili":
            sanifisha_imla = str_platform.checkbox(
                tr("sanifisha_label"), key="imla_sanifisha_v14")
        if sauti_imla is not None and str_platform.button(tr("dictate_btn"),
                                                         key="imla_btn_v14") and salio_la_bure.ruhusu():
            with str_platform.spinner(tr("listening_spinner")):
                try:
                    imla_matini = ubongo.chakata_sauti_na_imla(
                        sauti_imla, MISIMBO_YA_IMLA.get(lugha_chanzo, "sw"),
                        lahaja=lahaja_imla, muktadha=muktadha_chaguo, sanifisha=sanifisha_imla,
                    )
                except Exception as e:
                    imla_matini = None
                    onyesha_hitilafu("kuandika imla", e)
            if imla_matini:
                salio_la_bure.ongeza(hesabu_maneno(imla_matini))
                str_platform.session_state["trans_v14_clean_box"] = imla_matini[:MAX_CHARS]
                str_platform.success(tr("dictation_done"))
                _inj = getattr(ubongo, "injini_ya_imla", None)
                if _inj:
                    str_platform.caption(tr("imla_engine", injini=_inj))
                _mk = getattr(ubongo, "makosa_ya_imla", None)
                if _mk:
                    str_platform.caption("\u26A0\uFE0F " + " | ".join(_mk))

    # === TAFSIRI YA HATI NZIMA (Word/PDF) ===
    tafsiri_hati.onyesha(
        tafsiri=lambda v, c, l, m: ubongo.chakata_tafsiri_pacha(v, c, l, m),
        hesabu_maneno=hesabu_maneno,
        salio_baki=_salio_la_maneno(),
        kata_maneno=lambda n: (salio_la_bure.ongeza(n), onyesha_salio()),
        chanzo=lugha_chanzo, lengo=lugha_lengwa, muktadha=muktadha_chaguo)

    maandishi_t = str_platform.text_area(
        tr("translate_input"), key="trans_v14_clean_box",
        height=150, max_chars=MAX_CHARS)
    heabu_maneno_t = hesabu_maneno(maandishi_t)

    if maneno_yaliyobaki <= 0:
        _salio_limeisha()
    else:
        kagua_kwanza = str_platform.checkbox(
            tr("precheck_checkbox"), value=True, key="tr_precheck_v15",
            help=tr("precheck_help"))
        if str_platform.button(tr("launch_translate"), key="v14_btn_tr_clean"):
            str_platform.session_state.pop("tafsiri_precheck", None)
            _futa_pc()
            if not maandishi_t.strip():
                str_platform.warning(tr("empty_warning"))
            elif heabu_maneno_t > maneno_yaliyobaki:
                str_platform.warning(tr("words_exceed", maneno=heabu_maneno_t, baki=maneno_yaliyobaki))
            elif not kagua_kwanza:
                _fanya_tafsiri(maandishi_t, lugha_chanzo, lugha_lengwa, muktadha_chaguo)
            else:
                pk = None
                with str_platform.spinner(tr("precheck_spinner")):
                    try:
                        pk = sarufi_bridge.kagua_pamoja(
                            maandishi_t, piga_ai=_piga_ai,
                            piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
                            lugha=lugha_chanzo)
                    except Exception as e:
                        print(f"[tafsiri] ukaguzi wa awali umeshindwa: {type(e).__name__}")
                if pk and pk["issues"]:
                    str_platform.session_state["tafsiri_precheck"] = {
                        "text": maandishi_t, "chanzo": lugha_chanzo, "lengo": lugha_lengwa,
                        "muktadha": muktadha_chaguo,
                        "issues": pk["issues"], "ai": pk["ai_imetumika"],
                        "mwelekeo": pk.get("mwelekeo", "ltr"), "onyo": pk.get("onyo_la_lugha"),
                    }
                else:
                    _fanya_tafsiri(maandishi_t, lugha_chanzo, lugha_lengwa, muktadha_chaguo)

    _inasubiri = str_platform.session_state.pop("tafsiri_inasubiri", None)
    if _inasubiri:
        _fanya_tafsiri(_inasubiri["text"], _inasubiri["chanzo"],
                       _inasubiri["lengo"], _inasubiri["muktadha"])
    _pc = str_platform.session_state.get("tafsiri_precheck")
    if _pc:
        if (_pc["text"], _pc["chanzo"], _pc["lengo"]) != (maandishi_t, lugha_chanzo, lugha_lengwa):
            str_platform.session_state.pop("tafsiri_precheck", None)
            _futa_pc()
        else:
            _onyesha_precheck(_pc)

    _t_mwisho = str_platform.session_state.get("tafsiri_ya_mwisho")
    if _t_mwisho:
        onyesha_jibu(_t_mwisho["tafsiri"], border_color="rgba(255,255,255,0.1)",
                     bg="rgba(255,255,255,0.02)")

        # === UKAGUZI WA PILI === (baada ya tafsiri, kabla mwenye ujumbe hajanakili)
        # Hurudisha tafsiri ya sasa ya mwisho (huenda imesahihishwa); ndiyo inayotumika kwa matamshi.
        _tafsiri_ya_kusema = ukaguzi_wa_pili.onyesha_ukaguzi_wa_pili(
            chanzo=_t_mwisho["asili"],
            matokeo=_t_mwisho["tafsiri"],
            aina="tafsiri",
            lugha=_t_mwisho["lengo"],
            lugha_chanzo=_t_mwisho["chanzo"],
            piga_ai=_piga_ai,
            piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
            ufunguo="tafsiri",
            auto_awali=True,
        )

        # === UKAGUZI WA UAMINIFU === nambari, majina, viungo, sehemu zisizotafsiriwa
        _msimbo = {"kiswahili": "sw", "swahili": "sw", "kiingereza": "en", "english": "en"}
        _uk_alama = hash((_t_mwisho["asili"], _tafsiri_ya_kusema))
        if str_platform.button("\U0001F50E Kagua nambari, majina na sehemu zilizorukwa",
                               key="kagua_uaminifu_btn") and salio_la_bure.ruhusu():
            with str_platform.spinner("Inakagua tafsiri..."):
                try:
                    _uk = ukaguzi_wa_tafsiri.kagua_tafsiri(
                        _t_mwisho["asili"], _tafsiri_ya_kusema,
                        lambda mfumo, ujumbe: (_piga_ai(mfumo, ujumbe), "ai"),
                        lugha_chanzo=_msimbo.get(_t_mwisho["chanzo"].split()[0].lower(), _t_mwisho["chanzo"]),
                        lugha_lengwa=_msimbo.get(_t_mwisho["lengo"].split()[0].lower(), _t_mwisho["lengo"]))
                    str_platform.session_state["ukaguzi_uaminifu"] = (_uk_alama, _uk)
                except Exception as e:
                    onyesha_hitilafu("kukagua tafsiri", e)
        _uk_zamani = str_platform.session_state.get("ukaguzi_uaminifu")
        if _uk_zamani and _uk_zamani[0] == _uk_alama:
            _uk = _uk_zamani[1]
            str_platform.metric("Alama ya uaminifu", f"{_uk['alama']}/100")
            str_platform.caption(_uk["hukumu"])
            if _uk["ai"] is False:
                str_platform.caption("AI haikupatikana: ukaguzi wa msingi pekee umefanyika.")
            if _uk["ukaguzi_umekatwa"]:
                str_platform.caption("Maandishi ni marefu: AI imekagua sehemu ya mwanzo tu.")
            for _m in _uk["matatizo"]:
                _nukuu = f" \u00ab{_m['original']}\u00bb" if _m["original"] else ""
                _pendekezo = f" Pendekezo: {_m['suggestion']}" if _m["suggestion"] else ""
                str_platform.write(f"- {_m['maelezo']}{_nukuu}{_pendekezo}")

            # === REKEBISHA MAKOSA YALIYOPATIKANA === tafsiri mpya bila kukagua tena, yenye kitufe cha pili cha kunakili
            _tafsiri_mpya = marekebisho_ya_ukaguzi.onyesha_kitufe(
                _t_mwisho["asili"], _tafsiri_ya_kusema, _uk,
                lambda mfumo, ujumbe: (_piga_ai(mfumo, ujumbe), "ai"),
                lugha_chanzo=_t_mwisho["chanzo"], lugha_lengwa=_t_mwisho["lengo"],
                inaruhusiwa=salio_la_bure.ruhusu)
            if _tafsiri_mpya:
                _tafsiri_ya_kusema = _tafsiri_mpya      # matamshi, muhtasari na uhariri vitatumia tafsiri mpya

        # === NAMBA (bila AI) === namba zilizopotea au kuongezeka ghafla
        _nb = kanuni_za_jamii.namba_zilizotofautiana(_t_mwisho["asili"], _tafsiri_ya_kusema)
        if _nb["zimepotea"] or _nb["zimeongezeka"]:
            str_platform.warning(
                "\u26A0\uFE0F Namba hazilingani kati ya asili na tafsiri. "
                + (f"Zilizopotea: {', '.join(_nb['zimepotea'][:10])}. " if _nb["zimepotea"] else "")
                + (f"Zilizoongezeka: {', '.join(_nb['zimeongezeka'][:10])}." if _nb["zimeongezeka"] else ""))

        # === REKEBISHA MWENYEWE === mtumiaji anahariri, Sarufi inajifunza (hakitozwi salio)
        _tafsiri_ya_kusema = marekebisho_ya_mtumiaji_ui.onyesha(
            _tafsiri_ya_kusema, "tafsiri", piga_ai=_piga_ai, lugha=_t_mwisho["lengo"])

        # Muhtasari (hautozwi salio): wa tafsiri ya mwisho au wa maandishi asili
        # Thamani za radio zinabaki "Tafsiri"/"Maandishi asili" (zinatumika kwenye mantiki); lebo ndiyo inatafsiriwa
        _muh_chanzo = str_platform.radio(
            tr("summary_source_label"), ["Tafsiri", "Maandishi asili"],
            format_func=lambda v: tr("opt_translation") if v == "Tafsiri" else tr("opt_original"),
            key="muh_mtafsiri_chanzo", horizontal=True)
        muhtasari.onyesha_muhtasari(
            _tafsiri_ya_kusema if _muh_chanzo == "Tafsiri" else _t_mwisho["asili"],
            piga_ai=_piga_ai,
            piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
            ufunguo="mtafsiri_" + ("t" if _muh_chanzo == "Tafsiri" else "a"),
            tafsiri_fn=_tafsiri_ya_video)

        str_platform.caption(tr("listen_caption"))
        with str_platform.expander(tr("speech_settings")):
            _lh_lengo = orodha_ya_lahaja(_t_mwisho["lengo"])
            _lh_asili = orodha_ya_lahaja(_t_mwisho["chanzo"])
            mk1, mk2 = str_platform.columns(2)
            with mk1:
                lahaja_lengo = (str_platform.selectbox(tr("dialect_translation"), _lh_lengo,
                                                       key=f"lahaja_lengo_{_t_mwisho['lengo']}")
                                if len(_lh_lengo) > 1 else None)
                sauti_chaguo = str_platform.selectbox(tr("voice_label"), SAUTI_ZA_GEMINI,
                                                     key="sauti_chaguo_tafsiri")
            with mk2:
                lahaja_asili = (str_platform.selectbox(tr("dialect_original"), _lh_asili,
                                                       key=f"lahaja_asili_{_t_mwisho['chanzo']}")
                                if len(_lh_asili) > 1 else None)
                kasi_chaguo = str_platform.selectbox(tr("speed_label"), list(KASI_ZA_SAUTI.keys()),
                                                    key="kasi_chaguo_tafsiri")
        sc1, sc2 = str_platform.columns(2)
        with sc1:
            if str_platform.button(tr("listen_translation", lugha=_t_mwisho["lengo"]),
                                   key="sikiliza_tafsiri_btn") and salio_la_bure.ruhusu(
                                       hesabu_maneno(_tafsiri_ya_kusema)):
                with str_platform.spinner(tr("generating_audio")):
                    try:
                        str_platform.session_state["tafsiri_sauti_lengo"] = ubongo.zindua_jifunze_lugha_audio(
                            _tafsiri_ya_kusema, _t_mwisho["lengo"], lahaja=lahaja_lengo,
                            sauti=sauti_chaguo, kasi=kasi_chaguo)
                        salio_la_bure.ongeza(hesabu_maneno(_tafsiri_ya_kusema))
                    except Exception as e:
                        onyesha_hitilafu("kuzalisha sauti ya tafsiri", e)
        with sc2:
            if str_platform.button(tr("listen_original", lugha=_t_mwisho["chanzo"]),
                                   key="sikiliza_asili_btn") and salio_la_bure.ruhusu(
                                       hesabu_maneno(_t_mwisho["asili"])):
                with str_platform.spinner(tr("generating_audio")):
                    try:
                        str_platform.session_state["tafsiri_sauti_asili"] = ubongo.zindua_jifunze_lugha_audio(
                            _t_mwisho["asili"], _t_mwisho["chanzo"], lahaja=lahaja_asili,
                            sauti=sauti_chaguo, kasi=kasi_chaguo)
                        salio_la_bure.ongeza(hesabu_maneno(_t_mwisho["asili"]))
                    except Exception as e:
                        onyesha_hitilafu("kuzalisha sauti ya maandishi asili", e)
        if str_platform.session_state.get("tafsiri_sauti_lengo"):
            str_platform.caption(tr("pron_translation", lugha=_t_mwisho["lengo"]))
            str_platform.audio(str_platform.session_state["tafsiri_sauti_lengo"], format="audio/wav")
        if str_platform.session_state.get("tafsiri_sauti_asili"):
            str_platform.caption(tr("pron_original", lugha=_t_mwisho["chanzo"]))
            str_platform.audio(str_platform.session_state["tafsiri_sauti_asili"], format="audio/wav")


elif "kamusi" in chaguo_menyu:
    str_platform.markdown(
        f"<h3 style='color: #D97706;'>{html.escape(tr('title_kamusi'))}</h3>",
        unsafe_allow_html=True)
    with str_platform.form("kamusi_fomu", **_ARG_ZA_FOMU):
        msamiati = str_platform.text_input(tr("dict_input"), key="kamusi_input_v14_clean", max_chars=100)
        _kamusi_tuma = str_platform.form_submit_button(tr("dict_search_btn"))
    if _kamusi_tuma and msamiati.strip():
        str_platform.session_state["kamusi_neno"] = " ".join(msamiati.split())
        str_platform.session_state["kamusi_ai_kwa"] = None
        str_platform.session_state["kamusi_ai_imeshindwa"] = None
    if str_platform.session_state.get("kamusi_neno"):
        _onyesha_utafutaji_wa_kamusi(str_platform.session_state["kamusi_neno"])


elif "sauti" in chaguo_menyu:
    str_platform.markdown(
        f"<h3 style='color: #D97706;'>{html.escape(tr('title_sauti'))}</h3>",
        unsafe_allow_html=True)
    # Vichupo vyote vionekane: vikikosa nafasi vinahamia mstari unaofuata (simu pia)
    str_platform.markdown(
        "<style>[data-testid='stTabs'] [role='tablist']{flex-wrap:wrap !important;overflow:visible !important;"
        "height:auto !important;row-gap:4px;}"
        "[data-testid='stTabs'] [role='tab']{flex:0 0 auto;}</style>", unsafe_allow_html=True)
    t_imla, t_youtube, t_tts, t_pod, t_jifunze, t_mkalimani = str_platform.tabs([
        tr("tab_imla"), tr("tab_youtube"), maandishi_kuwa_sauti.jina_la_kichupo(),
        studio_ya_podcast.jina_la_kichupo(), tr("tab_learn"), Mkarimani.jina_la_kichupo()])

    with t_mkalimani:
        Mkarimani.onyesha(ubongo, list(MISIMBO_YA_IMLA.keys()), hesabu_maneno, salio_la_bure, ni_premium)

    with t_imla:
        _lugha_imla_tab = str_platform.selectbox(tr("audio_language"),
                                                 list(MISIMBO_YA_IMLA.keys()),
                                                 key="sauti_imla_lugha")
        _lh_imla_tab = orodha_ya_lahaja(_lugha_imla_tab)
        lahaja_imla_tab = (str_platform.selectbox(tr("dialect_label"), _lh_imla_tab,
                                                  key=f"sauti_imla_lahaja_{_lugha_imla_tab}")
                           if len(_lh_imla_tab) > 1 else None)
        sanifisha_imla_tab = False
        if _lugha_imla_tab == "Kiswahili":
            sanifisha_imla_tab = str_platform.checkbox(
                tr("sanifisha_label"),
                key="sauti_imla_sanifisha")
        boresha_kwa_mbali = str_platform.checkbox(
            tr("boost_audio"),
            value=True, key="sauti_imla_boresha")
        str_platform.markdown(tr("record_live"))
        if hasattr(str_platform, "audio_input"):
            sauti_iliyorekodiwa = str_platform.audio_input(tr("record_start"),
                                                          key="sauti_imla_rekodi_tab")
        else:
            sauti_iliyorekodiwa = None
            str_platform.warning(tr("old_streamlit"))
        str_platform.markdown(tr("upload_audio_md"))
        sauti_iliyopakiwa = str_platform.file_uploader(
            tr("upload_audio_file"), type=["mp3", "wav", "m4a"],
            key="whisper_audio_uploader")
        str_platform.caption(tr("seminar_caption"))

        audio_file = sauti_iliyorekodiwa if sauti_iliyorekodiwa is not None else sauti_iliyopakiwa
        if audio_file is not None:
            aina_sauti = getattr(audio_file, "type", None) or "audio/wav"
            str_platform.audio(audio_file.getvalue(), format=aina_sauti)
            if str_platform.button(tr("whisper_btn"), key="zindua_whisper_v3_btn") and salio_la_bure.ruhusu():
                str_platform.session_state.pop("imla_tab_matokeo", None)
                res_sauti = None
                injini_za_imla = []
                makosa_za_imla = []
                try:
                    data_sauti = audio_file.getvalue()
                    jina_sauti = getattr(audio_file, "name", "sauti.wav") or "sauti.wav"
                    ni_wav = jina_sauti.lower().endswith(".wav") or "wav" in aina_sauti.lower()
                    if ni_wav:
                        if boresha_kwa_mbali:
                            data_sauti, db_zilizoongezwa = boresha_sauti_wav(data_sauti)
                            if db_zilizoongezwa > 0:
                                str_platform.info(tr("boosted_info", db=f"{db_zilizoongezwa:.0f}"))
                        vipande = gawa_wav_vipande(data_sauti)
                    else:
                        vipande = [data_sauti]
                    matini_zote = []
                    upau = str_platform.progress(0.0, text=tr("progress_start"))
                    for n, kipande in enumerate(vipande, start=1):
                        faili_kipande = _FailiLaSauti(
                            kipande,
                            jina_sauti if len(vipande) == 1 else f"sauti_{n}.wav",
                            aina_sauti if len(vipande) == 1 else "audio/wav")
                        matini_zote.append(ubongo.chakata_sauti_na_imla(
                            faili_kipande, MISIMBO_YA_IMLA.get(_lugha_imla_tab, "sw"),
                            lahaja=lahaja_imla_tab, sanifisha=sanifisha_imla_tab))
                        _inj = getattr(ubongo, "injini_ya_imla", None)
                        if _inj and _inj not in injini_za_imla:
                            injini_za_imla.append(_inj)
                        for _m in (getattr(ubongo, "makosa_ya_imla", None) or []):
                            if _m not in makosa_za_imla:
                                makosa_za_imla.append(_m)
                        upau.progress(n / len(vipande),
                                     text=tr("chunk_done", n=n, jumla=len(vipande)))
                    upau.empty()
                    res_sauti = "\n\n".join(m for m in matini_zote if m)
                except Exception as e:
                    res_sauti = None
                    onyesha_hitilafu("kuandika imla", e)
                if res_sauti:
                    salio_la_bure.ongeza(hesabu_maneno(res_sauti))
                    # Hifadhi ili matini isipotee app inapo-rerun (mfano mteja akichagua aina ya muhtasari)
                    str_platform.session_state["imla_tab_matokeo"] = {
                        "matini": res_sauti, "injini": injini_za_imla, "makosa": makosa_za_imla}

        _imla = str_platform.session_state.get("imla_tab_matokeo")
        if _imla:
            str_platform.success(tr("dictation_complete"))
            if _imla["injini"]:
                str_platform.caption(tr("imla_engine", injini=", ".join(_imla["injini"])))
            if _imla["makosa"]:
                str_platform.caption("\u26A0\uFE0F " + " | ".join(_imla["makosa"]))
            onyesha_jibu(_imla["matini"])
            str_platform.download_button(tr("download_notes"), weka_alama(_imla["matini"]),
                                        file_name="imla_notes.txt", key="pakua_imla_notes")
            muhtasari_sauti.onyesha_muhtasari(_imla["matini"], piga_ai=_piga_ai, ufunguo="imla")

    with t_youtube:
        youtube_imla.onyesha_youtube_imla(
            piga_ai=_piga_ai,
            piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
            tafsiri_fn=_tafsiri_ya_video,
            ni_premium=ni_premium,
        )
        # Muhtasari wa matini ya video (inayotumia marekebisho ya mteja kwenye kisanduku)
        _yt = str_platform.session_state.get("yt_imla_yt_matokeo")
        if _yt:
            muhtasari_sauti.onyesha_muhtasari(
                str_platform.session_state.get("yt_imla_yt_eneo") or _yt["mhariri"],
                piga_ai=_piga_ai, ufunguo="youtube")

    with t_tts:
        # --- Maandishi kuwa Sauti: mtumiaji anaandika maneno, mfumo unayageuza kuwa sauti ---
        maandishi_kuwa_sauti.onyesha(
            ubongo, list(MISIMBO_YA_IMLA.keys()), orodha_ya_lahaja, SAUTI_ZA_GEMINI, list(KASI_ZA_SAUTI.keys()),
            KIKOMO_CHA_HERUFI_ZA_SAUTI, hesabu_maneno, salio_la_bure, ni_premium, onyesha_hitilafu)

    with t_pod:
        # --- Studio ya Podcast: wazungumzaji wengi (kila mmoja na sauti yake) + rekodi za mteja ---
        studio_ya_podcast.onyesha(
            ubongo, list(MISIMBO_YA_IMLA.keys()), orodha_ya_lahaja, SAUTI_ZA_GEMINI, list(KASI_ZA_SAUTI.keys()),
            maandishi_kuwa_sauti.STAILI, JINSIA_YA_SAUTI_ZA_GEMINI, hesabu_maneno, salio_la_bure, ni_premium,
            onyesha_hitilafu)

    with t_jifunze:
        # --- Mwalimu wa Sauti (mazungumzo ya kuongea): inatumia injini za CerebralCortex na salio la maneno ---
        def _tutor_speak(text, lugha, sauti, kasi):
            lh = (orodha_ya_lahaja(lugha) or [None])[0]
            # v4.1: sauti ya mwalimu yenye hisia (Gemini TTS); huduma nyingine hazitumii mtindo
            return ubongo.zindua_jifunze_lugha_audio(text, lugha, lahaja=lh, sauti=sauti, kasi=kasi,
                                                     mtindo="a warm, patient, encouraging teacher, smiling while speaking")

        def _tutor_usage(user_text, jibu):
            if not ni_premium:
                salio_la_bure.ongeza(hesabu_maneno(f"{user_text} {jibu}"))

        # Lugha 14 za mwalimu. Majina lazima yalingane hasa na funguo za LANGS ndani ya voice_tutor.py.
        _MSIMBO_WA_MWALIMU = {
            "Kiswahili": "sw", "Kiingereza": "en", "Kifaransa": "fr", "Kiarabu": "ar",
            "Kireno": "pt", "Kichina": "zh", "Kihispania": "es", "Kijerumani": "de",
            "Kizulu (isiZulu)": "zu", "Setswana (Botswana)": "tn", "Kinyarwanda": "rw",
            "Kiganda (Luganda)": "lg", "Lingala": "ln", "Kichewa": "ny",
        }

        def _tutor_transcribe(wav_bytes, lugha):
            # Injini ile ile ya imla ya app (Gemini -> Groq -> OpenAI, pamoja na marekebisho ya tahajia)
            return ubongo.chakata_sauti_na_imla(
                _FailiLaSauti(wav_bytes, "sauti.wav", "audio/wav"), _MSIMBO_WA_MWALIMU.get(lugha, "sw"))

        voice_tutor.render_voice_tutor(
            speak_fn=_tutor_speak,
            allow_turn=lambda: _salio_la_maneno() > 0,
            usage_hook=_tutor_usage,
            gemini_client=getattr(ubongo, "gemini_client", None),
            text_model=getattr(ubongo, "gemini_modeli", None),
            chat_fn=_piga_ai,                 # Gemini -> Groq -> OpenAI, kama huduma zingine
            transcribe_fn=_tutor_transcribe,
            voices=SAUTI_ZA_GEMINI,
            paces=list(KASI_ZA_SAUTI.keys()),
            languages=list(_MSIMBO_WA_MWALIMU.keys()),
            alama=None if ni_premium else ALAMA_YA_CHANZO,   # hakuna alama kwa waliolipia
        )

        # --- Chombo cha zamani: andika maandishi, sikiliza matamshi ---
        str_platform.write("---")
        with str_platform.expander("\U0001F50A Sikiliza maandishi yoyote (TTS)"):
            maandishi_sauti = str_platform.text_area(
                tr("tts_input"),
                value="Karibu kwenye chombo cha Ourworthlinks Business.",
                key="tts_zamani_input_box", max_chars=MAX_CHARS)
            lugha_tutorial = str_platform.selectbox(
                tr("tts_language"),
                ["Kiswahili", "Kiingereza", "Kifaransa", "Kiarabu", "Kireno", "Kichina"],
                key="tts_zamani_lang_select")
            _lh_tts = orodha_ya_lahaja(lugha_tutorial)
            tc1, tc2, tc3 = str_platform.columns(3)
            with tc1:
                lahaja_tts = (str_platform.selectbox(tr("dialect_short"), _lh_tts,
                                                    key=f"tts_zamani_lahaja_{lugha_tutorial}")
                              if len(_lh_tts) > 1 else None)
            with tc2:
                sauti_tts = str_platform.selectbox(tr("voice_label"), SAUTI_ZA_GEMINI, key="tts_zamani_sauti_select")
            with tc3:
                kasi_tts = str_platform.selectbox(tr("speed_label"), list(KASI_ZA_SAUTI.keys()),
                                                  key="tts_zamani_kasi_select")
            if str_platform.button(tr("gen_btn"), key="zalisha_tts_btn_zamani"):
                with str_platform.spinner(tr("generating_audio")):
                    try:
                        audio_bytes = ubongo.zindua_jifunze_lugha_audio(
                            maandishi_sauti, lugha_tutorial, lahaja=lahaja_tts,
                            sauti=sauti_tts, kasi=kasi_tts)
                    except Exception as e:
                        audio_bytes = None
                        onyesha_hitilafu("kuzalisha sauti", e)
                if audio_bytes:
                    str_platform.audio(audio_bytes, format="audio/wav")
                    _injini = getattr(ubongo, "injini_ya_sauti", None)
                    if _injini:
                        str_platform.caption(tr("voice_engine", injini=_injini))


str_platform.write("---")
skin_appearance.render_bottom_revenue_banner(ni_premium=ni_premium)
