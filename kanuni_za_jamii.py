"""kanuni_za_jamii.py - Sarufi inajifunza kutokana na marekebisho ya watumiaji (hakuna Streamlit humu).

Mtiririko:
  1. Mtumiaji anahariri matokeo ya mfumo. `toa_marekebisho` hutoa tofauti ndogo (maneno 1-4) kati ya
     maandishi ya mfumo na yake.
  2. `thibitisha` huchunguza kila tofauti: je, ni kosa la sarufi au ladha ya mtindo? Je, Sarufi tayari inalijua?
     Je, marekebisho yanaleta makosa mapya? (hiari: AI inathibitisha).
  3. `wasilisha` huhifadhi pendekezo (kabla -> baada + neno 1 la muktadha, hakuna maandishi kamili, hakuna namba)
     na kuhesabu watumiaji tofauti waliolipendekeza.
  4. Pendekezo likifikia watumiaji MIN_WACHANGIAJI, likipita jaribio la urejeshi (halibadilishi sentensi sahihi),
     hupandishwa kuwa kanuni ya jamii ("imependekezwa"). Kanuni hii hutoa PENDEKEZO tu; haitumiki yenyewe.
  5. Mwenye mradi akiithibitisha (`python kanuni_za_jamii.py thibitisha <id>`) inakuwa "imethibitishwa"
     na Sarufi inaitumia kiotomatiki.

Kanuni ni DATA (JSON), si kodi: hakuna kitu kinachoandikwa ndani ya kanuni_ya_sarufi.py wakati wa kuendesha app.
`kanuni_ya_sarufi.py` inazisoma kupitia `kanuni_hai()`.

Uhifadhi (chagua kwa mazingira):
  - GITHUB_TOKEN + KANUNI_JAMII_REPO ("mmiliki/jina-la-repo") zikiwepo: faili kwenye tawi "kanuni-jamii"
    (si tawi la app, kwa hiyo kila pendekezo halianzishi upya app).
  - Vinginevyo: data/kanuni_za_jamii.json (kwenye Streamlit Cloud hupotea app ikianzishwa upya).
"""
import base64
import difflib
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import time
from collections import Counter
from datetime import datetime, timezone

try:
    import requests
except ImportError:  # app ina requests; hii ni kwa usalama tu
    requests = None

MIN_WACHANGIAJI = 3
MAX_NENO_KWA_UPANDE = 4
MAX_RUKODI = 2000
MAX_WACHANGIAJI_KWA_REKODI = 50
MAX_MIKTADHA = 6
KIKOMO_KWA_KIKAO = 10            # mapendekezo kwa mtumiaji kwa saa
TTL_YA_KASHE = 600               # sekunde
HALI_ZINAZOTUMIKA = ("imependekezwa", "imethibitishwa")
HALI_ZOTE = ("inasubiri", "imependekezwa", "imethibitishwa", "imekataliwa")
FAILI_LA_NDANI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "kanuni_za_jamii.json")

# Sentensi sahihi za Kiswahili: kanuni mpya haitakiwi kubadilisha hata moja (jaribio la urejeshi).
SENTENSI_SALAMA = [
    "Serikali inataka kupunguza gharama za maisha.",
    "Hewa huwa baridi unapokuwa baridi sana mlimani.",
    "Wafanyakazi wa kampuni walitaka kuondoka mapema.",
    "Watoto wanasoma kitabu kizuri darasani.",
    "Alimwalika mgeni mmoja nyumbani kwake.",
    "Wananchi walisema serikali iliahidi kujenga barabara.",
    "Mwalimu aliwaeleza wanafunzi somo jipya.",
    "Biashara ndogondogo zinachangia uchumi wa nchi.",
    "Mkataba huu unaanza tarehe ya kusainiwa na pande zote.",
    "Akina mama wengi walihudhuria mkutano wa kijiji.",
    "Hospitali ilipokea wagonjwa wengi asubuhi ya leo.",
    "Tunatarajia mvua kubwa wiki ijayo katika mikoa ya kusini.",
    "Kila mtu ana haki ya kupata elimu bora.",
    "Wakulima walilima mashamba yao kabla ya mvua.",
    "Shule yetu ina walimu wazuri na vitabu vya kutosha.",
    "Nilimwambia rafiki yangu kwamba nitafika kesho.",
]



