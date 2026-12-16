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
import streamlit.components.v1 as components

from i18n import t as T, tafsiri_maelezo

# Ukaguzi wa kina wa tafsiri (hiari). Ukikosekana, ukaguzi wa jumla unatumika.
try:
    import ukaguzi_wa_tafsiri as _uwt
except Exception as e:  # noqa: BLE001
    print(f"[ukaguzi_wa_pili] ukaguzi_wa_tafsiri haipatikani: {type(e).__name__}: {e}")
    _uwt = None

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
)

_LEBO_ZA_AINA = {
    "muundo": "Muundo", "sarufi": "Sarufi", "maana": "Maana", "kuacha": "Kimeachwa",
    "kuongeza": "Kimeongezwa", "istilahi": "Istilahi", "mtindo": "Mtindo", "nambari": "Nambari",
    "kiungo": "Kiungo", "jina": "Jina maalum", "urefu": "Urefu",
    "haijatafsiriwa": "Haijatafsiriwa", "kiingereza": "Kiingereza kimebaki",
}
_ALAMA_ZA_UKALI = {"juu": "\U0001F534", "kati": "\U0001F7E0", "chini": "\U0001F7E1"}
_ORODHA_YA_UKALI = ("juu", "kati", "chini")


# ---------------------------------------------------------------------------
# Visaidizi
# ---------------------------------------------------------------------------
def _msimbo_wa_lugha(jina, chaguo_msingi="sw"):
    """'Kiswahili' -> 'sw'. Ikipewa msimbo tayari ('sw'), huurudisha."""
    j = str(jina or "").strip()
    if j in _MISIMBO_YA_LUGHA:
        return _MISIMBO_YA_LUGHA[j]
    if j.lower() in set(_MISIMBO_YA_LUGHA.values()):
        return j.lower()
    return chaguo_msingi


def _hashi(*sehemu):
    h = hashlib.sha1()
    for s in sehemu:
        h.update(str(s).encode("utf-8", "ignore"))
        h.update(b"\x1f")
    return h.hexdigest()


def _toa_json(jibu):
    """Toa kitu cha JSON kutoka kwenye jibu la AI (hata likiwa na ``` au maandishi mengine)."""
    t = str(jibu or "").strip()
    t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
    t = re.sub(r"\s*```$", "", t).strip()
    majaribio = [t]
    m = re.search(r"\{.*\}", t, re.S)
    if m:
        majaribio.append(m.group(0))
    for j in majaribio:
        try:
            return json.loads(j)
        except (ValueError, TypeError):
            continue
    return None


def _ita_ai_ya_uwt(piga_ai):
    """ukaguzi_wa_tafsiri unataka ita_ai(system, ujumbe) -> (maandishi, injini); piga_ai ya app
    hurudisha maandishi tu. Hitilafu hazitupwi: zinarudisha ('', None) ili ukaguzi uendelee."""
    def ita(system, ujumbe):
        if piga_ai is None:
            return "", None
        try:
            return (piga_ai(system, ujumbe) or ""), "AI"
        except Exception as e:  # noqa: BLE001
            print(f"[ukaguzi_wa_pili] AI imeshindwa: {type(e).__name__}: {e}")
            return "", None
    return ita


def _tatizo_la_ndani(aina, ukali, lilipo, pendekezo, maelezo, start=None, end=None, na="kanuni"):
    return {
        "aina": aina, "lebo": _LEBO_ZA_AINA.get(aina, "Mengineyo"), "ukali": ukali,
        "lilipo": lilipo or "", "pendekezo": pendekezo or "", "maelezo": maelezo or "",
        "start": start, "end": end, "na": na,
    }


def _eneo_la_tatizo(maandishi, x, vilivyotumika):
    """Rudisha (start, end) halali ya tatizo ndani ya maandishi, au None. Huepuka maeneo yaliyotumika."""
    lilipo = x.get("lilipo") or ""
    if not lilipo:
        return None
    s, e = x.get("start"), x.get("end")
    if isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= len(maandishi) and maandishi[s:e] == lilipo:
        if not any(s < b and a < e for a, b in vilivyotumika):
            return s, e
    kutoka = 0
    while True:
        i = maandishi.find(lilipo, kutoka)
        if i < 0:
            return None
        if not any(i < b and a < i + len(lilipo) for a, b in vilivyotumika):
            return i, i + len(lilipo)
        kutoka = i + 1


