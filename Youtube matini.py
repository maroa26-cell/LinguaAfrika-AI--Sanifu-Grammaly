"""
youtube_matini.py - Kuchukua matini (manukuu/subtitles) ya video ya YouTube kwa kiungo au msimbo wa video.

Hutumia maktaba ya `youtube-transcript-api` (ongeza kwenye requirements.txt):
    youtube-transcript-api>=1.0.0

Tahadhari muhimu: YouTube huzuia anwani za IP za seva za kampuni za cloud (kama Streamlit Cloud),
kwa hiyo kuchukua matini kunaweza kushindwa na kosa la RequestBlocked/IpBlocked. Suluhisho:
  1. Mtumiaji abandike matini mwenyewe (YouTube > "Show transcript" > nakili), au
  2. Weka proxy kwenye Streamlit Secrets: YOUTUBE_PROXY_URL = "http://mtumiaji:nenosiri@mwenyeji:bandari"
     (muhtasari.py inaisoma na kuipitisha kama proxy_url).
     Kumbuka: proxy za datacenter nazo mara nyingi zinazuiwa na YouTube; za makazi (residential)
     zinafanya kazi vizuri zaidi.

Moduli hii haitegemei Streamlit, kwa hiyo inajaribika peke yake.
Proxy_url haiandikwi kwenye ujumbe wowote wa kosa wala logi (ina nenosiri).

v1.1: njia ya toleo jipya la maktaba (instance .list) inajaribiwa KWANZA; njia ya zamani
(list_transcripts) ni akiba tu.

v1.2: safisha_matini inafuta maelezo ya sauti yanayojulikana tu, ishara za muziki, na unescape mara mbili;
pata_matini kamili; toleo la maktaba linatambuliwa kwa hasattr (si kwa kumeza makosa);
manukuu yanachaguliwa kwa mpangilio wazi (binadamu kisha kiotomatiki, lugha zinazopendelewa kwanza);
ramani ya makosa inapitia madarasa ya kosa (MRO) na inajumuisha makosa ya mtandao;
muda wa kusubiri (timeout) umewekwa; toa_video_id haichukui maneno ya kawaida ya herufi 11.
"""

import html
import re
from urllib.parse import parse_qs, urlparse

LUGHA_ZINAZOPENDELEWA = ("sw", "en")
MUDA_WA_KUSUBIRI_S = 20

JINA_LA_LUGHA = {
    "sw": "Kiswahili", "en": "Kiingereza (English)", "fr": "Kifaransa", "ar": "Kiarabu",
    "zh": "Kichina (Mandarin)", "es": "Kihispania", "de": "Kijerumani", "pt": "Kireno (Portugu\u00eas)",
    "zu": "Kizulu (isiZulu)", "tn": "Setswana (Botswana)", "rw": "Kinyarwanda", "lg": "Kiganda (Luganda)",
    "ln": "Lingala", "ny": "Kichewa",
}

_ID = re.compile(r"[A-Za-z0-9_-]{11}")
# Maelezo ya sauti kwenye mabano: [Music], [Applause], [Muziki]... Tunafuta yale ya sauti yanayojulikana tu,
# ili maudhui halali kama [1] au [sic] yasifutwe.
_MANENO_YA_SAUTI = ("music", "applause", "laughter", "laughing", "laughs", "cheering", "cheers", "singing",
                    "silence", "noise", "inaudible", "crosstalk", "blank_audio",
                    "muziki", "makofi", "kicheko", "vigelegele", "kimya",
                    "musique", "applaudissements", "m\u00fasica", "aplausos", "musik", "applaus")
_ALAMA_ZA_SAUTI = re.compile(r"\[\s*(?:" + "|".join(_MANENO_YA_SAUTI) + r")\b[^\]]{0,20}\]", re.IGNORECASE)
_ISHARA_ZA_MUZIKI = re.compile(r"[\u2669\u266a\u266b\u266c]")   # \u266a \u266b ...
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")


class _HakunaManukuu(LookupError):
    """Video ina orodha tupu ya manukuu (kosa letu wenyewe, linaoanishwa kwenye _UJUMBE_WA_MAKOSA)."""


def _inaonekana_kama_msimbo(k):
    """Msimbo mtupu wa video: herufi 11, na lazima uonekane kama msimbo (tarakimu, '_', '-', au herufi
    kubwa na ndogo pamoja). Hii inazuia neno la kawaida kama 'programming' kuchukuliwa kama video."""
    if not _ID.fullmatch(k):
        return False
    return (any(c.isdigit() or c in "_-" for c in k)
            or (any(c.isupper() for c in k) and any(c.islower() for c in k)))


