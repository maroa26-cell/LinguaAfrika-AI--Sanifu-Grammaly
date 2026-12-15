"""youtube_imla.py  v1.1
Kipengele cha Lingual Africa Sanifu: mteja anaweka kiungo cha YouTube, mfumo unaandika
maneno yote ya video, UNAYAHARIRI kabla ya kumpa matokeo, kisha anapata kitufe cha kunakili.

Hautozwi salio la maneno 600 (kama Muhtasari na Ukaguzi wa Pili).
Chanzo cha maneno: manukuu (captions) ya YouTube kupitia kifurushi `youtube-transcript-api`,
na akiba ya Gemini (kusikiliza video moja kwa moja).

Mabadiliko ya v1.1:
  - Kikomo cha matumizi kwa watumiaji wa bure (video KIKOMO_VIDEO_BURE kwa kipindi, na
    maneno KIKOMO_MANENO_BURE kwa video). Premium hana kikomo cha idadi ya video.
  - Proxy: Secret YOUTUBE_PROXY_URL sasa inasomwa (inapunguza kuzuiwa kwa seva za cloud na YouTube).
  - Aya hazipotei tena (gawa_vipande na ukataji wa video ndefu).
  - Majina ya lugha 12 yanatambulika; "Kutoka lugha" inaweza kurekebishwa na mteja.
  - _toa_maandishi haionyeshi JSON ghafi; _ni_kikomo haikosei tena kwa namba 429 ndani ya maandishi.

Matumizi kwenye app.py:
    import youtube_imla
    ...
    with t_youtube:
        youtube_imla.onyesha_youtube_imla(
            piga_ai=_piga_ai,
            piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
            tafsiri_fn=_tafsiri_ya_video,
            ni_premium=ni_premium,
        )
"""
import html
import time
import json
import re

import requests
import streamlit as st
import streamlit.components.v1 as components

import salio_la_bure

# --- Alama ya chanzo kwa watumiaji wa bure -------------------------------------------------
# app.py huweka st.session_state["alama_ya_chanzo"] kila ombi: maandishi ya alama kwa mtumiaji wa bure,
# au None kwa Premium. (session_state ni ya kipindi kimoja, kwa hiyo watumiaji hawachanganyikani.)
def _na_alama(matini, ni_premium=None):
    """Hurudisha matini na alama ya chanzo kwa mtumiaji wa bure. Premium: matini kama ilivyo."""
    if ni_premium or not matini:
        return matini
    alama = st.session_state.get("alama_ya_chanzo")
    if not alama:
        return matini
    return f"{str(matini).rstrip()}\n\n{alama}\n"


LUGHA_ZA_MANUKUU = {
    "Tambua yenyewe": None,
    "Kiswahili": ["sw"],
    "Kiingereza (English)": ["en", "en-US", "en-GB"],
    "Kifaransa": ["fr"],
    "Kiarabu": ["ar"],
    "Kireno (Portugu\u00eas)": ["pt", "pt-BR", "pt-PT"],
}

ORODHA_YA_TAFSIRI = [
    "Kiswahili", "Kiingereza (English)", "Kifaransa", "Kiarabu",
    "Kichina (Mandarin)", "Kireno (Portugu\u00eas)", "Kizulu (isiZulu)", "Setswana (Botswana)",
    "Kinyarwanda", "Kiganda (Luganda)", "Lingala", "Kichewa",
]
# Majina ya lugha zote 12 za orodha ya tafsiri, kwa msimbo wa herufi 2
_MAJINA_YA_LUGHA = {
    "sw": "Kiswahili", "en": "Kiingereza (English)", "fr": "Kifaransa", "ar": "Kiarabu",
    "zh": "Kichina (Mandarin)", "pt": "Kireno (Portugu\u00eas)", "zu": "Kizulu (isiZulu)",
    "tn": "Setswana (Botswana)", "rw": "Kinyarwanda", "lg": "Kiganda (Luganda)",
    "ln": "Lingala", "ny": "Kichewa",
}
# Gemini inaweza kurudisha msimbo wa herufi 3; tunaubadilisha kuwa wa herufi 2
_MIBADALA_YA_MISIMBO = {
    "swa": "sw", "eng": "en", "fra": "fr", "fre": "fr", "ara": "ar", "por": "pt",
    "zho": "zh", "chi": "zh", "zul": "zu", "tsn": "tn", "kin": "rw", "lug": "lg",
    "lin": "ln", "nya": "ny",
}

MANENO_KWA_KIPANDE = 800      # ukubwa wa kipande kimoja cha uhariri (vipande vichache = simu chache za AI)
KIKOMO_CHA_MANENO = 30000     # kinga ya video ndefu mno (Premium)
KIKOMO_VIDEO_BURE = 2         # video ngapi mtumiaji wa bure anaruhusiwa kwa kipindi kimoja
KIKOMO_MANENO_BURE = 8000     # maneno mengi zaidi kwa video moja kwa mtumiaji wa bure
_MUHURI = "yt_imla_"


