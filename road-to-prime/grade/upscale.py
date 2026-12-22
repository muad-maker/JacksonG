#!/usr/bin/env python3
"""KI-Hochskalierung (Real-ESRGAN realesr-general-x4v3, SRVGGNetCompact) für komprimiertes Material.

  upscale.py IN.mov OUT.mov [--denoise 0.5] [--width 3840]
Liest Frames per ffmpeg, skaliert x4 (CPU/Torch), verkleinert auf Zielbreite, schreibt ProRes 422 HQ (Ton wird kopiert).
--denoise mischt das Standard- mit dem wdn-Modell (0 = Details behalten, 1 = stark entrauschen).
"""
import argparse, subprocess, sys, time
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

MODELS = Path(__file__).resolve().parent.parent / "models"


class SRVGGNetCompact(nn.Module):
    def __init__(self, num_in_ch=3, num_out_ch=3, num_feat=64, num_conv=32, upscale=4):
        super().__init__()
        self.upscale = upscale
        self.body = nn.ModuleList([nn.Conv2d(num_in_ch, num_feat, 3, 1, 1), nn.PReLU(num_parameters=num_feat)])
        for _ in range(num_conv):
            self.body.append(nn.Conv2d(num_feat, num_feat, 3, 1, 1)); self.body.append(nn.PReLU(num_parameters=num_feat))
        self.body.append(nn.Conv2d(num_feat, num_out_ch * upscale * upscale, 3, 1, 1))
        self.upsampler = nn.PixelShuffle(upscale)

    def forward(self, x):
        out = x
        for m in self.body: out = m(out)
        out = self.upsampler(out)
        return out + F.interpolate(x, scale_factor=self.upscale, mode="nearest")


def load(denoise):
    def sd(name):
        d = torch.load(MODELS / name, map_location="cpu", weights_only=True)
        return d.get("params", d.get("params_ema", d))
    a, b = sd("realesr-general-x4v3.pth"), sd("realesr-general-wdn-x4v3.pth")
    mix = {k: (1 - denoise) * a[k] + denoise * b[k] for k in a} if denoise > 0 else a
    net = SRVGGNetCompact(); net.load_state_dict(mix); net.eval()
    return net


def probe(p):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True).stdout.strip().split(",")
    return int(o[0]), int(o[1]), o[2]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--denoise", type=float, default=0.5); ap.add_argument("--width", type=int, default=3840)
    ap.add_argument("--frames", type=int, default=0)
    a = ap.parse_args()
    torch.set_num_threads(max(1, torch.get_num_threads()))
    w, h, fr = probe(a.inp)
    ow = a.width; oh = round(h * ow / w / 2) * 2
    net = load(a.denoise)
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", a.inp, "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{ow}x{oh}", "-r", fr, "-i", "-",
                            "-i", a.inp, "-map", "0:v", "-map", "1:a?", "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le",
                            "-color_range", "pc", "-c:a", "copy", str(a.out)], stdin=subprocess.PIPE)
    n, t0 = 0, time.time()
    fsz = w * h * 3 * 2
    with torch.inference_mode():
        while True:
            buf = dec.stdout.read(fsz)
            if len(buf) < fsz: break
            x = torch.from_numpy(np.frombuffer(buf, np.uint16).reshape(h, w, 3).astype(np.float32) / 65535).permute(2, 0, 1)[None]
            y = net(x).clamp(0, 1)
            y = F.interpolate(y, size=(oh, ow), mode="bicubic", antialias=True, align_corners=False).clamp(0, 1)
            enc.stdin.write((y[0].permute(1, 2, 0).numpy() * 65535 + 0.5).astype(np.uint16).tobytes())
            n += 1
            if n % 25 == 0: print(f"  {n} Frames, {(time.time() - t0) / n:.2f} s/Frame", flush=True)
            if a.frames and n >= a.frames: break
    dec.stdout.close(); dec.kill(); enc.stdin.close(); enc.wait()
    print(f"fertig: {n} Frames in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
