
"""
rejesha_password.py (toleo 2): "Nimesahau nenosiri" kwa wateja wa dashboard, kupitia barua pepe.

Inafanya kazi na database.py na db_conn.py ulivyo (Neon/Postgres au SQLite); hubadilishi
chochote ndani ya database.py. Inaongeza yenyewe: safu `barua` kwenye jedwali `watumiaji`,
jedwali `rejesha_password` na jedwali `maombi_ya_rejesha`.

Mtiririko:
  1. Mteja anaweka barua pepe yake, anapokea msimbo wa tarakimu 6 (unaisha dakika 15).
  2. Anaweka msimbo + nenosiri jipya. Msimbo unatumika mara moja tu.
  Authenticator (2FA) HAIONDOLEWI: baada ya kurejesha nenosiri, bado anahitaji msimbo wa Authenticator.

MABORESHO YA TOLEO HILI:
  - Kutuma barua: ikikatika kwenye port moja (SMTPServerDisconnected), inajaribu port nyingine
    (465 <-> 587) yenyewe. Inasaidia SMTP_LOGIN tofauti na anwani ya mtumaji (Brevo, Resend, n.k.).
  - Kutuma kukishindwa, msimbo na hesabu ya maombi vinafutwa ili mteja asifungiwe bure.
  - Utafutaji wa barua hauangalii herufi kubwa/ndogo (LOWER).
  - Wateja wa zamani wasio na barua: onyesha_weka_barua(username) ya kuiweka baada ya kuingia.
  - Kusubiri sekunde 60 kabla ya kuomba msimbo tena (UI).
  - jaribu_smtp(): kwa admin kupima SMTP bila kutumia akaunti yoyote.
  - Lugha: "nenosiri" badala ya "password" kwenye fomu.

USALAMA:
- Akaunti ya admin HAIWEZI kurejeshwa kwa njia hii (hadhi 'admin' imeondolewa).
- Ujumbe ni uleule iwe barua pepe ipo au haipo.
- Maombi ya msimbo: mara 3 kwa dakika 15 kwa kila barua pepe. Majaribio ya msimbo: 5.
- Msimbo unahifadhiwa kama bcrypt hash, si maandishi wazi.

Secrets zinazotumika:
  BREVO_API_KEY          (inapendekezwa) ufunguo wa Brevo API; ukiwepo, barua hutumwa kwa HTTPS, si SMTP
  EMAIL_SENDER_USER      anwani ya mtumaji (lazima iwe imethibitishwa Brevo kama unatumia API)
  EMAIL_SENDER_PASSWORD  App Password ya Gmail au SMTP key ya Brevo/Resend
  SMTP_SERVER            chaguo-msingi smtp.gmail.com
  SMTP_PORT              chaguo-msingi 587 (465 inapendekezwa kwa Gmail kwenye Streamlit Cloud)
  SMTP_LOGIN             (chaguo) jina la kuingia kama ni tofauti na EMAIL_SENDER_USER
"""
import re
import secrets as _sec
import smtplib
import ssl
import time
from email.message import EmailMessage

import requests
import streamlit as st

import database
import db_conn

MUDA_WA_MSIMBO_SEK = 15 * 60
KIKOMO_CHA_MAOMBI = 3
KIKOMO_CHA_MAJARIBIO = 5
SEKUNDE_ZA_KUSUBIRI = 60
_BARUA_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_UJUMBE_JUMLA = ("Kama barua pepe hii imesajiliwa, tumetuma msimbo wa tarakimu 6 "
                 "(unaisha baada ya dakika 15). Angalia pia folda ya Spam na Promotions.")
_UJUMBE_MBAYA = "Msimbo si sahihi au umeisha muda. Omba msimbo mpya."
_IMEANZISHWA = {"ndiyo": False}


def _siri(jina, default=""):
    try:
        v = st.secrets.get(jina, default)
    except Exception:
        v = default
    return str(v if v is not None else default).strip()


def barua_imewekwa():
    return bool(_siri("EMAIL_SENDER_USER") and
                (_siri("EMAIL_SENDER_PASSWORD") or _siri("BREVO_API_KEY")))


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
        return "Andika barua pepe sahihi (utaitumia kurejesha nenosiri ukisahau)."
    conn = database.pata_muunganisho_wa_chuma()
    try:
        r = conn.execute("SELECT username FROM watumiaji WHERE LOWER(barua) = ?", (b,)).fetchone()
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
        print(f"[rejesha] weka_barua imeshindwa: {type(e).__name__}", flush=True)
        return False, "Imeshindikana kuhifadhi barua pepe."
    finally:
        conn.close()


