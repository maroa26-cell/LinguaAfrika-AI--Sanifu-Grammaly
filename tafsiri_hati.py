"""Tafsiri ya hati nzima (Word .docx / PDF) kwa Lingual Africa Sanifu.

Jinsi inavyofanya kazi:
  1. Inasoma hati na kuigawa kwa aya (Word: pamoja na majedwali, kwa mpangilio wake).
  2. Inapanga aya katika makundi ya maneno ~250 na kuyatafsiri sambamba kupitia
     `ubongo.chakata_tafsiri_pacha` (injini ile ile ya Tafsiri ya kawaida).
  3. Word: inaweka tafsiri ndani ya nakala ya hati asili (majedwali, vichwa na namba
     vinabaki). PDF: inatengeneza hati mpya ya Word.
  4. Inakagua namba (tarehe, kiasi, asilimia) zilizotofautiana kati ya asili na tafsiri.

Orodha ya istilahi iko kwenye ISTILAHI_ZA_MKATABA hapa chini; ihariri upendavyo.
"""
import collections
import copy
import io
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

import streamlit as st

JINA_LA_MUKTADHA = "Mkataba wa kisheria"
MAX_MANENO_HATI = 20000
MAX_MB = 10
MANENO_KWA_KUNDI = 250

ISTILAHI_ZA_MKATABA = {
    "Employer": "Mwajiri", "Employee": "Mwajiriwa", "Supervisor": "Msimamizi",
    "Contract": "Mkataba", "Funding Agreement": "Makubaliano ya Ufadhili",
    "Employment Period": "Kipindi cha Ajira", "Renewal": "Kuhuisha mkataba",
    "Termination": "Kusitisha ajira", "Notice": "Notisi",
    "Gross misconduct": "Utovu mkubwa wa nidhamu",
    "Disciplinary action": "Hatua za kinidhamu", "Grievance": "Malalamiko ya kazini",
    "Suspension": "Kusimamishwa kazi", "Dismissal": "Kufukuzwa kazi",
    "Annual leave": "Likizo ya mwaka", "Sick leave": "Likizo ya ugonjwa",
    "Maternity leave": "Likizo ya uzazi", "Paternity leave": "Likizo ya uzazi kwa baba",
    "Compassionate leave": "Likizo ya msiba na mahitaji ya kifamilia",
    "Gross salary": "Mshahara ghafi", "Net salary": "Mshahara halisi",
    "Payroll": "Orodha ya malipo", "Timesheet": "Fomu ya saa za kazi",
    "Overtime": "Saa za ziada", "Per diem": "Posho ya safari",
    "Pay slip": "Hati ya mshahara", "Deductions": "Makato",
    "Confidentiality": "Usiri", "Safeguarding": "Ulinzi wa jamii dhidi ya unyanyasaji",
    "Conflict of interest": "Mgongano wa maslahi", "Job Description": "Maelezo ya Kazi",
    "Performance appraisal": "Tathmini ya utendaji kazi",
    "Governing law": "Sheria inayotawala", "Entire agreement": "Makubaliano kamili",
    "Commission for Mediation and Arbitration": "Tume ya Usuluhishi na Uamuzi",
    "Certificate of Service": "Cheti cha Utumishi", "Handover": "Makabidhiano",
    "Annex": "Kiambatisho", "Clause": "Kifungu", "Duty station": "Kituo cha kazi",
    "Facility in charge": "Mkuu wa kituo", "Inmates": "Wafungwa",
    "Detainees": "Mahabusu", "Informed consent": "Ridhaa ya hiari baada ya kuelezwa",
}

_MAELEKEZO = (
    " Employment/legal contract context: use a formal, precise legal register. Keep clause "
    "numbers (1., 4.2, (a)), defined terms and their capitalization consistent throughout. "
    "Never translate acronyms, organization names, currencies or legal citations "
    "(e.g. NSSF, PAYE, HESLB, CMA, TZS, FHI 360, SHDEPHA+). Do not summarize, soften or "
    "reinterpret obligations: 'shall' means a binding duty. "
    "When translating into Kiswahili, use these standard terms consistently: "
    + "; ".join(f"{k} = {v}" for k, v in ISTILAHI_ZA_MKATABA.items()) + "."
)


def _sajili_muktadha():
    """Ongeza muktadha mpya wa 'Mkataba wa kisheria' kwenye injini bila kuhariri cerebral_cortex.py."""
    try:
        import cerebral_cortex as cc
        msingi = cc.MAELEKEZO_YA_MUKTADHA.get("Kisheria", "")
        cc.MAELEKEZO_YA_MUKTADHA[JINA_LA_MUKTADHA] = msingi + _MAELEKEZO
    except Exception as e:  # injini ikibadilika, tafsiri bado itafanya kazi kwa muktadha uliochaguliwa
        print(f"[tafsiri_hati] muktadha haukusajiliwa: {type(e).__name__}")


_sajili_muktadha()


# ---------- Kusoma hati ----------

