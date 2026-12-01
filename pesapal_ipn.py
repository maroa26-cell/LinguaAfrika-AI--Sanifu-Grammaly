"""
pesapal_ipn.py: kipokezi cha IPN (Instant Payment Notification) ya Pesapal, kwa seva ya Render.

URL ya kusajili kwa Pesapal:  https://JINA-LA-SEVA.onrender.com/pesapal/ipn
Inakubali GET (vigezo kwenye anwani) na POST (JSON), kwa hiyo inafanya kazi bila kujali
ulisajili aina gani.

USALAMA: data iliyotumwa kwenye IPN HAIAMINIKI. Tunachukua OrderTrackingId tu, kisha tunauliza
Pesapal yenyewe hali halisi (GetTransactionStatus), na namba ya agizo, kiasi na sarafu vyote
vinatoka kwenye jibu la Pesapal, si kwenye ombi lililoingia. Malipo yanaongezwa mara moja tu
(database.pandisha_hadhi_ya_mteja_kiotomatiki inalinda dhidi ya kurudiwa).

Render environment variables zinazohitajika:
  DATABASE_URL, PESAPAL_CONSUMER_KEY, PESAPAL_CONSUMER_SECRET, PESAPAL_ENV (sandbox au live)
requirements-api.txt iwe na: psycopg2-binary (au psycopg), bcrypt, requests.
"""
import re

from flask import Blueprint, jsonify, request

ipn_bp = Blueprint("pesapal_ipn", __name__)
_KITAMBULISHO = re.compile(r"^[A-Za-z0-9_\-]{8,100}$")


def _jibu(tracking, ref, aina, status):
    return jsonify({
        "orderNotificationType": aina or "IPNCHANGE",
        "orderTrackingId": tracking,
        "orderMerchantReference": ref,
        "status": status,
    }), status


@ipn_bp.route("/pesapal/ipn", methods=["GET", "POST"])
def pesapal_ipn():
    data = {}
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
    tracking = str(data.get("OrderTrackingId") or request.args.get("OrderTrackingId") or "").strip()
    ref = str(data.get("OrderMerchantReference") or request.args.get("OrderMerchantReference") or "").strip()
    aina = str(data.get("OrderNotificationType") or request.args.get("OrderNotificationType") or "IPNCHANGE").strip()

    if not _KITAMBULISHO.match(tracking) or (ref and not _KITAMBULISHO.match(ref)):
        print("[ipn] ombi lenye kitambulisho batili limekataliwa", flush=True)
        return _jibu(tracking[:100], ref[:100], aina[:30], 400)

    try:
        import database
        import pesapal_core
    except Exception as e:
        print(f"[ipn] imeshindwa kupakia database/pesapal_core: {type(e).__name__}: {e}", flush=True)
        return _jibu(tracking, ref, aina, 500)

    try:
        # Epuka simu zisizo za lazima kwa Pesapal: shughulikia maagizo tunayoyajua tu (kinga dhidi ya maombi ya bandia)
        conn = database.pata_muunganisho_wa_chuma()
        try:
            r = conn.execute(
                "SELECT 1 FROM malipo_trans WHERE tracking_id = ? OR merchant_ref = ?", (tracking, ref or "-")
            ).fetchone()
        finally:
            conn.close()
        if not r:
            print(f"[ipn] agizo lisilojulikana ({tracking}); limepuuzwa", flush=True)
            return _jibu(tracking, ref, aina, 200)

        hali = pesapal_core.angalia_hali_ya_malipo(tracking)
        desc = str(hali.get("status_desc") or "UNKNOWN").upper()
        if desc.startswith("ERROR") or desc == "UNKNOWN":
            print(f"[ipn] uthibitisho umeshindwa ({desc}); Pesapal ijaribu tena", flush=True)
            return _jibu(tracking, ref, aina, 500)

        if desc == "COMPLETED":
            tokeo = database.pandisha_hadhi_ya_mteja_kiotomatiki(
                tracking, desc,
                merchant_reference=hali.get("reference", ""),
                kiasi=hali.get("amount", 0.0),
                sarafu=hali.get("currency", ""),
                confirmation_code=hali.get("confirmation_code", ""),
                payment_method=hali.get("payment_method", ""),
                tarehe_malipo=hali.get("created_date", ""),
            )
            print(f"[ipn] {tracking} -> {tokeo}", flush=True)
            if tokeo == "error":
                return _jibu(tracking, ref, aina, 500)
        elif desc == "REVERSED":
            print(f"[ipn] ONYO: malipo {tracking} yamerudishwa (REVERSED). Hakiki mwenyewe.", flush=True)
        else:
            print(f"[ipn] {tracking} hali: {desc}", flush=True)
        return _jibu(tracking, ref, aina, 200)
    except Exception as e:
        print(f"[ipn] hitilafu: {type(e).__name__}: {e}", flush=True)
        return _jibu(tracking, ref, aina, 500)