def ana_barua(username):
    """True kama mteja tayari ana barua pepe iliyohifadhiwa."""
    anzisha()
    conn = database.pata_muunganisho_wa_chuma()
    try:
        r = conn.execute("SELECT barua FROM watumiaji WHERE username = ?",
                         (database._safisha_jina(username),)).fetchone()
    finally:
        conn.close()
    return bool(r and r[0] and str(r[0]).strip())


def onyesha_weka_barua(username):
    """Kwa wateja wa zamani wasio na barua pepe. Iite baada ya mteja kuingia (Sign In):

        import rejesha_password
        rejesha_password.onyesha_weka_barua(st.session_state["username"])

    Haionyeshi chochote kama mteja tayari ana barua pepe.
    """
    try:
        if ana_barua(username):
            return
    except Exception as e:
        print(f"[rejesha] ana_barua imeshindwa: {type(e).__name__}", flush=True)
        return
    with st.expander("⚠️ Weka barua pepe ya kurejesha nenosiri", expanded=True):
        st.caption("Akaunti yako haina barua pepe. Iweke sasa ili uweze kurejesha nenosiri ukilisahau.")
        b = st.text_input("Barua pepe yako:", key="rej_weka_barua_pembejeo")
        if st.button("Hifadhi barua pepe", key="rej_weka_barua_kitufe"):
            ok, ujumbe = weka_barua(username, b)
            if ok:
                st.success(ujumbe)
            else:
                st.error(ujumbe)


# ----------------------------- Kutuma barua --------------------------------
def _jaribu_kutuma(seva, port, login, nenosiri, m):
    """Jaribio moja la kutuma kupitia port moja."""
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(seva, port, timeout=20, context=ctx) as s:
            s.login(login, nenosiri)
            s.send_message(m)
    else:
        with smtplib.SMTP(seva, port, timeout=20) as s:
            s.ehlo()
            s.starttls(context=ctx)
            s.ehlo()
            s.login(login, nenosiri)
            s.send_message(m)


def _tuma_kwa_brevo(kwa, msimbo):
    """Hutuma kupitia Brevo HTTPS API (port 443), bila SMTP."""
    r = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": _siri("BREVO_API_KEY"),
                 "accept": "application/json",
                 "content-type": "application/json"},
        json={
            "sender": {"name": "Ourworthlinks Business", "email": _siri("EMAIL_SENDER_USER")},
            "to": [{"email": kwa}],
            "subject": "Msimbo wa kurejesha nenosiri",
            "textContent": (f"Msimbo wako wa kurejesha nenosiri ni: {msimbo}\n\n"
                            "Unaisha baada ya dakika 15. Kama hukuomba wewe, puuza ujumbe huu; "
                            "akaunti yako iko salama."),
        },
        timeout=20,
    )
    if r.status_code >= 300:
        raise RuntimeError(f"Brevo {r.status_code}: {r.text[:150]}")
    print("[rejesha] barua imetumwa kupitia Brevo API", flush=True)


def _tuma_barua(kwa, msimbo):
    """Hutuma barua. Kama BREVO_API_KEY ipo, hutumia Brevo API; vinginevyo SMTP.
    SMTP ikikatika, hujaribu port nyingine (465 <-> 587).
    Makosa ya kuingia (nenosiri) au ya mpokeaji hayajaribiwi tena; yanarushwa moja kwa moja."""
    if _siri("BREVO_API_KEY"):
        return _tuma_kwa_brevo(kwa, msimbo)
    mtumaji = _siri("EMAIL_SENDER_USER")
    login = _siri("SMTP_LOGIN") or mtumaji
    nenosiri = _siri("EMAIL_SENDER_PASSWORD").replace(" ", "")
    seva = _siri("SMTP_SERVER", "smtp.gmail.com") or "smtp.gmail.com"
    try:
        port = int(_siri("SMTP_PORT", "587") or 587)
    except ValueError:
        port = 587

    m = EmailMessage()
    m["From"] = f"Ourworthlinks Business <{mtumaji}>"
    m["To"] = kwa
    m["Subject"] = "Msimbo wa kurejesha nenosiri"
    m.set_content(
        f"Msimbo wako wa kurejesha nenosiri ni: {msimbo}\n\n"
        "Unaisha baada ya dakika 15. Kama hukuomba wewe, puuza ujumbe huu; akaunti yako iko salama.")

    bandari = [port] + [p for p in (465, 587) if p != port]
    kosa_la_mwisho = None
    for p in bandari:
        try:
            _jaribu_kutuma(seva, p, login, nenosiri, m)
            print(f"[rejesha] barua imetumwa kupitia {seva}:{p}", flush=True)
            return
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError,
                ConnectionError, TimeoutError, ssl.SSLError) as e:
            kosa_la_mwisho = e
            print(f"[rejesha] {seva}:{p} imekatika ({type(e).__name__}); najaribu port nyingine", flush=True)
    raise kosa_la_mwisho


