"""
pricing.py v2: bei, viongezi, kiwango cha dola na ulinzi wa gharama halisi kwa Lingual Africa Sanifu.

Misingi:
- Bei za msingi ziko kwa DOLA (USD). Bei ya shilingi inahesabiwa kutokana na kiwango cha dola cha siku:
      Tsh = USD x kiwango_cha_dola x 1.02, ikizungushwa JUU hadi Tsh 50.
- Salio linakatwa kwa kile KIKUBWA kati ya:
      (a) maneno x kiongezi cha huduma, na
      (b) gharama halisi ya AI x 2.5 / bei ya neno (ya kifurushi cha mteja, au ya chini kabisa kama hakijatajwa).

Mabadiliko ya v2 (baada ya ukaguzi wa gharama halisi):
- KifuatiliajiWaGharama: hujumlisha tokeni za simu ZOTE za ombi moja (mnyororo wa tafsiri hupiga simu 2 hadi 3).
- kadiria_gharama_usd / makadirio_ya_makato: makadirio KABLA ya ombi, ili mteja aonyeshwe takriban kiasi
  kitakachokatwa na ombi lisianzwe kama salio halitoshi (hakuna mshangao baada ya ombi).
- hesabu_makato(..., kifurushi=...): ulinzi unatumia bei ya neno ya kifurushi cha mteja (si cha Taasisi tu).
- rekodi_gharama: andika gharama halisi ya kila ombi (bila maandishi ya mtumiaji) kwa kipimo cha wiki moja.
- ukaguzi_wa_faida / kiongezi_kinachohitajika: toa uwiano na faida kwa vipimo HALISI, na onyesha kiongezi
  kinachohitajika ili kufikia uwiano lengwa. Viongezi vya sasa ni dhana hadi uvithibitishe kwa vipimo.
- Kiwango cha dola: mtoaji unaoweza kuchomekwa (mfano Neon) kabla ya faili na Secret.

DHANA ZISIZOTHIBITISHWA (hakiki kwa vipimo halisi):
- Ada ya Pesapal 5% (ADA_YA_MALIPO).
- Bei za Gemini kwa tokeni: za KAWAIDA za 2027 ($1.50 ingizo, $7.50 pato kwa tokeni milioni 1) zinatumika
  daima kwa usalama; za utangulizi hadi 2026-12-31 ni nusu yake. Hakiki ai.google.dev/pricing.
- Tokeni kwa neno kwa kila lugha (TOKENI_KWA_NENO): Kiswahili 2.2 (kutoka kwako); nyingine ni makadirio.
- Sauti (imla) inatozwa kama tokeni za maandishi (25 kwa sekunde); hakiki bei ya sauti.
"""
import json
import logging
import math
import os
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


def _desimali(thamani, akiba) -> Decimal:
    """Decimal salama kutoka env/string; rudi kwenye akiba kama si namba halali."""
    try:
        return Decimal(str(thamani).strip())
    except (InvalidOperation, AttributeError):
        logger.warning("Thamani si namba halali (%r); natumia %s.", thamani, akiba)
        return Decimal(str(akiba))


# ---------------------------------------------------------------------------
# 1. Vifurushi (bei za msingi, USD)
# ---------------------------------------------------------------------------
VIFURUSHI: Dict[str, dict] = {
    "salio_ndogo":   {"jina": "Salio ndogo",   "aina": "salio",   "maneno": 10_000,    "usd": Decimal("0.55")},
    "salio_la_kati": {"jina": "Salio la kati", "aina": "salio",   "maneno": 52_000,    "usd": Decimal("2.80")},
    "salio_kubwa":   {"jina": "Salio kubwa",   "aina": "salio",   "maneno": 108_000,   "usd": Decimal("5.55")},
    "binafsi":       {"jina": "Binafsi",       "aina": "usajili", "maneno": 120_000,   "usd": Decimal("5.50"),  "siku": 30},
    "pro":           {"jina": "Pro",           "aina": "usajili", "maneno": 330_000,   "usd": Decimal("13.90"), "siku": 30},
    "taasisi":       {"jina": "Taasisi",       "aina": "usajili", "maneno": 1_200_000, "usd": Decimal("44.00"), "siku": 30},
}


