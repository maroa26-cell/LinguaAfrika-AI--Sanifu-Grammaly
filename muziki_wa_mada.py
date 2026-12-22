"""Muziki unaotengenezwa hapa hapa kulingana na mada ya podcast (hauna hakimiliki ya msanii, hauna gharama).
Mahadhi huchaguliwa kwa kuhesabu maneno muhimu kwenye hati; mteja anaweza kubadilisha."""
import re

import numpy as np

# jina: (kasi BPM, noti za msingi (semitone kutoka C4), kodi ndogo?, noti kwa mpigo, ngoma, sw, en)
MAHADHI = {
    "utulivu": (70, (0, 9, 5, 7), (False, True, False, False), 1, 0.0, "Utulivu (afya, elimu)", "Calm (health, education)"),
    "furaha": (116, (0, 5, 7, 5), (False, False, False, False), 2, 0.5, "Furaha (burudani, sherehe)", "Happy (fun, celebration)"),
    "hamasa": (100, (0, 7, 9, 5), (False, False, True, False), 2, 0.35, "Hamasa (biashara, mafanikio)", "Inspiring (business, success)"),
    "huzuni": (60, (9, 5, 2, 4), (True, False, True, True), 1, 0.0, "Huzuni (msiba, changamoto)", "Sad (loss, hardship)"),
    "habari": (124, (2, 2, 0, 7), (True, True, False, False), 4, 0.6, "Habari (habari, siasa)", "News (news, politics)"),
    "ibada": (66, (0, 5, 0, 7), (False, False, False, False), 1, 0.0, "Ibada (dini, maombi)", "Worship (faith, prayer)"),
}
_MANENO = {
    "utulivu": "afya ugonjwa dawa daktari mjamzito mama mtoto lishe elimu shule somo health doctor disease education",
    "furaha": "furaha sherehe michezo burudani harusi hongera mpira party fun sport wedding happy",
    "hamasa": "biashara mafanikio ndoto kazi fedha ujasiriamali maendeleo vijana business success money dream",
    "huzuni": "kifo msiba huzuni maumivu vita ajali pole kilio death grief loss war accident",
    "habari": "habari serikali siasa uchaguzi rais bunge taarifa news government election president",
    "ibada": "mungu yesu kanisa ibada maombi injili biblia msikiti allah god jesus church prayer",
}


def chagua_hisia(maandishi):
    maneno = re.findall(r"[^\W\d_]+", (maandishi or "").lower())
    alama = {j: sum(maneno.count(n) for n in s.split()) for j, s in _MANENO.items()}
    bora = max(alama, key=alama.get)
    return bora if alama[bora] else "utulivu"


def tengeneza(mahadhi, rate):
    """Kipande cha kodi 4 (mipigo 4 kila moja) kinachoweza kurudiwa."""
    bpm, misingi, ndogo, noti_kwa_mpigo, ngoma, _, _ = MAHADHI[mahadhi]
    mpigo = int(rate * 60 / bpm)
    out = np.zeros(mpigo * 16, dtype=np.float64)

    def weka(mwanzo, n, semitone, nguvu, kufifia):
        t = np.arange(n) / rate
        f = 261.63 * 2 ** (semitone / 12)
        bahasha = np.minimum(1, t / 0.02) * np.exp(-kufifia * t) * np.minimum(1, (n - np.arange(n)) / (0.05 * rate))
        out[mwanzo:mwanzo + n] += nguvu * bahasha * (np.sin(2 * np.pi * f * t) + 0.2 * np.sin(4 * np.pi * f * t))

    for i, (msingi, ni_ndogo) in enumerate(zip(misingi, ndogo)):
        kodi = (msingi, msingi + (3 if ni_ndogo else 4), msingi + 7)
        mwanzo = i * 4 * mpigo
        for s in kodi:                                    # kodi ya nyuma
            weka(mwanzo, 4 * mpigo, s, 0.25, 0.4)
        weka(mwanzo, 4 * mpigo, msingi - 12, 0.35, 0.6)   # besi
        hatua = mpigo // noti_kwa_mpigo
        for j in range(4 * noti_kwa_mpigo):               # melodia
            weka(mwanzo + j * hatua, hatua, kodi[(0, 1, 2, 1)[j % 4]] + 12, 0.3, 3.0)
    if ngoma:
        n = int(0.12 * rate)
        t = np.arange(n) / rate
        dundo = ngoma * np.sin(2 * np.pi * 70 * t) * np.exp(-30 * t)
        for m in range(16):
            out[m * mpigo:m * mpigo + n] += dundo
    return (out / np.abs(out).max() * 0.5).astype(np.float32)
