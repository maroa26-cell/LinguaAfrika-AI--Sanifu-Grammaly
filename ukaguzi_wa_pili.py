"""
ukaguzi_wa_pili.py - Ukaguzi wa pili wa tafsiri na uhariri (muundo na sarufi).

Hufanyika BAADA ya tafsiri/uhariri kukamilika na mtumiaji kuchagua matokeo,
na KABLA mwenye ujumbe hajanakili maandishi.

Matumizi:
    import ukaguzi_wa_pili
    mwisho = ukaguzi_wa_pili.onyesha_ukaguzi_wa_pili(
        chanzo=maandishi_asili, matokeo=tafsiri, aina="tafsiri",
        lugha="Kiswahili", piga_ai=_piga_ai, piga_ai_kina=_piga_ai_kina,
        ufunguo="tafsiri", auto_awali=True)

Kumbuka: ukaguzi wa pili HAUTOZWI salio la maneno la mtumiaji.

Kwa aina="tafsiri", ikiwa ukaguzi_wa_tafsiri.py ipo kwenye folda moja, hutumika kulinganisha
CHANZO na TAFSIRI (nambari, viungo, majina, aya, istilahi + AI). Isipokuwepo, ukaguzi wa
jumla wa muundo na sarufi (ulio ndani ya faili hili) hutumika.
"""

import hashlib
import json
import re

import streamlit as st

try:
    import ukaguzi_wa_tafsiri as _uwt
except Exception as _e:  # faili halipo au lina hitilafu: tumia ukaguzi wa jumla
    _uwt = None
    print(f"[ukaguzi_wa_pili] ukaguzi_wa_tafsiri haujapakiwa: {type(_e).__name__}: {_e}")

# Majina ya lugha (kama kwenye app.py) -> misimbo
_MISIMBO_YA_LUGHA = {
    "Kiswahili": "sw", "Kiingereza (English)": "en", "Kiingereza": "en", "Kifaransa": "fr",
    "Kiarabu": "ar", "Kichina (Mandarin)": "zh", "Kichina": "zh",
    "Kireno (Portugu\u00eas)": "pt", "Kireno": "pt", "Kizulu (isiZulu)": "zu",
    "Setswana (Botswana)": "tn", "Kinyarwanda": "rw", "Kiganda (Luganda)": "lg",
    "Lingala": "ln", "Kichewa": "ny",
}

# ---------------------------------------------------------------------------
# Kanuni za ndani (hazihitaji AI): ngeli na maneno yanayojirudia kwenye makosa
# ---------------------------------------------------------------------------
_KANUNI_ZA_NDANI = [
    (re.compile(r"(?<!akina )\b(mama|baba)\s+wengi\b", re.IGNORECASE),
     r"akina \1 wengi", "sarufi",
     'Tumia "akina mama wengi" / "akina baba wengi".'),
    (re.compile(r"\bakina\s+watoto\b", re.IGNORECASE),
     "watoto", "sarufi",
     '"watoto" ni wingi tayari; usiseme "akina watoto".'),
    (re.compile(r"\b(wakati|muda)\s+mingi\b", re.IGNORECASE),
     r"\1 mwingi", "sarufi",
     'Ngeli sahihi ni "wakati mwingi" / "muda mwingi".'),
]


def _tumia_kanuni_za_ndani(maandishi):
    """Hurudisha (orodha_ya_matatizo, maandishi_yaliyorekebishwa)."""
    matatizo = []
    sasa = maandishi
    for muundo, badala, aina, sababu in _KANUNI_ZA_NDANI:
        for m in muundo.finditer(sasa):
            matatizo.append({
                "aina": aina,
                "lilipo": m.group(0),
                "pendekezo": muundo.sub(badala, m.group(0)),
                "sababu": sababu,
                "chanzo": "kanuni",
            })
        sasa = muundo.sub(badala, sasa)
    return matatizo, sasa


# ---------------------------------------------------------------------------
# Maelekezo kwa AI
# ---------------------------------------------------------------------------
_MAELEKEZO_MSINGI = """Wewe ni mkaguzi mkuu wa pili wa lugha. Umepewa MAANDISHI YA CHANZO na MATOKEO
(tafsiri au toleo lililohaririwa). Kagua MATOKEO tu, kwa mambo haya:
1. MUUNDO: mpangilio wa sentensi, aya, vichwa, orodha na alama za uandishi uwe kama chanzo;
   hakuna sehemu iliyorukwa, kurudiwa au kuongezwa (maandishi yakamilike bila mapengo).
2. SARUFI: upatanisho wa ngeli na viambishi, nyakati, tahajia, mpangilio wa maneno.
3. UAMINIFU: maana ya chanzo isipotee, isiongezwe wala kupunguzwa.
4. Kusiwe na maneno ya lugha nyingine yaliyochanganywa (code-switching), isipokuwa majina maalum.
{kanuni_za_lugha}
Usibadilishe maneno au mtindo usio na kosa. Rekebisha kwa kiwango kidogo kinachohitajika tu.
Jibu JSON tu, bila maelezo mengine wala alama za ```:
{{"sawa": true|false,
 "matatizo": [{{"aina": "muundo|sarufi|maana", "lilipo": "...", "pendekezo": "...", "sababu": "..."}}],
 "toleo_sahihi": "MATOKEO YOTE yaliyosahihishwa"}}
Kama hakuna tatizo: {{"sawa": true, "matatizo": [], "toleo_sahihi": "<matokeo yaleyale>"}}"""

_KANUNI_ZA_KISWAHILI = (
    'Kanuni maalum za Kiswahili: "akina mama wengi", "akina baba wengi" (si "mama wengi"); '
    '"watoto wengi" (si "akina watoto"); "wakati mwingi", "muda mwingi" (si "wakati mingi").'
