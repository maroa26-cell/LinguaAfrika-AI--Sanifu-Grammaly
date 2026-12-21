"""marekebisho_ya_ukaguzi.py - Tengeneza tafsiri mpya kwa kuondoa makosa yaliyopatikana na "Kagua nambari, majina na sehemu zilizorukwa".

Hakuna ukaguzi unaorudiwa: alama ya awali (mf. 94/100) inabaki kwa tafsiri ya zamani. Kinachofanyika ni hiki:
  1. Kila tatizo lenye kipande cha tafsiri (`original`) hutafutwa kwenye tafsiri, na sentensi yake kubainishwa.
  2. Pendekezo la ukaguzi likiwa salama (linafanana na kipande asili, namba hazibadiliki) linatumika moja kwa moja, bila AI.
  3. Matatizo yasiyo na pendekezo salama hupelekwa kwa AI KWA SENTENSI HUSIKA TU (si tafsiri nzima), kwa maelekezo ya
     kurekebisha yaliyoorodheshwa pekee. Sehemu nyingine za tafsiri hazigusiwi kabisa.
  4. Kila badiliko hupita ulinzi wa Python (bila AI): namba, urefu, kutobadilisha sentensi nzima, na Sarufi isiongeze makosa.
     Badiliko likishindwa ulinzi, linakataliwa na sentensi asili inabaki.
  5. Sehemu zilizoachwa kwenye tafsiri (hazina kipande cha kubadilisha) hutafsiriwa na kupendekezwa tu; mtumiaji huziingiza mwenyewe.

Matumizi kwenye app.py (baada ya orodha ya matatizo):
    import marekebisho_ya_ukaguzi
    mpya = marekebisho_ya_ukaguzi.onyesha_kitufe(chanzo, tafsiri, _uk, ita_ai, lugha_chanzo, lugha_lengwa)
    if mpya: _tafsiri_ya_kusema = mpya
"""
import difflib
import json
import re
from collections import Counter

import kanuni_za_jamii as kj

UPEO_WA_SENTENSI_KWA_SIMU = 10
UPEO_WA_CHANZO = 4000
AINA_YA_NAMBARI = "nambari"
AINA_YA_KUACHA = "kuacha"


# ---------------------------------------------------------------- Kutafuta sentensi

def _mipaka_ya_sentensi(t, s, e):
    """Mipaka (mwanzo, mwisho) ya sentensi inayozunguka t[s:e]; mwisho unajumuisha nukta."""
    a = max((t.rfind(x, 0, s) for x in (".", "!", "?", "\n", "\u2026")), default=-1)
    mwanzo = a + 1
    while mwanzo < len(t) and t[mwanzo] in " \t":
        mwanzo += 1
    b = [i for i in (t.find(x, e) for x in (".", "!", "?", "\n", "\u2026")) if i != -1]
    mwisho = (min(b) + 1) if b else len(t)
    return mwanzo, max(mwisho, e)


def _eneo_la(t, x):
    """(mwanzo, mwisho) wa kipande cha tatizo kwenye tafsiri, au None kama hakipatikani kwa uhakika."""
    orig = x.get("original") or ""
    if not orig:
        return None
    s, e = x.get("start"), x.get("end")
    if isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= len(t) and t[s:e] == orig:
        return s, e
    if t.count(orig) == 1:
        i = t.find(orig)
        return i, i + len(orig)
    return None


def _namba(t):
    return kj._namba_za(t)


# ---------------------------------------------------------------- Ulinzi (bila AI)

def _pendekezo_salama(x, chanzo):
    """Pendekezo la ukaguzi linaweza kutumika bila AI? (linafanana na asili, namba hazibadiliki)."""
    o, p = (x.get("original") or "").strip(), (x.get("suggestion") or "").strip()
    if not o or not p or o == p:
        return False
    if difflib.SequenceMatcher(None, o.lower(), p.lower()).ratio() < 0.6:
        return False
    if abs(len(o.split()) - len(p.split())) > 2:
        return False
    if x.get("aina") == AINA_YA_NAMBARI:
        return not (_namba(p) - _namba(chanzo))          # namba mpya zote lazima zitoke kwenye chanzo
    return _namba(o) == _namba(p)


