import streamlit as str_platform
import os
import time
import io
import wave
import numpy as np
import re
import collections
import json
import html
import pandas as pd
import requests
try:  # Streamlit inaondoa components.v1; usiruhusu app ianguke wakati wa import
    import streamlit.components.v1 as components
except Exception:
    components = None
from openai import OpenAI
import database
import auth_2fa
import mhariri
import mhariri_pro_ui
import muhtasari
import sarufi_bridge
import skin_appearance
import ukaguzi_wa_pili
import voice_tutor
import youtube_imla
import i18n
from i18n import language_selector, ensure_ready, tr
from cerebral_cortex import CerebralCortex, orodha_ya_lahaja, SAUTI_ZA_GEMINI, KASI_ZA_SAUTI

muda_mwanzo = time.time()
self_healing_status = "\U0001F7E2 autonomous shield: active & healthy"
str_platform.set_page_config(page_title="Lingual Africa Sanifu", page_icon="\U0001F9E0",
                             layout="wide", initial_sidebar_state="expanded")

# --- Kibadilisha lugha ya kiolesura (sidebar). Lazima kiitwe mara moja, mwanzoni. ---
language_selector()
# Kiarabu: herufi zilizounganishwa huharibika kukiwa na letter-spacing, kwa hiyo tunaiondoa
_LS3 = "0" if i18n.is_rtl() else "3px"
_LS1 = "0" if i18n.is_rtl() else "1px"

_APP_URL_MSINGI = "https://linguaafrika-ai--sanifu-grammaly-m5xtj9pydnpe2qibp2jezc.streamlit.app"
MAX_CHARS = 5000

MISIMBO_YA_IMLA = {
    "Kiswahili": "sw", "Kiingereza (English)": "en", "Kifaransa": "fr", "Kiarabu": "ar",
    "Kichina (Mandarin)": "zh", "Kireno (Portugu\u00eas)": "pt", "Kizulu (isiZulu)": "zu",
    "Setswana (Botswana)": "tn", "Kinyarwanda": "rw", "Kiganda (Luganda)": "lg",
    "Lingala": "ln", "Kichewa": "ny",
}


def _secret(jina):
    try:
        return str_platform.secrets.get(jina)
    except Exception:
        return None


APP_URL = str(_secret("APP_URL") or _APP_URL_MSINGI).strip().rstrip("/")


def weka_seo_schema():
    data = {
        "@context": "https://schema.org", "@type": "DefinedTermSet",
        "@id": f"{APP_URL}/#kamusi", "url": APP_URL,
        "name": "Kamusi Kuu ya Lingual Africa Sanifu",
        "description": "Kamusi ya kidijitali ya istilahi za Kiswahili na Kiingereza.",
        "inLanguage": ["sw", "en"],
        "provider": {"@type": "Organization", "name": "Lingual Africa Sanifu"},
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    js_literal = json.dumps(payload)
    kodi_html = (
        "<script>(function(){try{var d=window.parent.document;"
        "if(d.getElementById('seo-jsonld'))return;"
        "var s=d.createElement('script');s.type='application/ld+json';s.id='seo-jsonld';"
        f"s.text={js_literal};d.head.appendChild(s);}}catch(e){{}}}})();</script>"
    )
    try:
        # Streamlit mpya: st.iframe (components.v1.html imepitwa na wakati). Ikishindwa, tumia ya zamani.
        _imewekwa = False
        if hasattr(str_platform, "iframe"):
            try:
                str_platform.iframe(kodi_html, height=0)
                _imewekwa = True
            except Exception as e:
                print(f"[seo] st.iframe imeshindwa ({type(e).__name__}); najaribu components.html")
        if not _imewekwa and components is not None:
            components.html(kodi_html, height=0)
    except Exception as e:
        print(f"[seo] imeshindwa kuweka JSON-LD: {type(e).__name__}: {e}")


class _FailiLaSauti(io.BytesIO):
