"""Mirror Awakening. Run from the project root with NumPy and voice/8.wav."""

from pathlib import Path
import wave
import numpy as np


RATE = 44100
SIZE = 10 * RATE
TAU = 2 * np.pi
CAPTIONS = [
    (2750, 4500, "I stood completely still."),
    (4875, 6667, "But my reflection moved."),
    (8000, 9083, "What are you?"),
]


def timestamp(ms):
    return f"00:00:{ms // 1000:02},{ms % 1000:03}"


def render():
    rng = np.random.default_rng(604)
    t = np.arange(SIZE) / RATE
    bed = np.zeros(SIZE)
    voice = np.zeros(SIZE)
    duck = np.ones(SIZE)

    def env(start, stop, attack, release):
        up = np.clip((t - start) / attack, 0, 1)
        down = np.clip((stop - t) / release, 0, 1)
        return np.sin(np.minimum(up, down) * np.pi / 2) ** 2

    def wind(low, high):
        f = np.fft.rfftfreq(SIZE, 1 / RATE)
        z = rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))
        shape = (1 - np.exp(-(f / low) ** 4)) * np.exp(-(f / high) ** 4)
        a = np.fft.irfft(z * shape)
        return a / a.std()

    def layer(target, start, signal, gain=1):
        index = round(start * RATE)
        out = target[index:index + len(signal)]
        out += gain * signal[:len(out)]

    def hit(at, pitch, gain, decay, bend=0, attack=.004):
        u = np.arange(round(8 * RATE * decay)) / RATE
        phase = TAU * (pitch * u + bend * .04 * (1 - np.exp(-u / .04)))
        layer(bed, at, np.sin(phase) * np.exp(-u / decay) *
              (1 - np.exp(-u / attack)), gain)

    with wave.open("voice/8.wav", "rb") as source:
        assert source.getparams()[:3] == (1, 2, RATE)
        kai = np.frombuffer(source.readframes(source.getnframes()), "<i2") / 32768
    # Regions are speech-aligned trim points in the approved Episode 1 recording.
    assert 4.70 <= len(kai) / RATE <= 4.80, "Unexpected source, check speech alignment"
    for (ms, end, _), (a, b, speed) in zip(CAPTIONS, [
        (.07, 1.45, .965), (1.94, 3.28, .95), (3.90, 4.70, .91)
    ]):
        start = ms / 1000
        clip = kai[round(a * RATE):round(b * RATE)]
        clip = np.interp(np.arange(0, len(clip), speed), np.arange(len(clip)), clip)
        clip[:220] *= np.linspace(0, 1, 220)
        clip[-220:] *= np.linspace(1, 0, 220)
        layer(voice, start, clip)
        for delay, gain in [(.044, .08), (.093, .06), (.163, .045), (.244, .023)]:
            layer(voice, start + delay, clip, gain)
        duck -= .48 * env(start - .13, end / 1000 + .10, .13, .35)

    rumble, air, grit = wind(72, 255), wind(380, 1450), wind(1500, 4200)
    bed += .008 * rumble + .003 * air
    # A suspended D chord gradually destabilizes as the reflection breaks away.
    for hz, vol, start, end in [
        (73.42, .037, 0, 8.0), (110, .024, 0, 4.65), (146.83, .022, 0, 8.2),
        (220, .018, .4, 4.8), (233.08, .026, 3.3, 7.8),
        (155.56, .026, 4.35, 7.85), (293.66, .021, 5.6, 7.9)
    ]:
        for detune in (-.38, .38):
            bed += vol * env(start, end, 1, .52) * np.sin(
                TAU * ((hz + detune) * t + .08 * np.sin(1.8 * t + hz)))

    for at, pitch in [(.04, 587.33), (1.24, 440), (2.24, 466.16), (4.05, 622.25)]:
        for mult, volume in [(1, .06), (2.02, .012), (3.01, .005)]:
            hit(at, pitch * mult, volume, .65 / mult, attack=.014)

    # Heel and sole impacts plus a quieter wall return.
    for i, at in enumerate([.25, .75, 1.25, 1.75, 2.25, 2.75, 8.6]):
        v = [.70, .82, .86, 1., .91, .68, 1.12][i]
        hit(at, 89 + i % 2 * 9, .17 * v, .065, 92)
        hit(at + .046, 143, .072 * v, .068, 71)
        hit(at + .103, 111, .026 * v, .1)
        bed += v * (.070 * rumble + .038 * air) * env(at, at+.122, .005, .117)
        bed += v * (.015 * grit + .022 * air) * env(at-.062, at+.027, .049, .04)

    bed += (.024 * air + .03 * rumble) * env(4.1, 5.44, 1.0, .34)
    for k, freq in enumerate([1174.66, 1761.99, 2343.3, 1322.3]):
        hit(5.08 + k*.018, freq, .055/(k+1), .62, attack=.002)
    bed += .032 * air * env(5.36, 6.22, .64, .22)
    hit(6, 62, .235, .31, 152)
    hit(6, 124, .088, .33, 103)
    bed += env(6, 7.84, .16, .5) * (.034 * np.sin(TAU*(390*t + 2*np.sin(7*t))) +
                                   .018 * np.sin(TAU*784*t))
    for at in (7.10, 7.21, 7.44):
        bed += env(at, at + .063, .003, .06) * (.04 * grit + .032 * air)
        hit(at, 119, .14, .046, 144)
    for at in (7.35, 8.06, 8.70):
        hit(at, 72, .17, .075, 35)
        hit(at + .125, 95, .115, .06, 37)
    bed += (.05 * rumble + .019 * air) * env(8.78, 9.38, .39, .21)
    for hz, vol in [(55, .27), (110, .14), (165, .068), (220, .043), (415.3, .031)]:
        hit(9.17, hz, vol, .30, 130)
    bed += (.095 * rumble + .04 * air + .019 * grit) * env(9.17, 9.53, .003, .357)

    result = .90 * np.tanh(1.58 * (voice + bed * duck)) * env(0, 10, .028, .18)
    assert len(result) == SIZE and np.isfinite(result).all()
    with wave.open("mirror.wav", "wb") as output:
        output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        output.writeframes(np.rint(result * 32767).astype("<i2").tobytes())
    Path("Mirror.srt").write_text("\n".join(
        f"{n}\n{timestamp(a)} --> {timestamp(b)}\n{line}\n"
        for n, (a, b, line) in enumerate(CAPTIONS, 1)), encoding="utf-8")
    print("Peak and RMS (dBFS):", 20 * np.log10([abs(result).max(), result.std()]))


if __name__ == "__main__":
    render()
