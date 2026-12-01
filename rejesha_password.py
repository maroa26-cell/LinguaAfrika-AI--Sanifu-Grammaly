"""
rejesha_password.py: "Nimesahau password" kwa wateja wa dashboard, kupitia barua pepe.

Inafanya kazi na database.py na db_conn.py ulivyo (Neon/Postgres au SQLite); hubadilishi
chochote ndani ya database.py. Inaongeza yenyewe: safu `barua` kwenye jedwali `watumiaji`,
jedwali `rejesha_password` na jedwali `maombi_ya_rejesha`.

Mtiririko:
  1. Mteja anaweka barua pepe yake, anapokea msimbo wa tarakimu 6 (unaisha dakika 15).
  2. Anaweka msimbo + password mpya. Msimbo unatumika mara moja tu.
  Authenticator (2FA) HAIONDOLEWI: baada ya kurejesha password, bado anahitaji msimbo wa Authenticator.

USALAMA:
- Akaunti ya admin HAIWEZI kurejeshwa kwa njia hii (hadhi 'admin' imeondolewa).
- Ujumbe ni uleule iwe barua pepe ipo au haipo.
- Maombi ya msimbo: mara 3 kwa dakika 15 kwa kila barua pepe. Majaribio ya msimbo: 5.
- Msimbo unahifadhiwa kama bcrypt hash, si maandishi wazi.

Secrets zinazotumika (zile zile za admin.py): EMAIL_SENDER_USER, EMAIL_SENDER_PASSWORD,
SMTP_SERVER (chaguo-msingi smtp.gmail.com), SMTP_PORT (chaguo-msingi 587).
"""
import re
import secrets as _sec
import smtplib
import ssl
import time
from email.message import EmailMessage

import streamlit as st

import database
import db_conn

MUDA_WA_MSIMBO_SEK = 15 * 60
KIKOMO_CHA_MAOMBI = 3
KIKOMO_CHA_MAJARIBIO = 5
_BARUA_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_UJUMBE_JUMLA = ("Kama barua pepe hii imesajiliwa, tumetuma msimbo wa tarakimu 6 "
                 "(unaisha baada ya dakika 15). Angalia pia folda ya Spam.")
_UJUMBE_MBAYA = "Msimbo si sahihi au umeisha muda. Omba msimbo mpya."
_IMEANZISHWA = {"ndiyo": False}


def _siri(jina, default=""):
    try:
        v = st.secrets.get(jina, default)
    except Exception:
        v = default
    return str(v if v is not None else default).strip()


def barua_imewekwa():
    return bool(_siri("EMAIL_SENDER_USER") and _siri("EMAIL_SENDER_PASSWORD"))


def _safisha_barua(b):
    return str(b or "").strip().lower()


def anzisha():
    """Ongeza safu na majedwali yanayohitajika (inaendeshwa mara moja)."""
    if _IMEANZISHWA["ndiyo"]:
        return
    conn = database.pata_muunganisho_wa_chuma()
    try:
        id_col = db_conn.aina_ya_id(conn)
        db_conn.ongeza_safu_kama_haipo(conn, "watumiaji", "barua", "TEXT")
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS rejesha_password (
                id {id_col},
                username TEXT,
                msimbo_hash TEXT,
                mwisho BIGINT,
                majaribio INTEGER DEFAULT 0
            )""")
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS maombi_ya_rejesha (
                id {id_col},
                kitambulisho TEXT,
                wakati BIGINT
            )""")
        conn.commit()
        _IMEANZISHWA["ndiyo"] = True
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ----------------------------- Barua pepe wakati wa usajili ----------------
def kagua_barua(barua, username=None):
    """Hurudisha ujumbe wa kosa (str) kama barua si sahihi au inatumika na mtu mwingine; vinginevyo None."""
    anzisha()
    b = _safisha_barua(barua)
    if not b or len(b) > 254 or not _BARUA_RE.match(b):
        return "Andika barua pepe sahihi (utaitumia kurejesha password ukisahau)."
    conn = database.pata_muunganisho_wa_chuma()
    try:
        r = conn.execute("SELECT username FROM watumiaji WHERE barua = ?", (b,)).fetchone()
    finally:
        conn.close()
    if r and (username is None or str(r[0]) != database._safisha_jina(username)):
        return "Barua pepe hii tayari inatumika na akaunti nyingine."
    return None


