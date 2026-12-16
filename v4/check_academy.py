"""Check a local classroom export without making any network requests."""
import json
from fractions import Fraction
from pathlib import Path
import subprocess
import wave

from cut_academy import FPS, N, RATE, SIZE, mouth_track, read_inputs


def check():
    video = "Power_Test_V41.mp4"
    cues, lines, data = read_inputs()
    if Path("Academy.srt").read_text(encoding="utf-8-sig").strip() != "\n\n".join(cues):
        raise ValueError("Academy.srt does not match the first 24 input cues")
    for previous, current in zip(lines, lines[1:]):
        if current[0] < previous[1]:
            raise ValueError(f"Overlapping captions near {current[0]} seconds")
    with wave.open("Academy.wav", "rb") as track:
        if track.getparams()[:3] != (1, 2, RATE) or track.getnframes() != len(data):
            raise ValueError("Unexpected Academy.wav format or duration")
        if track.readframes(len(data)) != data.tobytes():
            raise ValueError("Academy.wav differs from the input trim and fade")
    if max(mouth_track(data)[483:]) == "0":
        raise ValueError("Check the dialogue level during the final exchange")

    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", video
    ])
    streams = {s["codec_type"]: s for s in json.loads(result)["streams"]}
    if not {"video", "audio"} <= streams.keys():
        raise ValueError("The MP4 must contain both picture and sound")
    picture = streams["video"]
    if (picture["width"], picture["height"]) != SIZE:
        raise ValueError("Expected a 720 by 1280 frame")
    if int(picture["nb_read_frames"]) != N or Fraction(picture["avg_frame_rate"]) != FPS:
        raise ValueError("Expected 650 frames at 24 fps")
    for kind in ("audio", "video"):
        if abs(float(streams[kind]["duration"]) - N / FPS) > 1 / FPS:
            raise ValueError(f"{kind} duration differs from the timeline by over a frame")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", video,
                    "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
    print(f"Decoded {N} frames at {FPS} fps. Audio timing and {len(cues)} caption cues passed.")


if __name__ == "__main__":
    check()