def bei_ya_neno_usd(kifurushi: Optional[str] = None) -> Decimal:
    """Bei ya neno moja (USD) ya kifurushi; bila kifurushi, ya CHINI kabisa kati ya vyote (ya Taasisi)."""
    if kifurushi in VIFURUSHI:
        v = VIFURUSHI[kifurushi]
        return v["usd"] / v["maneno"]
    return min(v["usd"] / v["maneno"] for v in VIFURUSHI.values())


BEI_CHINI_KWA_NENO_USD = bei_ya_neno_usd(None)

# ---------------------------------------------------------------------------
# 2. Kiwango cha dola (kinachosasishwa kila siku)
# ---------------------------------------------------------------------------
KIWANGO_CHA_AKIBA = Decimal("2700")
KIWANGO_NYONGEZA = Decimal("1.02")
KIWANGO_UZUNGUSHO_TSH = 50
KIWANGO_SIKU_ZA_JUU = 3
FAILI_LA_KIWANGO = os.environ.get("KIWANGO_FAILI", "kiwango_cha_dola.json")   # {"kiwango": 2700, "tarehe": "2026-11-29"}

_mtoaji_wa_kiwango: Optional[Callable] = None


def weka_mtoaji_wa_kiwango(fn: Optional[Callable]) -> None:
    """Chomeka chanzo chako (mfano Neon): fn() irudishe (kiwango, tarehe) ambapo tarehe ni date au 'YYYY-MM-DD'.
    Kikishindwa, mfumo unaendelea na faili, kisha Secret, kisha kiwango cha akiba."""
    global _mtoaji_wa_kiwango
    _mtoaji_wa_kiwango = fn


def _angalia_uzee(tarehe) -> None:
    if isinstance(tarehe, str):
        tarehe = datetime.strptime(tarehe, "%Y-%m-%d").date()
    siku = (date.today() - tarehe).days
    if siku > KIWANGO_SIKU_ZA_JUU:
        logger.warning("Kiwango cha dola kina siku %s (cha zamani); kisasishe.", siku)


def _kiwango_halali(k) -> Decimal:
    k = Decimal(str(k))
    if k < 500 or k > 20000:
        raise ValueError(f"Kiwango cha dola kisichoaminika: {k}")
    return k


def sasisha_kiwango(kiwango, njia: Optional[str] = None, tarehe: Optional[date] = None) -> str:
    """Andika kiwango kipya kwenye faili (kwa mkono, cron au GitHub Action). Mfano: sasisha_kiwango(2715)."""
    njia = njia or FAILI_LA_KIWANGO
    k = _kiwango_halali(kiwango)
    with open(njia, "w", encoding="utf-8") as f:
        json.dump({"kiwango": float(k), "tarehe": (tarehe or date.today()).isoformat()}, f)
    return njia


def kiwango_cha_dola(njia: Optional[str] = None) -> Decimal:
    """Tsh kwa USD. Mpangilio: (1) mtoaji uliochomeka, (2) faili, (3) Secret/env KIWANGO_CHA_DOLA, (4) akiba."""
    if _mtoaji_wa_kiwango:
        try:
            k, t = _mtoaji_wa_kiwango()
            _angalia_uzee(t)
            return _kiwango_halali(k)
        except Exception as e:
            logger.warning("Mtoaji wa kiwango ameshindwa (%s); najaribu faili.", type(e).__name__)
    try:
        with open(njia or FAILI_LA_KIWANGO, encoding="utf-8") as f:
            d = json.load(f)
        _angalia_uzee(d["tarehe"])
        return _kiwango_halali(d["kiwango"])
    except FileNotFoundError:
        pass
    except Exception as e:
        logger.warning("Faili la kiwango halisomeki (%s); najaribu env.", type(e).__name__)
    v = os.environ.get("KIWANGO_CHA_DOLA")
    if not v:
        try:
            import streamlit as st
            v = st.secrets.get("KIWANGO_CHA_DOLA")
        except Exception:
            v = None
    if v:
        try:
            return _kiwango_halali(v)
        except Exception:
            logger.warning("KIWANGO_CHA_DOLA si halali: %r", v)
    logger.warning("Kiwango cha dola hakijawekwa; natumia kiwango cha akiba %s.", KIWANGO_CHA_AKIBA)
    return KIWANGO_CHA_AKIBA