def jaribu_smtp():
    """Kwa admin: hupima muunganisho na kuingia kwenye SMTP bila kutuma barua.
    Hurudisha (imefanikiwa, ujumbe). Mfano kwenye admin.py:

        ok, ujumbe = rejesha_password.jaribu_smtp()
        (st.success if ok else st.error)(ujumbe)
    """
    if not barua_imewekwa():
        return False, "EMAIL_SENDER_USER na (EMAIL_SENDER_PASSWORD au BREVO_API_KEY) hazijawekwa kwenye Secrets."
    if _siri("BREVO_API_KEY"):
        try:
            r = requests.get("https://api.brevo.com/v3/account",
                             headers={"api-key": _siri("BREVO_API_KEY"), "accept": "application/json"},
                             timeout=20)
            if r.status_code == 200:
                return True, "Brevo API key ni sahihi."
            return False, f"Brevo {r.status_code}: {r.text[:120]}"
        except Exception as e:
            return False, f"Brevo imeshindwa: {type(e).__name__}: {str(e)[:100]}"
    mtumaji = _siri("EMAIL_SENDER_USER")
    login = _siri("SMTP_LOGIN") or mtumaji
    nenosiri = _siri("EMAIL_SENDER_PASSWORD").replace(" ", "")
    seva = _siri("SMTP_SERVER", "smtp.gmail.com") or "smtp.gmail.com"
    try:
        port = int(_siri("SMTP_PORT", "587") or 587)
    except ValueError:
        port = 587
    ctx = ssl.create_default_context()
    matokeo = []
    for p in [port] + [x for x in (465, 587) if x != port]:
        try:
            if p == 465:
                with smtplib.SMTP_SSL(seva, p, timeout=20, context=ctx) as s:
                    s.login(login, nenosiri)
            else:
                with smtplib.SMTP(seva, p, timeout=20) as s:
                    s.ehlo()
                    s.starttls(context=ctx)
                    s.ehlo()
                    s.login(login, nenosiri)
            matokeo.append(f"{seva}:{p} imefanya kazi")
            return True, "; ".join(matokeo)
        except smtplib.SMTPAuthenticationError:
            return False, f"{seva}:{p} imefika lakini kuingia kumekataliwa (angalia nenosiri/login)."
        except Exception as e:
            matokeo.append(f"{seva}:{p} {type(e).__name__}: {str(e)[:80]}")
    return False, "; ".join(matokeo)


# ----------------------------- Kurejesha -----------------------------------
def _futa_msimbo_ulioshindwa(username, b, wakati):
    """Kutuma kumeshindwa: ondoa msimbo na hesabu ya ombi ili mteja asifungiwe bure."""
    conn = database.pata_muunganisho_wa_chuma()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM rejesha_password WHERE username = ?", (username,))
        cur.execute("DELETE FROM maombi_ya_rejesha WHERE kitambulisho = ? AND wakati = ?", (b, wakati))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"[rejesha] kusafisha msimbo ulioshindwa kumeshindikana: {type(e).__name__}", flush=True)
    finally:
        conn.close()


def omba_msimbo(barua):
    """Hutuma msimbo. Hurudisha ujumbe wa jumla daima (haidhihirishi kama barua ipo)."""
    anzisha()
    b = _safisha_barua(barua)
    if not _BARUA_RE.match(b):
        print("[rejesha] barua pepe batili; hakuna msimbo uliotumwa", flush=True)
        return _UJUMBE_JUMLA
    if not barua_imewekwa():
        print("[rejesha] EMAIL_SENDER_USER na (EMAIL_SENDER_PASSWORD au BREVO_API_KEY) hazijawekwa; hakuna msimbo uliotumwa", flush=True)
        return _UJUMBE_JUMLA
    msimbo = None
    jina = None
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
        cur.execute("SELECT username FROM watumiaji WHERE LOWER(barua) = ? AND hadhi != 'admin'", (b,))
        r = cur.fetchone()
        if r:
            jina = r[0]
            msimbo = f"{_sec.randbelow(10 ** 6):06d}"
            cur.execute("DELETE FROM rejesha_password WHERE username = ?", (jina,))
            cur.execute("INSERT INTO rejesha_password (username, msimbo_hash, mwisho, majaribio) "
                        "VALUES (?, ?, ?, 0)",
                        (jina, database._tengeneza_hash(msimbo), sasa + MUDA_WA_MSIMBO_SEK))
        else:
            print("[rejesha] hakuna akaunti (isiyo ya admin) yenye barua hii; hakuna msimbo uliotumwa. "
                  "Akaunti zilizosajiliwa kabla ya kipengele hiki hazina barua pepe.", flush=True)
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"[rejesha] omba_msimbo imeshindwa: {type(e).__name__}", flush=True)
        return _UJUMBE_JUMLA
    finally:
        conn.close()
    if msimbo:
        try:
            _tuma_barua(b, msimbo)
        except Exception as e:
            print(f"[rejesha] kutuma barua kumeshindwa: {type(e).__name__}: {str(e)[:150]}", flush=True)
            _futa_msimbo_ulioshindwa(jina, b, sasa)
    return _UJUMBE_JUMLA


