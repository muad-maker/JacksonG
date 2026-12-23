#!/usr/bin/env python3
"""Tag 1 – Schnittliste (EDL) -> project.json + work/words.json.

Jede Zeile: Quelle, Start, Ende (Sekunden im Rohclip), Bildausschnitt x (0..1), Zoom.
Schnittpunkte werden auf die nächste Atempause gelegt (Energie < Grundrauschen + 7 dB),
Zeilen mit lock=True bleiben exakt (Schnitt mitten im Satz, an einem Verschlusslaut).
Untertitel kommen aus der Whisper-Erkennung der Rohclips (medium), korrigiert und auf die Timeline umgerechnet.
"""
import json, wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
FPS = 25
A, B = "C0981", "C0982"   # A = Mekka vor dem Haram (Nacht), B = Café

#        src  start   end    x     zoom  lock   Text (zur Kontrolle)
EDL = [
    (A,  54.30,  56.60, .42, 1.00, False, "Heute ist Tag 1 von 100."),
    (A,  11.42,  13.72, .44, 1.12, False, "Assalamu alaikum Leute. Was geht ab? Mein Name ist Muad."),
    (A,  14.08,  17.94, .47, 1.00, False, "Wie ihr seht, bin ich gerade in Mekka, vor dem Haram."),
    (A,  18.26,  20.92, .47, 1.12, False, "Ich habe meine Umrah gemacht und mir eine Sache geschworen."),
    (A,  21.12,  23.46, .46, 1.00, False, "Und zwar, dass ich ab heute mein Leben verändere."),
    (A,  29.96,  31.86, .56, 1.00, False, "Wir haben 23:59 Uhr."),
    (A,  32.84,  33.56, .50, 1.00, False, "Ab genau jetzt"),
    (A,  35.24,  36.40, .48, 1.00, False, "gehen 100 Tage."),
    (A,  36.50,  37.875, .48, 1.12, True,  "Für 100 Tage mache ich mir eine"),
    (A,  39.50,  41.86, .48, 1.00, True,  "große Challenge. Zwar möchte ich abnehmen."),
    (A,  42.60,  44.66, .44, 1.12, False, "Das ist das größte Hindernis, das bis jetzt in meinem Leben war."),
    (B,  36.95,  38.52, .43, 1.00, True,  "Wie funktioniert diese Challenge eigentlich genau?"),
    (B,  39.08,  42.94, .43, 1.12, False, "Ich möchte innerhalb dieser 100 Tage jeden Tag 10.000 Schritte machen"),
    (B,  43.82,  48.40, .43, 1.00, False, "und 2.300 Kalorien essen und wenn möglich eine Sporteinheit machen."),
    (B,  48.56,  52.58, .43, 1.12, False, "Ich weiß, das wird nicht jeden Tag möglich sein, aber ich versuche, es so oft wie möglich zu machen."),
    (B,  73.68,  75.96, .43, 1.00, True,  "Wir haben jetzt den 23. Dezember."),
    (B,  76.22,  78.20, .43, 1.12, False, "In genau 100 Tagen ist der 1. April."),
    (B,  79.00,  80.68, .43, 1.00, False, "Und da möchte ich mit der Challenge fertig sein."),
    (B, 107.24, 111.34, .43, 1.12, False, "Natürlich ist mein Ziel jetzt abzunehmen, aber gleichzeitig möchte ich auch etwas fit und sportlich werden."),
    (B, 112.20, 115.58, .43, 1.00, False, "Deswegen mache ich mir bestimmte Challenges, wie zum Beispiel wie viele Liegestütze ich schaffe,"),
    (B, 116.18, 118.92, .43, 1.12, False, "ob ich einen Klimmzug vielleicht schaffe, wer weiß."),
    (B, 125.18, 126.72, .43, 1.00, True, "Morgen fliege ich zurück nach Deutschland."),   # nur der 2. Anlauf (1. war doppelt)
    (B, 127.60, 129.64, .43, 1.12, False, "Das heißt, ab da wird es richtig anfangen."),
    (B, 129.72, 130.56, .43, 1.00, False, "Ich fange aber jetzt schon an,"),
    (B, 132.02, 132.62, .43, 1.12, False, "also keine Ausreden."),
]

