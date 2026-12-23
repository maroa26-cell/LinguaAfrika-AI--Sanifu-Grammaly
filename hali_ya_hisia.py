"""Hali ya hisia: hisia ya kila mstari inaamua jinsi unavyosemwa, jinsi anayefuata anavyojibu, na urefu wa pumziko.
Haibadilishi maneno ya hati wala idadi ya maombi ya sauti; haitumii SSML."""
import re

MANENO_YA_JIBU = 30
FARAJA = ("huzuni", "wasiwasi", "hasira", "hofu", "maumivu", "uchovu")
# ngazi: (sw, en, agizo kwa injini)
NGUVU = {"nyepesi": ("Nyepesi", "Subtle", "keep the emotion subtle and natural"),
         "wastani": ("Wastani", "Moderate", ""),
         "nzito": ("Nzito", "Strong", "make the emotion clearly audible, without overacting")}
# Jibu la faraja: anza chini, kisha uchangamfu na tumaini viongezeke
MWELEKEO = ("start low and gentle with a natural little hesitation, then let the voice grow slightly warmer and more "
            "hopeful when offering help, like a real friend talking, never like reading")
# hisia: (jinsi msemaji anavyosema, jinsi anayemjibu anavyosema, nyongeza ya pumziko kabla ya jibu kwa sekunde)
KANUNI = {
    "huzuni": ("speak slowly and softly, a heavy heart in the voice",
               "answer slowly and gently, with calm warmth, like comforting a friend", 0.6),
    "wasiwasi": ("speak with an unsure, slightly tense voice",
                 "answer calmly and reassuringly, without promising outcomes", 0.4),
    "hasira": ("sound frustrated but controlled, never shouting",
               "stay calm and soft, acknowledge the feeling, never sound defensive or argumentative", 0.4),
    "huruma": ("warm, tender and unhurried", "respond with quiet gratitude and relief", 0.2),
    "utulivu": ("relaxed, clear and steady", "", 0.0),
    "furaha": ("bright, with an audible smile", "share the joy with bright warmth", -0.2),
    "msisimko": ("lively and energetic, a little faster", "share the excitement warmly", -0.2),
    "hofu": ("speak with a frightened, shaky voice",
             "be steady, slow and reassuring, then say clearly what to do next, without promising outcomes", 0.4),
    "maumivu": ("speak with effort, in short phrases, as if in pain",
                "answer gently and briefly, with real concern, then guide calmly", 0.5),
    "uchovu": ("speak slowly, with low energy", "answer softly and simply, without rushing", 0.3),
    "mshangao": ("genuinely surprised, rising tone", "respond to the surprise naturally, then explain calmly", -0.1),
}


def _hisia(v):
    h = v.get("hisia") or v.get("hisia_auto")
    return (h[-1] if h else None) if isinstance(h, tuple) else h


def sitisha(maandishi, mtindo):
    """Kwenye jibu la faraja, weka kusita (...) baada ya sentensi ya kwanza. Ni kwa SAUTI tu; hati haibadiliki."""
    if MWELEKEO not in (mtindo or ""):
        return maandishi
    return re.sub(r"(?<![.])[.](\s+)(?=\S)", r"...\1", maandishi, count=1)


def tumia(vitu, pumziko_msingi, nguvu="wastani"):
    """Hurudisha (vitu vipya, majina ya waliojibu kwa mistari mirefu mno wakati wa kufariji)."""
    matokeo, ndefu, kabla = [], [], None            # kabla = (mzungumzaji, hisia) wa mstari uliopita
    for v in vitu:
        if v["aina"] != "hotuba":
            matokeo.append(v)
            kabla = None                            # muziki/rekodi/pumziko la mwandishi hukatiza mazungumzo
            continue
        hisia, mitindo = _hisia(v), []
        if hisia in KANUNI:
            mitindo.append(KANUNI[hisia][0])
        if kabla and kabla[0] != v["mzungumzaji"] and kabla[1] in KANUNI:
            _, jibu, nyongeza = KANUNI[kabla[1]]
            mitindo.append(jibu)
            if kabla[1] in FARAJA:
                mitindo.append(MWELEKEO)
                if len(v["maandishi"].split()) > MANENO_YA_JIBU:
                    ndefu.append(v["mzungumzaji"])
            if nyongeza:
                matokeo.append({"aina": "pumziko", "sekunde": max(0.2, pumziko_msingi + nyongeza)})
        if mitindo and NGUVU[nguvu][2]:
            mitindo.append(NGUVU[nguvu][2])
        matokeo.append({**v, "mtindo_hisia": "; ".join(x for x in mitindo if x)})
        kabla = (v["mzungumzaji"], hisia)
    return matokeo, sorted(set(ndefu))