def weka_barua(username, barua):
    """Hifadhi barua pepe ya mteja. Hurudisha (imefanikiwa, ujumbe)."""
    kosa = kagua_barua(barua, username)
    if kosa:
        return False, kosa
    conn = database.pata_muunganisho_wa_chuma()
    try:
        conn.execute("UPDATE watumiaji SET barua = ? WHERE username = ? AND hadhi != 'admin'",
                     (_safisha_barua(barua), database._safisha_jina(username)))
        conn.commit()
        return True, "Barua pepe imehifadhiwa."
    except Exception as e:
        conn.rollback()
        print(f"[rejesha] weka_barua imeshindwa: {type(e).__name__}")
        return False, "Imeshindikana kuhifadhi barua pepe."
    finally:
        conn.close()


# ----------------------------- Kutuma barua --------------------------------
def _tuma_barua(kwa, msimbo):
    mtumaji = _siri("EMAIL_SENDER_USER")
    nenosiri = _siri("EMAIL_SENDER_PASSWORD").replace(" ", "")
    seva = _siri("SMTP_SERVER", "smtp.gmail.com") or "smtp.gmail.com"
    port = int(_siri("SMTP_PORT", "587") or 587)
    m = EmailMessage()
    m["From"] = f"Ourworthlinks Business <{mtumaji}>"
    m["To"] = kwa
    m["Subject"] = "Msimbo wa kurejesha password"
    m.set_content(
        f"Msimbo wako wa kurejesha password ni: {msimbo}\n\n"
        "Unaisha baada ya dakika 15. Kama hukuomba wewe, puuza ujumbe huu; akaunti yako iko salama.")
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(seva, port, timeout=20, context=ctx) as s:
            s.login(mtumaji, nenosiri)
            s.send_message(m)
    else:
        with smtplib.SMTP(seva, port, timeout=20) as s:
            s.ehlo()
            s.starttls(context=ctx)
            s.ehlo()
            s.login(mtumaji, nenosiri)
            s.send_message(m)


# ----------------------------- Kurejesha -----------------------------------
def omba_msimbo(barua):
    """Hutuma msimbo. Hurudisha ujumbe wa jumla daima (haidhihirishi kama barua ipo)."""
    anzisha()
    b = _safisha_barua(barua)
    if not _BARUA_RE.match(b):
        print("[rejesha] barua pepe batili; hakuna msimbo uliotumwa", flush=True)
        return _UJUMBE_JUMLA
    if not barua_imewekwa():
        print("[rejesha] EMAIL_SENDER_USER au EMAIL_SENDER_PASSWORD haijawekwa; hakuna msimbo uliotumwa", flush=True)
        return _UJUMBE_JUMLA
    msimbo = None
    sasa = int(time.time())
    conn = database.pata_muunganisho_wa_chuma()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM maombi_ya_rejesha WHERE wakati < ?", (sasa - 24 * 3600,))
        cur.execute("SELECT COUNT(*) FROM maombi_ya_rejesha WHERE kitambulisho = ? AND wakati >= ?",
                    (b, sasa - MUDA_WA_MSIMBO_SEK))
        if cur.fetchone()[0] >= KIKOMO_CHA_MAOMBI:
            conn.commit()
            print("[rejesha] maombi ni mengi mno kwa barua hii (kikomo 3 kwa dakika 15); hakuna msimbo uliotumwa", flush=True)
            return _UJUMBE_JUMLA
        cur.execute("INSERT INTO maombi_ya_rejesha (kitambulisho, wakati) VALUES (?, ?)", (b, sasa))
        cur.execute("SELECT username FROM watumiaji WHERE barua = ? AND hadhi != 'admin'", (b,))
        r = cur.fetchone()
        if r:
            msimbo = f"{_sec.randbelow(10 ** 6):06d}"
            cur.execute("DELETE FROM rejesha_password WHERE username = ?", (r[0],))
            cur.execute("INSERT INTO rejesha_password (username, msimbo_hash, mwisho, majaribio) "
                        "VALUES (?, ?, ?, 0)",
                        (r[0], database._tengeneza_hash(msimbo), sasa + MUDA_WA_MSIMBO_SEK))
        else:
            print("[rejesha] hakuna akaunti (isiyo ya admin) yenye barua hii; hakuna msimbo uliotumwa. "
                  "Akaunti zilizosajiliwa kabla ya kipengele hiki hazina barua pepe.", flush=True)
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"[rejesha] omba_msimbo imeshindwa: {type(e).__name__}")
        return _UJUMBE_JUMLA
    finally:
        conn.close()
    if msimbo:
        try:
            _tuma_barua(b, msimbo)
            print("[rejesha] msimbo umetumwa kwa Gmail/SMTP (angalia Inbox na Spam)", flush=True)
        except Exception as e:
            print(f"[rejesha] kutuma barua kumeshindwa: {type(e).__name__}: {str(e)[:150]}", flush=True)
    return _UJUMBE_JUMLA