def weka_password_jipya(barua, msimbo, password, password2):
    """Hurudisha (imefanikiwa, ujumbe)."""
    anzisha()
    b = _safisha_barua(barua)
    p = str(password or "").strip()
    if p != str(password2 or "").strip():
        return False, "Nenosiri mbili hazilingani."
    if len(p) < 8:
        return False, "Nenosiri liwe na angalau herufi 8."
    sasa = int(time.time())
    conn = database.pata_muunganisho_wa_chuma()
    try:
        cur = conn.cursor()
        cur.execute("SELECT username FROM watumiaji WHERE LOWER(barua) = ? AND hadhi != 'admin'", (b,))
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
        kosa = database.thibitisha_data_ya_usajili(username, p)  # sheria za username/nenosiri
        if kosa:
            return False, kosa
        cur.execute("UPDATE watumiaji SET password_hash = ? WHERE username = ?",
                    (database._tengeneza_hash(p), username))
        cur.execute("DELETE FROM rejesha_password WHERE username = ?", (username,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"[rejesha] weka_password_jipya imeshindwa: {type(e).__name__}", flush=True)
        return False, "Imeshindikana. Jaribu tena baadaye."
    finally:
        conn.close()
    try:  # futa kufungiwa kwa majaribio ya awali, kama auth_2fa ipo
        import auth_2fa
        auth_2fa.futa_makosa(username)
    except Exception:
        pass
    return True, "Nenosiri jipya limewekwa. Sasa ingia kwenye kichupo cha Sign In."


# ----------------------------- Kiolesura (UI) ------------------------------
def onyesha_fomu():
    """Weka ndani ya kichupo cha 'Nimesahau password' kwenye dashboard."""
    if not barua_imewekwa():
        st.info("Huduma ya barua pepe bado haijawekwa. Wasiliana na msimamizi ili urejeshewe nenosiri.")
        return

    st.markdown("**Hatua 1:** weka barua pepe uliyotumia kujisajili, upate msimbo.")
    b1 = st.text_input("Barua pepe:", key="rej_barua_1")
    if st.button("Tuma msimbo", key="rej_tuma"):
        sasa = time.time()
        mwisho = st.session_state.get("rej_mwisho_kutuma", 0.0)
        baki = int(SEKUNDE_ZA_KUSUBIRI - (sasa - mwisho))
        if baki > 0:
            st.warning(f"Subiri sekunde {baki} kabla ya kuomba msimbo tena.")
        else:
            st.session_state["rej_mwisho_kutuma"] = sasa
            with st.spinner("Inatuma msimbo..."):
                ujumbe = omba_msimbo(b1)
            st.info(ujumbe)

    st.markdown("**Hatua 2:** weka msimbo uliopokea na nenosiri jipya.")
    # Jaza barua pepe ya Hatua 2 kutoka Hatua 1 kama bado ni tupu
    if b1 and not st.session_state.get("rej_barua_2"):
        st.session_state["rej_barua_2"] = b1
    b2 = st.text_input("Barua pepe (ileile):", key="rej_barua_2")
    m = st.text_input("Msimbo wa tarakimu 6:", max_chars=6, key="rej_msimbo")
    p1 = st.text_input("Nenosiri jipya:", type="password", key="rej_p1")
    st.caption("Nenosiri liwe na angalau herufi 8.")
    p2 = st.text_input("Rudia nenosiri jipya:", type="password", key="rej_p2")
    if st.button("Weka nenosiri jipya", type="primary", key="rej_weka"):
        ok, ujumbe = weka_password_jipya(b2, m, p1, p2)
        (st.success if ok else st.error)(ujumbe)
