"""
pages/admin.py: Ukurasa wa Admin (Ourworthlinks Business).

Hatua za kuingia: (1) username + password, (2) OTP ya barua pepe (2FA). Kisha paneli ya admin.

Marekebisho dhidi ya toleo la awali:
- Faili la awali liliishia mara tu baada ya OTP kuthibitishwa (hakukuwa na paneli).
- SMTP_SERVER ya chaguo-msingi ilikuwa imeharibika ("://gmail.com"); sasa ni smtp.gmail.com.
- Ulinganishaji wa password na OTP unatumia hmac.compare_digest.
- Majaribio ya OTP yanahesabiwa (MAX_OTP_ATTEMPTS), na kufungiwa kwa kuingia kunahifadhiwa
  pia kwenye hifadhidata (auth_2fa) ili kisiepukwe kwa kufungua kivinjari kipya.
- Makosa ya hifadhidata ya Postgres/Neon yanakamatwa (si sqlite3.Error tu).
- set_page_config iko mwanzoni, na muda wa kikao unaisha baada ya dakika 15 bila shughuli.

Secrets zinazohitajika: EMAIL_SENDER_USER, EMAIL_SENDER_PASSWORD (Gmail app password),
ADMIN_OTP_EMAIL, na (ADMIN_USERNAME + ADMIN_PASSWORD) au akaunti ya admin kwenye hifadhidata
(ADMIN_SEED_PASSWORD). Hiari: SMTP_SERVER (smtp.gmail.com), SMTP_PORT (587).
"""
import hmac
import io
import logging
import os
import secrets as py_secrets
import smtplib
import ssl
import sys
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import pandas as pd
import streamlit as str_platform

str_platform.set_page_config(page_title="Ourworthlinks Business - Admin Matrix", layout="wide")

root_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if root_path not in sys.path:
    sys.path.append(root_path)

import database
import skin_appearance

try:
    import rejesha_password
except Exception:  # faili halipo au limeshindwa kupakia: paneli bado inafanya kazi
    rejesha_password = None

try:
    database.anzisha_hifadhidata_ya_chuma()
except Exception:
    logging.exception("Database initialization failed on admin page startup.")
    str_platform.error("Imeshindikana kuanzisha hifadhidata. Kagua logs za hosting.")
    str_platform.stop()

skin_appearance.inject_premium_glassmorphic_skin()

# ------------------------------------------------------------------ #
#  VIGEZO VYA USALAMA
# ------------------------------------------------------------------ #
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 300
SESSION_TIMEOUT_SECONDS = 900
OTP_TTL_SECONDS = 300
MAX_OTP_ATTEMPTS = 5
MAX_CSV_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 20000

for _k, _v in {
    "admin_authenticated": False,
    "otp_verified": False,
    "generated_otp": None,
    "otp_email_sent": False,
    "otp_email_reason": "",
    "otp_created_at": 0.0,
    "otp_attempts": 0,
    "login_attempts": 0,
    "lockout_until": 0.0,
    "auth_time": 0.0,
}.items():
    if _k not in str_platform.session_state:
        str_platform.session_state[_k] = _v


def _sawa(a, b):
    """Ulinganishaji usiovuja muda (constant-time)."""
    return hmac.compare_digest(str(a or "").encode("utf-8"), str(b or "").encode("utf-8"))


def _siri(jina, default=""):
    try:
        v = str_platform.secrets.get(jina, default)
    except Exception:
        v = default
    return str(v if v is not None else default).strip()


# --- Kufungiwa kwa kuingia kunakohifadhiwa kwenye hifadhidata (kwa ziada ya kikao) ---
def _imefungwa_db(jina):
    try:
        import auth_2fa
        return bool(auth_2fa.login_imefungwa("admin:" + str(jina or "").strip().lower()))
    except Exception:
        return False


def _rekodi_kosa_db(jina):
    try:
        import auth_2fa
        auth_2fa.rekodi_kosa("admin:" + str(jina or "").strip().lower())
    except Exception:
        pass


