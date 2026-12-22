"""Video ya MP4 yenye manukuu yaliyoandikwa ndani yake (yanaonekana WhatsApp bila faili la SRT)."""
import os
import subprocess
import tempfile
import textwrap

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

import manukuu

UKUBWA = 720


NOTO = "/usr/share/fonts/truetype/noto/"      # fonts-noto-core (packages.txt)
DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _fonti(herufi, ukubwa):
    o = ord(herufi)
    if 0x0600 <= o <= 0x08FF or 0xFB50 <= o <= 0xFEFF:
        njia = (NOTO + "NotoNaskhArabic-Regular.ttf", DEJAVU)
    elif 0x1200 <= o <= 0x139F or 0x2D80 <= o <= 0x2DDF or 0xAB00 <= o <= 0xAB2F:
        njia = (NOTO + "NotoSansEthiopic-Regular.ttf",)
    else:
        njia = (NOTO + "NotoSans-Regular.ttf",)
    for n in njia:
        if os.path.exists(n):
            return ImageFont.truetype(n, ukubwa, layout_engine=ImageFont.Layout.BASIC)
    return ImageFont.load_default(size=ukubwa)


def _mstari(d, maandishi, y, ukubwa, rangi):
    """Huchora mstari mmoja katikati, kila kikundi cha herufi kwa fonti yake (Kiarabu huunganishwa, kulia-kushoto)."""
    try:                                  # zikikosekana, video bado inatengenezwa; Kiarabu tu hakiunganishwi
        import arabic_reshaper
        from bidi.algorithm import get_display
        maandishi = get_display(arabic_reshaper.reshape(maandishi))
    except ImportError:
        print("[video] arabic-reshaper/python-bidi hazijasakinishwa")
    vikundi = []
    for h in maandishi:
        f = _fonti(h, ukubwa)
        if vikundi and vikundi[-1][1].path == f.path:
            vikundi[-1][0] += h
        else:
            vikundi.append([h, f])
    x = (UKUBWA - sum(d.textlength(m, font=f) for m, f in vikundi)) / 2
    for m, f in vikundi:
        d.text((x, y), m, font=f, fill=rangi, anchor="ls")
        x += d.textlength(m, font=f)


def _picha(maandishi, njia):
    p = Image.new("RGB", (UKUBWA, UKUBWA), (14, 20, 40))
    d = ImageDraw.Draw(p)
    _mstari(d, "Lingual Africa Sanifu", 100, 40, (230, 126, 0))
    mistari = textwrap.wrap(maandishi, 32)
    y = UKUBWA / 2 - 28 * len(mistari) + 40
    for i, m in enumerate(mistari):
        _mstari(d, m, y + 56 * i, 36, "white")
    p.save(njia)


def mp4(wav, ratiba):
    """Hurudisha bytes za MP4, au None ikishindikana."""
    try:
        with tempfile.TemporaryDirectory() as folda:
            orodha, t = [], 0.0

            def weka(maandishi, muda):
                jina = f"{len(orodha)}.png"
                _picha(maandishi, os.path.join(folda, jina))
                orodha.append((jina, muda))

            for v in manukuu.vipande(ratiba):
                if v["mwanzo"] - t > 0.05:
                    weka("", v["mwanzo"] - t)
                weka(v["maandishi"], max(v["mwisho"] - v["mwanzo"], 0.05))
                t = v["mwisho"]
            weka("", 1.0)
            with open(os.path.join(folda, "o.txt"), "w") as f:
                f.write("".join(f"file '{j}'\nduration {m:.3f}\n" for j, m in orodha) + f"file '{orodha[-1][0]}'\n")
            with open(os.path.join(folda, "s.wav"), "wb") as f:
                f.write(wav)
            subprocess.run(
                [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "concat", "-i", "o.txt", "-i", "s.wav",
                 "-vf", "fps=10,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
                 "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-shortest", "-movflags", "+faststart", "v.mp4"],
                cwd=folda, check=True, capture_output=True, timeout=300)
            with open(os.path.join(folda, "v.mp4"), "rb") as f:
                return f.read()
    except Exception as e:
        print(f"[video] {type(e).__name__}")
        return None
