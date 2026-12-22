"""Marekebisho ya matamshi ya Studio ya Podcast.
Mteja huandika neno lililotamkwa vibaya na jinsi linavyotakiwa kusikika. Mabadiliko yanaenda kwenye SAUTI pekee;
hati na ratiba hubaki kama mteja alivyoziandika."""
import re

UPEO = 30
_MANENO = (
    {"fungua": "Rekebisha matamshi", "maelezo": "Andika neno lililokosewa, kisha jinsi linavyotakiwa kutamkwa (mf. Mtwara → Mtwaa-ra).",
     "neno": "Neno lililokosewa", "tamko": "Litamkwe hivi", "tuma": "Rekebisha", "orodha": "Marekebisho yako",
     "halipo": "Neno '{x}' halimo kwenye hati. Liandike kama lilivyo kwenye hati.", "tupu": "Jaza nafasi zote mbili.",
     "kikomo": "Umefikia kikomo cha marekebisho {n}.", "ondoa": "Ondoa"},
    {"fungua": "Fix pronunciation", "maelezo": "Type the mispronounced word, then how it should sound.",
     "neno": "Mispronounced word", "tamko": "Say it like this", "tuma": "Fix", "orodha": "Your corrections",
     "halipo": "'{x}' is not in the script. Type it exactly as written there.", "tupu": "Fill in both boxes.",
     "kikomo": "You have reached the limit of {n} corrections.", "ondoa": "Remove"},
)


def _muundo(neno):
    return re.compile(rf"(?<!\w){re.escape(neno)}(?!\w)", re.IGNORECASE)


def tamka(maandishi, kamusi):
    """Hurudisha maandishi ya kusomwa na injini ya sauti (maneno mazima tu, mara moja kwa kila neno)."""
    if not kamusi:
        return maandishi
    ramani = {n.lower(): t for n, t in kamusi.items()}
    chaguo = "|".join(re.escape(n) for n in sorted(ramani, key=len, reverse=True))
    return re.sub(rf"(?<!\w)(?:{chaguo})(?!\w)", lambda m: ramani.get(m.group(0).lower(), m.group(0)),
                  maandishi, flags=re.IGNORECASE)


def paneli(st, k, lugha, maandishi_yote, n_ui=0):
    """Kitufe na fomu chini ya podcast. Mabadiliko yakifanyika huweka bendera k('upya')."""
    T = _MANENO[n_ui]
    kamusi = st.session_state.setdefault(k(f"matamshi_{lugha}"), {})
    ujumbe = k("matamshi_kosa")

    def ongeza():
        neno = " ".join(st.session_state.get(k("neno"), "").split()).lower()
        tamko = " ".join(st.session_state.get(k("tamko"), "").split())[:60]
        if not neno or not tamko:
            st.session_state[ujumbe] = T["tupu"]
        elif not _muundo(neno).search(maandishi_yote):
            st.session_state[ujumbe] = T["halipo"].format(x=neno)
        elif neno not in kamusi and len(kamusi) >= UPEO:
            st.session_state[ujumbe] = T["kikomo"].format(n=UPEO)
        else:
            kamusi[neno] = tamko
            st.session_state[k("upya")] = True

    def ondoa(neno):
        kamusi.pop(neno, None)
        st.session_state[k("upya")] = True

    if st.button(T["fungua"], key=k("fungua_matamshi")):
        st.session_state[k("matamshi_wazi")] = True
    if not st.session_state.get(k("matamshi_wazi")):
        return
    with st.form(k("fomu_matamshi"), clear_on_submit=True):
        st.caption(T["maelezo"])
        a, b = st.columns(2)
        a.text_input(T["neno"], key=k("neno"), max_chars=60)
        b.text_input(T["tamko"], key=k("tamko"), max_chars=60)
        st.form_submit_button(T["tuma"], on_click=ongeza)
    if st.session_state.get(ujumbe):
        st.warning(st.session_state.pop(ujumbe))
    if kamusi:
        st.markdown(f"**{T['orodha']}**")
        for i, (neno, tamko) in enumerate(list(kamusi.items())):
            a, b = st.columns([4, 1])
            a.write(f"{neno} → {tamko}")
            b.button(T["ondoa"], key=k(f"ondoa_{i}"), on_click=ondoa, args=(neno,))
