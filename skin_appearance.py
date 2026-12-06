"""skin_appearance.py — toleo lililorekebishwa (v3.2).

Mabadiliko ya v3.2 (matangazo):
   Vipande vya matangazo (juu/chini) sasa vinafanya kazi kweli. Awali vilikuwa vishikilia-nafasi tupu
   (st.markdown haiwezi kuendesha script za mitandao ya matangazo), na maandishi ya mfano yangeonekana
   kwa wateja ikiwa flag imewashwa. Sasa:
     1. Matangazo ya kuuzwa moja kwa moja (picha + kiungo, bila script) kutoka Secret `MATANGAZO`.
     2. Hiari: msimbo wa mtandao wa matangazo (AdSense/Media.net/Ezoic) kutoka Secrets
        `MATANGAZO_KODI_JUU` / `MATANGAZO_KODI_CHINI` (unaonyeshwa kwenye iframe; mtandao lazima uwe umekubali).
     3. Wateja wa Premium hawaoni matangazo kamwe (ni_premium=True).
     4. Kuwasha: Secret `MATANGAZO_YAMEWASHWA = "true"` au flag ONYESHA_VIPANDE_VYA_MATANGAZO hapa chini.
   Kila tangazo lina lebo "Tangazo", kiungo chenye rel="sponsored", na nafasi ya kutosha kutoka kwenye vitufe.

Mabadiliko ya v3.1 (2026-11-29):

Mabadiliko ya v3.1 (2026-11-29):
   [data-testid="stHeader"] sasa ina rangi ya mandhari yenye uwazi kidogo (rgba) na blur nyepesi.
   Awali ilikuwa transparent kabisa, kwa hiyo vitufe vya Share/nyota/penseli vya Streamlit vilikuwa
   vinagongana na maandishi yanayopita chini yake. Hakuna overflow/height/position iliyoguswa, kwa hiyo
   scroll haivunjiki.

Mabadiliko makuu dhidi ya v2:

1. [data-testid="stHeader"] HAIPAKWI gradient tena. Header ya Streamlit ni
   position:fixed; gradient au rangi isiyo wazi inakuwa ukanda mweusi unaoganda juu.
   (v3.1: inapewa rangi ya mandhari yenye uwazi kidogo tu, angalia sehemu ya 1.)

2. Mandhari (gradient) imewekwa kwenye safu MOJA iliyofungwa: body::before
   yenye position:fixed. Safu hiyo haisogei kamwe, kwa hiyo rangi haibadiliki
   unaposcroll. Pia ni salama kwenye iOS/Android ambako
   background-attachment:fixed haitendwi vizuri.

3. Hakuna overflow / height / position inayogusa .stApp, body au main.
   Hizo ndizo zinazovunja scroll.

4. Rangi za maandishi zimewekwa kwa uangalifu: hazigongi st.success,
   st.warning, st.info, st.error wala code blocks.
"""

import html
import json
import random
from datetime import date

import streamlit as str_platform

# Weka True TU baada ya kuwa na msimbo halisi wa matangazo (Media.net / Ezoic)
# na domain yako mwenyewe. Ikiwa False, wateja hawaoni maandishi ya mfano.
ONYESHA_VIPANDE_VYA_MATANGAZO = False