def _tumia_marekebisho(maandishi, matatizo):
    """Tumia mapendekezo ya matatizo yaliyochaguliwa. Hurudisha (maandishi_mapya, idadi_iliyotumika)."""
    maeneo, vilivyotumika = [], []
    for x in matatizo:
        if not (x.get("lilipo") and x.get("pendekezo")) or x["pendekezo"] == x["lilipo"]:
            continue
        p = _eneo_la_tatizo(maandishi, x, vilivyotumika)
        if p:
            vilivyotumika.append(p)
            maeneo.append((p[0], p[1], x["pendekezo"]))
    mapya = maandishi
    for s, e, badala in sorted(maeneo, reverse=True):
        mapya = mapya[:s] + badala + mapya[e:]
    return mapya, len(maeneo)


def _inaweza_kurekebishwa(maandishi, x):
    return bool(x.get("lilipo") and x.get("pendekezo") and x["pendekezo"] != x["lilipo"]
                and _eneo_la_tatizo(maandishi, x, []) is not None)


# ---------------------------------------------------------------------------
# Ukaguzi wenyewe
# ---------------------------------------------------------------------------
def _kagua_kwa_ai_ya_jumla(chanzo, matokeo, lugha, msimbo, piga_ai, piga_ai_kina):
    """Ukaguzi wa jumla wa muundo na sarufi. Hurudisha (matatizo, toleo_sahihi|None, ai_imefanya_kazi)."""
    mfumo = _MAELEKEZO_MSINGI.format(kanuni_za_lugha=_KANUNI_ZA_KISWAHILI if msimbo == "sw" else "")
    ujumbe = (f"LUGHA YA MATOKEO: {lugha}\n=== CHANZO ===\n{chanzo}\n"
              f"=== MATOKEO ===\n{matokeo}\n=== MWISHO ===")
    data = None
    for kazi in (piga_ai_kina, piga_ai):
        if kazi is None:
            continue
        try:
            data = _toa_json(kazi(mfumo, ujumbe))
        except Exception as e:  # noqa: BLE001
            print(f"[ukaguzi_wa_pili] AI ya jumla imeshindwa: {type(e).__name__}: {e}")
            data = None
        if isinstance(data, dict):
            break
    if not isinstance(data, dict):
        return [], None, False

    matatizo = []
    for x in (data.get("matatizo") or [])[:20]:
        if not isinstance(x, dict):
            continue
        aina = str(x.get("aina") or "sarufi").lower().strip()
        aina = aina if aina in _LEBO_ZA_AINA else "sarufi"
        lilipo = str(x.get("lilipo") or "").strip()
        pend = str(x.get("pendekezo") or "").strip()
        if lilipo and lilipo not in matokeo:   # AI ilibuni kipande kisichopo: ondoa
            continue
        if lilipo and pend == lilipo:
            continue
        ukali = "juu" if aina in ("maana", "kuacha") else "kati"
        matatizo.append(_tatizo_la_ndani(aina, ukali, lilipo, pend,
                                         str(x.get("sababu") or "").strip(), na="ai"))

    toleo = data.get("toleo_sahihi")
    if isinstance(toleo, str):
        toleo = toleo.strip()
        # Kinga dhidi ya toleo lililokatika au kupanuliwa kupita kiasi
        if (not toleo or toleo == matokeo.strip()
                or not (0.6 * len(matokeo) <= len(toleo) <= 1.5 * len(matokeo))):
            toleo = None
    else:
        toleo = None
    return matatizo, toleo, True