def _jina_la_lugha(msimbo, mbadala=None):
    """Jina la lugha (kwa orodha ya tafsiri) kutoka msimbo kama 'sw', 'en-US', 'zul'.
    Msimbo usiojulikana ('und') ukipewa, hutumia lugha aliyochagua mteja, au Kiswahili."""
    b = str(msimbo or "").lower().replace("_", "-").split("-")[0]
    b = _MIBADALA_YA_MISIMBO.get(b, b)
    j = _MAJINA_YA_LUGHA.get(b)
    if j:
        return j
    if mbadala in ORODHA_YA_TAFSIRI:
        return mbadala
    return "Kiswahili"


# ----------------------------------------------------------------------------------------
# 1. Kiungo -> video id
# ----------------------------------------------------------------------------------------
_MIFUMO_YA_ID = [
    r"(?:youtu\.be/)([A-Za-z0-9_-]{11})",
    r"(?:youtube\.com|youtube-nocookie\.com)/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/|v/)([A-Za-z0-9_-]{11})",
]


def toa_video_id(kiungo):
    k = str(kiungo or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", k):
        return k
    for m in _MIFUMO_YA_ID:
        r = re.search(m, k)
        if r:
            return r.group(1)
    return None


def _kichwa_cha_video(video_id):
    try:
        r = requests.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
            timeout=8)
        if r.status_code == 200:
            return r.json().get("title", "")
    except Exception:
        pass
    return ""


# ----------------------------------------------------------------------------------------
# 2. Kuvuta manukuu
# ----------------------------------------------------------------------------------------
class KosaLaYouTube(Exception):
    """Kosa lenye ujumbe tayari wa kumwonyesha mtumiaji."""


def _maandishi_ya_kipande(s):
    if isinstance(s, dict):
        return s.get("text", "")
    return getattr(s, "text", "") or ""


def _secret(jina):
    try:
        return str(st.secrets.get(jina) or "").strip()
    except Exception:
        return ""


def _proxy_url():
    """Proxy ya hiari (YOUTUBE_PROXY_URL kwenye Secrets), mf. http://mtumiaji:nenosiri@mwenyeji:bandari.
    YouTube huzuia IP za seva za cloud; proxy ya makazi inapunguza tatizo hilo."""
    return _secret("YOUTUBE_PROXY_URL")


def _orodha_ya_manukuu(video_id):
    from youtube_transcript_api import YouTubeTranscriptApi
    proxy = _proxy_url()
    try:  # toleo jipya (>=1.0)
        if proxy:
            from youtube_transcript_api.proxies import GenericProxyConfig
            api = YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy))
        else:
            api = YouTubeTranscriptApi()
        return api.list(video_id)
    except (TypeError, AttributeError, ImportError):
        pass
    # toleo la zamani (0.x)
    if proxy:
        return YouTubeTranscriptApi.list_transcripts(video_id, proxies={"http": proxy, "https": proxy})
    return YouTubeTranscriptApi.list_transcripts(video_id)


def vuta_manukuu(video_id, lugha=None):
    """Hurudisha (matini, msimbo_wa_lugha, ni_ya_kutengenezwa_na_mashine)."""
    try:
        import youtube_transcript_api  # noqa: F401
    except ImportError:
        raise KosaLaYouTube(
            "Kifurushi cha youtube-transcript-api hakijawekwa. "
            "Ongeza `youtube-transcript-api>=1.0.0` kwenye requirements.txt.")
    try:
        orodha = _orodha_ya_manukuu(video_id)
        wote = list(orodha)
        if not wote:
            raise KosaLaYouTube("Video hii haina manukuu (captions).")
        chaguo = None
        if lugha:
            for t in wote:  # manukuu ya mtu kwanza, kisha ya mashine
                if not t.is_generated and t.language_code in lugha:
                    chaguo = t; break
            if chaguo is None:
                for t in wote:
                    if t.language_code in lugha:
                        chaguo = t; break
            if chaguo is None:
                raise KosaLaYouTube(
                    "Video haina manukuu ya lugha uliyochagua. Chagua 'Tambua yenyewe'.")
        else:
            chaguo = next((t for t in wote if not t.is_generated), wote[0])
        vipande = chaguo.fetch()
        matini = " ".join(_maandishi_ya_kipande(s).replace("\n", " ") for s in vipande)
        matini = re.sub(r"\[[^\]]{0,25}\]", " ", matini)   # [Muziki], [Applause]
        matini = re.sub(r"\s+", " ", matini).strip()
        if not matini:
            raise KosaLaYouTube("Manukuu yamepatikana lakini hayana maneno.")
        return matini, chaguo.language_code, bool(chaguo.is_generated)
    except KosaLaYouTube:
        raise
    except Exception as e:
        jina = type(e).__name__
        if jina in ("RequestBlocked", "IpBlocked"):
            raise KosaLaYouTube(
                "YouTube imezuia seva hii kuvuta manukuu (inatokea kwenye seva za cloud). "
                "Suluhisho: pakua sauti ya video, kisha tumia kichupo cha 'Imla na Nakala' kuipakia.")
        if jina in ("TranscriptsDisabled", "NoTranscriptFound"):
            raise KosaLaYouTube("Video hii haina manukuu au mmiliki ameyazima.")
        if jina in ("VideoUnavailable", "VideoUnplayable"):
            raise KosaLaYouTube("Video haipatikani (imefutwa, ni ya faragha au imezuiwa).")
        if jina == "AgeRestricted":
            raise KosaLaYouTube("Video ina kikomo cha umri, siwezi kuvuta manukuu yake.")
        print(f"[youtube_imla] {jina}: {e}")
        raise KosaLaYouTube(f"Imeshindikana kuvuta manukuu ({jina}). Jaribu tena au tumia kiungo kingine.")


