import os
import re
import time
import uuid

import requests

try:  # Streamlit haihitajiki kwenye seva ya Render (IPN)
    import streamlit as st
except Exception:
    st = None

# ====================================================================== #
#  PESAPAL API 3.0
# ====================================================================== #
#  Live:    https://pay.pesapal.com/v3
#  Sandbox: https://cybqa.pesapal.com/pesapalv3
#  Funguo (Consumer Key/Secret) lazima zilingane na mazingira (live au sandbox).
MISINGI_YA_PESAPAL = {
    "sandbox": "https://cybqa.pesapal.com/pesapalv3",
    "live": "https://pay.pesapal.com/v3",
}


def _secret(key, default=""):
    """Soma thamani kutoka environment variable (Render) kwanza, kisha Streamlit Secrets.
    Haivunjiki kama Streamlit au secrets hazipo."""
    v = os.environ.get(key)
    if v is not None and str(v).strip():
        return str(v).strip()
    if st is None:
        return default
    try:
        return str(st.secrets.get(key, default)).strip()
    except Exception:
        return default


def _mazingira():
    """'sandbox' (chaguo-msingi) au 'live', kutoka Secrets au environment."""
    thamani = (_secret("PESAPAL_ENV") or os.environ.get("PESAPAL_ENV") or "").strip().lower()
    if thamani not in MISINGI_YA_PESAPAL:
        if thamani:
            print(f"[pesapal] PESAPAL_ENV='{thamani}' si sahihi; inatumika 'sandbox'.")
        return "sandbox"
    return thamani


PESAPAL_ENV = _mazingira()
PESAPAL_BASE = MISINGI_YA_PESAPAL[PESAPAL_ENV]
AUTH_URL = f"{PESAPAL_BASE}/api/Auth/RequestToken"
ORDER_URL = f"{PESAPAL_BASE}/api/Transactions/SubmitOrderRequest"
STATUS_URL = f"{PESAPAL_BASE}/api/Transactions/GetTransactionStatus"

# URL ya app yako na IPN id: LAZIMA zisomwe kutoka Secrets (APP_URL, PESAPAL_IPN_ID).
APP_URL = _secret("APP_URL").rstrip("/")
IPN_ID = _secret("PESAPAL_IPN_ID")

if not APP_URL or not IPN_ID:
    print("[pesapal] usanidi haujakamilika: weka APP_URL na PESAPAL_IPN_ID kwenye Secrets.")


def _tsh_kutoka_pricing_imewashwa():
    """Kimezimwa kwa chaguo-msingi (bei ya Tsh = USD x 2600, kama awali). Washa kwa Secret TSH_KUTOKA_PRICING = "1"."""
    v = (_secret("TSH_KUTOKA_PRICING") or os.environ.get("TSH_KUTOKA_PRICING") or "").strip().lower()
    return v in ("1", "true", "yes", "ndiyo")


def kiasi_cha_tsh_kwa_usd(kiasi_usd):
    """Kiasi cha kulipa kwa Tsh kwa bei ya USD.
    - Chaguo-msingi: USD x 2600 (tabia ya awali, haijabadilika).
    - TSH_KUTOKA_PRICING = "1": pricing.bei_ya_tsh (kiwango cha dola cha siku x 1.02, juu hadi Tsh 50).
    Hitilafu yoyote ya pricing inarudi kwenye 2600 ili malipo yasivunjike."""
    if _tsh_kutoka_pricing_imewashwa():
        try:
            import pricing
            return float(pricing.bei_ya_tsh(kiasi_usd))
        except Exception as e:
            print(f"[pesapal] pricing imeshindwa ({type(e).__name__}); natumia 2600.")
    return float(kiasi_usd) * 2600.00


def _pata_funguo():
    """Soma Consumer Key/Secret kutoka Streamlit Secrets."""
    return _secret("PESAPAL_CONSUMER_KEY"), _secret("PESAPAL_CONSUMER_SECRET")