_CSS = """
<style>
:root {
    --la-bg:            #090D1A;
    --la-bg-juu:        #0F172A;
    --la-dhahabu:       #D97706;
    --la-dhahabu-nyepesi:#F59E0B;
    --la-blu:           #1D4ED8;
    --la-maandishi:     #F8FAFC;
    --la-maandishi-hafifu: #CBD5E1;
}

/* ==========================================================================
   1. MANDHARI — safu moja iliyofungwa, haisogei unaposcroll
   ========================================================================== */

html {
    background-color: var(--la-bg) !important;
}

body {
    background: transparent !important;
}

/* Safu ya mandhari: position:fixed inamaanisha haishiriki kwenye scroll. */
body::before {
    content: "";
    position: fixed;
    inset: 0;
    z-index: -1;
    pointer-events: none;
    background:
        radial-gradient(1100px 700px at 50% -10%, rgba(30, 58, 138, 0.38), transparent 65%),
        radial-gradient(900px 600px at 92% 108%, rgba(217, 119, 6, 0.10), transparent 65%),
        linear-gradient(180deg, var(--la-bg-juu) 0%, var(--la-bg) 100%);
}

/* Safu zote za Streamlit ziwe WAZI ili mandhari ya body ionekane.
   Hapa HATUBADILISHI overflow/height — ndiyo kunavunja scroll. */
[data-testid="stApp"],
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stMainBlockContainer"],
[data-testid="stToolbar"],
section.main,
.main,
.block-container {
    background: transparent !important;
}

/* v3.1: header ina rangi ya mandhari yenye uwazi kidogo ili Share/nyota/penseli zisigongane na maandishi.
   Hii HAIGUSI overflow, height wala position, kwa hiyo scroll haivunjiki. */
[data-testid="stHeader"] {
    background: rgba(9, 13, 26, 0.85) !important;
    backdrop-filter: blur(6px);
    -webkit-backdrop-filter: blur(6px);
}

[data-testid="stAppViewContainer"] {
    color: var(--la-maandishi) !important;
    font-family: 'Segoe UI', system-ui, sans-serif !important;
}

/* Mstari wa rangi juu ya ukurasa (decoration) — unaongeza "rangi inabadilika" */
[data-testid="stDecoration"] {
    display: none !important;
}

/* ==========================================================================
   2. SIDEBAR
   ========================================================================== */

[data-testid="stSidebar"] {
    background-color: #05070F !important;
    border-right: 2px solid rgba(217, 119, 6, 0.20) !important;
    box-shadow: 10px 0 30px rgba(0, 0, 0, 0.50) !important;
}

[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span {
    color: #E2E8F0 !important;
    font-weight: 700 !important;
}

/* Ficha menyu ya kurasa (app / admin / dashboard) kwa wateja.
   Admin inafikiwa kwa URL ya /admin; dashboard kupitia kitufe cha malipo. */
[data-testid="stSidebarNav"],
[data-testid="stSidebarNavItems"],
[data-testid="stSidebarNavSeparator"] {
    display: none !important;
}

/* ==========================================================================
   3. LEBU ZA WIDGET (Kutoka Lugha, Kwenda Lugha, Muktadha, n.k.)
   ========================================================================== */

[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label,
[data-testid="stWidgetLabel"] span {
    color: var(--la-maandishi-hafifu) !important;
    font-weight: 600 !important;
}

/* ==========================================================================
   4. RADIO — kila chaguo ni kadi
   ========================================================================== */

div[role="radiogroup"] > label {
    background: rgba(255, 255, 255, 0.02) !important;
    border: 1px solid rgba(255, 255, 255, 0.06) !important;
    padding: 12px 16px !important;
    border-radius: 12px !important;
    margin-bottom: 8px !important;
    transition: background .15s ease, border-color .15s ease, box-shadow .15s ease;
}

div[role="radiogroup"] > label:hover {
    border-color: rgba(217, 119, 6, 0.35) !important;
}

/* Chaguo lililochaguliwa */
div[role="radiogroup"] > label:has(input:checked) {
    background: linear-gradient(135deg, #D97706 0%, #B45309 100%) !important;
    border-color: rgba(217, 119, 6, 0.60) !important;
    box-shadow: 0 4px 15px rgba(217, 119, 6, 0.40) !important;
}

div[role="radiogroup"] > label:has(input:checked) p {
    color: #FFFFFF !important;
}

/* Matoleo ya zamani ya Streamlit */
div[data-testid="stRadio"] div[aria-checked="true"] {
    background: linear-gradient(135deg, #D97706 0%, #B45309 100%) !important;
    box-shadow: 0 4px 15px rgba(217, 119, 6, 0.40) !important;
    border-radius: 8px !important;
}

/* ==========================================================================
   5. VITUFE
   ========================================================================== */

div.stButton > button,
div[data-testid="stButton"] > button,
div.stLinkButton > a,
[data-testid="stLinkButton"] a,
[data-testid="stBaseLinkButton-primary"],
[data-testid="stBaseLinkButton-secondary"],
div[data-testid="stDownloadButton"] > button {
    background: linear-gradient(135deg, #1E3A8A 0%, var(--la-blu) 100%) !important;
    color: #FFFFFF !important;
    font-weight: 800 !important;
    padding: 14px 28px !important;
    border-radius: 12px !important;
    border: 1px solid rgba(59, 131, 246, 0.30) !important;
    width: 100% !important;
    text-align: center !important;
    text-decoration: none !important;
    /* transition huzuia kuruka-ruka wakati wa hover/scroll */
    transition: background .20s ease, box-shadow .20s ease, transform .15s ease;
}

div.stButton > button:hover,
div[data-testid="stButton"] > button:hover,
div.stLinkButton > a:hover,
[data-testid="stLinkButton"] a:hover,
[data-testid="stBaseLinkButton-primary"]:hover,
[data-testid="stBaseLinkButton-secondary"]:hover,
div[data-testid="stDownloadButton"] > button:hover {
    background: linear-gradient(135deg, #2563EB 0%, #3B82F6 100%) !important;
    box-shadow: 0 0 25px rgba(59, 130, 246, 0.60) !important;
    transform: translateY(-1px) !important;
    color: #FFFFFF !important;
}

/* ==========================================================================
   6. KADI / MAKONTENA
   ========================================================================== */

.b2b-safe-ad-banner,
.monetize-card {
    background: rgba(255, 255, 255, 0.02) !important;
    border: 1px solid rgba(255, 255, 255, 0.05) !important;
    border-radius: 16px !important;
    padding: 20px !important;
    margin: 20px 0 !important;
}

/* backdrop-filter ni nzito; weka tu kwenye kadi ndogo zenye maandishi */
.monetize-card {
    backdrop-filter: blur(10px) !important;
}

.pricing-card {
    background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%) !important;
    border: 3px solid var(--la-dhahabu) !important;
    border-radius: 16px !important;
    padding: 35px !important;
    text-align: center;
    margin: 20px auto !important;
    max-width: 450px !important;
}

/* ==========================================================================
   7. VISANDUKU VYA KUANDIKA
   ========================================================================== */

[data-testid="stTextArea"] textarea,
.stTextArea textarea,
[data-testid="stTextInput"] input,
.stTextInput input {
    background-color: #0B132B !important;
    border: 1px solid rgba(255, 255, 255, 0.10) !important;
    color: #FFFFFF !important;
    border-radius: 10px !important;
}

/* ==========================================================================
   8. MATANGAZO (kila tangazo lina lebo na nafasi kutoka kwenye vitufe)
   ========================================================================== */

.tangazo {
    margin: 32px auto !important;
    max-width: 728px;
    text-align: center;
    clear: both;
}
.tangazo-lebo {
    font-size: 11px;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: #94A3B8;
    margin-bottom: 6px;
}
.tangazo a img {
    max-width: 100%;
    height: auto;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.08);
}
.tangazo-maelezo {
    font-size: 11px;
    color: #64748B;
    margin-top: 4px;
}

/* ==========================================================================
   KUMBUKA: USIONGEZE hapa chini
   overflow:hidden | height:100vh | position:fixed  kwenye .stApp/body/main.
   Hizo ndizo zinazovunja scroll.
   ========================================================================== */
</style>
"""