def _fanya_ukaguzi(chanzo, matokeo, aina, lugha, lugha_chanzo, piga_ai, piga_ai_kina, kamusi):
    """Hurudisha ripoti: {"matatizo", "toleo_sahihi", "alama", "hukumu", "ai", "njia", "umekatwa"}."""
    msimbo = _msimbo_wa_lugha(lugha)
    matatizo, toleo, ai_ok, alama, hukumu, umekatwa = [], None, None, None, "", False
    njia = "jumla"

    if aina == "tafsiri" and _uwt is not None:
        njia = "tafsiri"
        r = _uwt.kagua_tafsiri(
            chanzo, matokeo, _ita_ai_ya_uwt(piga_ai),
            lugha_chanzo=_msimbo_wa_lugha(lugha_chanzo, "en"), lugha_lengwa=msimbo,
            kamusi=kamusi, tumia_ai=piga_ai is not None, max_workers=2)
        for x in r["matatizo"]:
            matatizo.append(_tatizo_la_ndani(
                x["aina"], x["ukali"], x.get("original", ""), x.get("suggestion", ""),
                x.get("maelezo", ""), x.get("start"), x.get("end"), x.get("na", "kanuni")))
        ai_ok, alama, hukumu, umekatwa = r.get("ai"), r.get("alama"), r.get("hukumu", ""), r.get("ukaguzi_umekatwa", False)
    else:
        if piga_ai is not None or piga_ai_kina is not None:
            matatizo, toleo, ai_ok = _kagua_kwa_ai_ya_jumla(
                chanzo, matokeo, lugha, msimbo, piga_ai, piga_ai_kina)

    # Kanuni za ndani (Kiswahili tu): huongezwa bila kurudia matatizo yaliyopo
    if msimbo == "sw":
        ndani, _ = _tumia_kanuni_za_ndani(matokeo)
        ona = {(x["lilipo"] or "").lower() for x in matatizo if x["lilipo"]}
        for k in ndani:
            if k["lilipo"].lower() in ona:
                continue
            ona.add(k["lilipo"].lower())
            matatizo.append(_tatizo_la_ndani(k["aina"], "kati", k["lilipo"], k["pendekezo"], k["sababu"]))

    agizo = {k: i for i, k in enumerate(_ORODHA_YA_UKALI)}
    matatizo.sort(key=lambda x: (agizo.get(x["ukali"], 1), x["start"] if x["start"] is not None else 10 ** 9))
    for i, x in enumerate(matatizo):
        x["id"] = i
    if not hukumu:
        hukumu = "Hakuna tatizo lililoonekana" if not matatizo else f"Matatizo yaliyoonekana: {len(matatizo)}"
    return {"matatizo": matatizo, "toleo_sahihi": toleo, "alama": alama, "hukumu": hukumu,
            "ai": ai_ok, "njia": njia, "umekatwa": umekatwa}


# ---------------------------------------------------------------------------
# Kiolesura (Streamlit)
# ---------------------------------------------------------------------------
def _hali(ufunguo):
    return st.session_state.setdefault(f"uwp_{ufunguo}", {})


def _anza_ukaguzi(ufunguo):
    h = _hali(ufunguo)
    h["ripoti"] = None          # bila hili "Kagua upya" haikagui tena
    h["inahitaji"] = True


def _tumia_yaliyochaguliwa(ufunguo):
    h = _hali(ufunguo)
    rip = h.get("ripoti") or {}
    chaguliwa = [x for x in rip.get("matatizo", [])
                 if st.session_state.get(f"uwp_{ufunguo}_{h.get('mzunguko', 0)}_{x['id']}", True)
                 and _inaweza_kurekebishwa(h["kazi"], x)]
    mapya, n = _tumia_marekebisho(h["kazi"], chaguliwa)
    if n:
        h["kazi"] = mapya
        h["ujumbe"] = f"Marekebisho {n} yametumika. Bonyeza 'Kagua upya' kuthibitisha."
        h["ripoti"] = None
        h["inahitaji"] = False
    else:
        h["ujumbe"] = "Hakuna marekebisho yaliyoweza kutumika."


def _tumia_toleo_lote(ufunguo):
    h = _hali(ufunguo)
    toleo = ((h.get("ripoti") or {}).get("toleo_sahihi"))
    if toleo:
        h["kazi"] = toleo
        h["ujumbe"] = "Toleo lililosahihishwa limetumika. Bonyeza 'Kagua upya' kuthibitisha."
        h["ripoti"] = None
        h["inahitaji"] = False


def _rudi_asili(ufunguo):
    h = _hali(ufunguo)
    h["kazi"] = h["asili"]
    h["ripoti"] = None
    h["inahitaji"] = False
    h["ujumbe"] = "Umerudi kwenye toleo la asili."