def _pata_token():
    """Pata bearer token kutoka Pesapal. Hurejesha (token, error)."""
    consumer_key, consumer_secret = _pata_funguo()
    if not consumer_key or not consumer_secret:
        return None, "Missing_Secrets"

    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    payload = {"consumer_key": consumer_key, "consumer_secret": consumer_secret}
    try:
        resp = requests.post(AUTH_URL, headers=headers, json=payload, timeout=20.0)
    except Exception as e:
        print(f"[pesapal] auth exception: {e}")
        return None, "System_Exception"

    if resp.status_code != 200:
        print(f"[pesapal] auth failed {resp.status_code}: {resp.text[:300]}")
        return None, f"Auth_Failed_{resp.status_code}"
    try:
        data = resp.json()
    except Exception:
        return None, "Auth_JSON_Fail"

    token = data.get("token")
    if not token:
        # Pesapal hujibu 200 lakini bila token ikiwa funguo si sahihi au hazilingani na mazingira.
        # Tunaonyesha msimbo wa kosa lao (si siri) ili sababu halisi ionekane.
        kosa = data.get("error")
        msimbo = ""
        if isinstance(kosa, dict):
            msimbo = str(kosa.get("code") or kosa.get("error_type") or kosa.get("message") or "")
        elif kosa:
            msimbo = str(kosa)
        msimbo = re.sub(r"[^A-Za-z0-9_.-]", "_", msimbo)[:60]
        print(f"[pesapal] auth no token (mazingira={PESAPAL_ENV}, msingi={PESAPAL_BASE}, "
              f"urefu wa key={len(consumer_key)}, urefu wa secret={len(consumer_secret)}): {str(data)[:300]}")
        return None, f"Auth_No_Token_{msimbo}" if msimbo else "Auth_No_Token"
    return token, None