def _inakubalika(kabla, baada, matatizo, chanzo, sarufi=None, kutoka_ai=True):
    """Ulinzi wa badiliko la sentensi moja. Hurudisha (kubali: bool, sababu: str)."""
    baada = (baada or "").strip()
    if not baada or baada == kabla.strip():
        return False, "hakuna badiliko"
    if "\n" in baada and "\n" not in kabla:
        return False, "imeongeza mistari mipya"
    r = len(baada) / max(len(kabla), 1)
    if not 0.5 <= r <= 1.8:
        return False, "urefu umebadilika sana"
    if kutoka_ai and difflib.SequenceMatcher(None, kabla.lower(), baada.lower()).ratio() < 0.45:
        return False, "imeandika upya sentensi nzima badala ya kurekebisha"
    if any(x.get("aina") == AINA_YA_NAMBARI for x in matatizo):
        if _namba(baada) - _namba(chanzo):
            return False, "ina namba isiyo kwenye chanzo"
    elif _namba(baada) != _namba(kabla):
        return False, "namba zimebadilika"
    if sarufi is not None:
        try:
            if sarufi.kagua_sentensi_nzima(baada).get("idadi_ya_makosa", 0) > sarufi.kagua_sentensi_nzima(kabla).get("idadi_ya_makosa", 0):
                return False, "ingeongeza makosa ya sarufi"
        except Exception:
            pass
    return True, ""


# ---------------------------------------------------------------- AI (sentensi husika tu)

def _toa_json(jibu):
    t = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", str(jibu or "").strip())
    for j in (t, *(m.group(0) for m in [re.search(r"\[.*\]", t, re.S)] if m)):
        try:
            return json.loads(j)
        except (ValueError, TypeError):
            continue
    return None


def _maelekezo_ya_ai(lugha_lengwa):
    return (
        "You are a careful translation editor. You receive JSON with a 'source' text and a list of 'items'. Each item has an 'id', "
        "a 'sentence' taken from a translation, and the 'issues' found in it (each with a description, the problematic fragment and "
        "sometimes a suggestion). Rewrite each sentence so that ONLY the listed issues are fixed. Rules: keep every other word "
        "exactly as it is; keep all numbers, names, links and punctuation exactly; do not add information that is not in the "
        f"source; do not summarize; write in correct, standard {lugha_lengwa}. "
        'Return JSON only, with no explanation, in the form [{"id": 0, "sentence": "..."}] containing every id.')


def _piga_ai(ita_ai, mfumo, ujumbe):
    jibu = ita_ai(mfumo, ujumbe)
    return jibu[0] if isinstance(jibu, tuple) else jibu


def _rekebisha_kwa_ai(ita_ai, chanzo, vitu, lugha_lengwa):
    """vitu: [{'id','sentence','issues':[...]}] -> {id: sentensi_mpya}."""
    out = {}
    for i in range(0, len(vitu), UPEO_WA_SENTENSI_KWA_SIMU):
        kundi = vitu[i:i + UPEO_WA_SENTENSI_KWA_SIMU]
        chanzo_cha_ai = chanzo if len(chanzo) <= UPEO_WA_CHANZO else " ... ".join(
            x["issues"][0].get("source_fragment", "") for x in kundi if x["issues"])[:UPEO_WA_CHANZO]
        ujumbe = json.dumps({"source": chanzo_cha_ai, "items": kundi}, ensure_ascii=False)
        try:
            data = _toa_json(_piga_ai(ita_ai, _maelekezo_ya_ai(lugha_lengwa), ujumbe))
        except Exception as e:
            print(f"[marekebisho_ya_ukaguzi] AI imeshindwa: {type(e).__name__}")
            continue
        for r in data if isinstance(data, list) else []:
            if isinstance(r, dict) and isinstance(r.get("id"), int) and isinstance(r.get("sentence"), str):
                out[r["id"]] = r["sentence"].strip()
    return out


def _tafsiri_sehemu_zilizoachwa(ita_ai, vipande, lugha_chanzo, lugha_lengwa):
    if not vipande:
        return []
    mfumo = (f"Translate each source fragment from {lugha_chanzo} to {lugha_lengwa} faithfully, keeping numbers and names exactly. "
             'Return JSON only: [{"id": 0, "text": "..."}].')
    try:
        data = _toa_json(_piga_ai(ita_ai, mfumo, json.dumps([{"id": i, "text": v} for i, v in enumerate(vipande)], ensure_ascii=False)))
    except Exception:
        return []
    kwa_id = {r["id"]: r["text"] for r in data if isinstance(r, dict) and isinstance(r.get("id"), int) and isinstance(r.get("text"), str)} if isinstance(data, list) else {}
    return [{"chanzo": v, "pendekezo": kwa_id[i].strip()} for i, v in enumerate(vipande) if kwa_id.get(i)]