def kitufe_cha_kunakili_na_alama(matini, ufunguo, ni_premium=None):
    """Kitufe cha kunakili kinachoongeza alama ya chanzo kwa mtumiaji wa bure.
    Tumia hiki badala ya kitufe cha st.code (kile hakipitii weka_alama)."""
    data = json.dumps(_na_alama(matini, ni_premium)).replace("</", "<\\/")
    nakili, imenakiliwa = (json.dumps(T(x)).replace("</", "<\\/") for x in ("uwp_copy", "uwp_copied"))
    kitambulisho = re.sub(r"\W", "_", str(ufunguo))
    components.html(f"""
    <button id="b{kitambulisho}" style="background:#D97706;color:#fff;border:0;border-radius:8px;
      padding:10px 18px;font-weight:700;cursor:pointer;font-size:15px;"></button>
    <script>
    const t={data};
    const b=document.getElementById("b{kitambulisho}");
    b.textContent={nakili};
    b.onclick=async()=>{{
      try{{await navigator.clipboard.writeText(t);}}
      catch(e){{const a=document.createElement("textarea");a.value=t;document.body.appendChild(a);
               a.select();document.execCommand("copy");document.body.removeChild(a);}}
      b.textContent={imenakiliwa};setTimeout(()=>b.textContent={nakili},2500);
    }};
    </script>""", height=55)


def _onyesha_maandishi_ya_mwisho(maandishi, ufunguo="ukaguzi"):
    st.caption(T("uwp_final"))
    # st.text_area badala ya st.code: kitufe cha ndani cha st.code kingenakili bila alama ya chanzo.
    st.text_area("Toleo la mwisho", maandishi, height=220, label_visibility="collapsed",
                 key=f"uwp_mwisho_{ufunguo}_{_hashi(maandishi)[:12]}")
    kitufe_cha_kunakili_na_alama(maandishi, f"uwp_{ufunguo}")