def anzisha_muamala_wa_pesapal(username, email, kiasi_usd=5.00, sarafu="TZS", simu=None, kiasi_halisi=None):
    """Hupeleka oda Pesapal na kurejesha redirect_url.

    kiasi_halisi (hiari, kwa TZS): kiasi cha Tsh kilichokwisha onyeshwa kwa mteja. Kikitolewa, ndicho kinachotozwa,
    ili kiasi kilichoonyeshwa na kilichotozwa kisitofautiane. Kisipotolewa, kinahesabiwa na kiasi_cha_tsh_kwa_usd().

    Kama kuna hitilafu, hurejesha APP_URL?error=... (ili UI iweze kuionyesha).
    """
    if not APP_URL or not IPN_ID:
        print("[pesapal] haiwezi kuanzisha malipo: APP_URL au PESAPAL_IPN_ID haipo kwenye Secrets.")
        return f"{APP_URL}?error=Missing_Config"

    # Pesapal: 'id' ni max herufi 50, hivyo tunaikata na kusafisha username.
    jina_safi = re.sub(r"[^a-z0-9]", "", str(username).lower())[:15] or "user"
    id_ya_muamala = f"owl-{int(time.time())}-{uuid.uuid4().hex[:8]}-{jina_safi}"[:50]

    # Badilisha sarafu / kiasi (viwango ni vya kukadiria; badilisha ukihitaji)
    sarafu_halisi = str(sarafu).upper().strip()
    if sarafu_halisi == "TZS":
        if kiasi_halisi is not None and float(kiasi_halisi) > 0:
            kiasi_cha_malipo = float(kiasi_halisi)
        else:
            kiasi_cha_malipo = kiasi_cha_tsh_kwa_usd(kiasi_usd)
    elif sarafu_halisi == "KES":
        kiasi_cha_malipo = float(kiasi_usd) * 130.00
    else:
        sarafu_halisi = "USD"
        kiasi_cha_malipo = float(kiasi_usd)
    kiasi_kilichozungushwa = round(kiasi_cha_malipo, 2)

    # 1) Pata token
    access_token, err = _pata_token()
    if err:
        return f"{APP_URL}?error={err}"

    # 2) Peleka oda
    nchi = "TZ" if sarafu_halisi == "TZS" else ("KE" if sarafu_halisi == "KES" else "US")
    # Pesapal inahitaji angalau email AU namba ya simu.
    if not email and not simu:
        return f"{APP_URL}?error=Missing_Email_Or_Phone"
    billing = {
        "country_code": nchi,
        "first_name": str(username) if len(str(username)) >= 2 else "Mteja",
        "last_name": "Business",
    }
    if email:
        billing["email_address"] = email
    if simu:  # namba halisi ya mteja (mf. 2557XXXXXXXX)
        billing["phone_number"] = str(simu)

    order_payload = {
        "id": id_ya_muamala,
        "currency": sarafu_halisi,
        "amount": kiasi_kilichozungushwa,
        "description": f"Ourworthlinks BUSINESS premium suite (base ${kiasi_usd} usd)"[:100],
        "callback_url": f"{APP_URL}/dashboard",
        "cancellation_url": f"{APP_URL}/dashboard",
        # Muhimu: mtoe mteja kwenye iframe ya Pesapal arudi kwenye app yako (dirisha kuu)
        "redirect_mode": "TOP_WINDOW",
        "notification_id": IPN_ID,
        "billing_address": billing,
    }
    headers_order = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}",
    }

    # Rekodi oda (mteja + kiasi) KABLA ya kwenda Pesapal, ili malipo yakirudi
    # tuweze kujua ni nani alilipa na kiasi gani kilitarajiwa.
    try:
        import database
        if not database.rekodi_oda_inasubiri(
            id_ya_muamala, str(username).strip().lower(), kiasi_kilichozungushwa, sarafu_halisi
        ):
            return f"{APP_URL}?error=Order_Record_Fail"
    except Exception as e:
        print(f"[pesapal] order record exception: {e}")
        return f"{APP_URL}?error=Order_Record_Fail"

    try:
        resp = requests.post(ORDER_URL, json=order_payload, headers=headers_order, timeout=20.0)
    except Exception as e:
        print(f"[pesapal] order exception: {e}")
        return f"{APP_URL}?error=System_Exception"

    if resp.status_code != 200:
        print(f"[pesapal] order failed {resp.status_code}: {resp.text[:500]}")
        return f"{APP_URL}?error=Order_Failed_{resp.status_code}"
    try:
        data = resp.json()
    except Exception:
        return f"{APP_URL}?error=Order_JSON_Fail"

    redirect_url = data.get("redirect_url")
    if not redirect_url:
        # Pesapal mara nyingine huweka hitilafu kwenye 'error'
        print(f"[pesapal] no redirect_url: {str(data)[:500]}")
        return f"{APP_URL}?error=Order_No_Redirect"

    # Hifadhi tracking id ili malipo yahakikiwe hata kama callback haikufika.
    tracking = data.get("order_tracking_id")
    if tracking:
        try:
            database.weka_tracking_id_ya_oda(id_ya_muamala, tracking)
        except Exception as e:
            print(f"[pesapal] save tracking id failed: {e}")
    return redirect_url