def bei_ya_tsh(usd, kiwango=None) -> int:
    """Tsh = USD x kiwango x 1.02, ikizungushwa JUU hadi Tsh 50 (Decimal, bila makosa ya kuelea)."""
    k = Decimal(str(kiwango)) if kiwango is not None else kiwango_cha_dola()
    hatua = Decimal(KIWANGO_UZUNGUSHO_TSH)
    return int((Decimal(str(usd)) * k * KIWANGO_NYONGEZA / hatua).to_integral_value(rounding=ROUND_CEILING) * hatua)


def bei_ya_kifurushi_tsh(kifurushi: str, kiwango=None) -> int:
    return bei_ya_tsh(VIFURUSHI[kifurushi]["usd"], kiwango)


def orodha_ya_bei(kiwango=None) -> List[dict]:
    """Vifurushi na bei za Tsh kwa kiwango husika (tayari kwa JSON na ukurasa wa malipo)."""
    k = Decimal(str(kiwango)) if kiwango is not None else kiwango_cha_dola()
    return [{"kifurushi": id_, "jina": v["jina"], "aina": v["aina"], "maneno": v["maneno"],
             "siku": v.get("siku"), "usd": float(v["usd"]), "tsh": bei_ya_tsh(v["usd"], k), "kiwango": float(k)}
            for id_, v in VIFURUSHI.items()]


# ---------------------------------------------------------------------------
# 3. Viongezi vya huduma (DHANA hadi uvithibitishe kwa vipimo: angalia ukaguzi_wa_faida)
# ---------------------------------------------------------------------------
LUGHA_ZA_MSINGI = {"sw", "en"}
LUGHA_NYINGINE = {"fr", "pt", "ar", "zh", "zu", "tn", "rw", "lg", "ln", "ny"}
VIONGEZI_VYA_LUGHA = {"msingi": Decimal("1"), "nyingine": Decimal("1.5"), "bila_sw_en": Decimal("2")}
KIONGEZI_CHA_MUKTADHA = {"Kitiba": Decimal("3"), "Kisheria": Decimal("3")}   # vingine x1
MANENO_KWA_DAKIKA = 300
MANENO_KWA_DAKIKA_KWA_KIFURUSHI: Dict[str, int] = {}   # mfano {"taasisi": 400} ukitaka
USHIRIKA_WA_GHARAMA = Decimal("2.5")                   # mapato >= 2.5 x gharama halisi kwa kila ombi
UWIANO_LENGWA = Decimal("2.5")

_RAMANI = {"kiswahili": "sw", "swahili": "sw", "kiingereza": "en", "english": "en",
           "kifaransa": "fr", "french": "fr", "kireno": "pt", "portuguese": "pt",
           "kiarabu": "ar", "arabic": "ar", "kichina": "zh", "chinese": "zh",
           "kizulu": "zu", "zulu": "zu", "setswana": "tn", "kinyarwanda": "rw",
           "kiganda": "lg", "luganda": "lg", "lingala": "ln", "kichewa": "ny", "chichewa": "ny"}