def _sentensi_za_seti_ya_dhahabu():
    """Kiswahili sahihi cha seti ya dhahabu (tests/data/seti_ya_dhahabu_tafsiri.json) kinaongeza kinga ya urejeshi.
    Visa vyenye 'mzozo_wa_sarufi' (kanuni inayobishaniwa) havijumuishwi."""
    njia = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "data", "seti_ya_dhahabu_tafsiri.json")
    try:
        with open(njia, encoding="utf-8") as f:
            return [str(v["sw"]) for v in json.load(f).get("visa", []) if v.get("sw") and not v.get("mzozo_wa_sarufi")]
    except (OSError, ValueError, KeyError, TypeError):
        return []


SENTENSI_SALAMA = SENTENSI_SALAMA + [s for s in _sentensi_za_seti_ya_dhahabu() if s not in SENTENSI_SALAMA]

_kufuli = threading.Lock()


# ---------------------------------------------------------------- Kutoa marekebisho

_TOKENI = re.compile(r"\w+(?:['\u2019\-]\w+)*|[^\w\s]", re.UNICODE)


def _tokeni(t):
    return _TOKENI.findall(t or "")


def _ni_neno(t):
    return bool(t) and bool(re.match(r"^[^\W\d_]+(?:['\u2019\-][^\W\d_]+)*$", t, re.UNICODE))