def toa_video_id(kiungo):
    """Toa msimbo wa video (herufi 11) kutoka kiungo cha YouTube au msimbo wenyewe. None kama si sahihi."""
    k = (kiungo or "").strip()
    if not k:
        return None
    if _inaonekana_kama_msimbo(k):
        return k
    if "://" not in k and "." in k:
        k = "https://" + k   # mf. "youtu.be/abc..." bila https
    try:
        u = urlparse(k)
    except ValueError:
        return None
    mwenyeji = (u.hostname or "").lower()
    for kiambishi in ("www.", "m."):
        if mwenyeji.startswith(kiambishi):
            mwenyeji = mwenyeji[len(kiambishi):]
    vid = None
    if mwenyeji == "youtu.be":
        sehemu = [s for s in u.path.split("/") if s]
        vid = sehemu[0] if sehemu else None
    elif mwenyeji in ("youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        if u.path == "/watch":
            vid = (parse_qs(u.query).get("v") or [None])[0]
        else:
            m = re.match(r"^/(?:shorts|embed|live|v)/([^/?#]+)", u.path)
            vid = m.group(1) if m else None
    return vid if vid and _ID.fullmatch(vid) else None


def safisha_matini(vipande):
    """Unganisha vipande vya manukuu kuwa matini moja safi."""
    t = " ".join(str(v) for v in vipande)
    # Baadhi ya manukuu yamefichwa mara mbili (&amp;#39;): unescape mara mbili (ya pili ikibadilisha kitu tu)
    for _ in range(2):
        kabla = t
        t = html.unescape(t)
        if t == kabla:
            break
    t = _ALAMA_ZA_SAUTI.sub(" ", t)
    t = _ISHARA_ZA_MUZIKI.sub(" ", t)
    t = t.replace(">>", " ")
    return re.sub(r"\s+", " ", t).strip()


def jina_la_lugha(msimbo):
    return JINA_LA_LUGHA.get((msimbo or "").split("-")[0].lower(), msimbo or "")


def _kosa(ujumbe, aina):
    return {"ok": False, "video_id": None, "matini": "", "lugha_msimbo": None, "lugha_jina": None,
            "ni_ya_kiotomatiki": None, "lugha_zilizopo": [], "maneno": 0,
            "kosa": ujumbe, "aina_ya_kosa": aina}


_BANDIKA_MWENYEWE = ("Bandika matini mwenyewe: kwenye YouTube bonyeza \u00abShow transcript\u00bb, nakili maandishi, "
                     "kisha yabandike kwenye kisanduku hapa chini.")
_IMEZUIWA = ("YouTube imezuia seva ya programu hii kuchukua matini (kawaida kwa seva za cloud). "
             + _BANDIKA_MWENYEWE)
_MTANDAO = "Tatizo la mtandao wakati wa kuwasiliana na YouTube. Jaribu tena baada ya muda mfupi."

_UJUMBE_WA_MAKOSA = {
    "TranscriptsDisabled": ("Video hii imezima manukuu (subtitles), kwa hiyo hakuna matini ya kuchukua.", "hakuna_manukuu"),
    "NoTranscriptFound": ("Hakuna manukuu yanayopatikana kwa video hii.", "hakuna_manukuu"),
    "_HakunaManukuu": ("Hakuna manukuu yanayopatikana kwa video hii.", "hakuna_manukuu"),
    "NotTranslatable": ("Manukuu haya hayawezi kutafsiriwa.", "hakuna_manukuu"),
    "TranslationLanguageNotAvailable": ("Lugha ya tafsiri uliyoomba haipatikani kwa video hii.", "hakuna_manukuu"),
    "VideoUnavailable": ("Video haipatikani (huenda imefutwa au ni ya faragha).", "video"),
    "VideoUnplayable": ("Video haiwezi kuchezwa (huenda ina kikomo cha umri au nchi).", "video"),
    "AgeRestricted": ("Video ina kikomo cha umri, kwa hiyo matini hayawezi kuchukuliwa.", "video"),
    "InvalidVideoId": ("Msimbo wa video si sahihi. Weka kiungo kamili cha video.", "kiungo"),
    "RequestBlocked": (_IMEZUIWA, "imezuiwa"),
    "IpBlocked": (_IMEZUIWA, "imezuiwa"),
    "TooManyRequests": ("YouTube imepokea maombi mengi mno kutoka kwa seva hii. Subiri kidogo kisha jaribu tena, "
                        "au bandika matini mwenyewe.", "imezuiwa"),
    "PoTokenRequired": ("YouTube inahitaji uthibitisho wa ziada kwa video hii, kwa hiyo siwezi kuchukua matini "
                        "moja kwa moja. " + _BANDIKA_MWENYEWE, "imezuiwa"),
    "YouTubeRequestFailed": ("YouTube imekataa ombi la kuchukua matini. Jaribu tena baadaye. "
                             + _BANDIKA_MWENYEWE, "mtandao"),
    "YouTubeDataUnparsable": ("YouTube ilirudisha data isiyosomeka kwa video hii. Jaribu tena baadaye. "
                              + _BANDIKA_MWENYEWE, "mtandao"),
    "CouldNotRetrieveTranscript": ("Imeshindwa kuchukua matini ya video hii. " + _BANDIKA_MWENYEWE, "nyingine"),
    "ProxyError": ("Proxy iliyowekwa haifanyi kazi. Hakikisha YOUTUBE_PROXY_URL ni sahihi.", "mtandao"),
    "ConnectionError": (_MTANDAO, "mtandao"),
    "Timeout": (_MTANDAO, "mtandao"),
    "TimeoutError": (_MTANDAO, "mtandao"),
}


def _tafsiri_kosa(e):
    """Geuza kosa lolote kuwa ujumbe wa mtumiaji kwa kupitia madarasa yake (MRO): darasa maalum
    kwanza, kisha la jumla. Hatuweki str(e) kwenye ujumbe kwa sababu linaweza kuwa na proxy_url."""
    for darasa in type(e).__mro__:
        if darasa.__name__ in _UJUMBE_WA_MAKOSA:
            ujumbe, aina = _UJUMBE_WA_MAKOSA[darasa.__name__]
            return _kosa(ujumbe, aina)
    return _kosa(f"Imeshindwa kuchukua matini ({type(e).__name__}). Jaribu tena, au bandika matini mwenyewe.",
                 "nyingine")


def _proxy(proxy_url):
    from youtube_transcript_api.proxies import GenericProxyConfig
    return GenericProxyConfig(http_url=proxy_url, https_url=proxy_url)


def _kikao_chenye_muda(muda_s):
    """requests.Session yenye timeout ya chaguo-msingi kwa kila ombi; None kama requests haipo."""
    try:
        import requests
        from requests.adapters import HTTPAdapter
    except ImportError:
        return None

    class _Adapta(HTTPAdapter):
        def send(self, *args, **kwargs):
            if not kwargs.get("timeout"):
                kwargs["timeout"] = muda_s
            return super().send(*args, **kwargs)

    kikao = requests.Session()
    adapta = _Adapta()
    kikao.mount("https://", adapta)
    kikao.mount("http://", adapta)
    return kikao


def _orodha_ya_manukuu(YT, video_id, proxy_url, muda_s=MUDA_WA_KUSUBIRI_S):
    # Toleo jipya (1.x) lina njia ya mfano `.list`; toleo la zamani (0.x) lina `list_transcripts` tuli.
    # Tunatambua toleo kwa hasattr, si kwa kumeza makosa, ili kosa halisi la maktaba lionekane.
    if hasattr(YT, "list"):
        vigezo = {}
        if proxy_url:
            vigezo["proxy_config"] = _proxy(proxy_url)
        kikao = _kikao_chenye_muda(muda_s)
        if kikao is not None:
            vigezo["http_client"] = kikao
        return YT(**vigezo).list(video_id)
    if proxy_url:
        return YT.list_transcripts(video_id, proxies={"http": proxy_url, "https": proxy_url})
    return YT.list_transcripts(video_id)


def _msingi_wa_lugha(t):
    return (getattr(t, "language_code", "") or "").split("-")[0].lower()


def _chagua(orodha, lugha):
    """Mpangilio wa uchaguzi:
    1) ya binadamu katika lugha inayopendelewa, 2) ya kiotomatiki katika lugha inayopendelewa
    (lugha za mwanzo kwenye `lugha` zina kipaumbele), 3) ya binadamu ya lugha yoyote,
    4) ya kiotomatiki ya lugha yoyote. Hakuna kitu: _HakunaManukuu."""
    vyote = list(orodha)
    if not vyote:
        raise _HakunaManukuu("orodha ya manukuu ni tupu")
    binadamu = [t for t in vyote if not getattr(t, "is_generated", False)]
    kiotomatiki = [t for t in vyote if getattr(t, "is_generated", False)]
    for kundi in (binadamu, kiotomatiki):
        for l in lugha:
            l = l.split("-")[0].lower()
            for t in kundi:
                if _msingi_wa_lugha(t) == l:
                    return t
    return (binadamu or kiotomatiki)[0]


def _maandishi_ya_kipande(s):
    return s.get("text", "") if isinstance(s, dict) else getattr(s, "text", "")


def _idadi_ya_maneno(matini):
    """Maneno kwa nafasi; kwa Kichina/Kijapani (bila nafasi) ni idadi ya herufi."""
    maneno = len(matini.split())
    herufi_cjk = len(_CJK.findall(matini))
    return herufi_cjk if herufi_cjk > maneno else maneno


def pata_matini(kiungo, lugha=LUGHA_ZINAZOPENDELEWA, proxy_url=None, muda_s=MUDA_WA_KUSUBIRI_S):
    """
    Hurudisha dict yenye funguo hizi (muundo ule ule wa _kosa):
        ok                 True kama matini yamepatikana
        video_id           msimbo wa video (au None kama kiungo si sahihi)
        matini             matini safi (tupu ikishindwa)
        lugha_msimbo       msimbo wa lugha ya manukuu yaliyochaguliwa (mf. "sw"); inaweza kuwa tofauti
                           na `lugha` ulizopendelea kama hazikupatikana, kwa hiyo UI iseme lugha halisi
        lugha_jina         jina la lugha hiyo kwa Kiswahili
        ni_ya_kiotomatiki  True kama manukuu yametengenezwa na YouTube (yanaweza kuwa na makosa zaidi)
        lugha_zilizopo     orodha ya {"msimbo", "jina", "ni_ya_kiotomatiki"} ya manukuu yote ya video
        maneno             idadi ya maneno (herufi kwa Kichina/Kijapani)
        kosa               ujumbe wa kosa kwa mtumiaji (None kama ok)
        aina_ya_kosa       "kiungo" | "hakuna_manukuu" | "video" | "imezuiwa" | "mtandao" | "maktaba" | "nyingine"

    kiungo: kiungo kamili cha YouTube au msimbo wa video.
    lugha: lugha zinazopendelewa kwa mpangilio wa kipaumbele.
    proxy_url: hiari; haiandikwi kwenye ujumbe wowote.
    muda_s: sekunde za kusubiri kwa kila ombi la mtandao (toleo la 1.x pekee).
    """
    vid = toa_video_id(kiungo)
    if not vid:
        return _kosa("Kiungo si sahihi. Weka kiungo kamili cha video ya YouTube (mf. https://www.youtube.com/watch?v=...).",
                     "kiungo")

    try:
        from youtube_transcript_api import YouTubeTranscriptApi as YT
    except ImportError:
        r = _kosa("Maktaba ya youtube-transcript-api haijasakinishwa. Iongeze kwenye requirements.txt.", "maktaba")
        r["video_id"] = vid
        return r

    try:
        orodha = _orodha_ya_manukuu(YT, vid, proxy_url, muda_s)
        chaguo = _chagua(orodha, lugha)
        vipande = chaguo.fetch()
        matini = safisha_matini([_maandishi_ya_kipande(s) for s in vipande])
        zilizopo = [{"msimbo": getattr(t, "language_code", "") or "",
                     "jina": jina_la_lugha(getattr(t, "language_code", "")),
                     "ni_ya_kiotomatiki": bool(getattr(t, "is_generated", False))}
                    for t in orodha]
    except Exception as e:  # noqa: BLE001 - kila kosa linageuzwa kuwa ujumbe wa mtumiaji
        r = _tafsiri_kosa(e)
        r["video_id"] = vid
        return r

    if not matini:
        r = _kosa("Manukuu yapo lakini hayana maneno yanayosomeka. " + _BANDIKA_MWENYEWE, "hakuna_manukuu")
        r["video_id"] = vid
        return r

    msimbo = getattr(chaguo, "language_code", "") or ""
    return {"ok": True, "video_id": vid, "matini": matini,
            "lugha_msimbo": msimbo, "lugha_jina": jina_la_lugha(msimbo),
            "ni_ya_kiotomatiki": bool(getattr(chaguo, "is_generated", False)),
            "lugha_zilizopo": zilizopo, "maneno": _idadi_ya_maneno(matini),
            "kosa": None, "aina_ya_kosa": None}