def _aya_za_docx(doc):
    """Aya zote (pamoja na zilizo ndani ya majedwali) kwa mpangilio wa hati."""
    from docx.text.paragraph import Paragraph
    seen = set()

    def pitia(mzazi):
        out = []
        vitu = mzazi.iter_inner_content() if hasattr(mzazi, "iter_inner_content") else mzazi.paragraphs
        for kitu in vitu:
            if isinstance(kitu, Paragraph):
                out.append(kitu)
            else:
                for safu in kitu.rows:
                    for seli in safu.cells:
                        if seli._tc in seen:
                            continue
                        seen.add(seli._tc)
                        out.extend(pitia(seli))
        return out

    return pitia(doc)


def _ina_herufi(t):
    return bool(re.search(r"[^\W\d_]", t or ""))


def _aya_za_pdf(data):
    from pypdf import PdfReader
    maandishi = "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages)
    aya, sasa = [], []
    mpya = re.compile(r"^(\d+(\.\d+)*[.)]?\s|[\u2022\-\u2013]\s|\([a-z]\)\s|[A-Z][A-Z \d&/,.\-]{6,}$)")
    for mstari in maandishi.splitlines():
        s = mstari.strip()
        if not s:
            if sasa:
                aya.append(" ".join(sasa))
                sasa = []
            continue
        if sasa and mpya.match(s):
            aya.append(" ".join(sasa))
            sasa = []
        sasa.append(s)
    if sasa:
        aya.append(" ".join(sasa))
    return aya


def soma_hati(jina, data):
    """Hurudisha dict: aina ('docx'|'pdf'), doc (Word pekee), aya (orodha ya Paragraph au str)."""
    if jina.lower().endswith(".docx"):
        import docx
        doc = docx.Document(io.BytesIO(data))
        aya = [p for p in _aya_za_docx(doc) if _ina_herufi(p.text)]
        return {"aina": "docx", "doc": doc, "aya": aya,
                "maandishi": [re.sub(r"\s+", " ", p.text).strip() for p in aya]}
    aya = [a for a in _aya_za_pdf(data) if _ina_herufi(a)]
    return {"aina": "pdf", "doc": None, "aya": aya,
            "maandishi": [re.sub(r"\s+", " ", a).strip() for a in aya]}


# ---------- Kutafsiri ----------

def _makundi(maandishi, kikomo=MANENO_KWA_KUNDI):
    makundi, sasa, n = [], [], 0
    for i, t in enumerate(maandishi):
        m = len(t.split())
        if sasa and n + m > kikomo:
            makundi.append(sasa)
            sasa, n = [], 0
        sasa.append(i)
        n += m
    if sasa:
        makundi.append(sasa)
    return makundi


def _tafsiri_kundi(idx, maandishi, tafsiri, chanzo, lengo, muktadha):
    """Hurudisha ({index: tafsiri}, idadi_ya_zilizoshindwa)."""
    def piga(t):
        for _ in range(2):
            try:
                j = (tafsiri(t, chanzo, lengo, muktadha) or "").strip()
                if j:
                    return j
            except Exception as e:
                print(f"[tafsiri_hati] hitilafu: {type(e).__name__}")
        return ""

    vipande = [maandishi[i] for i in idx]
    jibu = piga("\n\n".join(vipande))
    sehemu = [s.strip() for s in re.split(r"\n\s*\n", jibu)] if jibu else []
    if len(sehemu) == len(vipande) and all(sehemu):
        return dict(zip(idx, sehemu)), 0
    # Idadi ya aya haikulingana: tafsiri kila aya peke yake ili mpangilio usiharibike.
    out, shindwa = {}, 0
    for i in idx:
        j = piga(maandishi[i])
        if j:
            out[i] = j
        else:
            out[i] = maandishi[i]
            shindwa += 1
    return out, shindwa


def tafsiri_hati(hati, tafsiri, chanzo, lengo, muktadha, maendeleo=None):
    """Hurudisha (orodha_ya_tafsiri, idadi_ya_aya_zisizotafsiriwa)."""
    maandishi = hati["maandishi"]
    makundi = _makundi(maandishi)
    matokeo, shindwa, kamili = {}, 0, 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        kazi = [pool.submit(_tafsiri_kundi, k, maandishi, tafsiri, chanzo, lengo, muktadha) for k in makundi]
        for f in as_completed(kazi):
            m, s = f.result()
            matokeo.update(m)
            shindwa += s
            kamili += 1
            if maendeleo:
                maendeleo(kamili, len(makundi))
    return [matokeo[i] for i in range(len(maandishi))], shindwa


def _namba(t):
    return collections.Counter(re.findall(r"\d+(?:[.,]\d+)*", t))


def tofauti_za_namba(asili, tafsiri):
    a, b = _namba(" ".join(asili)), _namba(" ".join(tafsiri))
    return sorted(set((a - b).keys()) | set((b - a).keys()))


# ---------- Kuandika hati ----------

