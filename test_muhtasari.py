import contextvars
import json
import threading
import time

import pytest


@pytest.fixture
def m(pakia):
    return pakia("muhtasari.py")


def test_kichina_kinahesabiwa_kwa_herufi(m):
    assert m._hesabu_maneno("habari za leo") == 3
    assert m._hesabu_maneno("今天我们") == 2
    assert m._hesabu_maneno("今天 hello 我们") == 3
    zh = "今天我们来讲一讲怎样学习一门新的语言。" * 100
    assert m._hesabu_maneno(zh) > m.MANENO_CHINI
    vipande = m.gawa_kwa_maneno(zh, 100)
    assert len(vipande) > 1 and all(len(v) <= 200 for v in vipande) and "".join(vipande) == zh
    assert m.gawa_kwa_maneno("a b c d e", 2) == ["a b", "c d", "e"]     # Kilatini kama zamani


def test_sambamba_mpangilio_unabaki_na_nyuzi_ni_nyingi(m):
    nyuzi = set()

    def kazi(n):
        nyuzi.add(threading.get_ident())
        time.sleep(0.05 * (5 - n))              # wa kwanza anachelewa zaidi
        return n * 10
    assert m._endesha_sambamba(kazi, [0, 1, 2, 3, 4]) == [0, 10, 20, 30, 40]
    assert len(nyuzi) > 1


def test_sambamba_inahifadhi_contextvars(m):
    kifuatilia = contextvars.ContextVar("k", default=None)
    orodha = []
    kifuatilia.set(orodha)                      # kitu kinachoshirikiwa, kama KifuatiliajiWaMatumizi
    m._endesha_sambamba(lambda n: kifuatilia.get().append(n), [1, 2, 3, 4])
    assert sorted(orodha) == [1, 2, 3, 4]


def test_muhtasari_mrefu_unapiga_AI_kipande_kimoja_kimoja_na_mwisho(m):
    simu = []

    def ai(mfumo, mtumiaji):
        simu.append(1)
        return json.dumps({"muhtasari": "Video inaeleza njia za kujifunza lugha mpya kwa mazoezi ya kila siku."})
    maandishi = "neno " * (m.MANENO_YA_KIPANDE * 4)      # vipande 4 kamili
    r = m.fanya_muhtasari_refu(maandishi, piga_ai=ai)
    assert r["ok"], r
    assert len(simu) == 4 + 1                   # vipande 4 + muhtasari wa mwisho


def test_matini_ya_youtube_makosa_hayahifadhiwi_na_mafanikio_yanahifadhiwa(m, monkeypatch):
    miito = []
    majibu = [{"ok": False, "kosa": "imezuiwa", "aina_ya_kosa": "imezuiwa", "matini": ""},
              {"ok": True, "matini": "habari"}]

    def pata(kiungo, lugha=None, proxy_url=None):
        miito.append(kiungo)
        if not m.youtube_matini.toa_video_id(kiungo):
            return {"ok": False, "kosa": "kiungo", "aina_ya_kosa": "kiungo", "matini": ""}
        return majibu[min(len(miito) - 1, 1)]
    monkeypatch.setattr(m.youtube_matini, "pata_matini", pata)
    vid = "dQw4w9WgXcQ"
    assert m._pata_matini_na_cache(vid)["aina_ya_kosa"] == "imezuiwa"   # kosa linarudishwa kama ripoti
    assert m._pata_matini_na_cache(vid)["ok"]                            # kosa halikuhifadhiwa: jaribu jipya
    assert m._pata_matini_na_cache(vid)["ok"] and len(miito) == 2        # mafanikio yamehifadhiwa
    assert m._pata_matini_na_cache("kiungo kibaya")["aina_ya_kosa"] == "kiungo"   # kosa la kiungo: bila cache