# ----------------------------------------------------------------------------------------
# 2b. Akiba: Gemini isikilize video moja kwa moja (inafanya kazi hata YouTube ikizuia seva)
# ----------------------------------------------------------------------------------------
def _gemini_key_ya_youtube():
    """Ufunguo wa pekee wa YouTube (salio lake lenyewe). Tupu kama haujawekwa."""
    return _secret("GEMINI_API_KEY_YOUTUBE")


def _gemini_key():
    # Ufunguo wa YouTube ukiwekwa, ndio pekee unaotumika (hakuna kurudi kwenye ufunguo mkuu).
    return _gemini_key_ya_youtube() or _secret("GEMINI_API_KEY")


_MODELI_CACHE = {}
_MODELI_YA_MSINGI = "gemini-2.5-flash"


def _chagua_modeli(client):
    """Secret GEMINI_MODEL_YOUTUBE ikiwekwa, ndiyo inayotumika. Vinginevyo: flash ya toleo la juu kabisa
    inayopatikana kwenye akaunti (inakumbukwa), na gemini-2.5-flash kama kila kitu kikishindwa."""
    m = _secret("GEMINI_MODEL_YOUTUBE")
    if m:
        return m
    if "flash" in _MODELI_CACHE:
        return _MODELI_CACHE["flash"]
    try:
        bora = _modeli_ya_flash_ya_hivi_karibuni(client)
    except Exception as e:
        print(f"[youtube_imla] imeshindwa kuorodhesha modeli: {type(e).__name__}: {e}")
        bora = None
    if bora:
        _MODELI_CACHE["flash"] = bora
        return bora
    return _MODELI_YA_MSINGI


def _debug_imewashwa():
    return _secret("AI_DEBUG").lower() in ("1", "true", "yes", "ndiyo")


def _modeli_ya_flash_ya_hivi_karibuni(client):
    """Inatafuta modeli ya 'gemini-X.Y-flash' ya toleo la juu kabisa inayopatikana kwenye akaunti."""
    bora, toleo_bora = None, -1.0
    for m in client.models.list():
        jina = str(getattr(m, "name", "") or "")
        r = re.fullmatch(r"(?:models/)?(gemini-(\d+(?:\.\d+)?)-flash)", jina)
        if r and float(r.group(2)) > toleo_bora:
            bora, toleo_bora = r.group(1), float(r.group(2))
    return bora


def _ni_kikomo(t):
    """Kikomo cha matumizi (429 / quota). Namba 429 lazima isimame peke yake, si sehemu ya namba nyingine."""
    return bool(re.search(r"(?<!\d)429(?!\d)", t)) or "quota" in t or "resource_exhausted" in t \
        or "rate limit" in t


def _ni_hitilafu_ya_seva(e):
    """Hitilafu za 5xx kutoka kwa seva za Google (mara nyingi za muda)."""
    return type(e).__name__ == "ServerError" or bool(re.match(r"^\s*5\d\d\b", str(e)))


def _ni_ufikiaji(t):
    return any(x in t for x in ("private", "unlisted", "permission", "invalid_argument", "failed_precondition"))


def _piga_ai_ya_youtube(mfumo, mtumiaji):
    """Uhariri kwa ufunguo wa YouTube pekee. Hurudisha maandishi ya JSON. Ikishindwa, hutupa kosa
    (hariri_kipande kisha hurudisha kipande asili; hakuna matumizi ya ufunguo mkuu)."""
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=_gemini_key_ya_youtube())
    config = types.GenerateContentConfig(system_instruction=mfumo,
                                         response_mime_type="application/json")
    modeli = _chagua_modeli(client)
    try:
        jibu = client.models.generate_content(model=modeli, contents=mtumiaji, config=config)
    except Exception as e:
        t = str(e).lower()
        if _ni_kikomo(t) or not any(x in t for x in ("404", "not found", "no longer", "deprecat", "not supported")):
            raise
        mbadala = _modeli_ya_flash_ya_hivi_karibuni(client)
        if not mbadala or mbadala == modeli:
            raise
        jibu = client.models.generate_content(model=mbadala, contents=mtumiaji, config=config)
    return jibu.text