def angalia_hali_ya_malipo(order_tracking_id):
    """Hakiki hali HALISI ya malipo moja kwa moja na Pesapal.

    Hurejesha dict: {status_desc, amount, currency, reference, raw}.
    Tumia hii kabla ya kumpandisha mteja Premium - usiamini kigezo cha
    'status' kutoka kwenye URL pekee.
    """
    tokeo = {
        "status_desc": "UNKNOWN", "amount": 0.0, "currency": "", "reference": "",
        "payment_method": "", "confirmation_code": "", "created_date": "",
        "payment_account": "", "raw": None,
    }
    if not order_tracking_id:
        return tokeo

    access_token, err = _pata_token()
    if err:
        tokeo["status_desc"] = f"ERROR_{err}"
        return tokeo

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}",
    }
    try:
        resp = requests.get(
            STATUS_URL,
            params={"orderTrackingId": order_tracking_id},
            headers=headers,
            timeout=20.0,
        )
        data = resp.json()
    except Exception as e:
        print(f"[pesapal] status exception: {e}")
        tokeo["status_desc"] = "ERROR_System_Exception"
        return tokeo

    tokeo["status_desc"] = (data.get("payment_status_description") or "UNKNOWN").upper()
    tokeo["amount"] = float(data.get("amount", 0) or 0)
    tokeo["currency"] = data.get("currency", "")
    tokeo["reference"] = data.get("merchant_reference", "")
    tokeo["payment_method"] = data.get("payment_method") or ""
    tokeo["confirmation_code"] = data.get("confirmation_code") or ""
    tokeo["created_date"] = data.get("created_date") or ""
    tokeo["payment_account"] = data.get("payment_account") or ""
    tokeo["raw"] = data
    return tokeo


def sajili_ipn_url(url, aina="GET"):
    """Sajili URL ya IPN kwa Pesapal (mara moja kwa kila mazingira). Hurejesha (ipn_id, ujumbe_wa_kosa).
    aina = "GET" au "POST": njia ambayo Pesapal itatumia kuiita URL yako.
    Hakiki anwani ya RegisterIPN kwenye nyaraka za Pesapal ikiwa itabadilika."""
    aina = str(aina or "GET").upper()
    if aina not in ("GET", "POST"):
        return None, "Aina iwe GET au POST."
    url = str(url or "").strip()
    if not url.lower().startswith("https://"):
        return None, "URL ya IPN lazima ianze na https://"
    token, err = _pata_token()
    if err:
        return None, f"Imeshindikana kupata token ({err})."
    headers = {"Accept": "application/json", "Content-Type": "application/json",
               "Authorization": f"Bearer {token}"}
    try:
        resp = requests.post(f"{PESAPAL_BASE}/api/URLSetup/RegisterIPN", headers=headers,
                             json={"url": url, "ipn_notification_type": aina}, timeout=20.0)
        data = resp.json()
    except Exception as e:
        print(f"[pesapal] RegisterIPN exception: {e}")
        return None, "Imeshindikana kuwasiliana na Pesapal."
    ipn_id = data.get("ipn_id")
    if resp.status_code != 200 or not ipn_id:
        print(f"[pesapal] RegisterIPN failed {resp.status_code}: {str(data)[:300]}")
        return None, f"Pesapal imekataa usajili ({resp.status_code})."
    return ipn_id, None


def orodha_ya_ipn():
    """IPN zilizosajiliwa kwenye mazingira ya sasa. Hurejesha (orodha, ujumbe_wa_kosa)."""
    token, err = _pata_token()
    if err:
        return [], f"Imeshindikana kupata token ({err})."
    headers = {"Accept": "application/json", "Content-Type": "application/json",
               "Authorization": f"Bearer {token}"}
    try:
        resp = requests.get(f"{PESAPAL_BASE}/api/URLSetup/GetIpnList", headers=headers, timeout=20.0)
        data = resp.json()
    except Exception as e:
        print(f"[pesapal] GetIpnList exception: {e}")
        return [], "Imeshindikana kuwasiliana na Pesapal."
    if resp.status_code != 200 or not isinstance(data, list):
        return [], f"Pesapal imejibu {resp.status_code}."
    return data, None


def generate_stripe_global_checkout(username, client_package="code_auditor_license", dynamic_cost=49.00):
    """GLOBAL CREDIT CARD PIPELINE (placeholder).

    TAHADHARI: bado inarejesha kiungo cha mfano. Ili ifanye kazi halisi,
    tengeneza Stripe Checkout Session upande wa seva.
    """
    base_stripe_vault_link = "https://stripe.com"
    query = f"?package={client_package}&user={str(username).lower()}&amount={dynamic_cost}&currency=usd"
    return f"{base_stripe_vault_link}{query}"