def _msimbo(lugha) -> str:
    jina = str(lugha or "").strip().lower()
    if jina in LUGHA_ZA_MSINGI | LUGHA_NYINGINE:
        return jina
    for kitufe, msimbo in _RAMANI.items():
        if kitufe in jina:
            return msimbo
    return jina


def kiongezi_cha_lugha(chanzo, lengo) -> Decimal:
    a, b = _msimbo(chanzo), _msimbo(lengo)
    if a in LUGHA_ZA_MSINGI and b in LUGHA_ZA_MSINGI:
        return VIONGEZI_VYA_LUGHA["msingi"]
    if a in LUGHA_ZA_MSINGI or b in LUGHA_ZA_MSINGI:
        return VIONGEZI_VYA_LUGHA["nyingine"]
    return VIONGEZI_VYA_LUGHA["bila_sw_en"]


def kiongezi(chanzo, lengo, muktadha: Optional[str] = None) -> Decimal:
    """Kiwango cha lugha, kisha x3 kwa Kitiba na Kisheria."""
    return kiongezi_cha_lugha(chanzo, lengo) * KIONGEZI_CHA_MUKTADHA.get(str(muktadha or ""), Decimal("1"))


def maneno_ya_imla(dakika, kifurushi: Optional[str] = None) -> int:
    kwa_dakika = MANENO_KWA_DAKIKA_KWA_KIFURUSHI.get(kifurushi, MANENO_KWA_DAKIKA)
    return int(math.ceil(float(dakika) * kwa_dakika))


# ---------------------------------------------------------------------------
# 4. Gharama halisi ya Gemini
# ---------------------------------------------------------------------------
BEI_YA_GEMINI = {   # USD kwa tokeni milioni 1 (pato linajumuisha tokeni za 'thinking')
    "ingia": _desimali(os.environ.get("GEMINI_BEI_INGIA", "1.50"), "1.50"),
    "toka": _desimali(os.environ.get("GEMINI_BEI_TOKA", "7.50"), "7.50"),
}


def gharama_ya_ai_usd(tokeni_ingia: int, tokeni_toka: int) -> Decimal:
    return (Decimal(int(tokeni_ingia)) * BEI_YA_GEMINI["ingia"] + Decimal(int(tokeni_toka)) * BEI_YA_GEMINI["toka"]) / Decimal(1_000_000)