def nakili_kwa_gemini(video_id, lugha_jina="Tambua yenyewe"):
    """Gemini inapokea kiungo cha video ya umma na kuandika maneno yote. Hurudisha (matini, msimbo_wa_lugha)."""
    key = _gemini_key()
    if not key:
        raise KosaLaYouTube("Ufunguo wa Gemini haupo kwenye Secrets (GEMINI_API_KEY_YOUTUBE au GEMINI_API_KEY), "
                            "kwa hiyo siwezi kusikiliza video moja kwa moja.")
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        raise KosaLaYouTube("Kifurushi cha google-genai hakijawekwa kwenye requirements.txt.")

    url = f"https://www.youtube.com/watch?v={video_id}"
    kidokezo_cha_lugha = (f"Lugha inayozungumzwa inatarajiwa kuwa {lugha_jina}. "
                          if lugha_jina and lugha_jina != "Tambua yenyewe" else "")
    maelekezo = (
        "Andika neno kwa neno maneno yote yanayosemwa kwenye video hii (transcription kamili). "
        + kidokezo_cha_lugha +
        "USIFUPISHE, USITAFSIRI, na USIONGEZE maelezo yako. Baki kwenye lugha ile ile inayozungumzwa. "
        "Weka vituo na aya. Usiandike muziki, makofi wala maelezo ya picha. Usitaje majina ya wasemaji. "
        "Mstari wa kwanza wa jibu lako uwe huu tu: LUGHA=<msimbo wa ISO 639-1 wa lugha kuu, mfano sw au en>. "
        "Kisha acha mstari mtupu na uandike maandishi yote."
    )
    try:
        try:  # video ndefu huchukua muda: ruhusu hadi dakika 10 kwa ombi moja
            client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=600_000))
        except Exception:
            client = genai.Client(api_key=key)
        maudhui = types.Content(parts=[
            types.Part(file_data=types.FileData(file_uri=url)),
            types.Part(text=maelekezo),
        ])
        try:  # azimio la chini: tunahitaji sauti tu, inapunguza gharama
            config = types.GenerateContentConfig(
                media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW)
        except Exception:
            config = None
        modeli = _chagua_modeli(client)
        jibu, kosa_la_mwisho = None, None
        for jaribio in range(5):
            try:
                kw = {"config": config} if config is not None else {}
                jibu = client.models.generate_content(model=modeli, contents=maudhui, **kw)
                break
            except Exception as e:
                kosa_la_mwisho = e
                t = str(e).lower()
                print(f"[youtube_imla] jaribio {jaribio + 1} (modeli={modeli}, config={config is not None}) "
                      f"limeshindwa: {type(e).__name__}: {e}")
                if _ni_kikomo(t):
                    raise
                if _ni_hitilafu_ya_seva(e):
                    # hitilafu ya seva za Google: subiri kidogo kisha jaribu tena (hadi mara 4)
                    if jaribio >= 3:
                        raise
                    if jaribio == 2:  # jaribu modeli mbadala kabla ya jaribio la mwisho
                        mbadala = _modeli_ya_flash_ya_hivi_karibuni(client)
                        if mbadala and mbadala != modeli:
                            print(f"[youtube_imla] naajaribu modeli mbadala: {mbadala}")
                            modeli = mbadala
                    time.sleep(3 * (jaribio + 1))
                    continue
                if config is not None:      # jaribu tena bila mpangilio wa azimio
                    config = None
                    continue
                if any(x in t for x in ("404", "not found", "no longer", "deprecat", "not supported")):
                    mbadala = _modeli_ya_flash_ya_hivi_karibuni(client)
                    if mbadala and mbadala != modeli:
                        print(f"[youtube_imla] naajaribu modeli mbadala: {mbadala}")
                        modeli = mbadala
                        continue
                raise
        if jibu is None:
            raise kosa_la_mwisho
        maandishi = (jibu.text or "").strip()
    except KosaLaYouTube:
        raise
    except Exception as e:
        t = str(e).lower()
        print(f"[youtube_imla] Gemini imeshindwa: {type(e).__name__}: {e}")
        ziada = f" [{type(e).__name__}: {str(e)[:300]}]" if _debug_imewashwa() else ""
        if _ni_kikomo(t):
            raise KosaLaYouTube("Kikomo cha matumizi ya Gemini kimefikiwa kwa sasa. Jaribu tena baadaye." + ziada)
        if _ni_ufikiaji(t):
            raise KosaLaYouTube("Gemini haikuweza kufikia video hii. Video lazima iwe ya umma "
                                "(si ya faragha wala unlisted) na isiwe na kikomo cha umri." + ziada)
        if _ni_hitilafu_ya_seva(e):
            if "504" in t or "deadline" in t:
                maelezo = "Gemini ilichukua muda mrefu mno kuchakata video hii. Jaribu video fupi zaidi."
            elif "503" in t or "unavailable" in t or "overloaded" in t:
                maelezo = "Seva za Gemini zina msongamano kwa sasa. Jaribu tena baada ya dakika chache."
            else:
                maelezo = ("Seva za Gemini zimekumbwa na hitilafu ya muda. Jaribu tena baada ya dakika chache, "
                           "au tumia video fupi zaidi.")
            raise KosaLaYouTube(f"{maelezo} (aina ya kosa: {type(e).__name__})" + ziada)
        raise KosaLaYouTube("Imeshindikana kusikiliza video kupitia Gemini "
                            f"(aina ya kosa: {type(e).__name__}). Jaribu tena au tumia video nyingine." + ziada)

    if not maandishi:
        raise KosaLaYouTube("Gemini haikurudisha maandishi kwa video hii (huenda haina hotuba au maudhui yamezuiwa).")
    msimbo = "und"
    mstari1 = re.match(r"^\s*LUGHA\s*=\s*([A-Za-z]{2,3})\b[^\n]*\n?", maandishi)
    if mstari1:
        msimbo = mstari1.group(1).lower()
        maandishi = maandishi[mstari1.end():].strip()
    maandishi = re.sub(r"\n{3,}", "\n\n", maandishi)
    if len(maandishi.split()) < 3:
        raise KosaLaYouTube("Gemini haikupata hotuba ya kutosha kwenye video hii.")
    return maandishi, msimbo


