"""
imla_lugha.py: marekebisho ya imla kwa lugha zote 12 za mfumo (hayategemei AI, yanafanya kazi kila mara).

Lugha: sw, en, fr, ar, zh, pt, zu, tn, rw, lg, ln, ny (zinalingana na MISIMBO_YA_IMLA kwenye app.py).

Yanatumika na cerebral_cortex.py baada ya injini yoyote (Gemini, Groq Whisper, OpenAI) kunukuu.
Kila lugha ina sehemu mbili:
  1. ELEKEZO_WHISPER: sentensi fupi ya mfano inayotumwa kwa Whisper (kigezo 'prompt') kusaidia tahajia
     na alama za uandishi. Gemini haitumii.
  2. MAREKEBISHO_KWA_LUGHA: orodha ya (muundo, mbadala) ya makosa yanayojirudia.

MUHIMU kuhusu sheria za lugha zisizo Kiswahili: orodha zao ziko TUPU kwa makusudi. Sheria ya kubahatisha
inaweza kuharibu maandishi sahihi. Zijaze tu baada ya kuona kosa lile lile likijirudia kwenye imla halisi
ya lugha hiyo: nakili kosa kama lilivyotoka (kwenye muundo) na neno sahihi (kwenye mbadala).
Hakuna mabadiliko mengine zaidi ya nafasi za ziada hufanywa kwa lugha hizo.

Kuongeza kosa jipya: ongeza mstari (r"\\bkosa\\b", "sahihi") kwenye orodha ya lugha husika.
Mbadala unaweza kutumia \\1 kwa vikundi. Weka sheria ndefu kwanza.
"""
import re

LUGHA_ZINAZOUNGWA_MKONO = ("sw", "en", "fr", "ar", "zh", "pt", "zu", "tn", "rw", "lg", "ln", "ny")

# ---------------------------------------------------------------------------
# 1. Elekezo la Whisper kwa kila lugha (sentensi fupi, salamu za kawaida tu)
# ---------------------------------------------------------------------------
ELEKEZO_SW = (
    "Hii ni imla ya Kiswahili sanifu. Habari, asante sana. "
    "Nitahakikisha kwamba mfumo unafanya kazi vizuri."
)

ELEKEZO_WHISPER = {
    "sw": ELEKEZO_SW,
    "en": "This is a dictation. Hello, thank you very much.",
    "fr": "Ceci est une dictée. Bonjour, merci beaucoup.",
    "ar": "هذا إملاء. مرحباً، شكراً جزيلاً.",
    "zh": "这是听写。你好，非常感谢。",
    "pt": "Isto é um ditado. Olá, muito obrigado.",
    "zu": "Sawubona, ngiyabonga kakhulu.",
    "tn": "Dumela, ke a leboga thata.",
    "rw": "Muraho, murakoze cyane.",
    "lg": "Wasuze otya nno, weebale nnyo.",
    "ln": "Mbote, matondi mingi.",
    "ny": "Moni, zikomo kwambiri.",
}

# ---------------------------------------------------------------------------
# 2. Marekebisho ya makosa yanayojirudia
# ---------------------------------------------------------------------------
# (muundo, mbadala). Mbadala unaweza kutumia \1 kwa vikundi. Ndefu kwanza.
MAREKEBISHO = [
    (r"\bkwa\s+ajil[ai]\s+kwa\s+kisha\s+kwamba\b", "kwa ajili ya kuhakikisha kwamba"),
    (r"\bkwa\s+kisha\s+kwamba\b", "kuhakikisha kwamba"),
    (r"\bniku\s+wapa\b", "nakupa"),
    (r"\bniku\s+hapa\b", "nipo hapa"),
    (r"\bkuakita\b", "kuhakikisha"),
    (r"\bkuakikisha\b", "kuhakikisha"),
    (r"\bnitangalia\b", "nitaangalia"),
    (r"\bkwangalea\b", "kuangalia"),
    (r"\b(ni|u|a|tu|m|wa)naitaji\b", r"\1nahitaji"),
    (r"\bsante\b", "asante"),
    (r"\bmaeno\b", "maneno"),
    (r"\bmfumu\b", "mfumo"),
    (r"\bbizuri\b", "vizuri"),
    (r"\botuba\b", "hotuba"),
    (r"\bjie\b", "wewe"),
    (r"\bajila\b", "ajili"),
    (r"\bnbari\b", "habari"),
    (r"\babari\b", "habari"),
    (r"\biyo\b", "hiyo"),
    (r"\bilo\b", "hilo"),
    (r"\bndo\b", "ndio"),
    (r"\bwezo\b", "uwezo"),
]

MAREKEBISHO_KWA_LUGHA = {
    "sw": MAREKEBISHO,
    "en": [],
    "fr": [],
    "ar": [],
    "zh": [],
    "pt": [],
    "zu": [],
    "tn": [],
    "rw": [],
    "lg": [],
    "ln": [],
    "ny": [],
}

_MIFUMO = {
    lugha: [(re.compile(m, re.IGNORECASE), b) for m, b in orodha]
    for lugha, orodha in MAREKEBISHO_KWA_LUGHA.items()
}

_NAFASI_NYINGI = re.compile(r"[ \t]{2,}")


def _badilisha(m, mbadala):
    jibu = m.expand(mbadala)
    return jibu[:1].upper() + jibu[1:] if m.group(0)[:1].isupper() else jibu


def elekezo_kwa(lugha):
    """Elekezo la Whisper kwa lugha husika (tupu kama halipo)."""
    return ELEKEZO_WHISPER.get(lugha, "")


def sahihisha_imla(maandishi, lugha="sw"):
    """Hurekebisha makosa yanayojirudia kwa lugha husika.
    Lugha yoyote: nafasi za ziada mfululizo zinapunguzwa kuwa moja (mistari mipya haiguswi).
    Sheria za maneno zinatumika tu kwa lugha ambayo zimeandikwa kwa ajili yake."""
    if not maandishi:
        return maandishi
    maandishi = _NAFASI_NYINGI.sub(" ", maandishi)
    for muundo, mbadala in _MIFUMO.get(lugha, ()):
        maandishi = muundo.sub(lambda m, b=mbadala: _badilisha(m, b), maandishi)
    return maandishi
