#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Музыкальная подложка для рекламного ролика «Тройка»: мягкий эмбиент-пад.
Am - F - C - G, 48 с, стерео, тёплый лоу-фай характер, без ударных."""
import numpy as np
import wave

SR = 44100
DUR = 48.0
N = int(SR * DUR)
t = np.arange(N) / SR

# аккорды (частоты основного тона, Гц): Am (220), F (174.6), C (261.6->130.8), G (196)
CHORDS = [
    [220.00, 261.63, 329.63],          # A3 C4 E4
    [174.61, 220.00, 261.63],          # F3 A3 C4
    [130.81, 196.00, 261.63],          # C3 G3 C4
    [196.00, 246.94, 293.66],          # G3 B3 D4
]
seg = DUR / len(CHORDS)

left = np.zeros(N)
right = np.zeros(N)

def note(freq, t_arr, detune=0.15):
    """Тёплая нота: основной тон + октава + квинта, мягкие обертоны."""
    w = (np.sin(2 * np.pi * freq * t_arr) * 0.55 +
         np.sin(2 * np.pi * freq * 2 * t_arr) * 0.18 +
         np.sin(2 * np.pi * freq * 1.5 * t_arr + 0.7) * 0.12 +
         np.sin(2 * np.pi * (freq + detune) * t_arr) * 0.15)
    return w

for i, ch in enumerate(CHORDS):
    a = int(i * seg * SR)
    b = int(min((i + 1) * seg + 1.2, DUR) * SR)  # перекрытие аккордов
    n = b - a
    tt = np.arange(n) / SR
    env = np.ones(n)
    at = int(0.9 * SR)              # атака 0.9 с
    rl = int(1.4 * SR)              # релиз 1.4 с
    env[:at] = np.linspace(0, 1, at) ** 2
    env[-rl:] *= np.linspace(1, 0, rl) ** 1.5
    pan = 0.5 + 0.22 * np.sin(i * 1.7)
    for f in ch:
        w = note(f, tt)
        left[a:b] += w * env * (1 - pan) * 0.22
        right[a:b] += w * env * pan * 0.22

# лёгкая виниловая текстура + мягкий шум воздуха
rng = np.random.default_rng(42)
air = rng.normal(0, 1, N) * 0.0016
air = np.convolve(air, np.ones(96) / 96, mode="same")
left += air
right += air

# нормализация до ~-14 LUFS-подобного уровня
peak = max(np.abs(left).max(), np.abs(right).max())
k = 0.30 / peak
left *= k
right *= k

pcm = np.empty(2 * N, dtype=np.int16)
pcm[0::2] = (left * 32767).astype(np.int16)
pcm[1::2] = (right * 32767).astype(np.int16)
with wave.open("/home/z/my-project/scripts/adwork/aud/music.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("music.wav ok:", int(DUR), "s")
