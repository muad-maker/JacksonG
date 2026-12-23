#!/usr/bin/env python3
"""Sony S-Log3 / S-Gamut3.Cine -> Rec.709 mit echtem Grading, als 3D-LUT pro Szene.

Ablauf pro Pixel (alles in Fließkomma, dann als 65er-Würfel gebacken):
  1. S-Log3-Kurve -> szenenlineares Licht, S-Gamut3.Cine -> Rec.709-Primärfarben
  2. Weißabgleich (Temperatur/Tint) + Belichtung in Blenden, im linearen Licht
  3. Filmische Tonkurve (weicher Fuß, sanftes Highlight-Rolloff), Ausgabe BT.1886
  4. Sekundär in OKLCh: Blau (Thobe) betonen ohne Knallen, Haut schützen,
     warme Lichter/Marmor, Sättigung mit Soft-Clip begrenzt
  python grade/slog_grade.py            -> grade/luts/slog_<szene>.cube
  python grade/slog_grade.py --preview  -> Vorher/Nachher-Stills
"""
import sys, json, subprocess
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
LUTS = ROOT / "luts"

SCENES = {
    # Mekka, Nacht vor dem Haram: kühles LED-Licht -> warm, Marmor cremig, Thobe tiefblau
    # v2 "cinematic" nach Referenzen: tiefe Schwärzen, warme Lichter, kühle Schatten, Akzentfarben betont
    "mekka": dict(exposure=-0.22, temp=0.080, tint=-0.006, contrast=1.44, toe=0.002, sat=1.14,
                  blue_chroma=1.85, blue_hue=-2, warm_hi=0.046, warm_mid=0.010, skin_sat=1.05, shadow_cool=0.034,
                  cmax=0.18, accents=[(112, 32, 1.7)], accent_cmax=0.07),
    # Café: Kunstlicht, ~1,5 Blenden unterbelichtet -> aufhellen, nur leicht wärmer
    "cafe": dict(exposure=1.08, temp=0.024, tint=0.008, contrast=1.40, toe=0.004, sat=1.12,
                 blue_chroma=1.95, blue_hue=-7, warm_hi=0.032, warm_mid=0.008, skin_sat=0.98, shadow_cool=0.030,
                 cmax=0.18, accents=[(112, 32, 1.6)], accent_cmax=0.08),
}

SG3C_TO_709 = np.array([[1.6269474, -0.5401385, -0.0868089],
                        [-0.1785155, 1.4179409, -0.2394254],
                        [-0.0444361, -0.1959199, 1.2403560]])


def slog3_to_lin(y):
    y = np.asarray(y, float)
    hi = 10 ** ((y * 1023 - 420) / 261.5) * 0.19 - 0.01
    lo = (y * 1023 - 95) * 0.01125 / (171.2102946929 - 95)
    return np.where(y >= 171.2102946929 / 1023, hi, lo)


# --- OKLab (Björn Ottosson) auf linearem Rec.709 ---
M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
def lin_to_oklab(c):
    lms = np.cbrt(np.clip(c @ M1.T, 0, None)); return lms @ M2.T
def oklab_to_lin(l):
    lms = l @ np.linalg.inv(M2).T; return (lms ** 3) @ np.linalg.inv(M1).T


def filmic(x, contrast, toe):
    """Weiche S-Kurve um Mittelgrau (0.18 -> ~0.40 Anzeige), Highlights rollen sanft ab."""
    x = np.maximum(x, 0)
    ev = np.log2(np.maximum(x, 1e-6) / 0.18)                # Blenden relativ zu Mittelgrau
    # logistisch über ~14 Blenden, Kontrast steuert Steilheit
    k = 0.42 * contrast
    y = 1 / (1 + np.exp(-k * ev * 1.0))                   # 0..1, Mittelgrau -> 0.5
    lo, hi = 1 / (1 + np.exp(k * 7.5)), 1 / (1 + np.exp(-k * 6.5))
    y = (y - lo) / (hi - lo)                              # -7.5 EV -> 0, +6.5 EV -> 1
    y = np.clip(y, 0, 1)
    y = toe + (1 - toe) * y                               # ganz leicht angehobenes Schwarz (filmisch, nicht milchig)
    return y  # Anzeigewert (bereits "gamma-kodiert")