def tuma_otp_kwenda_email(otp_code, target_email):
    """Hutuma OTP ya 2FA kwa barua pepe. Hurudisha (imefanikiwa, sababu)."""
    sender_email = _siri("EMAIL_SENDER_USER")
    sender_password = _siri("EMAIL_SENDER_PASSWORD").replace(" ", "")
    smtp_server = _siri("SMTP_SERVER", "smtp.gmail.com") or "smtp.gmail.com"
    try:
        smtp_port = int(_siri("SMTP_PORT", "587") or 587)
    except (TypeError, ValueError):
        return False, "bad_smtp_port"
    target_email = (target_email or "").strip()
    if not sender_email or not sender_password or not target_email:
        return False, "no_secrets"

    msg = MIMEMultipart()
    msg["From"] = f"Ourworthlinks Business Security <{sender_email}>"
    msg["To"] = target_email
    msg["Subject"] = f"2FA Verification Code: {otp_code}"
    body = f"""
Hello,

A login attempt was made on the Ourworthlinks Business Management Control Panel.
Your six-digit administrative verification code is:

{otp_code}

This code expires in 5 minutes. If you did not initiate this login, secure your account.

© 2026 Ourworthlinks Autonomous Suite.
"""
    msg.attach(MIMEText(body, "plain"))
    try:
        context = ssl.create_default_context()
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=20.0, context=context) as server:
                server.login(sender_email, sender_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_server, smtp_port, timeout=20.0) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(sender_email, sender_password)
                server.send_message(msg)
        return True, "ok"
    except smtplib.SMTPAuthenticationError:
        logging.exception("SMTP authentication failed while sending admin OTP.")
        return False, "auth_failed"
    except Exception:
        logging.exception("SMTP delivery failed while sending admin OTP.")
        return False, "smtp_error"


def funga_kipindi():
    """Safisha hali ya kipindi (log out)."""
    for k, v in {
        "admin_authenticated": False, "otp_verified": False, "generated_otp": None,
        "otp_email_sent": False, "otp_email_reason": "", "otp_created_at": 0.0,
        "otp_attempts": 0, "auth_time": 0.0,
    }.items():
        str_platform.session_state[k] = v


# ------------------------------------------------------------------ #
#  HATUA YA 1: PASSWORD KUU
# ------------------------------------------------------------------ #
if not str_platform.session_state["admin_authenticated"]:
    str_platform.markdown("<h2 style='text-align: center; color: #D97706;'>🔐 ADMIN CONTROL GATEWAY - PASSWORD STAGE</h2>", unsafe_allow_html=True)
    col1, col2, col3 = str_platform.columns(3)
    with col2:
        kufungiwa = str_platform.session_state["lockout_until"] - time.time()
        if kufungiwa > 0:
            str_platform.error(f"🚫 Umefungiwa kwa muda. Jaribu tena baada ya sekunde {int(kufungiwa)}.")
            str_platform.stop()

        adm_user = str_platform.text_input("Admin Username:", key="admin_panel_u")
        adm_pass = str_platform.text_input("Admin Password:", type="password", key="admin_panel_p")
        if str_platform.button("Zindua Uhakiki wa Awali", use_container_width=True):
            if _imefungwa_db(adm_user):
                str_platform.error("🚫 Majaribio mengi yameshindikana. Subiri dakika 15 kisha ujaribu tena.")
                str_platform.stop()
            admin_user_ok = _siri("ADMIN_USERNAME")
            admin_pass_ok = _siri("ADMIN_PASSWORD")
            try:
                ni_sahihi = bool(database.thibitisha_utambulisho_wa_siri(adm_user, adm_pass, "admin"))
            except Exception:
                logging.exception("Admin database credential lookup failed.")
                ni_sahihi = False
            if admin_user_ok and admin_pass_ok:
                ni_sahihi = ni_sahihi or (_sawa(adm_user, admin_user_ok) and _sawa(adm_pass, admin_pass_ok))

            if ni_sahihi:
                str_platform.session_state["admin_authenticated"] = True
                str_platform.session_state["login_attempts"] = 0
                code_generated = str(py_secrets.randbelow(900000) + 100000)
                str_platform.session_state["generated_otp"] = code_generated
                str_platform.session_state["otp_created_at"] = time.time()
                str_platform.session_state["otp_attempts"] = 0
                ok_sent, sababu_sent = tuma_otp_kwenda_email(code_generated, _siri("ADMIN_OTP_EMAIL"))
                str_platform.session_state["otp_email_sent"] = ok_sent
                str_platform.session_state["otp_email_reason"] = sababu_sent
                str_platform.rerun()
            else:
                _rekodi_kosa_db(adm_user)
                str_platform.session_state["login_attempts"] += 1
                zilizobaki = MAX_LOGIN_ATTEMPTS - str_platform.session_state["login_attempts"]
                if zilizobaki <= 0:
                    str_platform.session_state["lockout_until"] = time.time() + LOCKOUT_SECONDS
                    str_platform.session_state["login_attempts"] = 0
                    str_platform.error(f"🚫 Majaribio mengi mno! Umefungiwa kwa dakika {LOCKOUT_SECONDS // 60}.")
                else:
                    str_platform.error(f"Mtumiaji au Password si sahihi! (Majaribio {zilizobaki} yamebaki)")
    str_platform.stop()

