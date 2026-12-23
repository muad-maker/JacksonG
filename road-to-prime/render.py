#!/usr/bin/env python3
"""Road to Prime – 4K Render-Pipeline.

  python render.py projects/tag01/project.json [--draft]

Ablauf:
  1. Clips vorbereiten: HDR (iPhone HLG/Dolby Vision) -> SDR, auf 2160x3840 zuschneiden,
     30 fps, Color Grading (LUT), leicht schärfen  -> ProRes-Zwischendatei
  2. Untertitel: Whisper erkennt jedes Wort mit Zeitstempel -> ASS (Wort-für-Wort, Schlüsselwörter gelb)
  3. Motion Graphics: Remotion rendert jede Grafik transparent (ProRes 4444)
  4. Finale: alles übereinander, Lautheit auf TikTok-Niveau, H.264 4K
"""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MOTION = ROOT / "motion"
LUTS = ROOT / "grade" / "luts"
FONTS = MOTION / "public" / "fonts"
W, H, FPS = 2160, 3840, 30


def run(cmd, **kw):
    print("  $", " ".join(str(c) for c in cmd)[:220], flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,color_transfer,color_primaries,r_frame_rate:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j["streams"][0]
    s["duration"] = float(j["format"]["duration"])
    return s


def has_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
    return bool(out.strip())


def crop_filter(info, c):
    """9:16-Ausschnitt aus beliebigem Material: crop_x/crop_y = Bildmitte (0..1), zoom = Punch-in."""
    iw, ih = int(info["width"]), int(info["height"])
    z = float(c.get("zoom", 1.0))
    if iw / ih > W / H:
        ch = ih / z; cw = ch * W / H
    else:
        cw = iw / z; ch = cw * H / W
    cw, ch = int(cw) // 2 * 2, int(ch) // 2 * 2
    x = min(max(float(c.get("crop_x", 0.5)) * iw - cw / 2, 0), iw - cw)
    y = min(max(float(c.get("crop_y", 0.4)) * ih - ch / 2, 0), ih - ch)
    return f"crop={cw}:{ch}:{int(x)}:{int(y)}"


def clip_gain(src, start, end, target=-20.0):
    """Lautheit eines Ausschnitts messen (EBU R128) -> dB-Korrektur, damit alle Szenen gleich laut sind."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats"]
    if start: cmd += ["-ss", str(start)]
    cmd += ["-i", str(src)]
    if end is not None: cmd += ["-t", str(float(end) - float(start or 0))]
    out = subprocess.run(cmd + ["-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    try:
        i = float(out.rsplit("I:", 1)[1].split("LUFS")[0])
    except (IndexError, ValueError):
        return 0.0
    return max(-12.0, min(12.0, target - i)) if i > -70 else 0.0


def grade_filter(info, look, strength, draft, c=None, proj=None):
    c, proj = c or {}, proj or {}
    w, h = (W // 2, H // 2) if draft else (W, H)
    fps = proj.get("fps", FPS)
    f = []
    if info.get("color_transfer") in ("arib-std-b67", "smpte2084"):
        # HDR -> SDR Tonemapping (sonst sieht iPhone-Material auf TikTok blass/ausgebrannt aus)
        f += ["zscale=t=linear:npl=203", "format=gbrpf32le", "zscale=p=bt709",
              "tonemap=tonemap=hable:desat=0", "zscale=t=bt709:m=bt709:r=tv", "format=yuv444p10le"]
    dn = c.get("denoise", proj.get("denoise"))
    if dn: f.append(dn)          # vor dem Hochskalieren: Kompressionsrauschen glätten
    if any(k in c for k in ("crop_x", "crop_y", "zoom")): f.append(crop_filter(info, c))
    if c.get("adjust", proj.get("adjust")): f.append(c.get("adjust", proj.get("adjust")))   # Belichtung/Kontrast vor dem Look
    f += [f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={w}:{h}", f"fps={fps}", "setsar=1"]
    if look and look != "none":
        lut = f"lut3d=file={LUTS / f'rtp_{look}.cube'}:interp=tetrahedral"
        if strength >= 0.999:
            f.append(lut)
        else:
            f.append(f"split[a][b];[b]{lut}[g];[a][g]blend=all_expr='A*(1-{strength})+B*{strength}'")
    f.append("unsharp=5:5:0.35:5:5:0")
    if c.get("relight"): f.append(c["relight"])         # Masking: Umgebung abdunkeln, Gesicht im Fokus
    if proj.get("finish"): f.append(proj["finish"])   # z. B. Vignette + Filmkorn
    return ",".join(f)


def prepare_clips(proj, work, draft):
    parts = []
    for i, c in enumerate(proj["clips"]):
        src = (proj["_dir"] / c["file"]).resolve()
        info = probe(src)
        out = work / f"clip_{i:02d}.mov"
        look = c.get("look", proj.get("look", "clean"))
        strength = c.get("look_strength", proj.get("look_strength", 1.0))
        vf = grade_filter(info, look, strength, draft, c, proj)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats"]
        if c.get("start"): cmd += ["-ss", c["start"]]
        cmd += ["-i", src]
        if c.get("end") is not None: cmd += ["-t", float(c["end"]) - float(c.get("start", 0))]
        if not has_audio(src):
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest"]
        vol = c.get("volume", 1.0)
        gain = clip_gain(src, c.get("start"), c.get("end")) if proj.get("level_match") else 0.0
        af = f"aresample=48000,volume={vol},volume={gain:.2f}dB"
        if c.get("fade") and c.get("end") is not None:   # Mini-Blenden gegen Knackser an Schnitten
            d, ln = float(c["fade"]), float(c["end"]) - float(c.get("start", 0))
            af += f",afade=t=in:d={d},afade=t=out:st={ln - d:.3f}:d={d}"
        cmd += ["-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "0:a?" if has_audio(src) else "1:a",
                "-af", af, "-ac", "2",
                "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-c:a", "pcm_s16le", out]
        key = hashlib.sha1(" ".join(map(str, cmd)).encode()).hexdigest()
        kf = out.with_suffix(".key")
        if not (out.exists() and kf.exists() and kf.read_text() == key):
            run(cmd); kf.write_text(key)
        parts.append(out)
    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    base = work / "base.mov"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    return base


# ---------- Untertitel ----------
def transcribe(base, work, cfg, proj_dir=None):
    if cfg.get("words_file"):   # fertige, korrigierte Wortliste (z. B. aus build.py eines Projekts)
        return json.loads((proj_dir / cfg["words_file"]).read_text())
    cache = work / "words.json"
    if cache.exists():
        return json.loads(cache.read_text())
    import whisper
    wav = work / "audio.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", base, "-ac", "1", "-ar", "16000", wav])
    model = whisper.load_model(cfg.get("model", "small"))
    res = model.transcribe(str(wav), language=cfg.get("language", "de"), word_timestamps=True,
                           initial_prompt=cfg.get("prompt", "Road to Prime. Tag 1 von 100. Bismillah."))
    words = [{"w": w["word"].strip(), "s": w["start"], "e": w["end"]}
             for seg in res["segments"] for w in seg.get("words", []) if w["word"].strip()]
    cache.write_text(json.dumps(words, ensure_ascii=False, indent=1))
    return words


def ass_time(t):
    t = max(t, 0)
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


def build_ass_cinema(words, cfg, out, draft, hide=()):
    """Ruhige, cineastische Untertitel: ganze Phrase, normale Schreibweise, weicher Schatten,
    gesprochene Wörter weiß, kommende Wörter gedimmt, Schlüsselwörter warm-gelb."""
    scale = 0.5 if draft else 1.0
    kw = {k.lower() for k in cfg.get("keywords", [])}
    size = int(cfg.get("size", 92 if W > H else 110) * scale)
    y = int(cfg.get("y", H * (0.885 if W > H else 0.72)) * scale)
    max_chars = cfg.get("max_chars", 42 if W > H else 26)
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        nxt_len = len(" ".join(x["w"] for x in cur)) + (len(words[i + 1]["w"]) + 1 if i + 1 < len(words) else 0)
        if gap > 0.45 or w["w"][-1:] in ".!?" or (w["w"][-1:] in ",;:" and len(cur) >= 3) or nxt_len > max_chars:
            groups.append(cur); cur = []
    if cur: groups.append(cur)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {int(W*scale)}
PlayResY: {int(H*scale)}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: C,Inter SemiBold,{size},&H00FFFFFF&,&H00FFFFFF&,&H64000000&,&H82000000&,0,0,0,0,100,100,{0.4*scale:.1f},0,1,{max(1,int(3*scale))},{max(1,int(4*scale))},2,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    warm = "&H5CC8FF&"   # warmes Gold (BGR)
    lines = []
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else 1e9
        g_end = min(g[-1]["e"] + 0.35, nxt - 0.02)
        for j, w in enumerate(g):
            start = w["s"] if j else max(w["s"] - 0.08, 0)
            end = g[j + 1]["s"] if j + 1 < len(g) else g_end
            if any(a <= start < b for a, b in hide):
                continue
            parts = []
            for k, x in enumerate(g):
                clean = x["w"].strip(".,!?:;").lower()
                spoken = k <= j
                col = warm if clean in kw else "&HFFFFFF&"
                alpha = "&H00&" if spoken else "&H8C&"
                parts.append(r"{\1c" + col + r"\1a" + alpha + r"\3a" + ("&H64&" if spoken else "&HC0&") + r"\4a" + ("&H82&" if spoken else "&HD8&") + "}" + x["w"])
            fad = r"\fad(140,0)" if j == 0 else ""
            if j == len(g) - 1: fad = r"\fad(%d,160)" % (140 if j == 0 else 0)
            pos = r"{\pos(%d,%d)\blur%d%s}" % (int(W * scale / 2), y, max(1, int(4 * scale)), fad)
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},C,,0,0,0,,{pos}{' '.join(parts)}")
    out.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    return out


def build_ass_serif(words, cfg, out, draft, hide=()):
    """Kleine Serifen-Untertitel (Buchschrift, Gold): kurze 2-4-Wort-Phrasen, ganze Phrase auf einmal."""
    scale = 0.5 if draft else 1.0
    size = int(cfg.get("size", 108 if W > H else 96) * scale)
    y = int(cfg.get("y", H * (0.865 if W > H else 0.70)) * scale)
    max_chars = cfg.get("max_chars", 24)
    color = cfg.get("color", "&H3AC6F4&")          # Gold #F4C63A (BGR)
    font = cfg.get("font", "Crimson Text SemiBold")
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        nxt_len = len(" ".join(x["w"] for x in cur)) + (len(words[i + 1]["w"]) + 1 if i + 1 < len(words) else 0)
        if gap > 0.35 or w["w"][-1:] in ".!?" or (w["w"][-1:] in ",;:" and len(cur) >= 2) or nxt_len > max_chars:
            groups.append(cur); cur = []
    if cur: groups.append(cur)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {int(W*scale)}
PlayResY: {int(H*scale)}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: S,{font},{size},{color},{color},&H78000000&,&H70000000&,0,0,0,0,100,100,0,0,1,{max(1,int(2*scale))},{max(1,int(2*scale))},2,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else 1e9
        start = max(g[0]["s"] - 0.05, 0)
        end = min(g[-1]["e"] + 0.25, nxt - 0.02)
        if any(a <= start < b for a, b in hide):
            continue
        text = " ".join(x["w"] for x in g)
        pos = r"{\pos(%d,%d)\blur%d\fad(90,90)}" % (int(W * scale / 2), y, max(1, int(3 * scale)))
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},S,,0,0,0,,{pos}{text}")
    out.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    return out


def build_ass(words, cfg, out, draft, hide=()):
    if cfg.get("style") == "serif":
        return build_ass_serif(words, cfg, out, draft, hide)
    if cfg.get("style") == "cinema":
        return build_ass_cinema(words, cfg, out, draft, hide)
    scale = 0.5 if draft else 1.0
    kw = {k.lower() for k in cfg.get("keywords", [])}
    max_words, y = cfg.get("max_words", 3), int(cfg.get("y", int(H * 0.70) if H > W else int(H * 0.80)) * scale)
    size = int(cfg.get("size", 150 if H > W else 128) * scale)
    yellow, white = "&H000AD6FF&", "&H00FFFFFF&"
    # Gruppen bilden: max N Wörter, Umbruch bei Pause oder Satzzeichen
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 9
        if len(cur) >= max_words or gap > 0.35 or w["w"][-1:] in ".,!?:;":
            groups.append(cur); cur = []
    if cur: groups.append(cur)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {int(W*scale)}
PlayResY: {int(H*scale)}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: W,Inter Black,{size},{white},{white},&H00000000&,&H90000000&,0,0,0,0,100,100,0,0,1,{max(2,int(7*scale))},{max(1,int(5*scale))},8,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else 1e9
        for j, w in enumerate(g):
            start = w["s"]
            end = g[j + 1]["s"] if j + 1 < len(g) else min(w["e"] + 0.15, nxt)   # nie zwei Zeilen gleichzeitig
            if any(a <= start < b for a, b in hide):   # während Grafiken mit hide_captions keine Untertitel
                continue
            parts = []
            for k, x in enumerate(g):
                clean = x["w"].strip(".,!?:;").lower()
                col = yellow if (k == j or clean in kw) else white
                txt = x["w"].upper() if cfg.get("uppercase", True) else x["w"]
                if k == j:
                    parts.append(r"{\c" + col + r"\fscx112\fscy112\t(0,90,\fscx100\fscy100)}" + txt)
                else:
                    parts.append(r"{\c" + col + r"\fscx100\fscy100}" + txt)
            pop = r"{\pos(%d,%d)}" % (int(W * scale / 2), y)
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},W,,0,0,0,,{pop}{' '.join(parts)}")
    out.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    return out


# ---------- Motion Graphics ----------
def render_graphic(g, cache_dir, draft, fps=FPS):
    props = dict(g.get("props", {}))
    props.setdefault("fps", fps)
    if g["type"] in ("Header", "Calendar"):
        props.setdefault("day", g.get("_day"))
    src_hash = hashlib.sha1(b"".join(p.read_bytes() for p in sorted((MOTION / "src").glob("*.tsx")))).hexdigest()[:8]
    key = hashlib.sha1(json.dumps([g["type"], props, draft, src_hash], sort_keys=True).encode()).hexdigest()[:12]
    out = cache_dir / f"{g['type']}_{key}.mov"
    if not out.exists():
        cmd = ["npx", "remotion", "render", "src/index.ts", g["type"], out, "--codec=prores", "--prores-profile=4444",
               "--pixel-format=yuva444p10le", "--image-format=png", f"--props={json.dumps(props)}", "--log=error"]
        if draft: cmd.append("--scale=0.5")
        if g.get("frames"): cmd.append(f"--frames=0-{int(g['frames'])-1}")
        run(cmd, cwd=MOTION)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--draft", action="store_true", help="schnelle Vorschau in 1080p")
    ap.add_argument("--audio-only", action="store_true", help="nur Ton neu mischen, fertiges Bild behalten")
    a = ap.parse_args()
    pfile = Path(a.project).resolve()
    proj = json.loads(pfile.read_text()); proj["_dir"] = pfile.parent
    global W, H
    if proj.get("format") == "landscape":   # Querformat 4K UHD (Grafiken werden als Ebene skaliert und platziert)
        W, H = 3840, 2160
    work = pfile.parent / ("work_draft" if a.draft else "work"); work.mkdir(exist_ok=True)
    cache = ROOT / ".graphics_cache"; cache.mkdir(exist_ok=True)

    print("[1/4] Clips vorbereiten + Color Grading"); base = prepare_clips(proj, work, a.draft)
    dur = probe(base)["duration"]

    cap = proj.get("captions", {"enabled": True})
    ass = None
    if cap.get("enabled", True):
        print("[2/4] Untertitel (Whisper)")
        words = transcribe(base, work, cap, proj["_dir"])
        for fix in cap.get("replace", []):  # Korrekturen falsch erkannter Wörter
            for w in words:
                if w["w"].strip(".,!?").lower() == fix[0].lower(): w["w"] = w["w"].replace(w["w"].strip(".,!?"), fix[1])
        fps = proj.get("fps", FPS)
        hide = [(float(g["at"]), float(g["at"]) + g.get("props", {}).get("frames", 0) / fps)
                for g in proj.get("graphics", []) if g.get("hide_captions")]
        ass = build_ass(words, cap, work / "captions.ass", a.draft, hide)

    print("[3/4] Motion Graphics")
    gfx = []
    for g in proj.get("graphics", []):
        g["_day"] = proj["day"]
        gfx.append((float(g.get("at", 0)), render_graphic(g, cache, a.draft, proj.get("fps", FPS)), g))

    print("[4/4] Finales Video")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats", "-i", base]
    for at, f, _ in gfx: cmd += ["-itsoffset", at, "-i", f]
    music = proj.get("music")
    if music: cmd += ["-stream_loop", "-1", "-i", (proj["_dir"] / music["file"]).resolve()]
    fc, last = [], "0:v"
    k = 0.5 if a.draft else 1.0
    for i, (_, _, g) in enumerate(gfx, 1):
        sc, dy = float(g.get("scale", 1.0)), int(float(g.get("dy", 0)) * k)
        src = f"[{i}:v]"
        if sc != 1.0:
            fc.append(f"[{i}:v]scale=iw*{sc}:-2:flags=lanczos[g{i}]"); src = f"[g{i}]"
        dx = int(float(g.get("dx", 0)) * k)
        fc.append(f"[{last}]{src}overlay=(W-w)/2+{dx}:(H-h)/2+{dy}:eof_action=pass:format=auto[v{i}]"); last = f"v{i}"
    if ass:
        fc.append(f"[{last}]subtitles={ass}:fontsdir={FONTS}[vs]"); last = "vs"
    fc.append(f"[{last}]format=yuv420p[vout]")
    # Ton: Stimme + Soundeffekte der Grafiken (+ optional Musik)
    sfx_vol = proj.get("sfx", {}).get("volume", 1.0)
    voice = "[0:a]"
    if proj.get("voice"):   # Stimme: Rumpeln weg, leichtes Entrauschen, sanft komprimieren
        # sanft: Rumpeln raus, leichtes Entrauschen ohne "Unterwasser"-Klang, etwas Präsenz, ruhige Kompression
        fc.append("[0:a]highpass=f=75,afftdn=nr=5:nf=-50:tn=0,equalizer=f=250:t=q:w=1.2:g=-1.5,"
                  "equalizer=f=3500:t=q:w=1.0:g=1.5,acompressor=threshold=-24dB:ratio=2:attack=15:release=200:makeup=1.5[vox]")
        voice = "[vox]"
    mix = [voice]
    for i, (at, f, _) in enumerate(gfx, 1):
        if has_audio(f) and sfx_vol > 0:
            ms = int(at * 1000)
            fc.append(f"[{i}:a]asetpts=PTS-STARTPTS,aresample=48000,volume={sfx_vol},adelay={ms}:all=1[s{i}]")
            mix.append(f"[s{i}]")
    if music:
        mi = len(gfx) + 1
        fc.append(f"[{mi}:a]volume={music.get('volume', 0.12)},atrim=0:{dur}[m]")
        mix.append("[m]")
    if len(mix) > 1:
        fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0[mix]")
        fc.append("[mix]loudnorm=I=-14:TP=-1.0:LRA=11[aout]")
    else:
        fc.append(f"{voice}loudnorm=I=-14:TP=-1.0:LRA=11[aout]")
    if proj.get("level_match"):
        # 2 Durchgänge: Ton-Mix messen, dann linear auf -14 LUFS (kein dynamisches Pumpen der Hintergrundgeräusche)
        afc = [x for x in fc if "[aout]" not in x and (":a]" in x or "amix" in x or x.startswith("[vox]") or x.startswith("[0:a]"))]
        last_a = "[mix]" if any("[mix]" in x for x in afc) else voice
        afc.append(f"{last_a}loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json[aout]")
        mcmd = [str(x) for x in cmd] + ["-filter_complex", ";".join(afc), "-map", "[aout]", "-t", str(dur), "-f", "null", "-"]
        mcmd = [("info" if x == "error" else x) for x in mcmd if x != "-stats"]   # loudnorm meldet JSON auf Info-Level
        err = subprocess.run(mcmd, capture_output=True, text=True).stderr
        if "{" not in err: print(" ".join(mcmd)[-900:]); print(err[-1500:])
        m = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
        ln = (f"loudnorm=I=-14:TP=-1.0:LRA=11:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
              f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}[aout]")
        fc = [x.replace("loudnorm=I=-14:TP=-1.0:LRA=11[aout]", ln) for x in fc]
        print(f"  Lautheit gemessen: {m['input_i']} LUFS -> -14 LUFS linear")
    name = proj.get("output", f"RoadToPrime_Tag{proj['day']:02d}") + ("_draft" if a.draft else "_4K") + ".mp4"
    out = pfile.parent / name
    if a.audio_only and out.exists():
        # Nur Ton neu: Audio-Graph rendern und an das fertige Bild hängen (Video wird nur kopiert)
        afc = [x for x in fc if (":a]" in x or "amix" in x or x.startswith("[vox]") or x.startswith("[0:a]") or "[aout]" in x)
               and "[vout]" not in x]
        wav = pfile.parent / "work" / "audio_mix.wav"
        run([str(x) for x in cmd] + ["-filter_complex", ";".join(afc), "-map", "[aout]", "-t", str(dur), "-c:a", "pcm_s16le", "-ar", "48000", str(wav)])
        for f in [out] + [p for p in [out.with_name(out.stem + "_HEVC.mp4")] if p.exists()]:
            tmp = f.with_suffix(".tmp.mp4")
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", f, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                 "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", "-shortest", tmp])
            tmp.replace(f); print("  Ton ersetzt:", f.name)
        print("\nFERTIG:", out); return
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", dur,
            "-c:v", "libx264", "-preset", "veryfast" if a.draft else "slow", "-crf", "22" if a.draft else "16",
            "-profile:v", "high", "-level", "5.2", "-r", proj.get("fps", FPS), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", out]
    run(cmd)
    print("\nFERTIG:", out)


if __name__ == "__main__":
    main()
