"""
mhariri_pro_ui.py - Kiolesura cha Streamlit cha Mhariri Pro v3.

Matumizi kwenye app.py:
    import mhariri_pro_ui
    r = mhariri_pro_ui.onyesha_mhariri_pro(
        kamusi=KAMUSI_SET, piga_ai=_piga_ai,
        piga_ai_kina=_piga_ai_kina if _UTHIBITISHO_WA_PRO else None,
        max_chars=MAX_CHARS, kikomo_maneno=maneno_yaliyobaki,
    )
    if r and r.get("ai_imetumika") and r["text_hash"] != st.session_state.get("mhariri_billed_hash"):
        st.session_state["freemium_words_used"] += r["maneno"]
        st.session_state["mhariri_billed_hash"] = r["text_hash"]
        onyesha_rada()

Ukaguzi wa pili (ukaguzi_wa_pili.py) hufanyika baada ya mtumiaji kuchagua marekebisho
na kabla ya kunakili. Hautozwi salio la maneno.
"""

import hashlib
import re

import streamlit as st

from i18n import t as T, tafsiri_maelezo
import mhariri_pro as mp
import ukaguzi_wa_pili

MFANO = "mwalimu wetu anafundisha vizuri na na wanafunzi wanafurahia masomo. kesho watoto hii watafanya mtihani"


def _weka_mfano():
    st.session_state["pro_maandishi"] = MFANO


def _maelezo_ya_rangi():
    k = " &nbsp; ".join(f"{a} {T('kundi_' + b)}" for a, b in zip("🟥🟧🟪🟩", ("Tahajia", "Sarufi", "Uakifishaji", "Mtindo")))
    return f"{k} — {T('ed_legend')}"


def _kundi(k):
    return T("kundi_" + k) if k in mp.KUNDI else k


def _futa_chaguo_za_zamani():
    for k in [k for k in st.session_state
              if k.startswith("pro_chagua_") or k.startswith("pro_mbadala_")]:
        del st.session_state[k]


