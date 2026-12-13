import sys
import types

import pytest

import youtube_matini as y


@pytest.mark.parametrize("kiungo,tarajio", [
    ("dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://youtu.be/dQw4w9WgXcQ?t=5", "dQw4w9WgXcQ"),
    ("youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://m.youtube.com/watch?v=dQw4w9WgXcQ&list=x", "dQw4w9WgXcQ"),
    ("  dQw4w9WgXcQ\n", "dQw4w9WgXcQ"),
    ("programming", None),          # neno la kawaida la herufi 11 si msimbo
    ("hello", None), ("", None), (None, None),
    ("https://example.com/watch?v=dQw4w9WgXcQ", None),
])
def test_toa_video_id(kiungo, tarajio):
    assert y.toa_video_id(kiungo) == tarajio


def test_safisha_matini():
    f = y.safisha_matini
    assert f(["it&amp;#39;s", "[Music]", "[Applause]", "[Muziki] habari"]) == "it's habari"
    assert f(["see [1] and [sic]"]) == "see [1] and [sic]"          # maudhui halali yanabaki
    assert f(["\u266a la la \u266b", "[Music playing]", ">> hi"]) == "la la hi"
    assert f(["a &lt;b&gt; c"]) == "a <b> c"


class Mf:
    def __init__(self, msimbo, kiotomatiki, maandishi="Habari [Music] dunia"):
        self.language_code, self.is_generated, self._m = msimbo, kiotomatiki, maandishi

    def fetch(self):
        return [types.SimpleNamespace(text=self._m)]


@pytest.mark.parametrize("orodha,tarajio", [
    ([Mf("en", True), Mf("fr", False)], "en"),    # kiotomatiki ya lugha inayopendelewa
    ([Mf("sw", True), Mf("en", False)], "en"),    # binadamu anashinda kiotomatiki
    ([Mf("fr", True), Mf("de", False)], "de"),    # hakuna inayopendelewa: binadamu kwanza
    ([Mf("en-US", False)], "en-US"),
])
def test_chagua(orodha, tarajio):
    assert y._chagua(orodha, ("sw", "en")).language_code == tarajio


def test_chagua_tupu():
    with pytest.raises(y._HakunaManukuu):
        y._chagua([], ("sw",))


def _maktaba_bandia(monkeypatch, **madarasa):
    m = types.ModuleType("youtube_transcript_api")
    for jina, d in madarasa.items():
        setattr(m, jina, d)
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", m)


def _yt_mpya(orodha):
    class YT:
        def __init__(self, **k): pass
        def list(self, v):
            if isinstance(orodha, Exception):
                raise orodha
            return orodha
    return YT


def test_pata_matini_mafanikio(monkeypatch):
    _maktaba_bandia(monkeypatch, YouTubeTranscriptApi=_yt_mpya([Mf("sw", False), Mf("en", True)]))
    r = y.pata_matini("dQw4w9WgXcQ")
    assert r["ok"] and r["matini"] == "Habari dunia" and r["maneno"] == 2
    assert r["lugha_msimbo"] == "sw" and r["lugha_jina"] == "Kiswahili" and r["ni_ya_kiotomatiki"] is False
    assert r["lugha_zilizopo"] == ["Kiswahili", "Kiingereza (English) (kiotomatiki)"]   # orodha ya MAANDISHI
    assert ", ".join(r["lugha_zilizopo"][:8])                                           # muhtasari.py inafanya hivi


def test_pata_matini_makosa(monkeypatch):
    class RequestBlocked(Exception): pass
    class IpBlocked(RequestBlocked): pass
    _maktaba_bandia(monkeypatch, YouTubeTranscriptApi=_yt_mpya(IpBlocked("http://u:siri@h:1")))
    r = y.pata_matini("dQw4w9WgXcQ")
    assert not r["ok"] and r["aina_ya_kosa"] == "imezuiwa" and "siri" not in r["kosa"]   # proxy_url haivuji
    assert r["video_id"] == "dQw4w9WgXcQ"

    import requests
    _maktaba_bandia(monkeypatch, YouTubeTranscriptApi=_yt_mpya(requests.exceptions.ReadTimeout("x")))
    assert y.pata_matini("dQw4w9WgXcQ")["aina_ya_kosa"] == "mtandao"

    _maktaba_bandia(monkeypatch, YouTubeTranscriptApi=_yt_mpya([]))
    assert y.pata_matini("dQw4w9WgXcQ")["aina_ya_kosa"] == "hakuna_manukuu"

    assert y.pata_matini("xx")["aina_ya_kosa"] == "kiungo"


def test_pata_matini_toleo_la_zamani(monkeypatch):
    class Zamani:
        @staticmethod
        def list_transcripts(v, proxies=None):
            return [Mf("en", False)]
    _maktaba_bandia(monkeypatch, YouTubeTranscriptApi=Zamani)
    assert y.pata_matini("dQw4w9WgXcQ")["ok"]


def test_idadi_ya_maneno_kichina():
    assert y._idadi_ya_maneno("今天我们来学习") == 7
    assert y._idadi_ya_maneno("habari za leo") == 3