def tokeni_kutoka_jibu(jibu) -> tuple:
    """(ingia, toka) kutoka kwa usage_metadata ya jibu la Gemini; tokeni za 'thinking' ni za kutoka."""
    u = getattr(jibu, "usage_metadata", None)
    if u is None:
        return 0, 0
    ingia = getattr(u, "prompt_token_count", 0) or 0
    toka = (getattr(u, "candidates_token_count", 0) or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
    return int(ingia), int(toka)


class KifuatiliajiWaGharama:
    """Hujumlisha tokeni za simu zote za ombi MOJA (rasimu + mhariri + marekebisho).
    Matumizi:  k = KifuatiliajiWaGharama(); k.ongeza(jibu_la_gemini); ...; k.jumla_usd()"""

    def __init__(self):
        self.ingia = 0
        self.toka = 0
        self.simu = 0

    def ongeza(self, jibu=None, ingia: Optional[int] = None, toka: Optional[int] = None) -> None:
        if ingia is None and toka is None:
            ingia, toka = tokeni_kutoka_jibu(jibu)
        self.ingia += int(ingia or 0)
        self.toka += int(toka or 0)
        self.simu += 1

    def jumla_usd(self) -> Decimal:
        return gharama_ya_ai_usd(self.ingia, self.toka)

    def muhtasari(self) -> dict:
        return {"simu": self.simu, "tokeni_ingia": self.ingia, "tokeni_toka": self.toka, "gharama_usd": float(self.jumla_usd())}


# --- Makadirio KABLA ya ombi (kwa kuonyesha mteja na kukagua salio) ---
TOKENI_KWA_NENO = {   # Kiswahili 2.2 (kutoka kwako); nyingine ni MAKADIRIO ya kihafidhina, yarekebishe kwa vipimo
    "sw": Decimal("2.2"), "en": Decimal("1.3"), "fr": Decimal("1.8"), "pt": Decimal("1.8"),
    "ar": Decimal("2.5"), "zh": Decimal("2.0"),
    "zu": Decimal("2.8"), "tn": Decimal("2.8"), "rw": Decimal("2.8"), "lg": Decimal("2.8"),
    "ln": Decimal("2.8"), "ny": Decimal("2.8"),
}
TOKENI_ZA_MAELEKEZO = 400          # maelekezo ya mfumo kwa kila simu
KINGA_YA_THINKING = Decimal("1.0")  # zidisha tokeni za pato kama modeli inatumia 'thinking' (mfano 1.5)
TOKENI_ZA_SAUTI_KWA_SEKUNDE = 25


def _tok(lugha) -> Decimal:
    return TOKENI_KWA_NENO.get(_msimbo(lugha), Decimal("2.8"))


def kadiria_gharama_usd(maneno: int, chanzo, lengo, simu: int = 3) -> Decimal:
    """Makadirio ya gharama ya tafsiri (rasimu, mhariri mkuu, marekebisho). simu = 1, 2 au 3 (kihafidhina: 3)."""
    t_in, t_out = Decimal(maneno) * _tok(chanzo), Decimal(maneno) * _tok(lengo)
    ingia = t_in + TOKENI_ZA_MAELEKEZO
    toka = t_out * KINGA_YA_THINKING
    for n in range(2, max(1, min(int(simu), 3)) + 1):
        ingia += t_in + t_out + TOKENI_ZA_MAELEKEZO
        toka += t_out * KINGA_YA_THINKING
    return gharama_ya_ai_usd(int(ingia), int(toka))


def kadiria_gharama_imla_usd(dakika, lugha="sw") -> Decimal:
    ingia = Decimal(str(dakika)) * 60 * TOKENI_ZA_SAUTI_KWA_SEKUNDE + TOKENI_ZA_MAELEKEZO
    toka = Decimal(maneno_ya_imla(dakika)) * _tok(lugha) * KINGA_YA_THINKING
    return gharama_ya_ai_usd(int(ingia), int(toka))


# --- Makato ---
def hesabu_makato(maneno: int, kiongezi_cha_huduma, gharama_halisi_usd=None, kifurushi: Optional[str] = None) -> dict:
    """Kata kikubwa kati ya (maneno x kiongezi) na (gharama x 2.5 / bei ya neno).
    Bei ya neno ni ya kifurushi cha mteja ikitajwa; vinginevyo ya chini kabisa (Taasisi)."""
    if maneno <= 0:
        return {"kata": 0, "sababu": "kiongezi", "kwa_kiongezi": 0, "kwa_gharama": 0, "bei_ya_neno_usd": float(bei_ya_neno_usd(kifurushi))}
    bei_neno = bei_ya_neno_usd(kifurushi)
    kwa_kiongezi = int(math.ceil(Decimal(maneno) * Decimal(str(kiongezi_cha_huduma))))
    kwa_gharama = 0
    if gharama_halisi_usd is not None:
        kwa_gharama = int(math.ceil(Decimal(str(gharama_halisi_usd)) * USHIRIKA_WA_GHARAMA / bei_neno))
    return {"kata": max(kwa_kiongezi, kwa_gharama),
            "sababu": "ulinzi_wa_gharama" if kwa_gharama > kwa_kiongezi else "kiongezi",
            "kwa_kiongezi": kwa_kiongezi, "kwa_gharama": kwa_gharama, "bei_ya_neno_usd": float(bei_neno)}


def makadirio_ya_makato(maneno: int, chanzo, lengo, muktadha: Optional[str] = None,
                        kifurushi: Optional[str] = None, simu: int = 3) -> dict:
    """Makadirio KABLA ya ombi: onyesha mteja takriban kiasi, na kataa kama salio halitoshi."""
    return hesabu_makato(maneno, kiongezi(chanzo, lengo, muktadha), kadiria_gharama_usd(maneno, chanzo, lengo, simu), kifurushi)


def rekodi_gharama(huduma: str, maneno: int, kiongezi_cha_huduma, makato: dict, kifuatilia: "KifuatiliajiWaGharama",
                   kifurushi: Optional[str] = None, njia: Optional[str] = "gharama_za_maombi.jsonl") -> dict:
    """Rekodi ya gharama halisi ya ombi (BILA maandishi ya mtumiaji). Inaandika mstari wa JSON kwenye faili
    (njia=None kuruka) na inarudisha dict ili uihifadhi kwenye Neon, kwa kipimo cha wiki moja."""
    r = {"wakati": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "huduma": huduma, "maneno": int(maneno),
         "kiongezi": float(Decimal(str(kiongezi_cha_huduma))), "kifurushi": kifurushi, "kata": makato.get("kata"),
         "sababu": makato.get("sababu"), **kifuatilia.muhtasari()}
    if njia:
        try:
            with open(njia, "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning("rekodi_gharama imeshindwa kuandika (%s).", type(e).__name__)
    return r


# ---------------------------------------------------------------------------
# 5. Ukaguzi wa faida kwa VIPIMO HALISI
# ---------------------------------------------------------------------------
ADA_YA_MALIPO = Decimal("0.05")   # Pesapal 5%: DHANA, bado haijathibitishwa


def kiongezi_kinachohitajika(gharama_kwa_neno_usd, kifurushi: str, uwiano_lengwa=None) -> Decimal:
    """Kiongezi cha chini ili bei ya kifurushi kwa neno ifikie uwiano lengwa dhidi ya gharama halisi kwa neno."""
    u = Decimal(str(uwiano_lengwa)) if uwiano_lengwa is not None else UWIANO_LENGWA
    return Decimal(str(gharama_kwa_neno_usd)) * u / bei_ya_neno_usd(kifurushi)


def ukaguzi_wa_faida(vipimo: List[dict], uwiano_lengwa=None) -> List[dict]:
    """vipimo: [{"jina": "en->sw kawaida", "chanzo": "en", "lengo": "sw", "muktadha": None, "gharama_10k_usd": 0.40}, ...]
    gharama_10k_usd = gharama halisi ya AI kwa maneno 10,000 (wastani wa vipimo vyako).
    Kwa kila kipimo na kifurushi: uwiano wa mapato dhidi ya gharama (ukihesabu kiongezi), faida ghafi baada ya ada,
    na kiongezi kinachohitajika. 'inalipa' = uwiano >= uwiano lengwa."""
    lengo_u = Decimal(str(uwiano_lengwa)) if uwiano_lengwa is not None else UWIANO_LENGWA
    safu = []
    for p in vipimo:
        g = Decimal(str(p["gharama_10k_usd"]))
        kio = kiongezi(p.get("chanzo"), p.get("lengo"), p.get("muktadha"))
        for id_ in VIFURUSHI:
            mapato = bei_ya_neno_usd(id_) * Decimal(10_000) * kio          # mapato kwa maneno 10,000 ya huduma hii
            net = mapato * (1 - ADA_YA_MALIPO)
            uwiano = mapato / g if g else Decimal("Infinity")
            safu.append({"huduma": p.get("jina", ""), "kifurushi": id_, "kiongezi": float(kio),
                         "uwiano": round(float(uwiano), 2),
                         "faida_ghafi_asilimia": round(float((net - g) / net * 100), 1) if net else 0.0,
                         "inalipa": bool(uwiano >= lengo_u),
                         "kiongezi_kinachohitajika": round(float(kiongezi_kinachohitajika(g / 10_000, id_, lengo_u)), 2)})
    return safu


# ---------------------------------------------------------------------------
# Majaribio ya ndani: python pricing.py
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import tempfile
    from types import SimpleNamespace

    # (1) Meza ya bei uliyoidhinisha, viwango 2,700 na 3,000
    TARAJIO = {"salio_ndogo": (1550, 1700), "salio_la_kati": (7750, 8600), "salio_kubwa": (15300, 17000),
               "binafsi": (15150, 16850), "pro": (38300, 42550), "taasisi": (121200, 134650)}
    for id_, (a, b) in TARAJIO.items():
        assert bei_ya_kifurushi_tsh(id_, 2700) == a and bei_ya_kifurushi_tsh(id_, 3000) == b, id_
    # (2) Viongezi
    assert kiongezi("sw", "en") == 1 and kiongezi("Kiswahili", "Kizulu") == Decimal("1.5")
    assert kiongezi("fr", "ar") == 2 and kiongezi("sw", "en", "Kitiba") == 3 and kiongezi("en", "zu", "Kisheria") == Decimal("4.5")
    # (3) Ulinzi wa makato, kifurushi cha mteja dhidi ya cha chini kabisa
    assert hesabu_makato(1000, 1, None)["kata"] == 1000 and hesabu_makato(0, 1)["kata"] == 0
    g = Decimal("0.20")
    assert hesabu_makato(1000, 1, g)["sababu"] == "ulinzi_wa_gharama"
    assert hesabu_makato(1000, 1, g, "salio_ndogo")["kata"] < hesabu_makato(1000, 1, g)["kata"]
    # (4) Kifuatiliaji, simu 2
    k = KifuatiliajiWaGharama()
    k.ongeza(SimpleNamespace(usage_metadata=SimpleNamespace(prompt_token_count=13000, candidates_token_count=20000, thoughts_token_count=2000)))
    k.ongeza(ingia=35000, toka=22000)
    assert k.simu == 2 and k.ingia == 48000 and k.toka == 44000
    assert abs(float(k.jumla_usd()) - (48000 * 1.5 + 44000 * 7.5) / 1e6) < 1e-9
    # (5) Makadirio ya tafsiri na imla
    assert kadiria_gharama_usd(10_000, "en", "sw", 1) < kadiria_gharama_usd(10_000, "en", "sw", 2) < kadiria_gharama_usd(10_000, "en", "sw", 3)
    assert kadiria_gharama_imla_usd(1, "sw") > 0 and maneno_ya_imla(1) == 300
    # (6) Ukaguzi wa faida
    sa = ukaguzi_wa_faida([{"jina": "en->sw", "chanzo": "en", "lengo": "sw", "gharama_10k_usd": 0.403}])
    assert any(not r["inalipa"] for r in sa) and any(r["kiongezi_kinachohitajika"] > 1 for r in sa)
    # (7) Mtoaji wa kiwango, faili la kiwango na rekodi
    weka_mtoaji_wa_kiwango(lambda: (2712, date.today()))
    assert kiwango_cha_dola() == Decimal("2712")
    weka_mtoaji_wa_kiwango(lambda: (_ for _ in ()).throw(RuntimeError("hitilafu")))
    with tempfile.TemporaryDirectory() as d:
        n = os.path.join(d, "k.json")
        sasisha_kiwango(2800, n)
        assert kiwango_cha_dola(n) == Decimal("2800")
        r = rekodi_gharama("tafsiri", 1000, 1, hesabu_makato(1000, 1, k.jumla_usd()), k, "pro", njia=os.path.join(d, "g.jsonl"))
        assert r["simu"] == 2 and os.path.exists(os.path.join(d, "g.jsonl"))
    weka_mtoaji_wa_kiwango(None)
    try:
        sasisha_kiwango(10)
        raise SystemExit("kiwango kibaya kimekubaliwa")
    except ValueError:
        pass
    print("pricing.py v2: ukaguzi wote umepita.")