def onyesha_ukaguzi_wa_pili(chanzo, matokeo, aina="tafsiri", lugha="Kiswahili",
                            piga_ai=None, piga_ai_kina=None, ufunguo="ukaguzi",
                            auto_awali=False, lugha_chanzo=None, kamusi=None, **_ignored):
    """Onyesha ukaguzi wa pili. Hurudisha maandishi ya sasa ya mwisho (huenda yamesahihishwa).
    Ukaguzi huu HAUTOZWI salio la maneno la mtumiaji."""
    matokeo = str(matokeo or "")
    chanzo = str(chanzo or "")
    if not matokeo.strip():
        return matokeo

    h = _hali(ufunguo)
    hashi = _hashi(chanzo, matokeo, aina, lugha)
    if h.get("hashi") != hashi:   # matokeo mapya: anza upya
        h.clear()
        h.update({"hashi": hashi, "asili": matokeo, "kazi": matokeo, "ripoti": None,
                  "inahitaji": bool(auto_awali), "mzunguko": 0, "ujumbe": ""})

    st.markdown("---")
    st.markdown("#### " + T("uwp_title"))
    st.caption(T("uwp_caption"))

    if piga_ai is None and piga_ai_kina is None and not (aina == "tafsiri" and _uwt is not None):
        st.info(T("uwp_no_ai"))

    if h["ripoti"] is None and h["inahitaji"]:
        with st.spinner(T("uwp_checking")):
            try:
                h["ripoti"] = _fanya_ukaguzi(chanzo, h["kazi"], aina, lugha, lugha_chanzo,
                                             piga_ai, piga_ai_kina, kamusi)
                h["mzunguko"] += 1
                h["kosa"] = ""
                if h["mzunguko"] > 1:
                    h["ujumbe"] = f"Ukaguzi umekamilika (mara ya {h['mzunguko']})."
            except Exception as e:  # noqa: BLE001
                print(f"[ukaguzi_wa_pili] ukaguzi umeshindwa: {type(e).__name__}: {e}")
                h["kosa"] = T("uwp_failed")
        h["inahitaji"] = False

    if h.get("ujumbe"):
        st.success(h["ujumbe"])
        h["ujumbe"] = ""
    if h.get("kosa"):
        st.warning(h["kosa"])

    rip = h["ripoti"]
    if rip is None:
        st.button(T("uwp_check") if h["kazi"] == h["asili"] else T("uwp_again"),
                  key=f"uwp_btn_kagua_{ufunguo}", on_click=_anza_ukaguzi, args=(ufunguo,))
    else:
        matatizo = rip["matatizo"]
        hukumu = tafsiri_maelezo([rip["hukumu"]], piga_ai)[0]
        maelezo_yote = tafsiri_maelezo([x["maelezo"] or "" for x in matatizo], piga_ai)
        lebo_zote = tafsiri_maelezo([x["lebo"] for x in matatizo], piga_ai)
        if rip.get("alama") is not None:
            st.markdown(f"**{hukumu}** \u2022 {T('uwp_score')} {rip['alama']}/100")
        else:
            st.markdown(f"**{hukumu}**")
        if rip.get("ai") is False:
            st.caption(T("uwp_rules_only"))
        if rip.get("umekatwa"):
            st.caption(T("uwp_cut"))

        if matatizo:
            st.caption(T("uwp_choose"))
            for x, maelezo, jina_la_lebo in zip(matatizo, maelezo_yote, lebo_zote):
                alama = _ALAMA_ZA_UKALI.get(x["ukali"], "")
                kichwa = f"{alama} {jina_la_lebo}"
                kuonyesha = x["lilipo"] and x["lilipo"] != x["pendekezo"]
                if _inaweza_kurekebishwa(h["kazi"], x):
                    lebo = f'{kichwa}: "{x["lilipo"]}" \u2192 "{x["pendekezo"]}". {maelezo}'
                    st.checkbox(lebo, value=True, key=f"uwp_{ufunguo}_{h['mzunguko']}_{x['id']}")
                else:
                    ziada = f' "{x["lilipo"]}"' if kuonyesha else ""
                    ushauri = f' {T("uwp_suggest")}: "{x["pendekezo"]}".' if x["pendekezo"] else ""
                    st.markdown(f"- {kichwa}{ziada}. {maelezo}{ushauri}")
            c1, c2 = st.columns(2)
            c1.button(T("uwp_apply"), type="primary",
                      key=f"uwp_btn_tumia_{ufunguo}", on_click=_tumia_yaliyochaguliwa, args=(ufunguo,))
            if rip.get("toleo_sahihi"):
                c2.button(T("uwp_apply_all"), key=f"uwp_btn_lote_{ufunguo}",
                          on_click=_tumia_toleo_lote, args=(ufunguo,))
        else:
            st.success(T("uwp_ok"))
        st.button(T("uwp_again"), key=f"uwp_btn_upya_{ufunguo}", on_click=_anza_ukaguzi, args=(ufunguo,))

    if aina == "tafsiri" or h["kazi"] != h["asili"]:   # tafsiri: sehemu ya kunakili daima
        _onyesha_maandishi_ya_mwisho(h["kazi"], ufunguo)
    if h["kazi"] != h["asili"]:
        st.button(T("uwp_restore"), key=f"uwp_btn_asili_{ufunguo}",
                  on_click=_rudi_asili, args=(ufunguo,))
    return h["kazi"]


def sehemu_ya_kunakili(matini, k, lugha="Kiswahili", piga_ai=None, piga_ai_kina=None):
    """Onyesha matini, ukaguzi wa pili, kisha kitufe cha kunakili (chenye alama ya chanzo kwa
    mtumiaji wa bure) na kupakua. k(s) hutoa ufunguo wa kipekee, mf. k("nakili").
    Hurudisha maandishi ya mwisho (huenda yamesahihishwa kwenye ukaguzi wa pili)."""
    matini = str(matini or "")
    if not matini.strip():
        return matini
    st.text_area("Matokeo", matini, height=220, label_visibility="collapsed",
                 key=k("eneo_" + _hashi(matini)[:12]))
    mwisho = onyesha_ukaguzi_wa_pili(
        chanzo=matini, matokeo=matini, aina="uhariri", lugha=lugha,
        piga_ai=piga_ai, piga_ai_kina=piga_ai_kina, ufunguo=k("ukaguzi"), auto_awali=False)
    c1, c2 = st.columns(2)
    with c1:
        kitufe_cha_kunakili_na_alama(mwisho, k("nakili"))
    with c2:
        st.download_button(T("uwp_download"), _na_alama(mwisho),
                           file_name="matokeo.txt", key=k("pakua"))
    return mwisho
