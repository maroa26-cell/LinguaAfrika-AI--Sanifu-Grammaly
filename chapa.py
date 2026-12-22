"""Chapa ya sauti kwa wasiolipia, na ubadilishaji wa WAV kuwa MP3 (WhatsApp inaikubali)."""
import subprocess

import imageio_ffmpeg

MANENO = {"sw": "Podcast hii imetengenezwa na Lingual Africa Sanifu.",
          "en": "This podcast was made with Lingual Africa Sanifu."}


def mp3(wav):
    """MP3 ya mono 44.1kHz. Hurudisha None ikishindikana."""
    try:
        return subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "44100",
             "-b:a", "96k", "-metadata", "title=Lingual Africa Sanifu Podcast", "-f", "mp3", "pipe:1"],
            input=wav, capture_output=True, check=True, timeout=180).stdout
    except Exception as e:
        print(f"[chapa] {type(e).__name__}")
        return None