# ------------------------------------------------------------------ #
#  HATUA YA 2: 2FA (OTP)
# ------------------------------------------------------------------ #
if str_platform.session_state["admin_authenticated"] and not str_platform.session_state["otp_verified"]:
    str_platform.markdown("<h2 style='text-align: center; color: #3B82F6;'>🔐 TWO-FACTOR AUTHENTICATION (2FA SHIELD)</h2>", unsafe_allow_html=True)
    barua_pepe = _siri("ADMIN_OTP_EMAIL")

    col1, col2, col3 = str_platform.columns(3)
    with col2:
        if time.time() - str_platform.session_state["otp_created_at"] > OTP_TTL_SECONDS:
            str_platform.error("⏰ Nambari ya siri (OTP) imeisha muda. Tafadhali ingia upya.")
            if str_platform.button("Rudi Kuingia"):
                funga_kipindi()
                str_platform.rerun()
            str_platform.stop()

        if not str_platform.session_state["otp_email_sent"]:
            sababu = str_platform.session_state.get("otp_email_reason", "smtp_error")
            if sababu == "no_secrets":
                str_platform.error("Mipangilio ya barua pepe haijakamilika. Weka EMAIL_SENDER_USER, EMAIL_SENDER_PASSWORD, na ADMIN_OTP_EMAIL kwenye Streamlit Secrets.")
            elif sababu == "auth_failed":
                str_platform.error("Gmail imekataa kuingia. Hakikisha unatumia Google App Password (herufi 16), si nywila ya kawaida ya Gmail.")
            elif sababu == "bad_smtp_port":
                str_platform.error("SMTP_PORT si namba halali. Tumia 587 (STARTTLS) au 465 (SSL).")
            else:
                str_platform.error("OTP haikutumwa. Angalia SMTP_SERVER, SMTP_PORT, credentials, na logs za hosting.")
            if str_platform.button("Rudia kuingia baada ya kurekebisha email"):
                funga_kipindi()
                str_platform.rerun()
            str_platform.stop()

        str_platform.warning(f"OTP imetumwa kwenye barua pepe ya msimamizi: {barua_pepe}")
        input_otp = str_platform.text_input("Ingiza Nambari ya Siri (6-Digit OTP Code):", max_chars=6, key="otp_input_box")
        if str_platform.button("Thibitisha Utambulisho wa Utawala", use_container_width=True, type="primary"):
            if _sawa(input_otp.strip(), str_platform.session_state["generated_otp"]):
                str_platform.session_state["otp_verified"] = True
                str_platform.session_state["auth_time"] = time.time()
                str_platform.session_state["generated_otp"] = None
                str_platform.rerun()
            else:
                str_platform.session_state["otp_attempts"] += 1
                if str_platform.session_state["otp_attempts"] >= MAX_OTP_ATTEMPTS:
                    funga_kipindi()
                    str_platform.error("🚫 Majaribio ya OTP yamezidi. Ingia upya.")
                    str_platform.stop()
                str_platform.error(f"OTP si sahihi. (Majaribio {MAX_OTP_ATTEMPTS - str_platform.session_state['otp_attempts']} yamebaki)")
    str_platform.stop()

# ------------------------------------------------------------------ #
#  KIKAO KIMEFUNGULIWA: kikomo cha muda bila shughuli
# ------------------------------------------------------------------ #
if time.time() - str_platform.session_state["auth_time"] > SESSION_TIMEOUT_SECONDS:
    funga_kipindi()
    str_platform.warning("⏰ Kikao kimeisha kwa kukaa bila shughuli. Ingia upya.")
    str_platform.stop()