# ----------------------------------------------------------------------------------------
# 3. Uhariri wa AI (kwa vipande, bila kufupisha)
# ----------------------------------------------------------------------------------------
def kata_kwa_maneno(matini, kikomo):
    """Kata matini ibaki na maneno `kikomo` ya kwanza, bila kupoteza mistari mipya/aya."""
    for n, m in enumerate(re.finditer(r"\S+", matini), start=1):
        if n == kikomo:
            return matini[:m.end()]
    return matini


def gawa_vipande(matini, ukubwa=MANENO_KWA_KIPANDE):
    """Gawa matini kwa vipande vya takriban `ukubwa` maneno, ukihifadhi aya (mistari mitupu).
    Aya moja ndefu kuliko `ukubwa` inagawanywa kwa maneno."""
    aya = [a.strip() for a in re.split(r"\n\s*\n", str(matini or "").strip()) if a.strip()]
    vipande, sasa, hesabu = [], [], 0

    def toa():
        nonlocal sasa, hesabu
        if sasa:
            vipande.append("\n\n".join(sasa))
        sasa, hesabu = [], 0

    for a in aya:
        maneno = a.split()
        n = len(maneno)
        if n > ukubwa:
            toa()
            for i in range(0, n, ukubwa):
                vipande.append(" ".join(maneno[i:i + ukubwa]))
            continue
        if hesabu + n > ukubwa:
            toa()
        sasa.append(a)
        hesabu += n
    toa()
    return vipande


def _mfumo_wa_uhariri(msimbo_lugha, sanifu):
    kiswahili = (msimbo_lugha or "").lower().startswith("sw")
    msingi = (
        "Wewe ni mhariri wa maandishi yaliyotolewa kwenye manukuu ya video. "
        "Maandishi hayana vituo wala herufi kubwa. KAZI YAKO: weka vituo (. , ? !), herufi kubwa, "
        "na aya; rekebisha makosa dhahiri ya tahajia na maneno yaliyosikika vibaya; ondoa marudio ya "
        "kigugumizi (kama 'ee ee', 'yaani yaani'). "
        "USIFUPISHE, USIONGEZE mawazo mapya, USIBADILISHE maana, na USITAFSIRI: baki kwenye lugha ile ile. "
        "Maneno yote muhimu ya mzungumzaji lazima yabaki. "
    )
    if kiswahili and sanifu:
        msingi += ("Kwa kuwa ni Kiswahili, tumia Kiswahili Sanifu: sahihisha ngeli, viambishi na tahajia; "
                   "badilisha maneno ya Sheng/lahaja kuwa ya kawaida pale maana ni ileile. ")
    msingi += ('Jibu kwa JSON tu, bila maelezo mengine: {"maandishi": "<maandishi yaliyohaririwa>"}')
    return msingi


