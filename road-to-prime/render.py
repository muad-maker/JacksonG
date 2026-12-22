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


def grade_filter(info, look, strength, draft):
    w, h = (1080, 1920) if draft else (W, H)
    f = []
    if info.get("color_transfer") in ("arib-std-b67", "smpte2084"):
        # HDR -> SDR Tonemapping (sonst sieht iPhone-Material auf TikTok blass/ausgebrannt aus)
        f += ["zscale=t=linear:npl=203", "format=gbrpf32le", "zscale=p=bt709",
              "tonemap=tonemap=hable:desat=0", "zscale=t=bt709:m=bt709:r=tv", "format=yuv444p10le"]
    f += [f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={w}:{h}", f"fps={FPS}", "setsar=1"]
    if look and look != "none":
        lut = f"lut3d=file={LUTS / f'rtp_{look}.cube'}:interp=tetrahedral"
        if strength >= 0.999:
            f.append(lut)
        else:
            f.append(f"split[a][b];[b]{lut}[g];[a][g]blend=all_expr='A*(1-{strength})+B*{strength}'")
    f.append("unsharp=5:5:0.35:5:5:0")
    return ",".join(f)


def prepare_clips(proj, work, draft):
    parts = []
    for i, c in enumerate(proj["clips"]):
        src = (proj["_dir"] / c["file"]).resolve()
        info = probe(src)
        out = work / f"clip_{i:02d}.mov"
        look = c.get("look", proj.get("look", "clean"))
        strength = c.get("look_strength", proj.get("look_strength", 1.0))
        vf = grade_filter(info, look, strength, draft)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats"]
        if c.get("start"): cmd += ["-ss", c["start"]]
        cmd += ["-i", src]
        if c.get("end") is not None: cmd += ["-t", float(c["end"]) - float(c.get("start", 0))]
        if not has_audio(src):
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest"]
        vol = c.get("volume", 1.0)
        cmd += ["-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "0:a?" if has_audio(src) else "1:a",
                "-af", f"aresample=48000,volume={vol}", "-ac", "2",
                "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", "-c:a", "pcm_s16le", out]
        run(cmd)
        parts.append(out)
    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    base = work / "base.mov"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    return base


# ---------- Untertitel ----------
def transcribe(base, work, cfg):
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


def build_ass(words, cfg, out, draft):
    scale = 0.5 if draft else 1.0
    kw = {k.lower() for k in cfg.get("keywords", [])}
    max_words, y = cfg.get("max_words", 3), int(cfg.get("y", 2700) * scale)
    size = int(cfg.get("size", 150) * scale)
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
    for g in groups:
        for j, w in enumerate(g):
            start = w["s"]
            end = g[j + 1]["s"] if j + 1 < len(g) else w["e"] + 0.15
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
def render_graphic(g, cache_dir, draft):
    props = dict(g.get("props", {}))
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
    a = ap.parse_args()
    pfile = Path(a.project).resolve()
    proj = json.loads(pfile.read_text()); proj["_dir"] = pfile.parent
    work = pfile.parent / ("work_draft" if a.draft else "work"); work.mkdir(exist_ok=True)
    cache = ROOT / ".graphics_cache"; cache.mkdir(exist_ok=True)

    print("[1/4] Clips vorbereiten + Color Grading"); base = prepare_clips(proj, work, a.draft)
    dur = probe(base)["duration"]

    cap = proj.get("captions", {"enabled": True})
    ass = None
    if cap.get("enabled", True):
        print("[2/4] Untertitel (Whisper)")
        words = transcribe(base, work, cap)
        for fix in cap.get("replace", []):  # Korrekturen falsch erkannter Wörter
            for w in words:
                if w["w"].strip(".,!?").lower() == fix[0].lower(): w["w"] = w["w"].replace(w["w"].strip(".,!?"), fix[1])
        ass = build_ass(words, cap, work / "captions.ass", a.draft)

    print("[3/4] Motion Graphics")
    gfx = []
    for g in proj.get("graphics", []):
        g["_day"] = proj["day"]
        gfx.append((float(g.get("at", 0)), render_graphic(g, cache, a.draft)))

    print("[4/4] Finales Video")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats", "-i", base]
    for at, f in gfx: cmd += ["-itsoffset", at, "-i", f]
    music = proj.get("music")
    if music: cmd += ["-stream_loop", "-1", "-i", (proj["_dir"] / music["file"]).resolve()]
    fc, last = [], "0:v"
    for i, _ in enumerate(gfx, 1):
        fc.append(f"[{last}][{i}:v]overlay=0:0:eof_action=pass:format=auto[v{i}]"); last = f"v{i}"
    if ass:
        fc.append(f"[{last}]subtitles={ass}:fontsdir={FONTS}[vs]"); last = "vs"
    fc.append(f"[{last}]format=yuv420p[vout]")
    # Ton: Stimme + Soundeffekte der Grafiken (+ optional Musik)
    sfx_vol = proj.get("sfx", {}).get("volume", 1.0)
    mix = ["[0:a]"]
    for i, (at, f) in enumerate(gfx, 1):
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
        fc.append("[0:a]loudnorm=I=-14:TP=-1.0:LRA=11[aout]")
    name = proj.get("output", f"RoadToPrime_Tag{proj['day']:02d}") + ("_draft" if a.draft else "_4K") + ".mp4"
    out = pfile.parent / name
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", dur,
            "-c:v", "libx264", "-preset", "veryfast" if a.draft else "slow", "-crf", "22" if a.draft else "16",
            "-profile:v", "high", "-level", "5.2", "-r", FPS, "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", out]
    run(cmd)
    print("\nFERTIG:", out)


if __name__ == "__main__":
    main()