# Wort-Korrekturen für die Untertitel (Whisper-Text -> richtig)
FIX = {"Kim": "Klimm", "-Zug": "zug", "viele": "wie viele", ",50": ":59", "Euro.": "Uhr.", ".59": ":59",
       ".000": ".000", ".300": ".300"}
JOIN_NEXT = {"23", "10", "2", "Kim"}   # mit dem folgenden Token zu einem Wort verbinden

# Handgesetzte Wörter, wo Whisper zwei Anläufe zusammengezogen hat
OVERRIDE = {(B, 125.18): [("Morgen", 125.30, 125.52), ("fliege", 125.52, 125.72), ("ich", 125.72, 125.86),
                          ("zurück", 125.86, 126.10), ("nach", 126.10, 126.25), ("Deutschland.", 126.25, 126.62)]}
DROP = {(B, 115.58)}   # von Whisper erfundenes "Aber" in einer Pause

KEYWORDS = ["mekka", "haram", "umrah", "leben", "100", "challenge", "abnehmen", "10.000", "2.300", "sporteinheit",
            "april", "liegestütze", "klimmzug", "ausreden", "23:59"]


def energy(name):
    w = wave.open(str(HERE / "work" / f"{name}.wav"))
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    hop = 160  # 10 ms @ 16 kHz
    n = len(a) // hop
    db = 20 * np.log10(np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    return db, np.percentile(db, 12) + 7


def refine(db, thr, s, e):
    i = lambda t: int(round(t * 100))
    # Start: von der Wortgrenze rückwärts bis zur ersten ruhigen Stelle, dann 40 ms Luft
    st = s
    for k in range(i(s) + 2, i(s) - 16, -1):
        if db[k] < thr:
            st = k / 100 - 0.04; break
    en = e
    for k in range(i(e) - 2, i(e) + 22):
        if db[k] < thr:
            en = k / 100 + 0.06; break
    return round(st, 3), round(en, 3)


def main():
    db = {n: energy(n) for n in (A, B)}
    words_src = {n: json.load(open(HERE / "work" / f"{n}_txm.json"))["words"] for n in (A, B)}
    clips, words, t = [], [], 0.0
    report = []
    for idx, (src, s, e, x, z, lock, text) in enumerate(EDL):
        if not lock:
            s2, e2 = refine(*db[src], s, e)
        else:
            s2, e2 = s, e
        s2, e2 = round(round(s2 * FPS) / FPS, 3), round(round(e2 * FPS) / FPS, 3)   # auf Frame-Raster, sonst driftet Ton/Bild
        dur = round(e2 - s2, 3)
        look = "slog_cafe" if src == B else "slog_mekka"   # S-Log3-Grade pro Szene (grade/slog_grade.py)
        orig = HERE / "raw" / "orig" / f"{src}.MP4"     # Kamera-Original (4K) statt 720p-Vorschau, gleiche Zeitbasis
        clip = {"file": f"raw/orig/{src}.MP4" if orig.exists() else f"raw/{src}.mp4", "start": s2, "end": e2,
                "crop_x": x, "zoom": z, "fade": 0.012, "look": look}
        cy = 0.38 if src == B else 0.32                   # Gesichtshöhe im Bild
        clip["relight"] = "vignette=angle=0.5"                 # weiches Masking, zentriert (kein harter Rand)
        if orig.exists():
            clip["denoise"] = "hqdn3d=1.2:1:3:2.5"          # nur leicht: echtes 4K braucht kaum Glättung
        clips.append(clip)
        report.append(f"{idx:2d} {src} {s2:7.2f}-{e2:7.2f} ({dur:4.2f}s) @ {t:6.2f}  {text}")
        def inside(w):
            if (src, w["s"]) in DROP: return False
            if s2 - 0.06 <= w["s"] < e2: return True
            ov = min(w["e"], e2) - max(w["s"], s2)
            if w["e"] > w["s"] and ov > 0.5 * (w["e"] - w["s"]): return True
            return w["e"] == w["s"] and e2 <= w["s"] <= e2 + 0.2   # Whisper setzt manche Endwörter ohne Länge hinter die Pause
        seg = ([{"w": w, "s": ws, "e": we} for w, ws, we in OVERRIDE[(src, s)]] if (src, s) in OVERRIDE
               else [w for w in words_src[src] if inside(w)])
        # Tokens reparieren und zusammenführen
        toks = []
        for w in seg:
            txt = FIX.get(w["w"], w["w"])
            if toks and toks[-1]["join"]:
                toks[-1]["w"] += txt.lstrip("-"); toks[-1]["e"] = w["e"]; toks[-1]["join"] = False
                continue
            toks.append({"w": txt, "s": w["s"], "e": w["e"], "join": w["w"] in JOIN_NEXT})
        for k in toks:
            words.append({"w": k["w"], "s": round(max(k["s"], s2) - s2 + t, 3), "e": round(min(k["e"], e2) - s2 + t, 3)})
        t = round(t + dur, 3)
    # Fester Satzbeginn groß
    for w in words:
        if w["w"] == "Zwar": w["w"] = "Zwar"
    print("\n".join(report)); print(f"Gesamt: {t:.2f}s")
    (HERE / "work").mkdir(exist_ok=True)
    (HERE / "work" / "words_edit.json").write_text(json.dumps(words, ensure_ascii=False, indent=1))
    json.dump({"timeline": [[r.split()[0], r] for r in report], "total": t}, open(HERE / "work" / "edl_report.json", "w"), ensure_ascii=False)

    def at(seg_idx, src_time=None):
        """Timeline-Zeit eines Moments: Clip-Index + Zeit im Rohclip (oder Clip-Anfang)."""
        tt = 0.0
        for k, c in enumerate(clips):
            if k == seg_idx:
                return round(tt + ((src_time - c["start"]) if src_time is not None else 0), 3)
            tt += c["end"] - c["start"]
    seg_dur = lambda a, b: sum(c["end"] - c["start"] for c in clips[a:b + 1])
    F = lambda sec: int(round(sec * FPS))

    clock_at = at(5)
    rules_at = at(12, 40.95)
    cal_at = at(16)
    outro_at = at(22)
    # Querformat: Grafik-Ebenen (hochkant gebaut) werden skaliert und rechts neben Muad platziert.
    S = 0.80
    def side(yc, dx=1150):   # yc = Kartenmitte in der Hochkant-Ebene -> vertikal mittig ins Bild
        return {"scale": S, "dx": dx, "dy": int(1080 - (2160 - 3840 * S) / 2 - yc * S)}
    head = {"scale": 0.85, "dx": 1000, "dy": int(110 + (3840 * 0.85 - 2160) / 2 - 260 * 0.85)}   # Ladebalken oben rechts, nicht über dem Gesicht
    graphics = [
        {"type": "Header", "at": 0.0, **head, "props": {"fps": FPS}},
        {"type": "Clock", "at": clock_at, **side(1300),
         "props": {"fps": FPS, "frames": F(seg_dur(5, 7)) + 8, "flipAt": F(at(6, 33.40) - clock_at),
                   "from": "23:59", "to": "00:00", "label": "Tag 1 startet", "caption": "Mekka · Ortszeit"}},
        {"type": "Rules", "at": rules_at, **side(1620),
         "props": {"fps": FPS, "frames": F(at(13) + (48.44 - clips[13]["start"]) - rules_at) + 18, "title": "Jeden Tag · 100 Tage",
                   "items": [{"icon": "steps", "text": "10.000 Schritte", "at": F(at(12, 41.90) - rules_at)},
                             {"icon": "kcal", "text": "2.300 kcal", "at": F(at(13, 44.28) - rules_at)},
                             {"icon": "sport", "text": "Sport", "sub": "wenn möglich", "at": F(at(13, 47.40) - rules_at)}]}},
        {"type": "Calendar", "at": cal_at, **side(1670),
         "props": {"fps": FPS, "frames": F(seg_dur(16, 17)) + 6, "results": "", "footer": "23.12.2026  →  01.04.2027"}},
        {"type": "Header", "at": outro_at, **head, "props": {"fps": FPS, "frames": F(t - outro_at)}},
    ]
    proj = {
        "day": 1, "fps": FPS, "format": "landscape", "look_strength": 1.0,
        "finish": "noise=alls=3:allf=t",
        "denoise": "hqdn3d=2:1.5:5:4",
        "voice": True, "level_match": True,
        "clips": clips,
        "captions": {"enabled": True, "language": "de", "words_file": "work/words_edit.json",
                     "keywords": KEYWORDS, "style": "serif"},
        "graphics": graphics,
        "sfx": {"volume": 0.045},           # User: nur 10 % der vorherigen Lautstärke
    }
    (HERE / "project.json").write_text(json.dumps(proj, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
