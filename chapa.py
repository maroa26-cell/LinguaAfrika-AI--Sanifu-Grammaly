"""Chapa ya sauti kwa wasiolipia, na ubadilishaji wa WAV kuwa MP3 (WhatsApp inaikubali)."""
import io
import os
import subprocess
import tempfile

import imageio_ffmpeg

MANENO = {"sw": "Podcast hii imetengenezwa na Lingual Africa Sanifu.",
          "en": "This podcast was made with Lingual Africa Sanifu."}


def jalada(kichwa, chapisha_jina=True):
    """Picha ya jalada (JPEG 1000x1000) ya MP3. Hurudisha None ikishindikana."""
    try:
        from PIL import Image, ImageDraw, ImageFont

        def fonti(ukubwa):
            try:
                return ImageFont.truetype("DejaVuSans-Bold.ttf", ukubwa)
            except OSError:
                return ImageFont.load_default(size=ukubwa)

        img = Image.new("RGB", (1000, 1000))
        d = ImageDraw.Draw(img)
        for y in range(1000):                       # mandhari: bluu nzito -> kijani
            t = y / 999
            d.line([(0, y), (1000, y)], fill=(int(12 + 4 * t), int(24 + 88 * t), int(58 + 30 * t)))
        for i in range(31):                         # mawimbi ya sauti
            h = 30 + (i * 47 % 11) * 18
            x = 100 + i * 26
            d.rounded_rectangle([x, 300 - h // 2, x + 14, 300 + h // 2], radius=7, fill=(255, 196, 61))
        f, mistari = fonti(74), [""]
        for neno in kichwa.split():                 # kata kichwa kiwe na mistari isiyozidi mitatu
            jaribio = (mistari[-1] + " " + neno).strip()
            if d.textlength(jaribio, font=f) <= 840 or not mistari[-1]:
                mistari[-1] = jaribio
            else:
                mistari.append(neno)
        if len(mistari) > 3:
            mistari = mistari[:3]
            mistari[2] += "\u2026"
        for i, m in enumerate(mistari):
            d.text((500, 540 + i * 100), m, font=f, fill="white", anchor="mm")
        d.text((500, 880), "PODCAST", font=fonti(44), fill=(255, 196, 61), anchor="mm")
        if chapisha_jina:
            d.text((500, 945), "Lingual Africa Sanifu", font=fonti(34), fill="white", anchor="mm")
        nje = io.BytesIO()
        img.save(nje, "JPEG", quality=90)
        return nje.getvalue()
    except Exception as e:
        print(f"[chapa] jalada: {type(e).__name__}")
        return None


def mp3(wav, kichwa="Podcast", picha=None, chapisha_jina=True):
    """MP3 ya mono 44.1kHz yenye kichwa na picha ya jalada. Hurudisha None ikishindikana."""
    try:
        with tempfile.TemporaryDirectory() as folda:
            amri = [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", "pipe:0"]
            if picha:
                njia = os.path.join(folda, "jalada.jpg")
                with open(njia, "wb") as f:
                    f.write(picha)
                amri += ["-i", njia, "-map", "0:a", "-map", "1:v", "-c:v", "copy",
                         "-disposition:v", "attached_pic", "-metadata:s:v", "comment=Cover (front)"]
            amri += ["-ac", "1", "-ar", "44100", "-b:a", "96k", "-id3v2_version", "3", "-metadata", f"title={kichwa}"]
            if chapisha_jina:
                amri += ["-metadata", "artist=Lingual Africa Sanifu"]
            nje = os.path.join(folda, "podcast.mp3")
            subprocess.run(amri + [nje], input=wav, capture_output=True, check=True, timeout=180)
            with open(nje, "rb") as f:
                return f.read()
    except Exception as e:
        print(f"[chapa] {type(e).__name__}")
        return None


def video_jalada(wav, picha):
    """MP4 ya WhatsApp: jalada lisilosogea + sauti. Hurudisha None ikishindikana."""
    try:
        with tempfile.TemporaryDirectory() as folda:
            njia = os.path.join(folda, "jalada.jpg")
            with open(njia, "wb") as f:
                f.write(picha)
            nje = os.path.join(folda, "whatsapp.mp4")
            subprocess.run(
                [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-loop", "1", "-framerate", "2", "-i", njia,
                 "-i", "pipe:0", "-vf", "scale=720:720", "-c:v", "libx264", "-preset", "veryfast",
                 "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-ac", "1",
                 "-ar", "44100", "-shortest", "-movflags", "+faststart", nje],
                input=wav, capture_output=True, check=True, timeout=240)
            with open(nje, "rb") as f:
                return f.read()
    except Exception as e:
        print(f"[chapa] video: {type(e).__name__}")
        return None
