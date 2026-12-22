"""Synthetisiert die Road-to-Prime Soundeffekte (48 kHz, Stereo, WAV) nach motion/public/sfx/.

whoosh_in / whoosh_out  Widget kommt rein / geht raus
tick                    Zähler-Klick (Schritte-Segmente, Ladebalken)
pop                     Mahlzeit / Element ploppt rein
load                    Ladebalken lädt (aufsteigender Blip)
shimmer                 Glanz über den Balken
success                 Geschafft (heller Akkord-Chime)
fail                    Nicht geschafft (tiefes Doppel-Buzz)
impact                  Dumpfer Schlag (Fail-Shake)
pulse                   Spannung vor dem Ergebnis (Herzschlag)
riser                   Kalender füllt sich
"""
import numpy as np, wave
from pathlib import Path

SR = 48000
OUT = Path(__file__).resolve().parent.parent / "motion" / "public" / "sfx"
rng = np.random.default_rng(7)

def t(d): return np.arange(int(SR * d)) / SR

def env(n, a=0.005, r=0.1, shape=3.0):
    x = np.ones(n); A = max(1, int(a * SR)); R = max(1, int(r * SR))
    x[:A] = np.linspace(0, 1, A)
    x[-R:] *= np.linspace(1, 0, R) ** shape
    return x

def lowpass(x, fc):
    # Ein-Pol-Tiefpass, fc darf ein Array (Sweep) sein
    fc = np.broadcast_to(fc, x.shape)
    a = np.exp(-2 * np.pi * fc / SR); y = np.zeros_like(x); s = 0.0
    for i in range(len(x)):
        s = (1 - a[i]) * x[i] + a[i] * s; y[i] = s
    return y

def bandnoise(d, f0, f1):
    n = rng.standard_normal(len(t(d)))
    f = np.geomspace(f0, f1, len(n))
    return lowpass(n, f * 1.6) - lowpass(n, f * 0.6)

def tone(d, f, kind="sine"):
    ph = 2 * np.pi * np.cumsum(np.broadcast_to(f, t(d).shape)) / SR
    if kind == "tri": return 2 / np.pi * np.arcsin(np.sin(ph))
    if kind == "saw": return 2 * ((ph / (2 * np.pi)) % 1) - 1
    return np.sin(ph)

def reverb(x, amt=0.25, decay=0.35):
    tail = int(SR * decay * 2); y = np.concatenate([x, np.zeros(tail)])
    for dly, g in [(0.029, .5), (0.047, .4), (0.071, .32), (0.113, .25), (0.167, .18)]:
        k = int(dly * SR); y[k:] += amt * g * y[:-k]
    return y

def norm(x, peak=0.8): return x / (np.max(np.abs(x)) + 1e-9) * peak

def save(name, x, width=0.25):
    x = norm(x)
    d = int(0.0006 * SR)  # leichte Stereobreite
    L, R = x, np.concatenate([np.zeros(d), x[:-d]]) * (1 - width) + x * width
    data = (np.stack([L, R], 1) * 32767).astype("<i2")
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
    print("sfx", name, f"{len(x)/SR:.2f}s")

def build():
    d = 0.42; x = bandnoise(d, 300, 5000) * env(len(t(d)), a=0.25, r=0.17, shape=2)
    save("whoosh_in", reverb(x, .2))
    d = 0.3; x = bandnoise(d, 4000, 250) * env(len(t(d)), a=0.03, r=0.25, shape=2)
    save("whoosh_out", x * 0.8)
    d = 0.03; x = (tone(d, 2600) * 0.6 + rng.standard_normal(len(t(d))) * 0.4) * np.exp(-t(d) * 180)
    save("tick", x, 0)
    d = 0.12; f = 300 + 900 * np.exp(-t(d) * 40); x = tone(d, f) * np.exp(-t(d) * 35)
    save("pop", reverb(x, .15, .2))
    d = 0.9; f = np.geomspace(320, 1280, len(t(d)))
    x = (tone(d, f, "tri") * 0.5 + tone(d, f * 2) * 0.2) * env(len(t(d)), a=0.05, r=0.2)
    x *= 0.6 + 0.4 * (np.sin(2 * np.pi * 18 * t(d)) > 0)  # "Daten"-Gating
    save("load", reverb(x, .2))
    d = 0.6; x = sum(tone(d, f) * np.exp(-t(d) * (8 + i * 2)) for i, f in enumerate([3136, 3951, 4699, 5274]))
    x += bandnoise(d, 6000, 9000) * 0.3 * env(len(t(d)), a=0.1, r=0.4)
    save("shimmer", reverb(x * env(len(t(d)), a=0.02, r=0.3), .35, .4))
    notes = [523.25, 659.25, 783.99, 1046.5]; d = 1.4; x = np.zeros(len(t(d)))
    for i, f in enumerate(notes):
        k = int(i * 0.07 * SR); tt = t(d - i * 0.07)
        x[k:k + len(tt)] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 3.2)
    save("success", reverb(x, .35, .5))
    d = 0.75; x = np.zeros(len(t(d)))
    for k0, f0 in [(0, 233), (0.24, 196)]:
        tt = t(0.32); s = tone(0.32, f0 * np.linspace(1, .94, len(tt)), "saw") + tone(0.32, f0 * 1.01, "saw")
        k = int(k0 * SR); x[k:k + len(tt)] += lowpass(s, 900) * env(len(tt), a=0.01, r=0.12)
    save("fail", reverb(x, .2))
    d = 0.35; f = 140 * np.exp(-t(d) * 9) + 45
    x = tone(d, f) * np.exp(-t(d) * 12) + lowpass(rng.standard_normal(len(t(d))), 400) * np.exp(-t(d) * 30) * 2
    save("impact", x, 0)
    d = 0.4; x = np.zeros(len(t(d)))
    for k0, g in [(0, 1), (0.16, .7)]:
        tt = t(0.15); k = int(k0 * SR); x[k:k + len(tt)] += g * tone(0.15, 70 * np.exp(-tt * 6) + 40) * np.exp(-tt * 25)
    save("pulse", x, 0)
    d = 1.6; f = np.geomspace(200, 1600, len(t(d)))
    x = (tone(d, f, "tri") * 0.3 + bandnoise(d, 500, 8000) * 0.7) * env(len(t(d)), a=1.3, r=0.25, shape=1.5)
    save("riser", reverb(x, .3))

if __name__ == "__main__":
    build()