def onyesha_mhariri_pro(kamusi=None, piga_ai=None, piga_ai_kina=None,
                        max_chars=None, kikomo_maneno=None):
    """Onyesha UI. Hurudisha bill dict au None."""
    st.info(T("ed_steps"))
    st.button(T("ed_example"), key="pro_mfano", on_click=_weka_mfano)
    maandishi = st.text_area(T("ed_input"), height=220, key="pro_maandishi", max_chars=max_chars)
    kutumia_ai = st.checkbox(T("ed_ai"), value=True, key="pro_ai", help=T("ed_ai_help"))

    hesabu = len(re.findall(r"\w+", maandishi or ""))
    kikomo = kikomo_maneno if kikomo_maneno is not None else 10**9
    zidi = hesabu > kikomo
    if zidi:
        st.warning(T("ed_over", maneno=hesabu, baki=kikomo))

    if st.button(T("ed_check"), type="primary", key="pro_chambua", disabled=zidi):
        if not maandishi.strip():
            st.warning(T("ed_empty"))
        else:
            with st.spinner(T("ed_checking")):
                _futa_chaguo_za_zamani()
                st.session_state.pop("pro_matokeo", None)
                try:
                    r = mp.chambua(
                        maandishi, kamusi=kamusi, kutumia_ai=kutumia_ai,
                        piga_ai=piga_ai, piga_ai_kina=piga_ai_kina,
                    )
                    st.session_state["pro_matokeo"] = {"maandishi": maandishi, "r": r}
                except Exception as e:
                    st.error(f"{T('ed_error')}: {type(e).__name__}: {e}")

    hali = st.session_state.get("pro_matokeo")
    if not hali:
        st.session_state.pop("pro_maandishi_ya_mwisho", None)
        return None

    maandishi, r = hali["maandishi"], hali["r"]
    masuala = r["masuala"]

    cols = st.columns(5)
    cols[0].metric(T("ed_score"), f"{r['alama']}/100")
    for c, kundi in zip(cols[1:], mp.KUNDI):
        c.metric(_kundi(kundi), r["idadi_kwa_kundi"][kundi])
    for onyo in tafsiri_maelezo(r["tahadhari"], piga_ai):
        st.caption(f"ℹ️ {onyo}")
    if r.get("kina_imetumika"):
        st.caption(T("ed_pro_done"))
        if r.get("yaliyokataliwa"):
            with st.expander(T("ed_rejected", n=len(r["yaliyokataliwa"]))):
                for k in r["yaliyokataliwa"][:10]:
                    st.write(f"- «{k['kabla']}» → «{k['baada']}»: {k['sababu']}")

    bill = {
        "maneno": r["maneno"],
        "text_hash": hashlib.sha256(maandishi.encode("utf-8")).hexdigest(),
        "alama": r["alama"],
        "masuala_idadi": len(masuala),
        # mfano wa kujaribu hautozwi salio
        "ai_imetumika": r.get("ai_imetumika", False) and maandishi != MFANO,
    }

    if not masuala:
        st.success(T("ed_no_errors"))
        # === UKAGUZI WA PILI === (kabla ya kunakili)
        st.session_state["pro_maandishi_ya_mwisho"] = ukaguzi_wa_pili.onyesha_ukaguzi_wa_pili(
            chanzo=maandishi, matokeo=maandishi, aina="uhariri", lugha="Kiswahili",
            piga_ai=piga_ai, piga_ai_kina=piga_ai_kina,
            ufunguo="mhariri", auto_awali=False)
        return bill

    st.markdown(_maelezo_ya_rangi(), unsafe_allow_html=True)
    st.markdown(mp.onyesha_kwa_rangi(maandishi, masuala), unsafe_allow_html=True)

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button(T("ed_all"), key="pro_all"):
            for m in masuala:
                if m["inaweza_kutumika"]:
                    st.session_state[f"pro_chagua_{m['id']}"] = True
            st.rerun()
    with col_b:
        if st.button(T("ed_none"), key="pro_none"):
            for m in masuala:
                if m["inaweza_kutumika"]:
                    st.session_state[f"pro_chagua_{m['id']}"] = False
            st.rerun()

    st.markdown(T("ed_choose"))
    chaguliwa, mbadala = set(), {}
    sababu = tafsiri_maelezo([m["sababu"] for m in masuala], piga_ai)
    for m, maelezo in zip(masuala, sababu):
        ufunguo = f"pro_chagua_{m['id']}"
        if not m["inaweza_kutumika"]:
            st.markdown(f"ℹ️ **{_kundi(m['kundi'])}**: «{m['kabla']}» — {maelezo}")
            continue
        st.session_state.setdefault(ufunguo, m["imechaguliwa_awali"])
        baada = m["baada"] if m["baada"] != "" else T("ed_remove")
        tahadhari_ya_uhakika = " " + T("ed_guess") if m["uhakika"] == "wastani" else ""
        if st.checkbox(
            f"**{_kundi(m['kundi'])}**: «{m['kabla']}» → «{baada}» — {maelezo}{tahadhari_ya_uhakika}",
            key=ufunguo,
        ):
            chaguliwa.add(m["id"])
        if len(m["chaguo"]) > 1:
            mbadala[m["id"]] = st.selectbox(
                T("ed_option"), range(len(m["chaguo"])),
                format_func=lambda i, m=m: m["chaguo"][i] or T("ed_remove"),
                key=f"pro_mbadala_{m['id']}",
            )

    maandishi_yaliyosahihishwa = mp.tumia_marekebisho(maandishi, masuala, chaguliwa, mbadala)

    # === UKAGUZI WA PILI === (baada ya kuchagua marekebisho, kabla ya kunakili)
    st.session_state["pro_maandishi_ya_mwisho"] = ukaguzi_wa_pili.onyesha_ukaguzi_wa_pili(
        chanzo=maandishi, matokeo=maandishi_yaliyosahihishwa, aina="uhariri",
        lugha="Kiswahili", piga_ai=piga_ai, piga_ai_kina=piga_ai_kina,
        ufunguo="mhariri", auto_awali=False)

    # Mtumiaji lazima aone na kunakili maandishi yaliyosahihishwa hata bila ukaguzi wa pili
    if st.session_state["pro_maandishi_ya_mwisho"] == maandishi_yaliyosahihishwa:
        ukaguzi_wa_pili._onyesha_maandishi_ya_mwisho(maandishi_yaliyosahihishwa, "mhariri")

    return bill