def weka_password_jipya(barua, msimbo, password, password2):
    """Hurudisha (imefanikiwa, ujumbe)."""
    anzisha()
    b = _safisha_barua(barua)
    p = str(password or "").strip()
    if p != str(password2 or "").strip():
        return False, "Password mbili hazilingani."
    if len(p) < 8:
        return False, "Password iwe na angalau herufi 8."
    sasa = int(time.time())
    conn = database.pata_muunganisho_wa_chuma()
    try:
        cur = conn.cursor()
        cur.execute("SELECT username FROM watumiaji WHERE barua = ? AND hadhi != 'admin'", (b,))
        r = cur.fetchone()
        if not r:
            return False, _UJUMBE_MBAYA
        username = r[0]
        cur.execute("SELECT msimbo_hash, mwisho, majaribio FROM rejesha_password WHERE username = ?", (username,))
        k = cur.fetchone()
        if not k or int(k[1]) < sasa or int(k[2] or 0) >= KIKOMO_CHA_MAJARIBIO:
            return False, _UJUMBE_MBAYA
        if not database._hakiki_hash(str(msimbo or "").strip(), k[0]):
            cur.execute("UPDATE rejesha_password SET majaribio = majaribio + 1 WHERE username = ?", (username,))
            conn.commit()
            return False, _UJUMBE_MBAYA
        kosa = database.thibitisha_data_ya_usajili(username, p)  # sheria za username/password
        if kosa:
            return False, kosa
        cur.execute("UPDATE watumiaji SET password_hash = ? WHERE username = ?",
                    (database._tengeneza_hash(p), username))
        cur.execute("DELETE FROM rejesha_password WHERE username = ?", (username,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"[rejesha] weka_password_jipya imeshindwa: {type(e).__name__}")
        return False, "Imeshindikana. Jaribu tena baadaye."
    finally:
        conn.close()
    try:  # futa kufungiwa kwa majaribio ya awali, kama auth_2fa ipo
        import auth_2fa
        auth_2fa.futa_makosa(username)
    except Exception:
        pass
    return True, "Password mpya imewekwa. Sasa ingia kwenye kichupo cha Sign In."


# ----------------------------- Kiolesura (UI) ------------------------------
def onyesha_fomu():
    """Weka ndani ya kichupo cha 'Nimesahau password' kwenye dashboard."""
    if not barua_imewekwa():
        st.info("Huduma ya barua pepe bado haijawekwa. Wasiliana na msimamizi ili urejeshewe password.")
        return
    st.markdown("**Hatua 1:** weka barua pepe uliyotumia kujisajili, upate msimbo.")
    b1 = st.text_input("Barua pepe:", key="rej_barua_1")
    if st.button("Tuma msimbo", key="rej_tuma"):
        st.info(omba_msimbo(b1))
    st.markdown("**Hatua 2:** weka msimbo uliopokea na password mpya.")
    b2 = st.text_input("Barua pepe (ileile):", key="rej_barua_2")
    m = st.text_input("Msimbo wa tarakimu 6:", max_chars=6, key="rej_msimbo")
    p1 = st.text_input("Password mpya:", type="password", key="rej_p1")
    p2 = st.text_input("Rudia password mpya:", type="password", key="rej_p2")
    if st.button("Weka password mpya", type="primary", key="rej_weka"):
        ok, ujumbe = weka_password_jipya(b2, m, p1, p2)
        (st.success if ok else st.error)(ujumbe)
