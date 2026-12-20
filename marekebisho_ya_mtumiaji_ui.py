"""marekebisho_ya_mtumiaji_ui.py - Mtumiaji anahariri matokeo ya mfumo mwenyewe, na Sarufi inajifunza.

Matumizi kwenye app.py (baada ya tafsiri au uhariri kukamilika):
    import marekebisho_ya_mtumiaji_ui
    ya_mwisho = marekebisho_ya_mtumiaji_ui.onyesha(maandishi_ya_mfumo, ufunguo="tafsiri", piga_ai=_piga_ai)

Hurudisha maandishi ya mtumiaji (yaliyohaririwa) au ya mfumo kama hajabadilisha chochote.
Hakuna salio la maneno linalokatwa. Maandishi kamili hayahifadhiwi: ni maneno machache tu (kabla -> baada).
"""
import hashlib
import time
import uuid

import streamlit as st

import kanuni_za_jamii as kj

UPEO_WA_AI_KWA_WASILISHO = 3


@st.cache_resource
def _sarufi():
    import kanuni_ya_sarufi
    return kanuni_ya_sarufi.KanuniZaSarufiKiswahili()


def _kagua_fn(t):
    return _sarufi().kagua_sentensi_nzima(t).get("idadi_ya_makosa", 0)


def _rekebisha_fn(t):
    # Kanuni zilizopo zinazotumika kiotomatiki (bila chanzo cha Kiingereza) zikiwemo za jamii zilizothibitishwa
    return _sarufi().kagua_sentensi_nzima(t).get("maandishi_yaliyorekebishwa", t)


def _kikao():
    if "kj_kikao" not in st.session_state:
        st.session_state["kj_kikao"] = uuid.uuid4().hex
    return st.session_state["kj_kikao"]


def _ndani_ya_kikomo():
    saa = time.time() - 3600
    wakati = [x for x in st.session_state.get("kj_nyakati", []) if x > saa]
    st.session_state["kj_nyakati"] = wakati
    return len(wakati) < kj.KIKOMO_KWA_KIKAO


def onyesha(maandishi_ya_mfumo, ufunguo, piga_ai=None, lugha="Kiswahili"):
    if not (maandishi_ya_mfumo or "").strip() or not str(lugha).lower().startswith(("kiswahili", "swahili", "sw")):
        return maandishi_ya_mfumo
    toleo = hashlib.sha1(maandishi_ya_mfumo.encode("utf-8")).hexdigest()[:8]
    with st.expander("\u270D\uFE0F Rekebisha mwenyewe na uifundishe Sarufi"):
        st.caption("Hariri maandishi hapa chini. Ukirekebisha kosa la sarufi (kiambishi, tahajia, upatanisho), Sarufi "
                   "itachunguza, na likipendekezwa na watumiaji wengine wa kutosha litakuwa kanuni mpya.")
        hariri = st.text_area("Maandishi yako ya mwisho", value=maandishi_ya_mfumo, height=180,
                              key=f"kj_hariri_{ufunguo}_{toleo}")
        if hariri.strip() == maandishi_ya_mfumo.strip():
            return maandishi_ya_mfumo

        marekebisho = kj.toa_marekebisho(maandishi_ya_mfumo, hariri)
        if not marekebisho:
            st.caption("Mabadiliko yako ni makubwa au ya uakifishaji/namba tu; hayawezi kugeuzwa kuwa kanuni.")
            return hariri
        st.markdown("**Marekebisho niliyoyaona** (chagua yale ambayo ni makosa ya sarufi, si mapendeleo yako ya mtindo):")
        chaguo = []
        for i, c in enumerate(marekebisho):
            aina = kj.pima_aina(c["kabla"], c["baada"])
            lebo = f"\u00ab{c['kabla']}\u00bb \u2192 \u00ab{c['baada']}\u00bb"
            if st.checkbox(lebo, value=(aina == "sarufi"), key=f"kj_chagua_{ufunguo}_{toleo}_{i}"):
                chaguo.append(c)
        ruhusa = st.checkbox(
            "Ninaruhusu maneno haya machache (si maandishi yote) yatumike kuboresha Sarufi.",
            key=f"kj_ruhusa_{ufunguo}")
        if st.button("Wasilisha kwa ukaguzi", key=f"kj_wasilisha_{ufunguo}_{toleo}", disabled=not (ruhusa and chaguo)):
            if not _ndani_ya_kikomo():
                st.warning("Umefikia kikomo cha mapendekezo kwa saa hii. Jaribu tena baadaye.")
                return hariri
            st.session_state["kj_nyakati"].append(time.time())
            kagua_ai = 0
            matokeo = []
            with st.spinner("Inachunguza marekebisho yako..."):
                for c in chaguo:
                    ai = piga_ai if (piga_ai and kagua_ai < UPEO_WA_AI_KWA_WASILISHO) else None
                    if ai:
                        kagua_ai += 1
                    matokeo.append((c, kj.thibitisha(c, _kagua_fn, _rekebisha_fn, ai)))
                try:
                    ripoti = kj.wasilisha(kj.chagua_hifadhi(), kj.mchangiaji_id(_kikao()), matokeo)
                except Exception as e:
                    ripoti = {}
                    st.error(f"Marekebisho hayakuhifadhiwa ({type(e).__name__}). Jaribu tena baadaye.")
            for c, t in matokeo:
                kid = kj.kitambulisho_cha(c["kabla"], c["baada"])
                hali = ripoti.get(kid)
                kichwa = f"\u00ab{c['kabla']}\u00bb \u2192 \u00ab{c['baada']}\u00bb"
                if t["hali"] == "kanuni_mpya" and hali in ("imependekezwa", "imethibitishwa"):
                    st.success(f"\u2705 {kichwa}: imekuwa kanuni ya jamii ({hali}). Asante!")
                elif t["hali"] == "kanuni_mpya":
                    st.info(f"\U0001F4E5 {kichwa}: imepokelewa. Inasubiri watumiaji wengine {kj.MIN_WACHANGIAJI} kuthibitisha.")
                elif t["hali"] == "tayari_ipo":
                    st.info(f"\u2139\uFE0F {kichwa}: Sarufi tayari inalijua kosa hili. Asante kwa kuthibitisha.")
                elif t["hali"] == "mtindo":
                    st.info(f"\U0001F3A8 {kichwa}: {t['sababu']}")
                else:
                    st.warning(f"\u26A0\uFE0F {kichwa}: haikukubaliwa. {t['sababu']}")
        return hariri