def _toa_maandishi(jibu):
    """Toa maandishi yaliyohaririwa kutoka kwa jibu la AI. Hurudisha "" kama jibu ni JSON iliyoharibika
    ambayo haiwezi kusomwa (ili kipande asili kitumike badala ya kuonyesha alama za JSON)."""
    if isinstance(jibu, dict):
        return str(jibu.get("maandishi") or "").strip()
    if isinstance(jibu, str):
        s = jibu.strip()
        safi = re.sub(r"^```(?:json)?|```$", "", s, flags=re.M).strip()
        try:
            d = json.loads(safi)
            if isinstance(d, dict):
                return str(d.get("maandishi") or "").strip()
            return ""
        except Exception:
            pass
        if safi.startswith("{"):
            # JSON imekatika au imeharibika: jaribu kutoa thamani ya "maandishi" kwa mkono
            m = re.search(r'"maandishi"\s*:\s*"((?:[^"\\]|\\.)*)', safi, flags=re.S)
            if m:
                try:
                    return json.loads('"' + m.group(1) + '"').strip()
                except Exception:
                    return m.group(1).replace("\\n", "\n").replace('\\"', '"').strip()
            return ""
        return s
    return ""


def hariri_kipande(kipande, msimbo_lugha, sanifu, piga_ai):
    """Hurudisha (maandishi, yamehaririwa_kweli). Kipande kikiharibika au kufupishwa mno, kinarudi asili."""
    try:
        jibu = piga_ai(_mfumo_wa_uhariri(msimbo_lugha, sanifu),
                       f"Hariri maandishi haya:\n\n{kipande}")
        mpya = _toa_maandishi(jibu)
    except Exception as e:
        print(f"[youtube_imla] uhariri umeshindwa: {type(e).__name__}: {e}")
        return kipande, False
    if not mpya or len(mpya.split()) < 0.7 * len(kipande.split()):
        return kipande, False   # kinga dhidi ya AI kufupisha maudhui
    return mpya, True


# ----------------------------------------------------------------------------------------
# 4. Kitufe cha kunakili
# ----------------------------------------------------------------------------------------
def kitufe_cha_kunakili(matini, ufunguo, ni_premium=False):
    data = json.dumps(_na_alama(matini, ni_premium)).replace("</", "<\\/")
    components.html(f"""
    <button id="b{ufunguo}" style="background:#D97706;color:#fff;border:0;border-radius:8px;
      padding:10px 18px;font-weight:700;cursor:pointer;font-size:15px;">\U0001F4CB Nakili maandishi yote</button>
    <script>
    const t={data};
    const b=document.getElementById("b{ufunguo}");
    b.onclick=async()=>{{
      try{{await navigator.clipboard.writeText(t);}}
      catch(e){{const a=document.createElement("textarea");a.value=t;document.body.appendChild(a);
               a.select();document.execCommand("copy");document.body.removeChild(a);}}
      b.textContent="\u2705 Yamenakiliwa!";setTimeout(()=>b.textContent="\U0001F4CB Nakili maandishi yote",2500);
    }};
    </script>""", height=55)


