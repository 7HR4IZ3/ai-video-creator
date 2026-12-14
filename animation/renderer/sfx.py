"""Synthesized sound effects. No samples, no external services."""

import wave

import numpy as np

RATE = 48000


def _env(n, attack=0.005, release=1.0):
    t = np.arange(n) / RATE
    env = np.minimum(1.0, t / attack) * np.exp(-t * (6.0 / max(release, 1e-3)))
    return env


def pop():
    n = int(0.12 * RATE)
    t = np.arange(n) / RATE
    freq = 500 + 1500 * t / t[-1]
    return 0.5 * np.sin(2 * np.pi * np.cumsum(freq) / RATE) * _env(n, release=0.12)


def boing():
    n = int(0.6 * RATE)
    t = np.arange(n) / RATE
    freq = 180 + 90 * np.sin(2 * np.pi * 9 * t) * np.exp(-4 * t)
    return 0.6 * np.sin(2 * np.pi * np.cumsum(freq) / RATE) * _env(n, release=0.6)


def whoosh():
    n = int(0.5 * RATE)
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n)
    # Simple moving-average low-pass whose width shrinks: a rising swish
    out = np.convolve(noise, np.ones(24) / 24, mode="same")
    shape = np.sin(np.linspace(0, np.pi, n)) ** 2
    return 0.35 * out * shape


def tick():
    n = int(0.05 * RATE)
    t = np.arange(n) / RATE
    return 0.4 * np.sin(2 * np.pi * 2200 * t) * _env(n, attack=0.001, release=0.05)


SOUNDS = {"pop": pop, "boing": boing, "whoosh": whoosh, "tick": tick}


def mix(cues, duration_s, path):
    track = np.zeros(int(duration_s * RATE) + RATE)
    for name, at in cues:
        clip = SOUNDS[name]()
        start = int(at * RATE)
        track[start : start + len(clip)] += clip[: len(track) - start]
    track = track[: int(duration_s * RATE)]
    peak = np.max(np.abs(track)) or 1.0
    pcm = (track / peak * 0.8 * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(pcm.tobytes())