# ---------------------------------------------------------------- Kazi kuu

def rekebisha_kwa_matatizo(chanzo, tafsiri, matatizo, ita_ai=None, lugha_chanzo="en", lugha_lengwa="Kiswahili", sarufi=None):
    """Hurudisha {"tafsiri_mpya", "mabadiliko", "hazikurekebishwa", "sehemu_zilizoachwa", "ai_imetumika"}."""
    mabadiliko, hazikurekebishwa, zilizoachwa = [], [], []
    vikundi = {}                                   # (mwanzo, mwisho wa sentensi) -> {"sentensi", "matatizo"}
    for x in matatizo:
        eneo = _eneo_la(tafsiri, x)
        if eneo is None:
            if x.get("aina") == AINA_YA_KUACHA and x.get("chanzo_kipande"):
                zilizoachwa.append(x["chanzo_kipande"])
            else:
                hazikurekebishwa.append({"maelezo": x.get("maelezo", ""), "sababu": "kipande hakipatikani kwa uhakika kwenye tafsiri"})
            continue
        mipaka = _mipaka_ya_sentensi(tafsiri, *eneo)
        k = vikundi.setdefault(mipaka, {"sentensi": tafsiri[mipaka[0]:mipaka[1]], "matatizo": []})
        k["matatizo"].append(x)

    # Hatua ya 1: mapendekezo salama (bila AI)
    kwa_ai = []
    for mipaka, k in vikundi.items():
        sasa = k["sentensi"]
        zilizobaki = []
        for x in k["matatizo"]:
            if _pendekezo_salama(x, chanzo) and sasa.count(x["original"]) == 1:
                jaribio = sasa.replace(x["original"], x["suggestion"].strip(), 1)
                ok, sababu = _inakubalika(sasa, jaribio, [x], chanzo, sarufi, kutoka_ai=False)
                if ok:
                    sasa = jaribio
                    mabadiliko.append({"kabla": x["original"], "baada": x["suggestion"].strip(), "njia": "pendekezo"})
                    continue
            zilizobaki.append(x)
        k["sasa"], k["zilizobaki"] = sasa, zilizobaki
        if zilizobaki:
            kwa_ai.append((mipaka, k))

    # Hatua ya 2: AI kwa sentensi zenye matatizo yasiyo na pendekezo salama
    ai_imetumika = False
    if kwa_ai and ita_ai is not None:
        vitu = [{"id": i, "sentence": k["sasa"],
                 "issues": [{"description": x.get("maelezo", ""), "fragment": x.get("original", ""),
                             "suggestion": x.get("suggestion", ""), "source_fragment": x.get("chanzo_kipande", "")}
                            for x in k["zilizobaki"]]} for i, (_, k) in enumerate(kwa_ai)]
        majibu = _rekebisha_kwa_ai(ita_ai, chanzo, vitu, lugha_lengwa)
        ai_imetumika = bool(majibu)
        for i, (mipaka, k) in enumerate(kwa_ai):
            mpya = majibu.get(i)
            ok, sababu = _inakubalika(k["sasa"], mpya, k["zilizobaki"], chanzo, sarufi) if mpya else (False, "AI haikutoa jibu")
            if ok:
                mabadiliko.append({"kabla": k["sasa"], "baada": mpya, "njia": "ai"})
                k["sasa"] = mpya
            else:
                for x in k["zilizobaki"]:
                    hazikurekebishwa.append({"maelezo": x.get("maelezo", ""), "sababu": sababu})
    else:
        for _, k in kwa_ai:
            for x in k["zilizobaki"]:
                hazikurekebishwa.append({"maelezo": x.get("maelezo", ""),
                                         "sababu": "hakuna pendekezo salama na AI haikupatikana" if ita_ai is None else "AI haikutumika"})

    # Kujenga tafsiri mpya: badilisha kutoka mwisho kwenda mwanzo ili nafasi zisibadilike
    mpya_t = tafsiri
    for (s, e), k in sorted(vikundi.items(), reverse=True):
        if k["sasa"] != k["sentensi"]:
            mpya_t = mpya_t[:s] + k["sasa"] + mpya_t[e:]

    return {
        "tafsiri_mpya": mpya_t,
        "mabadiliko": mabadiliko,
        "hazikurekebishwa": hazikurekebishwa,
        "sehemu_zilizoachwa": _tafsiri_sehemu_zilizoachwa(ita_ai, zilizoachwa, lugha_chanzo, lugha_lengwa) if ita_ai else
                              [{"chanzo": v, "pendekezo": ""} for v in zilizoachwa],
        "ai_imetumika": ai_imetumika,
        "namba_zinatofautiana": kj.namba_zilizotofautiana(chanzo, mpya_t),
    }