str_platform.session_state["auth_time"] = time.time()


# ------------------------------------------------------------------ #
#  KAZI ZA PANELI (data)
# ------------------------------------------------------------------ #
def _tengeneza_jedwali(sql, params, safu):
    conn = database.pata_muunganisho_wa_chuma()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    return pd.DataFrame([list(r) for r in rows], columns=safu)


def pata_takwimu():
    conn = database.pata_muunganisho_wa_chuma()
    try:
        jumla = conn.execute("SELECT COUNT(*) FROM watumiaji").fetchone()[0]
        premium_rows = conn.execute("SELECT premium_hadi FROM watumiaji WHERE premium_hadi IS NOT NULL").fetchall()
        malipo = conn.execute(
            "SELECT sarafu, COUNT(*), SUM(kiasi) FROM malipo_trans WHERE status = 'completed' GROUP BY sarafu"
        ).fetchall()
        zinazosubiri = conn.execute("SELECT COUNT(*) FROM malipo_trans WHERE status != 'completed'").fetchone()[0]
    finally:
        conn.close()
    sasa = time.time()
    hai = 0
    for (p,) in premium_rows:
        d = database._soma_tarehe(p)
        if d and d.timestamp() > sasa:
            hai += 1
    return {"wateja": int(jumla), "premium_hai": hai, "malipo": malipo, "zinazosubiri": int(zinazosubiri)}


def orodha_ya_wateja(tafuta="", kikomo=200):
    if rejesha_password:
        try:
            rejesha_password.anzisha()
        except Exception:
            pass
    q = f"%{tafuta.strip().lower()}%"
    try:
        return _tengeneza_jedwali(
            "SELECT username, hadhi, premium_hadi, barua FROM watumiaji "
            "WHERE username LIKE ? ORDER BY id DESC LIMIT ?", (q, int(kikomo)),
            ["username", "hadhi", "premium_hadi", "barua"])
    except Exception:
        return _tengeneza_jedwali(
            "SELECT username, hadhi, premium_hadi FROM watumiaji WHERE username LIKE ? ORDER BY id DESC LIMIT ?",
            (q, int(kikomo)), ["username", "hadhi", "premium_hadi"])


def orodha_ya_malipo(kikomo=100):
    return _tengeneza_jedwali(
        "SELECT merchant_ref, username, kiasi, sarafu, status, tracking_id, payment_method, muda "
        "FROM malipo_trans ORDER BY id DESC LIMIT ?", (int(kikomo),),
        ["merchant_ref", "username", "kiasi", "sarafu", "status", "tracking_id", "payment_method", "muda"])


def weka_password_ya_muda(username):
    """Weka password ya muda kwa mteja (si admin). Hurudisha password mpya, au None kama imeshindikana."""
    u = database._safisha_jina(username)
    if not u:
        return None
    p = py_secrets.token_urlsafe(9)
    conn = database.pata_muunganisho_wa_chuma()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE watumiaji SET password_hash = ? WHERE username = ? AND hadhi != 'admin'",
                    (database._tengeneza_hash(p), u))
        ilibadilika = cur.rowcount
        conn.commit()
    except Exception:
        conn.rollback()
        logging.exception("weka_password_ya_muda imeshindwa")
        return None
    finally:
        conn.close()
    return p if ilibadilika == 1 else None