def grade(rgb, p):
    """rgb: S-Log3-Codewerte 0..1 (N,3) -> Rec.709 Anzeige 0..1."""
    lin = slog3_to_lin(rgb) @ SG3C_TO_709.T
    # Weißabgleich in linear: temp >0 = wärmer (R hoch, B runter), tint >0 = Richtung Magenta
    wb = np.array([1 + p["temp"], 1 - p["tint"] * 0.5, 1 - p["temp"] * 1.1])
    lin = lin * wb * (2 ** p["exposure"])
    # Tonkurve auf Luminanz, Farbe proportional mitnehmen (verhindert Farbverschiebung in Lichtern)
    Y = lin @ np.array([0.2126, 0.7152, 0.0722])
    Yd = filmic(Y, p["contrast"], p["toe"])
    disp_lin = Yd ** 2.4                                  # Anzeige-Luminanz linear (BT.1886)
    ratio = np.where(Y[:, None] > 1e-6, lin / np.maximum(Y[:, None], 1e-6), 1.0)
    # Highlights leicht entsättigen (natürliches Rolloff)
    hl = np.clip((Yd - 0.78) / 0.22, 0, 1)[:, None]
    ratio = ratio * (1 - 0.55 * hl) + 0.55 * hl
    col = np.clip(ratio * disp_lin[:, None], 0, None)

    # --- Sekundär in OKLCh ---
    lab = lin_to_oklab(col)
    L, a, b = lab[:, 0], lab[:, 1], lab[:, 2]
    C = np.hypot(a, b); h = np.degrees(np.arctan2(b, a)) % 360
    def band(center, width):                               # weiche Hue-Maske
        d = np.abs((h - center + 180) % 360 - 180); return np.clip(1 - d / width, 0, 1) ** 1.5
    blue = band(262, 45) * np.clip(C / 0.02, 0, 1)        # Navy/Blau, nicht bei Grau
    skin = band(55, 30)
    C = C * p["sat"] * (1 + (p["blue_chroma"] - 1) * blue) * (1 + (p["skin_sat"] - 1) * skin)
    h = h + p["blue_hue"] * blue                           # Blau minimal Richtung tiefes Navy
    # Akzentfarben gezielt betonen (z. B. Warnwesten gelbgrün), Haut bleibt geschützt
    acc = np.zeros_like(C)
    for center, width, gain in p.get("accents", []):
        m = band(center, width) * np.clip(C / 0.03, 0, 1) * (1 - skin)
        C = C * (1 + (gain - 1) * m); acc = np.maximum(acc, m)
    acc = np.maximum(acc, blue)
    # Blau in den Tiefen minimal aufhellen, damit der Stoff Zeichnung hat
    L = L + 0.018 * blue * np.clip((0.55 - L) / 0.35, 0, 1)
    # Sättigungs-Soft-Clip: nie knallig
    cmax = p.get("cmax", 0.16) + p.get("accent_cmax", 0.0) * acc   # betonte Farben dürfen satter werden
    C = cmax * np.tanh(C / cmax)
    a, b = C * np.cos(np.radians(h)), C * np.sin(np.radians(h))
    # Wärme: Lichter (Marmor, Lampen) Richtung Champagner, Mitten minimal
    hi_w = np.clip((L - 0.55) / 0.35, 0, 1); mid_w = np.clip(1 - np.abs(L - 0.5) / 0.3, 0, 1)
    warm = p["warm_hi"] * hi_w + p["warm_mid"] * mid_w
    warm = warm * (1 - 0.8 * blue)                         # Blau nicht verwärmen
    a = a + warm * 0.08; b = b + warm                      # Gold, nicht rosa
    # Tiefen minimal kühl (Tiefe, Warm/Kalt-Trennung wie in den Referenzen), Haut ausgenommen
    sh = np.clip((0.42 - L) / 0.30, 0, 1) * (1 - skin) * p.get("shadow_cool", 0)
    a = a - sh * 0.5; b = b - sh
    out = oklab_to_lin(np.stack([L, a, b], 1))
    out = np.clip(out, 0, 1) ** (1 / 2.4)
    return np.clip(out, 0, 1)


def bake(name, p, n=65):
    g = np.linspace(0, 1, n)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")        # .cube: R läuft am schnellsten
    rgb = np.stack([r.ravel(), gg.ravel(), b.ravel()], 1)
    out = grade(rgb, p)
    LUTS.mkdir(exist_ok=True)
    path = LUTS / f"rtp_slog_{name}.cube"
    with open(path, "w") as f:
        f.write(f'TITLE "Road to Prime S-Log3 {name}"\nLUT_3D_SIZE {n}\n')
        f.write("\n".join(f"{x:.6f} {y:.6f} {z:.6f}" for x, y, z in out))
    print("LUT:", path)


PW = 640


def preview(specs, out):
    """specs: [(datei, sekunde, szene)] -> Vorher/Nachher-Collage."""
    from PIL import Image
    rows = []
    for f, t, sc in specs:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", f, "-frames:v", "1", "-vf", f"scale={PW}:{PW*9//16}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.uint8).reshape(PW * 9 // 16, PW, 3).astype(float) / 255
        gr = grade(a.reshape(-1, 3), SCENES[sc]).reshape(PW * 9 // 16, PW, 3)
        rows.append(np.concatenate([a, gr], 1))
    Image.fromarray((np.concatenate(rows, 0) * 255).astype(np.uint8)).save(out, quality=92)
    print("Preview:", out)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        i = sys.argv.index("--preview")
        preview(json.loads(sys.argv[i + 1]), sys.argv[i + 2])
    else:
        for k, v in SCENES.items():
            bake(k, v)
