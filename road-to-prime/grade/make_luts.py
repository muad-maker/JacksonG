"""Erzeugt die Road-to-Prime Looks als .cube-LUTs (Rec.709, 33er Raster).

Looks:
  clean   – Alltag/Daily: sauber, leicht filmisch, natürliche Haut
  golden  – Mekka/Draußen: warme Highlights, goldene Stimmung
  moody   – Abend/Gym: mehr Kontrast, kühle Schatten, entsättigt
Aufruf: python make_luts.py  (schreibt nach grade/luts/)
"""
import numpy as np
from pathlib import Path

N = 33
OUT = Path(__file__).parent / "luts"

def smooth(x):
    return np.clip(x, 0, 1)

def s_curve(x, amount):
    # weiche S-Kurve um Mitte 0.5, Schwarz-/Weißpunkt bleiben
    return smooth(x + amount * (x - 0.5) * (1 - np.abs(2 * x - 1)) * 2)

def luma(rgb):
    return rgb @ np.array([0.2126, 0.7152, 0.0722])

def look(rgb, contrast, sat, shadow_tint, high_tint, lift, roll, skin_keep):
    l = luma(rgb)[..., None]
    # Kontrast
    out = s_curve(rgb, contrast)
    # Lift (Schwarz leicht anheben = filmisch) und Highlight-Rolloff
    out = lift + out * (1 - lift)
    out = np.where(out > 0.8, 0.8 + (out - 0.8) * (1 - roll), out)
    # Split-Toning nach Helligkeit
    ws = np.clip(1 - l / 0.45, 0, 1) ** 1.5
    wh = np.clip((l - 0.55) / 0.45, 0, 1) ** 1.2
    out = out + ws * np.array(shadow_tint) + wh * np.array(high_tint)
    # Sättigung, Hauttöne (orange Achse) geschützt
    l2 = luma(out)[..., None]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    skin = np.clip(1 - np.abs((r - g) - 0.12) / 0.12, 0, 1) * (r > g) * (g > b)
    s = sat + (1 - sat) * skin_keep * skin[..., None]
    out = l2 + (out - l2) * s
    return smooth(out)

LOOKS = {
    "clean":  dict(contrast=0.10, sat=1.06, shadow_tint=(-0.006, 0.004, 0.012), high_tint=(0.010, 0.004, -0.008), lift=0.015, roll=0.35, skin_keep=0.6),
    "golden": dict(contrast=0.16, sat=1.12, shadow_tint=(-0.004, 0.006, 0.022), high_tint=(0.050, 0.022, -0.040), lift=0.020, roll=0.45, skin_keep=0.5),
    "moody":  dict(contrast=0.22, sat=0.86, shadow_tint=(-0.012, 0.006, 0.026), high_tint=(0.018, 0.010, -0.010), lift=0.030, roll=0.50, skin_keep=0.7),
}

def write(name, params):
    g = np.linspace(0, 1, N)
    # .cube: R läuft am schnellsten
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")
    rgb = np.stack([r, gg, b], axis=-1).reshape(-1, 3)
    out = look(rgb, **params)
    OUT.mkdir(exist_ok=True)
    p = OUT / f"rtp_{name}.cube"
    with open(p, "w") as f:
        f.write(f'TITLE "Road to Prime {name}"\nLUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        for v in out:
            f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    print("wrote", p)

if __name__ == "__main__":
    for k, v in LOOKS.items():
        write(k, v)
