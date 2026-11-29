"""Gera uma música de fundo ORIGINAL (loop de ~34 s), sem direitos de autor de terceiros.

Uso: python tools/make_music.py   ->  assets/music.mp3
Podes trocar assets/music.mp3 por outra faixa livre de direitos quando quiseres.
"""

import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 112
BEAT = 60 / BPM
BARS = 16
TOTAL = int(SR * BEAT * 4 * BARS)
rng = np.random.default_rng(7)

left = np.zeros(TOTAL)
right = np.zeros(TOTAL)


def place(sig: np.ndarray, t: float, pan: float = 0.0, gain: float = 1.0) -> None:
    i = int(t * SR)
    if i >= TOTAL:
        return
    n = min(len(sig), TOTAL - i)
    left[i:i + n] += sig[:n] * gain * (1 - max(pan, 0))
    right[i:i + n] += sig[:n] * gain * (1 + min(pan, 0))


def env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    a = np.minimum(t / max(attack, 1e-4), 1.0)
    return a * np.exp(-t / decay)


def kick() -> np.ndarray:
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    freq = 45 + 90 * np.exp(-t * 28)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return np.sin(phase) * np.exp(-t * 9)


def clap() -> np.ndarray:
    n = int(0.22 * SR)
    noise = rng.standard_normal(n)
    noise = noise - np.convolve(noise, np.ones(8) / 8, mode="same")  # tira graves
    return noise * env(n, 0.002, 0.05)


def hat() -> np.ndarray:
    n = int(0.08 * SR)
    noise = rng.standard_normal(n)
    noise = noise - np.convolve(noise, np.ones(4) / 4, mode="same")
    return noise * env(n, 0.001, 0.018)


def tone(freq: float, dur: float, kind: str = "sine", attack: float = 0.005, decay: float = 0.3) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    if kind == "saw":
        sig = 2 * ((t * freq) % 1.0) - 1
    elif kind == "tri":
        sig = 2 * np.abs(2 * ((t * freq) % 1.0) - 1) - 1
    else:
        sig = np.sin(2 * np.pi * freq * t)
    return sig * env(n, attack, decay)


# Am - F - C - G
chords = [
    (110.00, [220.00, 261.63, 329.63]),
    (87.31, [174.61, 220.00, 261.63]),
    (130.81, [261.63, 329.63, 392.00]),
    (98.00, [196.00, 246.94, 293.66]),
]

for bar in range(BARS):
    root, notes = chords[bar % 4]
    t0 = bar * 4 * BEAT
    # pad suave
    for f in notes:
        for detune in (0.997, 1.003):
            pad = tone(f * detune, 4 * BEAT, "tri", attack=0.4, decay=3.0) * 0.05
            place(pad, t0, pan=0.3 if detune < 1 else -0.3)
    for beat in range(4):
        tb = t0 + beat * BEAT
        place(kick(), tb, gain=0.9)
        if beat in (1, 3):
            place(clap(), tb, gain=0.22)
        place(hat(), tb + BEAT / 2, gain=0.10, pan=0.2)
        # baixo em colcheias
        for half in (0, 1):
            tt = tb + half * BEAT / 2
            f = root * (2 if (beat + half) % 4 == 3 else 1)
            bass = tone(f, BEAT / 2, "saw", attack=0.004, decay=0.16) * 0.10
            place(bass, tt)
        # arpejo
        for sub in range(2):
            tt = tb + sub * BEAT / 2
            f = notes[(beat * 2 + sub) % 3] * 2
            place(tone(f, 0.5, "sine", attack=0.003, decay=0.18) * 0.07, tt, pan=-0.35 if sub else 0.35)

mix = np.stack([left, right], axis=1)
mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.6
pcm = (mix * 32767).astype(np.int16)

out = Path(__file__).resolve().parent.parent / "assets"
out.mkdir(exist_ok=True)
wav = out / "music.wav"
with wave.open(str(wav), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
subprocess.run(
    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libmp3lame", "-b:a", "128k", str(out / "music.mp3")],
    check=True,
)
wav.unlink()
print("ok:", out / "music.mp3")
