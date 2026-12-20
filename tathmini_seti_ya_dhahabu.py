"""tathmini_seti_ya_dhahabu.py - Tathmini ya tafsiri HALISI ya AI dhidi ya seti ya dhahabu (inahitaji funguo za API).

Haiendeshwi na majaribio ya kawaida wala CI ya kila 'push' (inagharimu na inategemea mtandao).
Endesha mwenyewe, au kwa mkono kupitia GitHub Actions (workflow_dispatch) kukiwa na secrets.

    python tathmini_seti_ya_dhahabu.py --kikomo 40                # visa 40 vya kwanza
    python tathmini_seti_ya_dhahabu.py --kundi namba --kundi mkataba
    python tathmini_seti_ya_dhahabu.py --bandia                   # jaribu hati yenyewe bila AI (tafsiri = marejeleo)

Vipimo kwa kila kisa (vinavyoweza kuthibitishwa bila mhakiki):
  namba_sawa   namba zote za chanzo zipo kwenye tafsiri, hakuna za ziada
  lazima_sawa  maneno ya 'lazima' yapo
  epuka_sawa   maneno ya 'epuka' hayapo
  makosa_sarufi idadi ya makosa ambayo Sarufi inaona kwenye tafsiri (chini ni bora)
  ufanano      ufanano wa herufi na marejeleo (0-1); ni kiashiria tu, tafsiri sahihi inaweza kutofautiana
Matokeo yanaandikwa kwenye ripoti_tathmini.json. Hati inashindwa (exit 1) kama kiwango cha namba sahihi ni chini ya --upeo-namba.
"""
import argparse
import difflib
import json
import os
import sys
import time

KIINI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KIINI)
NJIA_YA_SETI = os.path.join(KIINI, "tests", "data", "seti_ya_dhahabu_tafsiri.json")


def pakia_seti(njia=NJIA_YA_SETI):
    with open(njia, encoding="utf-8") as f:
        return json.load(f)["visa"]


def alama_ya_kisa(kisa, tafsiri, sarufi=None):
    """Hurudisha dict ya vipimo kwa tafsiri moja."""
    import kanuni_za_jamii as kj
    t = (tafsiri or "").strip()
    nb = kj.namba_zilizotofautiana(kisa["en"], t)
    chini = t.lower()
    out = {
        "id": kisa["id"], "kundi": kisa["kundi"],
        "namba_sawa": not nb["zimepotea"] and not nb["zimeongezeka"],
        "lazima_sawa": all(x.lower() in chini for x in kisa.get("lazima", [])),
        "epuka_sawa": all(x.lower() not in chini for x in kisa.get("epuka", [])),
        "ufanano": round(difflib.SequenceMatcher(None, t.lower(), kisa["sw"].lower()).ratio(), 3),
        "tafsiri": t,
    }
    if sarufi is not None:
        try:
            out["makosa_sarufi"] = int(sarufi.kagua_sentensi_nzima(t).get("idadi_ya_makosa", 0))
        except Exception:
            out["makosa_sarufi"] = None
    return out


def muhtasari(matokeo):
    """Muhtasari kwa kundi na jumla: asilimia ya namba/lazima/epuka sahihi na wastani wa ufanano."""
    def kwa(sehemu):
        n = len(sehemu)
        if not n:
            return {"idadi": 0}
        asilimia = lambda k: round(100 * sum(1 for x in sehemu if x[k]) / n, 1)
        makosa = [x["makosa_sarufi"] for x in sehemu if x.get("makosa_sarufi") is not None]
        return {"idadi": n, "namba_sawa_%": asilimia("namba_sawa"), "lazima_sawa_%": asilimia("lazima_sawa"),
                "epuka_sawa_%": asilimia("epuka_sawa"), "ufanano_wastani": round(sum(x["ufanano"] for x in sehemu) / n, 3),
                "makosa_sarufi_wastani": round(sum(makosa) / len(makosa), 2) if makosa else None}
    viundo = sorted({x["kundi"] for x in matokeo})
    return {"jumla": kwa(matokeo), "kwa_kundi": {k: kwa([x for x in matokeo if x["kundi"] == k]) for k in viundo}}


def _muktadha_wa(kundi, chaguo):
    if chaguo != "otomatiki":
        return chaguo
    if kundi == "mkataba":
        try:                                  # tafsiri_hati husajili "Mkataba wa kisheria" inapopakiwa
            import tafsiri_hati
            return tafsiri_hati.JINA_LA_MUKTADHA
        except Exception:
            return "Kisheria"
    return {"afya": "Kitiba", "kilimo": "Kilimo", "elimu": "Kielimu", "biashara": "Kibiashara"}.get(kundi, "Kawaida")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kikomo", type=int, default=0, help="idadi ya visa vya kuendesha (0 = vyote)")
    ap.add_argument("--kundi", action="append", help="kundi la kuchagua (linaweza kurudiwa)")
    ap.add_argument("--muktadha", default="otomatiki", help="rejista ya tafsiri; 'otomatiki' huchagua kwa kundi")
    ap.add_argument("--ripoti", default=os.path.join(KIINI, "ripoti_tathmini.json"))
    ap.add_argument("--upeo-namba", type=float, default=95.0, help="kiwango cha chini cha namba sahihi (%%) ili kufaulu")
    ap.add_argument("--bandia", action="store_true", help="jaribu hati bila AI: tafsiri = marejeleo")
    a = ap.parse_args(argv)

    visa = pakia_seti()
    if a.kundi:
        visa = [v for v in visa if v["kundi"] in a.kundi]
    if a.kikomo:
        visa = visa[:a.kikomo]
    if not visa:
        print("Hakuna visa vilivyochaguliwa.")
        return 2

    import kanuni_ya_sarufi as ks
    sarufi = ks.KanuniZaSarufiKiswahili()
    ubongo = None
    if not a.bandia:
        import cerebral_cortex as cc          # inahitaji GEMINI_API_KEY (au mtoa huduma mwingine) kwenye mazingira
        ubongo = cc.CerebralCortex()

    matokeo = []
    for i, v in enumerate(visa, 1):
        t0 = time.time()
        try:
            tafsiri = v["sw"] if a.bandia else ubongo.chakata_tafsiri_kamili(
                v["en"], "Kiingereza", "Kiswahili", _muktadha_wa(v["kundi"], a.muktadha))["tafsiri"]
        except Exception as e:
            tafsiri = ""
            print(f"  [{v['id']}] imeshindwa: {type(e).__name__}: {str(e)[:100]}")
        r = alama_ya_kisa(v, tafsiri, sarufi)
        r["sekunde"] = round(time.time() - t0, 1)
        matokeo.append(r)
        hali = "OK " if r["namba_sawa"] and r["lazima_sawa"] and r["epuka_sawa"] else "XX "
        print(f"{hali}{i:>3}/{len(visa)} {v['id']} {v['kundi']:<10} ufanano={r['ufanano']:.2f} makosa_sarufi={r.get('makosa_sarufi')}")

    m = muhtasari(matokeo)
    with open(a.ripoti, "w", encoding="utf-8") as f:
        json.dump({"muhtasari": m, "visa": matokeo}, f, ensure_ascii=False, indent=1)
    print("\n=== MUHTASARI ===")
    print(json.dumps(m, ensure_ascii=False, indent=1))
    print(f"\nRipoti kamili: {a.ripoti}")
    return 0 if m["jumla"].get("namba_sawa_%", 0) >= a.upeo_namba else 1


if __name__ == "__main__":
    sys.exit(main())
