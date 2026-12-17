"""Vitufe vya kushiriki referral: Facebook, Instagram na TikTok."""
from urllib.parse import quote

import streamlit as st

APP_URL = "https://linguaafrika-ai--sanifu-grammaly-m5xtj9pydnpe2qibp2jezc.streamlit.app"


def onyesha_mitandao(kiungo: str = APP_URL) -> None:
    """kiungo = kiungo cha referral cha mtumiaji aliyeingia."""
    ujumbe = (
        "Ninatumia Lingual Africa Sanifu kuhariri na kutafsiri Kiswahili. "
        f"Jaribu hapa: {kiungo}"
    )

    st.markdown("**Shiriki kiungo chako**")
    st.caption("Kwa Instagram na TikTok: nakili ujumbe huu kwanza, kisha ubandike huko.")
    st.code(ujumbe, language=None, wrap_lines=True)  # ina kitufe cha kunakili

    fb, ig, tt = st.container(), st.container(), st.container()  # kimoja chini ya kingine
    fb.link_button(
        "Facebook",
        f"https://www.facebook.com/sharer/sharer.php?u={quote(kiungo, safe='')}",
        use_container_width=True,
    )
    ig.link_button("Instagram", "https://www.instagram.com/", use_container_width=True)
    tt.link_button("TikTok", "https://www.tiktok.com/", use_container_width=True)
