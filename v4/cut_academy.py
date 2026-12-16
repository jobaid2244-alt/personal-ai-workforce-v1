"""Export the first 24 cues and classroom sequence from private episode inputs."""
import os
from pathlib import Path
import re
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from classroom import compile_scene

N = 650
FPS = 24
RATE = 44100
SIZE = (720, 1280)


def stamp(value):
    hours, minutes, seconds, millis = map(int, re.split('[:,]', value))
    return 3600 * hours + 60 * minutes + seconds + millis / 1000


def read_inputs():
    text = Path("Episode1.srt").read_text(encoding="utf-8-sig").strip()
    cues = re.split(r"\n[ \t]*\n", text)[:24]
    if len(cues) != 24:
        raise ValueError("The classroom requires the first 24 Episode 1 captions")
    lines = []
    for cue in cues:
        index, times, *words = cue.splitlines()
        start, end = map(stamp, times.split(" --> "))
        if not words or not 0 <= start < end <= N / FPS + .001:
            raise ValueError(f"Check the text and timing of classroom cue {index}")
        lines.append((start, end, " ".join(words).upper()))

    samples = round(N * RATE / FPS)
    with wave.open("mix.wav", "rb") as src:
        if src.getparams()[:3] != (1, 2, RATE) or src.getnframes() < samples:
            raise ValueError("mix.wav needs at least 27.084 s of mono 44.1 kHz 16-bit PCM")
        data = np.frombuffer(src.readframes(samples), dtype="<i2").copy()
    if len(data) != samples:
        raise ValueError("mix.wav ended before the classroom sequence finished")
    data[-6600:] = data[-6600:] * np.linspace(1, 0, 6600)
    return cues, lines, data


def mouth_track(data):
    # Emphasize changes in speech over the lower-frequency score.
    samples = data.astype(float) / 32768
    voice = samples - np.convolve(samples, np.ones(111) / 111, mode="same")
    frames = np.array_split(voice, N)
    level = np.array([np.sqrt(np.mean(frame ** 2)) for frame in frames])
    level = np.convolve(level, [.18, .64, .18], mode="same")
    peak = max(.04, np.percentile(level[483:], 95))
    opening = np.clip((level - .012) / (peak - .012), 0, 1)
    return "".join(str(int(round(9 * v))) for v in opening)


def caption_rows(text, font):
    rows = []
    for word in text.split():
        if rows and font.getlength(rows[-1] + " " + word) <= 600:
            rows[-1] += " " + word
        else:
            rows.append(word)
    return rows


def cut(renderer="v4/Academy.exe"):
    cues, lines, data = read_inputs()
    font = ImageFont.truetype(os.getenv("ACADEMY_FONT", "C:/Windows/Fonts/impact.ttf"), 54)
    captions = [(a, b, caption_rows(s, font)) for a, b, s in lines]
    Path("Academy.srt").write_text("\n\n".join(cues) + "\n", encoding="utf8")
    with wave.open("Academy.wav", "wb") as dst:
        dst.setparams((1, 2, RATE, 0, "NONE", ""))
        dst.writeframes(data.tobytes())

    name = "Power_Test_V41.mp4"
    if Path("encode/mux709.exe").is_file():
        cmd = ["encode/mux709.exe", "Academy.wav", name]
    else:
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0",
               "-s", "720x1280", "-r", str(FPS), "-i", "-", "-i", "Academy.wav",
               "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac",
               "-movflags", "+faststart", name]
    env = dict(os.environ, ACADEMY_MOUTH=mouth_track(data))
    with subprocess.Popen([renderer, str(SIZE[0])], stdout=subprocess.PIPE, env=env) as render, \
            subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for frame in range(N):
            raw = render.stdout.read(SIZE[0] * SIZE[1] * 3)
            if len(raw) != SIZE[0] * SIZE[1] * 3:
                raise RuntimeError(f"Renderer stopped at frame {frame} of {N}")
            image = Image.frombytes("RGB", SIZE, raw)
            draw = ImageDraw.Draw(image)
            t = frame / FPS
            for start, end, rows in captions:
                if start <= t < end:
                    color = "#71dfff"
                    if 4.2 < t < 8.25 or t > 23:
                        color = "#61ffce"
                    elif 17.4 < t < 20.16:
                        color = "#ff6e75"
                    elif 20.16 < t < 23:
                        color = "#ffc960"
                    for j, row in enumerate(rows):
                        draw.text((360, 942 + j * 62), row, font=font, anchor="mm",
                                  fill=color if j or len(row) < 12 else "white",
                                  stroke_width=5, stroke_fill="#0c0d25")
            encoder.stdin.write(image.tobytes("raw", "BGRX"))
            if frame % 100 == 0:
                print(frame, flush=True)
        encoder.stdin.close()
        if render.wait() != 0 or encoder.wait() != 0:
            raise RuntimeError("Classroom rendering or encoding failed")


if __name__ == "__main__":
    compile_scene()
    cut()