def ingiza_kamusi(df):
    """Ingiza CSV (keyword, semantic_meaning, category) kwenye kamusi_dataset. Hurudisha (zilizoongezwa, zilizorukwa)."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "keyword" not in df.columns or "semantic_meaning" not in df.columns:
        raise ValueError("CSV iwe na safu 'keyword' na 'semantic_meaning' (na 'category' si lazima).")
    if "category" not in df.columns:
        df["category"] = "general"
    ongezwa = rukwa = 0
    conn = database.pata_muunganisho_wa_chuma()
    try:
        cur = conn.cursor()
        for k, m, c in zip(df["keyword"], df["semantic_meaning"], df["category"]):
            k = str(k).strip().lower()[:200]
            m = str(m).strip()[:2000]
            c = (str(c).strip() or "general")[:60]
            if not k or not m:
                rukwa += 1
                continue
            cur.execute("INSERT INTO kamusi_dataset (keyword, semantic_meaning, category) VALUES (?, ?, ?) "
                        "ON CONFLICT (keyword) DO NOTHING", (k, m, c))
            if cur.rowcount == 1:
                ongezwa += 1
            else:
                rukwa += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return ongezwa, rukwa


# ------------------------------------------------------------------ #
#  PANELI YA ADMIN
# ------------------------------------------------------------------ #
str_platform.sidebar.write("👑 Umeingia kama Admin")
if str_platform.sidebar.button("Toka (Log out)", key="admin_toka"):
    funga_kipindi()
    str_platform.rerun()

str_platform.markdown("<h2 style='color: #D97706;'>👑 Ourworthlinks Business: Admin Matrix</h2>", unsafe_allow_html=True)
t_muhtasari, t_wateja, t_malipo, t_kamusi, t_mfumo, t_ipn = str_platform.tabs(
    ["📊 Muhtasari", "👥 Wateja", "💳 Malipo", "📚 Kamusi (CSV)", "🔧 Hali ya mfumo", "🔔 Pesapal IPN"])

with t_muhtasari:
    try:
        tk = pata_takwimu()
        c1, c2, c3 = str_platform.columns(3)
        c1.metric("Wateja wote", tk["wateja"])
        c2.metric("Premium hai", tk["premium_hai"])
        c3.metric("Malipo yanayosubiri", tk["zinazosubiri"])
        str_platform.markdown("**Malipo yaliyokamilika:**")
        if tk["malipo"]:
            for sarafu, idadi, jumla in tk["malipo"]:
                str_platform.write(f"{sarafu or '?'}: malipo {int(idadi)}, jumla {float(jumla or 0):,.2f}")
        else:
            str_platform.caption("Hakuna malipo yaliyokamilika bado.")
    except Exception:
        logging.exception("Muhtasari umeshindwa")
        str_platform.error("Imeshindikana kupata takwimu. Angalia logs.")

with t_wateja:
    tafuta = str_platform.text_input("Tafuta username:", key="adm_tafuta")
    try:
        str_platform.dataframe(orodha_ya_wateja(tafuta), use_container_width=True)
    except Exception:
        logging.exception("Orodha ya wateja imeshindwa")
        str_platform.error("Imeshindikana kupata orodha ya wateja.")
    str_platform.markdown("**Weka password ya muda** (kwa mteja aliyesahau na hana barua pepe):")
    mteja = str_platform.text_input("Username ya mteja:", key="adm_reset_u")
    thibitisha = str_platform.checkbox("Nathibitisha kumwekea mteja huyu password ya muda", key="adm_reset_ok")
    if str_platform.button("Tengeneza password ya muda", key="adm_reset_btn") and mteja.strip():
        if not thibitisha:
            str_platform.warning("Weka alama ya kuthibitisha kwanza.")
        else:
            p = weka_password_ya_muda(mteja)
            if p:
                str_platform.success("Password ya muda imewekwa. Mpe mteja kwa njia salama (itaonyeshwa mara moja tu):")
                str_platform.code(p)
            else:
                str_platform.error("Imeshindikana: username haipo, au ni akaunti ya admin.")

with t_malipo:
    try:
        str_platform.dataframe(orodha_ya_malipo(), use_container_width=True)
    except Exception:
        logging.exception("Orodha ya malipo imeshindwa")
        str_platform.error("Imeshindikana kupata malipo.")

with t_kamusi:
    str_platform.caption("Pakia CSV yenye safu: keyword, semantic_meaning, category (si lazima). "
                         "Maneno yaliyopo tayari yanarukwa.")
    faili = str_platform.file_uploader("Faili la CSV:", type=["csv"], key="adm_csv")
    if faili is not None:
        try:
            if faili.size > MAX_CSV_BYTES:
                raise ValueError("Faili ni kubwa mno (kikomo 5 MB).")
            df = pd.read_csv(io.BytesIO(faili.getvalue()), dtype=str, encoding="utf-8-sig",
                             nrows=MAX_CSV_ROWS + 1).fillna("")
            if len(df) > MAX_CSV_ROWS:
                raise ValueError(f"Mistari ni mingi mno (kikomo {MAX_CSV_ROWS}).")
            str_platform.dataframe(df.head(20), use_container_width=True)
            if str_platform.button("Ingiza kwenye kamusi", type="primary", key="adm_csv_btn"):
                ongezwa, rukwa = ingiza_kamusi(df)
                str_platform.success(f"Maneno {ongezwa} yameongezwa; {rukwa} yamerukwa (yapo tayari au tupu).")
        except ValueError as e:
            str_platform.error(str(e))
        except Exception:
            logging.exception("Uingizaji wa CSV umeshindwa")
            str_platform.error("Imeshindikana kuingiza CSV. Angalia muundo wa faili.")

with t_mfumo:
    str_platform.caption("Hali ya Secrets (thamani hazionyeshwi kamwe):")
    hali = {
        "DATABASE_URL (Neon, data ya kudumu)": bool(_siri("DATABASE_URL")),
        "GEMINI_API_KEY": bool(_siri("GEMINI_API_KEY") or _siri("GOOGLE_API_KEY")),
        "GROQ_API_KEY": bool(_siri("GROQ_API_KEY") or _siri("CROQ_API_KEY")),
        "OPENAI_API_KEY": bool(_siri("OPENAI_API_KEY")),
        "EMAIL_SENDER_USER": bool(_siri("EMAIL_SENDER_USER")),
        "EMAIL_SENDER_PASSWORD": bool(_siri("EMAIL_SENDER_PASSWORD")),
        "ADMIN_OTP_EMAIL": bool(_siri("ADMIN_OTP_EMAIL")),
        "PESAPAL_CONSUMER_KEY": bool(_siri("PESAPAL_CONSUMER_KEY")),
        "PESAPAL_CONSUMER_SECRET": bool(_siri("PESAPAL_CONSUMER_SECRET")),
    }
    for jina, imewekwa in hali.items():
        str_platform.write(("✅ " if imewekwa else "❌ ") + jina)
    if not hali["DATABASE_URL (Neon, data ya kudumu)"]:
        str_platform.warning("DATABASE_URL haijawekwa: data inaweza kupotea programu ikianzishwa upya.")

with t_ipn:
    try:
        import pesapal_core
    except Exception:
        pesapal_core = None
        logging.exception("pesapal_core haikupakiwa")
    if pesapal_core is None:
        str_platform.error("pesapal_core.py haikupakiwa. Angalia logs.")
    else:
        str_platform.info(f"Mazingira ya sasa ya Pesapal: **{pesapal_core.PESAPAL_ENV}** "
                          "(sandbox na live zina usajili wa IPN tofauti).")
        str_platform.caption("IPN lazima iwe URL ya seva ya Render (si ya Streamlit), mfano "
                             "https://jina-la-seva.onrender.com/pesapal/ipn. Usajili ni mara moja kwa kila mazingira.")
        ipn_url = str_platform.text_input("URL ya IPN:", value=_siri("PESAPAL_IPN_URL"), key="adm_ipn_url")
        ipn_aina = str_platform.selectbox("Aina ya ombi (GET inapendekezwa):", ["GET", "POST"], key="adm_ipn_aina")
        if str_platform.button("Sajili IPN", type="primary", key="adm_ipn_sajili"):
            ipn_id, kosa = pesapal_core.sajili_ipn_url(ipn_url, ipn_aina)
            if ipn_id:
                str_platform.success("IPN imesajiliwa. Nakili ipn_id hii na uiweke kwenye Streamlit Secrets kama PESAPAL_IPN_ID:")
                str_platform.code(ipn_id)
            else:
                str_platform.error(kosa)
        if str_platform.button("Orodhesha IPN zilizosajiliwa", key="adm_ipn_orodha"):
            orodha, kosa = pesapal_core.orodha_ya_ipn()
            if kosa:
                str_platform.error(kosa)
            elif not orodha:
                str_platform.info("Hakuna IPN iliyosajiliwa kwenye mazingira haya bado.")
            else:
                safu = ["url", "ipn_id", "ipn_notification_type_description", "ipn_status_decription", "created_date"]
                str_platform.dataframe(pd.DataFrame([{k: i.get(k, "") for k in safu} for i in orodha]),
                                       use_container_width=True)