def toa_marekebisho(kabla, baada):
    """Hurudisha orodha ya {kabla, baada, kushoto, kulia}: tofauti ndogo za maneno kati ya maandishi mawili."""
    a, b = _tokeni(kabla), _tokeni(baada)
    sm = difflib.SequenceMatcher(None, [x.lower() for x in a], [x.lower() for x in b], autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        k, n = a[i1:i2], b[j1:j2]
        if tag in ("insert", "delete"):
            # Ongeza neno jirani pande zote mbili ili kupata kanuni inayoeleweka ('wanafunzi' -> 'wanafunzi wote').
            if i1 > 0 and _ni_neno(a[i1 - 1]):
                k, n = [a[i1 - 1]] + k, [a[i1 - 1]] + n
                i1 -= 1
            elif i2 < len(a) and _ni_neno(a[i2]):
                k, n = k + [a[i2]], n + [a[i2]]
                i2 += 1
            else:
                continue
        if not k or not n:
            continue
        if len(k) > MAX_NENO_KWA_UPANDE or len(n) > MAX_NENO_KWA_UPANDE:
            continue                                   # uandishi upya, si marekebisho madogo
        if not all(_ni_neno(t) for t in k + n):
            continue                                   # uakifishaji au namba: si kanuni za maneno
        kushoto = a[i1 - 1] if i1 > 0 and _ni_neno(a[i1 - 1]) else ""
        kulia = a[i2] if i2 < len(a) and _ni_neno(a[i2]) else ""
        out.append({"kabla": " ".join(k), "baada": " ".join(n), "kushoto": kushoto, "kulia": kulia})
    return out


def pima_aina(kabla, baada):
    """'sarufi' = tofauti ndogo ya umbo (kiambishi, tahajia, upatanisho); 'mtindo' = kubadilisha neno kwa jingine."""
    k, b = kabla.lower().split(), baada.lower().split()
    if SequenceMatcher_ratio(" ".join(k), " ".join(b)) >= 0.6:
        return "sarufi"
    if len(k) == len(b) and any(SequenceMatcher_ratio(x, y) >= 0.6 for x, y in zip(k, b) if x != y):
        return "sarufi"
    return "mtindo"


def SequenceMatcher_ratio(x, y):
    return difflib.SequenceMatcher(None, x, y).ratio()


def _inaweza_kuhifadhiwa(c):
    """Faragha na usalama: maneno tu, bila namba, barua pepe au viungo; mafupi."""
    for sehemu in (c["kabla"], c["baada"], c["kushoto"], c["kulia"]):
        if len(sehemu) > 60 or re.search(r"[\d@]|https?:|www\.", sehemu, re.IGNORECASE):
            return False
    return c["kabla"].lower() != c["baada"].lower()


# ---------------------------------------------------------------- Kuchunguza

def _kanuni_kama_regex(rekodi):
    """Rekodi -> (regex, kitendo). Hutumia re.escape kwa hiyo data haiwezi kuingiza regex hatari."""
    kabla, baada = rekodi["kabla"], rekodi["baada"]
    m = rekodi.get("muktadha") or {}
    kushoto, kulia = m.get("kushoto", ""), m.get("kulia", "")
    mwanzo = (re.escape(kushoto) + r"\s+") if kushoto else ""
    mwisho = (r"\s+" + re.escape(kulia)) if kulia else ""
    muundo = re.compile(rf"(?<!\w)({mwanzo})({re.escape(kabla).replace(chr(92) + ' ', r'\s+')})({mwisho})(?!\w)",
                        re.IGNORECASE)

    def kitendo(mm):
        mpya = baada
        if mm.group(2)[:1].isupper():
            mpya = mpya[:1].upper() + mpya[1:]
        return f"{mm.group(1)}{mpya}{mm.group(3)}"

    return muundo, kitendo


def _hesabu_makosa(kagua_fn, t):
    try:
        return int(kagua_fn(t)) if kagua_fn else 0
    except Exception:
        return 0


def thibitisha(c, kagua_fn=None, rekebisha_fn=None, piga_ai=None):
    """Chunguza pendekezo moja. kagua_fn(t)->idadi ya makosa; rekebisha_fn(t)->t iliyorekebishwa na Sarufi.
    Hurudisha {"hali", "aina", "alama", "sababu"}; hali: kanuni_mpya | tayari_ipo | mtindo | imekataliwa."""
    if not _inaweza_kuhifadhiwa(c):
        return {"hali": "imekataliwa", "aina": "?", "alama": 0.0,
                "sababu": "Lina namba, barua pepe, kiungo au ni refu mno; halihifadhiwi."}
    aina = pima_aina(c["kabla"], c["baada"])
    if aina == "mtindo":
        return {"hali": "mtindo", "aina": aina, "alama": 0.0,
                "sababu": "Ni kubadilisha neno kwa jingine (mtindo/ladha), si kosa la sarufi; haihifadhiwi kama kanuni."}
    kabla_m = " ".join(x for x in (c["kushoto"], c["kabla"], c["kulia"]) if x)
    baada_m = " ".join(x for x in (c["kushoto"], c["baada"], c["kulia"]) if x)
    alama = 0.5
    sababu = ["Tofauti ndogo ya umbo la neno (inafanana na kosa la kiambishi/tahajia/upatanisho)."]

    if rekebisha_fn:
        try:
            sawazisha = lambda x: re.sub(r"[\s.!?,;:]+$", "", x.strip().lower())   # Sarufi huongeza nukta mwishoni
            if sawazisha(rekebisha_fn(kabla_m)) == sawazisha(baada_m):
                return {"hali": "tayari_ipo", "aina": aina, "alama": 1.0,
                        "sababu": "Sarufi tayari inajua marekebisho haya."}
        except Exception:
            pass
    if kagua_fn:
        k, b = _hesabu_makosa(kagua_fn, kabla_m), _hesabu_makosa(kagua_fn, baada_m)
        if b > k:
            return {"hali": "imekataliwa", "aina": aina, "alama": 0.0,
                    "sababu": "Toleo lako jipya linaonekana kuwa na makosa zaidi kuliko la awali kwa kanuni za Sarufi."}
        if b < k:
            alama += 0.2
            sababu.append("Sarufi inakubali toleo lako lina makosa machache zaidi.")

    if piga_ai:
        try:
            jibu = piga_ai(
                "Wewe ni mhakiki wa Kiswahili sanifu. Jibu JSON pekee, bila maelezo mengine.",
                'Linganisha vifungu viwili. Jibu {"kabla_sahihi": true|false, "baada_sahihi": true|false, '
                '"uhakika": "juu"|"wastani"|"chini"}.\n'
                f"KABLA: {kabla_m}\nBAADA: {baada_m}")
            jibu = jibu[0] if isinstance(jibu, tuple) else jibu
            j = json.loads(re.search(r"\{.*\}", str(jibu), re.DOTALL).group(0))
            if j.get("kabla_sahihi") is True and j.get("baada_sahihi") is True:
                return {"hali": "mtindo", "aina": "mtindo", "alama": 0.0,
                        "sababu": "AI inasema matoleo yote mawili ni sahihi: ni mtindo, si kosa."}
            if j.get("baada_sahihi") is False:
                return {"hali": "imekataliwa", "aina": aina, "alama": 0.0,
                        "sababu": "AI haikubaliani na toleo lako jipya."}
            if j.get("kabla_sahihi") is False and j.get("baada_sahihi") is True:
                alama += 0.3 if j.get("uhakika") == "juu" else 0.15
                sababu.append("AI inakubali kuwa toleo la awali lilikuwa kosa.")
        except Exception:
            pass
    return {"hali": "kanuni_mpya", "aina": aina, "alama": round(min(alama, 1.0), 2), "sababu": " ".join(sababu)}


# ---------------------------------------------------------------- Uhifadhi

def _sasa():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _tupu():
    return {"toleo": 1, "kanuni": {}}


def _safisha(data):
    """Kubali data yenye muundo sahihi tu (faili la mbali haliaminiki)."""
    if not isinstance(data, dict) or not isinstance(data.get("kanuni"), dict):
        return _tupu()
    safi = {}
    for k, r in list(data["kanuni"].items())[:MAX_RUKODI]:
        try:
            if not (isinstance(r, dict) and re.fullmatch(r"[0-9a-f]{12}", str(k))):
                continue
            c = {"kabla": str(r["kabla"])[:60], "baada": str(r["baada"])[:60]}
            if not (c["kabla"] and c["baada"]) or r.get("hali") not in HALI_ZOTE:
                continue
            m = r.get("muktadha") or {}
            safi[k] = {
                **c, "hali": r["hali"], "aina": str(r.get("aina", "sarufi"))[:10],
                "alama": float(r.get("alama", 0)),
                "wachangiaji": [str(x)[:16] for x in (r.get("wachangiaji") or [])][:MAX_WACHANGIAJI_KWA_REKODI],
                "miktadha": [{"kushoto": str(x.get("kushoto", ""))[:40], "kulia": str(x.get("kulia", ""))[:40]}
                             for x in (r.get("miktadha") or []) if isinstance(x, dict)][:MAX_MIKTADHA],
                "muktadha": {"kushoto": str(m.get("kushoto", ""))[:40], "kulia": str(m.get("kulia", ""))[:40]},
                "sababu": str(r.get("sababu", ""))[:200],
                "imeanza": str(r.get("imeanza", ""))[:20], "imesasishwa": str(r.get("imesasishwa", ""))[:20],
            }
        except Exception:
            continue
    return {"toleo": 1, "kanuni": safi}


class HifadhiYaFaili:
    jina = "faili"

    def __init__(self, njia=FAILI_LA_NDANI):
        self.njia = njia

    def soma(self):
        try:
            with open(self.njia, encoding="utf-8") as f:
                return _safisha(json.load(f))
        except (OSError, ValueError):
            return _tupu()

    def sasisha(self, fn):
        with _kufuli:
            data = fn(self.soma())
            os.makedirs(os.path.dirname(self.njia), exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.njia), suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.njia)
            return data


