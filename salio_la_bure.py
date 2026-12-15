"""Salio la bure (maneno 600 kwa kila akaunti ya Google), linahifadhiwa kwenye Neon.

Hadi [auth] iwekwe kwenye Secrets, app inaendelea kama zamani (mwanya bado upo).
"""
import psycopg2
import streamlit as st

MANENO_YA_BURE = 600
_UFUNGUO = "freemium_words_used"


@st.cache_resource(show_spinner=False)
def _andaa_jedwali():
    _sql("CREATE TABLE IF NOT EXISTS matumizi_bure "
         "(email TEXT PRIMARY KEY, yametumika INTEGER NOT NULL DEFAULT 0)")
    return True


def _sql(query, params=()):
    url = st.secrets.get("DATABASE_URL") or st.secrets.get("NEON_DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL haipo kwenye Secrets")
    conn = psycopg2.connect(url, connect_timeout=10)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchone() if cur.description else None
    finally:
        conn.close()


def _auth_imewekwa():
    try:
        return "auth" in st.secrets
    except Exception:
        return False


def _email():
    if _auth_imewekwa() and st.user.is_logged_in:
        return st.user.email.lower()
    return None


def pakia():
    """Iite kila mara app inapoendeshwa, kabla ya salio kuhesabiwa."""
    st.session_state.setdefault(_UFUNGUO, 0)
    if not _auth_imewekwa():
        return
    email = _email()
    if not email:
        st.session_state[_UFUNGUO] = MANENO_YA_BURE  # hakuna salio bila kuingia
        st.info(f"Ingia kwa Google upate maneno {MANENO_YA_BURE} ya bure.")
        st.button("Ingia kwa Google", key="ingia_google", on_click=st.login)
        return
    try:
        _andaa_jedwali()
        safu = _sql("SELECT yametumika FROM matumizi_bure WHERE email = %s", (email,))
        st.session_state[_UFUNGUO] = safu[0] if safu else 0
    except Exception as e:
        print(f"salio_la_bure: {type(e).__name__}: {e}")
        st.session_state[_UFUNGUO] = MANENO_YA_BURE  # hitilafu: usigawe bure
        st.warning("Salio la bure halipatikani kwa sasa. Jaribu tena baadaye.")


def baki():
    """Maneno yaliyobaki. Premium: bila kikomo."""
    if st.session_state.get("_ni_premium"):
        return 10 ** 9
    return max(0, MANENO_YA_BURE - st.session_state.get(_UFUNGUO, 0))


def ruhusu(maneno=1):
    """True kama salio linatosha; vinginevyo onyesha onyo."""
    b = baki()
    if b >= max(1, maneno):
        return True
    st.warning(f"Salio halitoshi (yamebaki maneno {b}, yanahitajika {max(1, maneno)}). "
               "Ingia kwa Google kama bado, au nunua salio.")
    return False


def ongeza(idadi):
    """Rekodi maneno yaliyotumika."""
    st.session_state[_UFUNGUO] = st.session_state.get(_UFUNGUO, 0) + idadi
    email = _email()
    if not email or st.session_state.get("_ni_premium"):
        return
    try:
        _sql("INSERT INTO matumizi_bure (email, yametumika) VALUES (%s, %s) "
             "ON CONFLICT (email) DO UPDATE "
             "SET yametumika = matumizi_bure.yametumika + EXCLUDED.yametumika",
             (email, idadi))
    except Exception as e:
        print(f"salio_la_bure: {type(e).__name__}: {e}")