# ----------------------------------------------------------------------------------------
# 5. Kiolesura
# ----------------------------------------------------------------------------------------
def onyesha_youtube_imla(piga_ai, piga_ai_kina=None, tafsiri_fn=None, ufunguo="yt", ni_premium=False):
    """piga_ai_kina imehifadhiwa kwa ulinganifu na app.py (haitumiki bado).
    ni_premium=True: hakuna kikomo cha idadi ya video na maneno ni hadi KIKOMO_CHA_MANENO."""
    k = lambda n: f"{_MUHURI}{ufunguo}_{n}"
    # Ufunguo wa YouTube ukiwekwa, uhariri nao unatumia salio lake (si la ufunguo mkuu)
    ai_hariri = _piga_ai_ya_youtube if _gemini_key_ya_youtube() else piga_ai
    kikomo_maneno = KIKOMO_CHA_MANENO if ni_premium else KIKOMO_MANENO_BURE

    def _hesabu_video():
        st.session_state[k("idadi")] = st.session_state.get(k("idadi"), 0) + 1

    st.caption("Weka kiungo cha video ya YouTube. Mfumo utaandika maneno yote ya video, "
               "utayahariri, kisha utakupa nafasi ya kunakili. Inakata salio la maneno.")

    kiungo = st.text_input("\U0001F517 Kiungo cha YouTube:", key=k("kiungo"),
                           placeholder="https://www.youtube.com/watch?v=...")
    c1, c2 = st.columns(2)
    with c1:
        lugha_jina = st.selectbox("Lugha ya manukuu:", list(LUGHA_ZA_MANUKUU.keys()), key=k("lugha"))
    with c2:
        hariri_wazi = st.checkbox("Hariri maandishi kabla ya kunipa (inapendekezwa)",
                                  value=True, key=k("hariri"))
    sanifu = st.checkbox("Kama ni Kiswahili: andika kwa Kiswahili Sanifu", value=True, key=k("sanifu"))

    if st.button("\u25B6\uFE0F Andika maneno yote ya video", type="primary", key=k("kitufe")):
        vid = toa_video_id(kiungo)
        st.session_state.pop(k("matokeo"), None)
        if not vid:
            if "list=" in str(kiungo) and "youtu" in str(kiungo):
                st.warning("Hiki ni kiungo cha orodha (playlist), si cha video moja. "
                           "Fungua video unayotaka kwenye YouTube, kisha nakili kiungo chake "
                           "(kinachoonekana kama youtube.com/watch?v=... au youtu.be/...).")
            else:
                st.warning("Kiungo hakionekani kuwa cha video ya YouTube. Angalia kisha ujaribu tena.")
        elif not ni_premium and st.session_state.get(k("idadi"), 0) >= KIKOMO_VIDEO_BURE:
            st.warning(f"Umefikia kikomo cha video {KIKOMO_VIDEO_BURE} za bure kwa kipindi hiki. "
                       "Pata Premium kupitia kitufe cha malipo kwenye sidebar, au ingia kama tayari una Premium.")
        elif salio_la_bure.ruhusu():
            kikomo_maneno = min(kikomo_maneno, salio_la_bure.baki())
            upau = st.progress(0.0, text="Inavuta maneno ya video...")
            asili, chanzo = None, "manukuu"
            try:
                asili, msimbo, ya_mashine = vuta_manukuu(vid, LUGHA_ZA_MANUKUU[lugha_jina])
                _hesabu_video()
            except KosaLaYouTube as e1:
                print(f"[youtube_imla] manukuu hayakupatikana: {e1}")
                upau.progress(0.1, text="Manukuu hayapatikani. Inasikiliza sauti ya video kupitia Gemini "
                                        "(inaweza kuchukua dakika chache kwa video ndefu)...")
                _hesabu_video()   # njia hii ina gharama hata ikishindwa, kwa hiyo inahesabiwa
                try:
                    asili, msimbo = nakili_kwa_gemini(vid, lugha_jina)
                    ya_mashine, chanzo = False, "gemini"
                except KosaLaYouTube as e2:
                    upau.empty()
                    st.error(str(e2))
                    asili = None
            if asili:
                maneno = len(asili.split())
                if maneno > kikomo_maneno:
                    asili = kata_kwa_maneno(asili, kikomo_maneno)
                    ujumbe = f"Nimeandika maneno {kikomo_maneno:,} ya kwanza (kikomo cha salio lako)."
                    if not ni_premium:
                        ujumbe += f" Premium inaruhusu hadi maneno {KIKOMO_CHA_MANENO:,}."
                    st.info(ujumbe)
                salio_la_bure.ongeza(len(asili.split()))
                vipande = gawa_vipande(asili)
                matokeo, yaliyohaririwa = [], 0
                for n, kp in enumerate(vipande, start=1):
                    if hariri_wazi:
                        upau.progress((n - 1) / len(vipande),
                                      text=f"Inahariri kipande {n} kati ya {len(vipande)}...")
                        mpya, sawa = hariri_kipande(kp, msimbo, sanifu, ai_hariri)
                        yaliyohaririwa += int(sawa)
                    else:
                        mpya = kp
                    matokeo.append(mpya)
                upau.progress(1.0, text="Imekamilika")
                upau.empty()
                st.session_state[k("matokeo")] = {
                    "vid": vid, "kichwa": _kichwa_cha_video(vid), "lugha": msimbo,
                    "lugha_chaguo": lugha_jina,
                    "mashine": ya_mashine, "chanzo": chanzo, "asili": asili,
                    "mhariri": "\n\n".join(matokeo),
                    "vipande": len(vipande), "vimehaririwa": yaliyohaririwa,
                    "ilihaririwa": hariri_wazi,
                }
                st.session_state[k("eneo")] = st.session_state[k("matokeo")]["mhariri"]

    if not ni_premium:
        _imetumika = min(st.session_state.get(k("idadi"), 0), KIKOMO_VIDEO_BURE)
        st.caption(f"Mtumiaji wa bure: video {_imetumika} kati ya {KIKOMO_VIDEO_BURE} kwa kipindi hiki, "
                   f"hadi maneno {KIKOMO_MANENO_BURE:,} kwa video. Premium: video bila kikomo cha idadi.")

    m = st.session_state.get(k("matokeo"))
    if not m:
        return

    st.markdown("---")
    if m["kichwa"]:
        st.markdown(f"**\U0001F3AC {html.escape(m['kichwa'])}**")
    if m.get("chanzo") == "gemini":
        maelezo_ya_chanzo = ("imeandikwa kwa kusikiliza sauti ya video (Gemini); "
                             "inaweza kuwa na makosa madogo")
        lugha_txt = f"Lugha: {m['lugha']}" if m["lugha"] != "und" else "Lugha: imetambuliwa kiotomatiki"
    else:
        maelezo_ya_chanzo = ("manukuu yametengenezwa na mashine ya YouTube (yanaweza kuwa na makosa)"
                             if m["mashine"] else "manukuu yameandikwa na mmiliki wa video")
        lugha_txt = f"Lugha ya manukuu: {m['lugha']}"
    st.caption(f"{lugha_txt} \u2022 {maelezo_ya_chanzo} \u2022 maneno {len(m['asili'].split())}")
    if m["ilihaririwa"]:
        if m["vimehaririwa"] == m["vipande"]:
            st.success("\u2728 Maandishi yamehaririwa. Pitia hapa chini kisha unakili.")
        elif m["vimehaririwa"] == 0:
            st.warning("Uhariri wa AI haukufanikiwa; unaona maandishi ya asili. "
                       "Unaweza kuyahariri mwenyewe hapa chini.")
        else:
            st.warning(f"Vipande {m['vimehaririwa']} kati ya {m['vipande']} ndivyo vimehaririwa; "
                       "vingine vimebaki vya asili.")

    if st.button("\u270F\uFE0F Hariri tena kwa AI", key=k("hariri_tena"),
                 help="Inahariri tena maandishi yaliyo kwenye kisanduku hapa chini."):
        _sasa = st.session_state.get(k("eneo"), m["mhariri"])
        if salio_la_bure.ruhusu(len(_sasa.split())):
            with st.spinner("Inahariri..."):
                _vp = [hariri_kipande(v, m["lugha"], sanifu, ai_hariri)[0] for v in gawa_vipande(_sasa)]
            st.session_state[k("eneo")] = "\n\n".join(_vp)
            salio_la_bure.ongeza(len(_sasa.split()))

    toleo = st.text_area("Maandishi (unaweza kuyarekebisha moja kwa moja):",
                         key=k("eneo"), height=380)
    kb1, kb2 = st.columns([1, 1])
    with kb1:
        kitufe_cha_kunakili(toleo, ufunguo, ni_premium)
    with kb2:
        st.download_button("\u2B07\uFE0F Pakua (.txt)", _na_alama(toleo, ni_premium),
                           file_name=f"youtube_{m['vid']}.txt", key=k("pakua"))
    with st.expander("Angalia maandishi ya asili (kabla ya uhariri)"):
        st.text_area("Asili:", m["asili"], height=200, key=k("asili_eneo"), disabled=True)

    # --- Tafsiri ---
    st.markdown("---")
    st.markdown("**\U0001F500 Tafsiri maandishi haya**")
    if tafsiri_fn is None:
        st.caption("Tafsiri haijaunganishwa (pitisha tafsiri_fn kwenye app.py).")
        return
    jina_la_chanzo = _jina_la_lugha(m["lugha"], m.get("lugha_chaguo"))
    t1, t2 = st.columns(2)
    with t1:
        # Mteja anaweza kurekebisha lugha ya chanzo kama utambuzi si sahihi
        chanzo_lugha = st.selectbox("Kutoka lugha:", ORODHA_YA_TAFSIRI,
                                    index=ORODHA_YA_TAFSIRI.index(jina_la_chanzo),
                                    key=k("t_chanzo_" + m["vid"]))
    lengo_msingi = "Kiingereza (English)" if chanzo_lugha == "Kiswahili" else "Kiswahili"
    with t2:
        lengo = st.selectbox("Kwenda lugha:", ORODHA_YA_TAFSIRI,
                             index=ORODHA_YA_TAFSIRI.index(lengo_msingi),
                             key=k("t_lengo_" + m["vid"]))
    st.caption("Tafsiri inakata salio la maneno 600 (kama Mtafsiri wa kawaida); Premium hana kikomo.")
    if st.button("\U0001F500 Tafsiri sasa", key=k("t_kitufe")):
        if chanzo_lugha == lengo:
            st.warning("Lugha ya chanzo na lengo ni ileile. Chagua lugha tofauti.")
        else:
            with st.spinner("Inatafsiri..."):
                try:
                    st.session_state[k("tafsiri")] = tafsiri_fn(toleo, chanzo_lugha, lengo)
                    st.session_state[k("tafsiri_lengo")] = lengo
                except Exception as e:
                    st.session_state.pop(k("tafsiri"), None)
                    st.error(str(e))
    if st.session_state.get(k("tafsiri")):
        st.text_area(f"Tafsiri ({st.session_state.get(k('tafsiri_lengo'), '')}):",
                     st.session_state[k("tafsiri")], height=300, key=k("t_eneo"))
        tb1, tb2 = st.columns(2)
        with tb1:
            kitufe_cha_kunakili(st.session_state[k("tafsiri")], "t" + ufunguo, ni_premium)
        with tb2:
            st.download_button("\u2B07\uFE0F Pakua tafsiri (.txt)",
                               _na_alama(st.session_state[k("tafsiri")], ni_premium),
                               file_name=f"youtube_{m['vid']}_tafsiri.txt", key=k("t_pakua"))