class HifadhiYaGitHub:
    """Faili la JSON kwenye tawi tofauti la repo (si tawi la app). Linahitaji token yenye ruhusa ya 'Contents: write'."""
    jina = "github"

    def __init__(self, token, repo, tawi="kanuni-jamii", njia="kanuni_za_jamii.json"):
        self.token, self.repo, self.tawi, self.njia = token, repo, tawi, njia
        self.api = f"https://api.github.com/repos/{repo}"
        self._tawi_lipo = False

    def _h(self):
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"}

    def _hakikisha_tawi(self):
        if self._tawi_lipo:
            return
        r = requests.get(f"{self.api}/git/ref/heads/{self.tawi}", headers=self._h(), timeout=10)
        if r.status_code == 404:
            msingi = requests.get(self.api, headers=self._h(), timeout=10).json()["default_branch"]
            sha = requests.get(f"{self.api}/git/ref/heads/{msingi}", headers=self._h(), timeout=10).json()["object"]["sha"]
            requests.post(f"{self.api}/git/refs", headers=self._h(), timeout=10,
                          json={"ref": f"refs/heads/{self.tawi}", "sha": sha}).raise_for_status()
        else:
            r.raise_for_status()
        self._tawi_lipo = True

    def _soma_na_sha(self):
        r = requests.get(f"{self.api}/contents/{self.njia}", headers=self._h(), params={"ref": self.tawi}, timeout=10)
        if r.status_code == 404:
            return _tupu(), None
        r.raise_for_status()
        j = r.json()
        return _safisha(json.loads(base64.b64decode(j["content"]).decode("utf-8"))), j["sha"]

    def soma(self):
        try:
            return self._soma_na_sha()[0]
        except Exception:
            return _tupu()

    def sasisha(self, fn):
        self._hakikisha_tawi()
        for _ in range(4):
            data, sha = self._soma_na_sha()
            data = fn(data)
            mwili = {"message": "kanuni-jamii: sasisho la kiotomatiki", "branch": self.tawi,
                     "content": base64.b64encode(json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")).decode()}
            if sha:
                mwili["sha"] = sha
            r = requests.put(f"{self.api}/contents/{self.njia}", headers=self._h(), json=mwili, timeout=15)
            if r.status_code in (409, 422):          # mtu mwingine ameandika kwa wakati mmoja: jaribu tena
                time.sleep(0.5)
                continue
            r.raise_for_status()
            return data
        raise RuntimeError("Imeshindwa kuhifadhi baada ya majaribio kadhaa (mgongano wa uandishi).")


def chagua_hifadhi():
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("KANUNI_JAMII_REPO")
    if token and repo and requests is not None:
        return HifadhiYaGitHub(token, repo, tawi=os.environ.get("KANUNI_JAMII_TAWI", "kanuni-jamii"))
    return HifadhiYaFaili()


# ---------------------------------------------------------------- Kukusanya na kupandisha

def kitambulisho_cha(kabla, baada):
    return hashlib.sha1(f"{kabla.lower()}\u2192{baada.lower()}".encode("utf-8")).hexdigest()[:12]


def mchangiaji_id(kikao):
    return hashlib.sha256(f"kj|{kikao}".encode("utf-8")).hexdigest()[:16]


def _chagua_muktadha(r):
    """Neno 1 la muktadha linalojirudia kwa wachangiaji tofauti. Kifungu chenye maneno 2+ hakihitaji muktadha."""
    if len(r["kabla"].split()) >= 2:
        return {"kushoto": "", "kulia": ""}
    hesabu = Counter()
    for m in r["miktadha"]:
        if m["kushoto"]:
            hesabu[("kushoto", m["kushoto"].lower())] += 1
        if m["kulia"]:
            hesabu[("kulia", m["kulia"].lower())] += 1
    for (upande, neno), n in hesabu.most_common():
        if n >= 2:
            return {"kushoto": neno if upande == "kushoto" else "", "kulia": neno if upande == "kulia" else ""}
    return None


def jaribio_la_urejeshi(r):
    """Kanuni isibadilishe sentensi sahihi, na ibadilishe muktadha wake wenyewe."""
    try:
        muundo, kitendo = _kanuni_kama_regex(r)
    except re.error:
        return False
    for s in SENTENSI_SALAMA:
        if muundo.sub(kitendo, s) != s:
            return False
    m = r["muktadha"]
    mfano = " ".join(x for x in (m["kushoto"], r["kabla"], m["kulia"]) if x)
    return muundo.sub(kitendo, mfano).lower() == " ".join(x for x in (m["kushoto"], r["baada"], m["kulia"]) if x).lower()


def jaribu_kupandisha(r):
    if r["hali"] != "inasubiri" or r["aina"] != "sarufi":
        return r
    if len(r["wachangiaji"]) < MIN_WACHANGIAJI or r["alama"] < 0.6:
        return r
    muktadha = _chagua_muktadha(r)
    if muktadha is None:
        return r
    r = {**r, "muktadha": muktadha}
    if jaribio_la_urejeshi(r):
        return {**r, "hali": "imependekezwa"}
    return {**r, "hali": "imekataliwa", "sababu": "Ingebadilisha sentensi sahihi (jaribio la urejeshi lilishindwa)."}


def wasilisha(hifadhi, mchangiaji, marekebisho):
    """marekebisho: orodha ya (pendekezo, matokeo_ya_thibitisha). Huhifadhi yaliyo 'kanuni_mpya' tu
    (yaliyo 'tayari_ipo' yapo kwenye Sarufi). Hurudisha {kitambulisho: hali}."""
    ripoti = {}

    def sasisha(data):
        kanuni = data["kanuni"]
        for c, t in marekebisho:
            if t["hali"] != "kanuni_mpya" or not _inaweza_kuhifadhiwa(c):      # 'tayari_ipo' haiundi kanuni mara mbili
                continue
            kid = kitambulisho_cha(c["kabla"], c["baada"])
            r = kanuni.get(kid)
            if r is None:
                if len(kanuni) >= MAX_RUKODI:
                    continue
                r = {"kabla": c["kabla"].lower(), "baada": c["baada"].lower(), "hali": "inasubiri",
                     "aina": t["aina"], "alama": t["alama"], "wachangiaji": [], "miktadha": [],
                     "muktadha": {"kushoto": "", "kulia": ""}, "sababu": t["sababu"][:200],
                     "imeanza": _sasa(), "imesasishwa": _sasa()}
            if r["hali"] in ("imekataliwa",):
                ripoti[kid] = r["hali"]
                continue
            if mchangiaji not in r["wachangiaji"] and len(r["wachangiaji"]) < MAX_WACHANGIAJI_KWA_REKODI:
                r["wachangiaji"].append(mchangiaji)
                r["miktadha"] = (r["miktadha"] + [{"kushoto": c["kushoto"].lower(), "kulia": c["kulia"].lower()}])[:MAX_MIKTADHA]
                r["alama"] = round((r["alama"] * (len(r["wachangiaji"]) - 1) + t["alama"]) / len(r["wachangiaji"]), 2)
                r["imesasishwa"] = _sasa()
            r = jaribu_kupandisha(r)
            kanuni[kid] = r
            ripoti[kid] = r["hali"]
        return data

    hifadhi.sasisha(sasisha)
    return ripoti


# ---------------------------------------------------------------- Kusoma kanuni zinazotumika (kwa Sarufi)

_kashe = {"wakati": 0.0, "kanuni": []}


def kanuni_hai(hifadhi=None, lazimisha=False):
    """Kanuni zinazotumika sasa: orodha ya rekodi zenye hali 'imependekezwa' au 'imethibitishwa'.
    Hukumbukwa kwa TTL_YA_KASHE sekunde; hushindwa kimya (Sarufi lazima ifanye kazi bila hizi)."""
    sasa = time.time()
    if not lazimisha and sasa - _kashe["wakati"] < TTL_YA_KASHE:
        return _kashe["kanuni"]
    kanuni = []
    try:
        if hifadhi is None:
            repo = os.environ.get("KANUNI_JAMII_REPO")
            if repo and requests is not None and not os.environ.get("GITHUB_TOKEN"):
                tawi = os.environ.get("KANUNI_JAMII_TAWI", "kanuni-jamii")
                r = requests.get(f"https://raw.githubusercontent.com/{repo}/{tawi}/kanuni_za_jamii.json", timeout=3)
                data = _safisha(r.json()) if r.status_code == 200 else _tupu()
            else:
                data = chagua_hifadhi().soma()
        else:
            data = hifadhi.soma()
        for r in data["kanuni"].values():
            if r["hali"] in HALI_ZINAZOTUMIKA and r["aina"] == "sarufi" and jaribio_la_urejeshi(r):
                kanuni.append(r)
    except Exception as e:
        print(f"[kanuni_za_jamii] hazikusomeka: {type(e).__name__}")
    _kashe.update(wakati=sasa, kanuni=kanuni)
    return kanuni


def kanuni_za_regex():
    """Kanuni hai zikiwa tayari kutumika: orodha ya (regex, kitendo, chanzo, ujumbe). Hukumbukwa pamoja na kanuni_hai."""
    rekodi = kanuni_hai()
    if _kashe.get("rekodi_za_regex") is rekodi:
        return _kashe["regex"]
    orodha = []
    for r in rekodi:
        try:
            muundo, kitendo = _kanuni_kama_regex(r)
        except re.error:
            continue
        chanzo = "kanuni_jamii_imethibitishwa" if r["hali"] == "imethibitishwa" else "kanuni_jamii"
        ujumbe = (f"Kanuni ya jamii: '{r['kabla']}' hurekebishwa kuwa '{r['baada']}' "
                  f"(imependekezwa na watumiaji {len(r['wachangiaji'])}).")
        orodha.append((muundo, kitendo, chanzo, ujumbe))
    _kashe["rekodi_za_regex"], _kashe["regex"] = rekodi, orodha
    return orodha


# ---------------------------------------------------------------- Ukaguzi wa namba (bila AI)

def _namba_za(t):
    t = re.sub(r"(?<=\d)[.,](?=\d)", "", t or "")
    t = re.sub(r"(?<=\d)[ \u00a0](?=\d{3}(?!\d))", "", t)
    return Counter(re.findall(r"\d+", t))


def namba_zilizotofautiana(asili, tafsiri):
    """Namba zilizopotea au kuongezeka kati ya asili na tafsiri (haihitaji AI)."""
    a, b = _namba_za(asili), _namba_za(tafsiri)
    return {"zimepotea": sorted((a - b).keys()), "zimeongezeka": sorted((b - a).keys())}


# ---------------------------------------------------------------- Zana ya mmiliki

def _orodha(data):
    for kid, r in sorted(data["kanuni"].items(), key=lambda x: (x[1]["hali"], -len(x[1]["wachangiaji"]))):
        m = r["muktadha"]
        muktadha = f" [{m['kushoto']} _ {m['kulia']}]" if (m["kushoto"] or m["kulia"]) else ""
        print(f"{kid}  {r['hali']:<14} watu={len(r['wachangiaji'])} alama={r['alama']}  «{r['kabla']}» -> «{r['baada']}»{muktadha}")


def _cli(argv):
    hifadhi = chagua_hifadhi()
    if not argv or argv[0] == "orodha":
        _orodha(hifadhi.soma())
        return 0
    if argv[0] in ("thibitisha", "kataa") and len(argv) == 2:
        mpya = "imethibitishwa" if argv[0] == "thibitisha" else "imekataliwa"
        kid, tokea = argv[1], []

        def sasisha(data):
            r = data["kanuni"].get(kid)
            if r is None:
                return data
            if mpya == "imethibitishwa" and not (r["muktadha"]["kushoto"] or r["muktadha"]["kulia"] or len(r["kabla"].split()) >= 2):
                r["muktadha"] = _chagua_muktadha(r) or r["muktadha"]
            if mpya == "imethibitishwa" and not jaribio_la_urejeshi(r):
                print("Jaribio la urejeshi limeshindwa; haijathibitishwa.")
                return data
            r["hali"] = mpya
            tokea.append(kid)
            return data

        hifadhi.sasisha(sasisha)
        print("Imefanyika." if tokea else "Kitambulisho hakikupatikana au haikuthibitishwa.")
        return 0
    print("Matumizi: python kanuni_za_jamii.py [orodha | thibitisha <id> | kataa <id>]")
    return 1


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
