"""tests/test_marekebisho_ya_ukaguzi.py - Kurekebisha makosa ya ukaguzi wa uaminifu bila kukagua tena (bila AI halisi)."""
import json
import os
import sys

KIINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIINI not in sys.path:
    sys.path.insert(0, KIINI)

import marekebisho_ya_ukaguzi as mu  # noqa: E402

CHANZO = ("On Friday morning, 21 December 2026, the port technician opened 18 water pumps near Lindi. "
          "He smiled warmly at the trainees and avoided cutting corners. The tank holds 300 meters of cable.")
TAFSIRI = ("Ijumaa asubuhi, 21 Desemba 2026, fundi wa bandari alifungua pampu 18 za maji karibu na Lindi. "
           "Alimwonyesha tabasamu changamfu kwa wafunzwa na akaepuka kufanya kazi kwa mkato. "
           "Tangi hubeba mita 300 za kebo.")


def tatizo(original, suggestion="", aina="sarufi", **ziada):
    s = TAFSIRI.find(original)
    return {"id": 0, "aina": aina, "ukali": "kati", "maelezo": "tatizo la majaribio", "original": original,
            "suggestion": suggestion, "start": s if s >= 0 else None, "end": s + len(original) if s >= 0 else None,
            "chanzo_kipande": "", "na": "ai", **ziada}


def test_pendekezo_salama_linatumika_bila_ai_na_sehemu_nyingine_hazigusiwi():
    x = tatizo("Alimwonyesha tabasamu changamfu kwa wafunzwa", "Aliwaonyesha tabasamu changamfu wafunzwa")
    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=None)
    assert "Aliwaonyesha tabasamu changamfu wafunzwa" in r["tafsiri_mpya"]
    assert r["ai_imetumika"] is False and r["mabadiliko"][0]["njia"] == "pendekezo"
    # sentensi nyingine zinabaki kama zilivyokuwa herufi kwa herufi
    assert r["tafsiri_mpya"].startswith("Ijumaa asubuhi, 21 Desemba 2026, fundi wa bandari alifungua pampu 18 za maji karibu na Lindi. ")
    assert r["tafsiri_mpya"].endswith("Tangi hubeba mita 300 za kebo.")
    assert not r["namba_zinatofautiana"]["zimepotea"] and not r["namba_zinatofautiana"]["zimeongezeka"]


def test_ai_inarekebisha_sentensi_husika_tu():
    x = tatizo("akaepuka kufanya kazi kwa mkato", "")
    simu = []

    def ai(mfumo, ujumbe):
        simu.append(json.loads(ujumbe))
        s = simu[-1]["items"][0]["sentence"]
        return json.dumps([{"id": 0, "sentence": s.replace("akaepuka kufanya kazi kwa mkato", "hakukiuka hatua muhimu")}])

    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=ai)
    assert len(simu) == 1 and simu[0]["items"][0]["sentence"].startswith("Alimwonyesha")
    assert "hakukiuka hatua muhimu" in r["tafsiri_mpya"] and r["ai_imetumika"]
    assert "Tangi hubeba mita 300 za kebo." in r["tafsiri_mpya"]


def test_ulinzi_unakataa_badiliko_linalobadilisha_namba():
    x = tatizo("alifungua pampu 18 za maji", "")
    ai = lambda m, u: json.dumps([{"id": 0, "sentence": "Ijumaa asubuhi, 21 Desemba 2026, fundi wa bandari alifungua pampu 81 za maji karibu na Lindi."}])
    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=ai)
    assert r["tafsiri_mpya"] == TAFSIRI
    assert r["hazikurekebishwa"] and "namba" in r["hazikurekebishwa"][0]["sababu"]


def test_ulinzi_unakataa_kuandika_upya_sentensi_nzima():
    x = tatizo("akaepuka kufanya kazi kwa mkato", "")
    ai = lambda m, u: json.dumps([{"id": 0, "sentence": "Mimi nimekula wali mwingi sana leo jioni nyumbani."}])
    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=ai)
    assert r["tafsiri_mpya"] == TAFSIRI and r["hazikurekebishwa"]


def test_tatizo_la_nambari_linaruhusu_kubadilisha_namba_kuelekea_chanzo():
    t = TAFSIRI.replace("pampu 18", "pampu 81")
    x = {"id": 0, "aina": "nambari", "ukali": "juu", "maelezo": "namba si sahihi", "original": "alifungua pampu 81 za maji",
         "suggestion": "alifungua pampu 18 za maji", "start": t.find("alifungua pampu 81 za maji"),
         "end": t.find("alifungua pampu 81 za maji") + len("alifungua pampu 81 za maji"), "chanzo_kipande": "", "na": "kanuni"}
    r = mu.rekebisha_kwa_matatizo(CHANZO, t, [x], ita_ai=None)
    assert "pampu 18 za maji" in r["tafsiri_mpya"] and not r["namba_zinatofautiana"]["zimepotea"]


def test_mapendekezo_mengi_na_sentensi_nyingi_yanatumika_bila_kuharibu_nafasi():
    x1 = tatizo("Alimwonyesha tabasamu changamfu kwa wafunzwa", "Aliwaonyesha tabasamu changamfu wafunzwa")
    x2 = tatizo("Tangi hubeba mita 300 za kebo", "Tangi linabeba mita 300 za kebo")
    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x2, x1], ita_ai=None)
    assert "Aliwaonyesha tabasamu" in r["tafsiri_mpya"] and "Tangi linabeba mita 300 za kebo." in r["tafsiri_mpya"]
    assert len(r["mabadiliko"]) == 2


def test_kipande_kisichopatikana_hakirekebishwi_na_kinaripotiwa():
    x = tatizo("kipande kisichokuwepo", "kingine")
    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=None)
    assert r["tafsiri_mpya"] == TAFSIRI and len(r["hazikurekebishwa"]) == 1


def test_sehemu_iliyoachwa_inapendekezwa_si_kuingizwa_kiotomatiki():
    x = {"id": 0, "aina": "kuacha", "ukali": "juu", "maelezo": "sentensi imeachwa", "original": "", "suggestion": "",
         "start": None, "end": None, "chanzo_kipande": "He smiled warmly at the trainees.", "na": "ai"}
    ai = lambda m, u: json.dumps([{"id": 0, "text": "Alitabasamu kwa uchangamfu kwa wafunzwa."}])
    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=ai)
    assert r["tafsiri_mpya"] == TAFSIRI
    assert r["sehemu_zilizoachwa"] == [{"chanzo": "He smiled warmly at the trainees.", "pendekezo": "Alitabasamu kwa uchangamfu kwa wafunzwa."}]


def test_ai_ikishindwa_hakuna_uharibifu():
    x = tatizo("akaepuka kufanya kazi kwa mkato", "")

    def ai(m, u):
        raise RuntimeError("mtandao")

    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=ai)
    assert r["tafsiri_mpya"] == TAFSIRI and r["hazikurekebishwa"]


def test_pendekezo_lisilo_salama_halitumiki_bila_ai():
    x = tatizo("alifungua pampu 18 za maji", "alifunga bomba moja tu")          # haifanani na asili
    r = mu.rekebisha_kwa_matatizo(CHANZO, TAFSIRI, [x], ita_ai=None)
    assert r["tafsiri_mpya"] == TAFSIRI and r["hazikurekebishwa"]