def inject_premium_glassmorphic_skin():
    """Injects the unified premium glassmorphism stylesheet (v3).

    Tofauti na v2: header haipakwi rangi, na mandhari iko kwenye safu
    iliyofungwa — kwa hiyo scroll na rangi hazibadiliki.
    """
    str_platform.markdown(_CSS, unsafe_allow_html=True)


# ----------------------------------------------------------------------------------------
# Matangazo
# ----------------------------------------------------------------------------------------
def _secret(jina):
    try:
        return str(str_platform.secrets.get(jina) or "").strip()
    except Exception:
        return ""


def _matangazo_yamewashwa():
    return bool(ONYESHA_VIPANDE_VYA_MATANGAZO) or _secret("MATANGAZO_YAMEWASHWA").lower() in (
        "1", "true", "yes", "ndiyo")


def _soma_orodha_ya_matangazo():
    """Orodha ya matangazo ya moja kwa moja kutoka Secret `MATANGAZO` (JSON au orodha ya TOML).
    Kila kipengele: {"picha": "https://...", "kiungo": "https://...", "maelezo": "Jina la mdhamini",
                     "mahali": "juu" | "chini" | "zote", "kuanzia": "2026-12-01", "mwisho": "2027-01-31"}"""
    try:
        ghafi = str_platform.secrets.get("MATANGAZO")
    except Exception:
        return []
    if not ghafi:
        return []
    if isinstance(ghafi, str):
        try:
            ghafi = json.loads(ghafi)
        except ValueError:
            print("[matangazo] Secret MATANGAZO si JSON sahihi")
            return []
    try:
        return [dict(x) for x in ghafi]
    except Exception:
        return []