# ---------------------------------------------------------------- Kiolesura cha Streamlit

def onyesha_kitufe(chanzo, tafsiri, ukaguzi, ita_ai, lugha_chanzo="en", lugha_lengwa="Kiswahili", ufunguo="tafsiri",
                   inaruhusiwa=None, sarufi=None):
    """Kitufe cha "Rekebisha makosa haya" + tafsiri mpya yenye kitufe cha pili cha kunakili.
    Hakirudii ukaguzi. Hurudisha tafsiri mpya (au None kama haijatengenezwa)."""
    import streamlit as st
    import ukaguzi_wa_pili

    matatizo = (ukaguzi or {}).get("matatizo") or []
    if not matatizo:
        return None
    hali = f"{ufunguo}_marekebisho_ya_ukaguzi"
    alama = hash((chanzo, tafsiri, len(matatizo)))
    if st.button("\U0001F6E0\uFE0F Rekebisha makosa haya na utengeneze tafsiri mpya (bila kukagua tena)", key=f"{ufunguo}_rekebisha_btn"):
        if inaruhusiwa is not None and not inaruhusiwa():
            return None
        with st.spinner("Inarekebisha makosa yaliyopatikana..."):
            try:
                if sarufi is None:
                    import kanuni_ya_sarufi
                    sarufi = kanuni_ya_sarufi.KanuniZaSarufiKiswahili()
                st.session_state[hali] = (alama, rekebisha_kwa_matatizo(
                    chanzo, tafsiri, matatizo, ita_ai, lugha_chanzo, lugha_lengwa, sarufi))
            except Exception as e:
                print(f"[marekebisho_ya_ukaguzi] {type(e).__name__}: {e}")
                st.error("Imeshindwa kutengeneza tafsiri mpya. Jaribu tena.")
                return None
    zamani = st.session_state.get(hali)
    if not zamani or zamani[0] != alama:
        return None
    r = zamani[1]
    if not r["mabadiliko"]:
        st.warning("Hakuna kosa lililoweza kurekebishwa kwa usalama. Hariri mwenyewe sehemu hapa chini.")
    else:
        st.success(f"Tafsiri mpya imetengenezwa: marekebisho {len(r['mabadiliko'])}.")
        st.caption("Alama ya uaminifu hapo juu haijabadilika kwa sababu ukaguzi haukurudiwa. Tafsiri mpya imepitia ulinzi wa namba na Sarufi pekee (bila AI).")
        with st.expander("Mabadiliko yaliyofanywa"):
            for m in r["mabadiliko"]:
                st.write(f"- \u00ab{m['kabla']}\u00bb \u2192 \u00ab{m['baada']}\u00bb ({'AI' if m['njia'] == 'ai' else 'pendekezo la ukaguzi'})")
    if r["hazikurekebishwa"]:
        with st.expander(f"Hazikurekebishwa ({len(r['hazikurekebishwa'])})"):
            for h in r["hazikurekebishwa"]:
                st.write(f"- {h['maelezo']} \u2014 {h['sababu']}")
    for z in r["sehemu_zilizoachwa"]:
        st.info(f"Sehemu iliyoachwa kwenye tafsiri: \u00ab{z['chanzo']}\u00bb" + (f"\nPendekezo: {z['pendekezo']}" if z["pendekezo"] else ""))
    nb = r["namba_zinatofautiana"]
    if nb["zimepotea"] or nb["zimeongezeka"]:
        st.warning("Namba bado hazilingani na chanzo: " + ", ".join(nb["zimepotea"][:8] + nb["zimeongezeka"][:8]))
    if r["tafsiri_mpya"] == tafsiri:
        return None
    st.markdown("**Tafsiri mpya**")
    st.text_area("Tafsiri mpya", r["tafsiri_mpya"], height=220, label_visibility="collapsed",
                 key=f"{ufunguo}_tafsiri_mpya_{abs(hash(r['tafsiri_mpya']))}")
    ukaguzi_wa_pili.kitufe_cha_kunakili_na_alama(r["tafsiri_mpya"], f"{ufunguo}_tafsiri_mpya")
    return r["tafsiri_mpya"]