def _weka_maandishi(p, t):
    """Badilisha maandishi ya aya huku ukibakiza mtindo wa aya na wa herufi ya kwanza."""
    from docx.oxml.ns import qn
    rpr = None
    for r in p.runs:
        if r._r.rPr is not None:
            rpr = copy.deepcopy(r._r.rPr)
            break
    for mtoto in list(p._p):
        if mtoto.tag != qn("w:pPr"):
            p._p.remove(mtoto)
    run = p.add_run(t)
    if rpr is not None:
        run._r.insert(0, rpr)


def jenga_docx(hati, tafsiri_aya):
    import docx
    if hati["aina"] == "docx":
        doc = hati["doc"]
        for p, t in zip(hati["aya"], tafsiri_aya):
            _weka_maandishi(p, t)
    else:
        doc = docx.Document()
        for t in tafsiri_aya:
            doc.add_paragraph(t)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------- Kiolesura cha Streamlit ----------

def onyesha(tafsiri, hesabu_maneno, salio_baki, kata_maneno, chanzo, lengo, muktadha="Kawaida", ufunguo="hati"):
    """tafsiri(maandishi, chanzo, lengo, muktadha) -> str;  kata_maneno(n) hukata salio baada ya mafanikio."""
    with st.expander("\U0001F4C4 Tafsiri hati nzima (Word au PDF) \u2014 mikataba, barua, ripoti"):
        st.caption("Pakia hati, kisha pakua tafsiri ya Word. Majedwali na namba za vifungu vinabaki. "
                   "PDF inatoa hati mpya ya Word (PDF ya picha/scan haisomeki).")
        faili = st.file_uploader("Pakia hati (.docx au .pdf)", type=["docx", "pdf"], key=f"{ufunguo}_faili")
        ni_mkataba = st.checkbox("Hii ni mkataba au hati ya kisheria (tumia istilahi rasmi)", value=True,
                                 key=f"{ufunguo}_mkataba")
        hali = f"{ufunguo}_matokeo"
        if not faili:
            st.session_state.pop(hali, None)
            return
        if faili.size > MAX_MB * 1024 * 1024:
            st.warning(f"Faili ni kubwa mno (zaidi ya {MAX_MB} MB).")
            return
        data = faili.getvalue()
        funguo_la_faili = (faili.name, faili.size, chanzo, lengo, ni_mkataba)
        if (st.session_state.get(hali) or {}).get("funguo") != funguo_la_faili:
            st.session_state.pop(hali, None)
        try:
            hati = soma_hati(faili.name, data)
        except Exception as e:
            st.error(f"Hati haikusomeka ({type(e).__name__}). Jaribu .docx, au PDF yenye maandishi.")
            return
        if not hati["maandishi"]:
            st.warning("Hakuna maandishi yaliyopatikana. Kama ni PDF ya picha (scan), haiwezi kusomwa bado.")
            return
        maneno = sum(hesabu_maneno(t) for t in hati["maandishi"])
        st.write(f"Aya **{len(hati['maandishi'])}** \u00b7 maneno **{maneno:,}**")
        if maneno > MAX_MANENO_HATI:
            st.warning(f"Hati ina maneno mengi mno (kikomo {MAX_MANENO_HATI:,}). Igawe sehemu mbili.")
            return
        if maneno > salio_baki:
            st.warning(f"Hati ina maneno {maneno:,} lakini salio lako ni {salio_baki:,}. Pata Premium au punguza hati.")
            return
        if st.button("Tafsiri hati", key=f"{ufunguo}_anza", type="primary"):
            upau = st.progress(0.0, text="Inaanza...")
            try:
                tafsiri_aya, shindwa = tafsiri_hati(
                    hati, tafsiri, chanzo, lengo, JINA_LA_MUKTADHA if ni_mkataba else muktadha,
                    maendeleo=lambda n, j: upau.progress(n / j, text=f"Imetafsiriwa {n}/{j} ya makundi"))
                bytes_docx = jenga_docx(hati, tafsiri_aya)
            except Exception as e:
                upau.empty()
                st.error(f"Tafsiri ya hati imeshindwa ({type(e).__name__}). Jaribu tena.")
                return
            upau.empty()
            kata_maneno(maneno)
            st.session_state[hali] = {
                "funguo": funguo_la_faili, "docx": bytes_docx, "shindwa": shindwa,
                "namba": tofauti_za_namba(hati["maandishi"], tafsiri_aya),
                "jina": re.sub(r"\.(docx|pdf)$", "", faili.name, flags=re.I) + "_tafsiri.docx",
            }
        r = st.session_state.get(hali)
        if r:
            st.success("Tafsiri imekamilika.")
            if r["shindwa"]:
                st.warning(f"Aya {r['shindwa']} hazikutafsiriwa na zimebaki kama asili. Zikague kwenye hati.")
            if r["namba"]:
                st.warning("Namba hizi hazilingani kati ya asili na tafsiri, zikague: " + ", ".join(r["namba"][:15]))
            st.download_button("\u2B07\uFE0F Pakua tafsiri (Word)", r["docx"], file_name=r["jina"],
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                               key=f"{ufunguo}_pakua")
            st.caption("Tafsiri ya AI ni msaada tu. Kwa mikataba, mwanasheria ahakiki toleo la mwisho kabla ya kusainiwa.")