def _tangazo_linafaa(t, mahali, leo):
    """https tu (kinga dhidi ya javascript:), mahali sahihi, na ndani ya tarehe za kuanzia/mwisho."""
    picha, kiungo = str(t.get("picha") or ""), str(t.get("kiungo") or "")
    if not (picha.startswith("https://") and kiungo.startswith("https://")):
        return False
    if str(t.get("mahali") or "zote").lower() not in (mahali, "zote"):
        return False
    for ufunguo, ni_mwisho in (("kuanzia", False), ("mwisho", True)):
        tarehe = str(t.get(ufunguo) or "").strip()
        if not tarehe:
            continue
        try:
            d = date.fromisoformat(tarehe)
        except ValueError:
            return False          # tarehe mbovu: usionyeshe tangazo
        if (ni_mwisho and d < leo) or (not ni_mwisho and d > leo):
            return False
    return True


def _chagua_tangazo(orodha, mahali, leo, hali):
    """Chagua tangazo moja linalofaa; linabaki lilelile ndani ya kipindi cha mteja (halibadiliki kila bonyezo)."""
    wanaofaa = [t for t in orodha if _tangazo_linafaa(t, mahali, leo)]
    if not wanaofaa:
        return None
    ufunguo = f"_tangazo_{mahali}"
    if ufunguo not in hali:
        hali[ufunguo] = random.randrange(len(wanaofaa))
    return wanaofaa[hali[ufunguo] % len(wanaofaa)]


def _html_ya_tangazo(t):
    q = lambda v: html.escape(str(v), quote=True)
    maelezo = str(t.get("maelezo") or "").strip()
    picha = (f'<a href="{q(t["kiungo"])}" target="_blank" rel="sponsored noopener noreferrer">'
             f'<img src="{q(t["picha"])}" alt="{q(maelezo or "Tangazo")}" loading="lazy"></a>')
    jina = f'<div class="tangazo-maelezo">{q(maelezo)}</div>' if maelezo else ""
    # mstari mmoja: nafasi mwanzoni mwa mstari zingefanya markdown kuiona kama code block
    return f'<div class="tangazo"><div class="tangazo-lebo">Tangazo</div>{picha}{jina}</div>'


def _onyesha_tangazo(mahali, ni_premium):
    if ni_premium or not _matangazo_yamewashwa():
        return
    t = _chagua_tangazo(_soma_orodha_ya_matangazo(), mahali, date.today(), str_platform.session_state)
    if t:
        str_platform.markdown(_html_ya_tangazo(t), unsafe_allow_html=True)
        return
    # Hakuna tangazo la moja kwa moja: tumia msimbo wa mtandao wa matangazo (kama umewekwa kwenye Secrets)
    kodi = _secret("MATANGAZO_KODI_JUU" if mahali == "juu" else "MATANGAZO_KODI_CHINI")
    if not kodi:
        return
    try:
        import streamlit.components.v1 as components
        try:
            urefu = int(_secret("MATANGAZO_KIMO") or 120)
        except ValueError:
            urefu = 120
        str_platform.markdown('<div class="tangazo"><div class="tangazo-lebo">Tangazo</div></div>',
                              unsafe_allow_html=True)
        components.html(kodi, height=urefu)
    except Exception as e:
        print(f"[matangazo] msimbo wa mtandao umeshindwa kuonyeshwa: {type(e).__name__}: {e}")


def render_top_revenue_banner(ni_premium=False):
    """Tangazo la juu. Halionyeshi chochote kama matangazo yamezimwa, hakuna tangazo, au mteja ni Premium."""
    _onyesha_tangazo("juu", ni_premium)


def render_bottom_revenue_banner(ni_premium=False):
    """Tangazo la chini. Halionyeshi chochote kama matangazo yamezimwa, hakuna tangazo, au mteja ni Premium."""
    _onyesha_tangazo("chini", ni_premium)
