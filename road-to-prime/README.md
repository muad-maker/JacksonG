# Road to Prime – Video-Pipeline

100 Tage, jeden Tag ein Video (23.12.2026 – 01.04.2027). Diese Pipeline macht aus Rohmaterial
fertige **4K-Videos (2160×3840, 30 fps)** mit Color Grading, Wort-für-Wort-Untertiteln und Motion Graphics.

## Einrichten
```bash
./setup.sh
```

## Ein Video rendern
1. Ordner `projects/tagXX/` anlegen, Rohclips nach `projects/tagXX/raw/` legen.
2. `project.json` ausfüllen (Vorlage: `projects/tag01/project.json`).
3. Schnelle Vorschau (1080p): `.venv/bin/python render.py projects/tagXX/project.json --draft`
4. Final in 4K: `.venv/bin/python render.py projects/tagXX/project.json`

## project.json
| Feld | Bedeutung |
|---|---|
| `day` | Tag 1–100 (steuert Ladebalken) |
| `look` | `clean` (Alltag), `golden` (draußen/Mekka), `moody` (Abend/Gym), `none` |
| `look_strength` | 0–1, wie stark der Look wirkt |
| `clips[]` | `file`, `start`/`end` in Sekunden, optional `look`, `volume` |
| `captions` | `language`, `model` (base/small/medium), `keywords` (immer gelb), `replace` ([["falsch","richtig"]]) |
| `graphics[]` | `type`, `at` (Sekunde im Video), `props` |
| `music` | optional `{"file": "...", "volume": 0.12}` |
| `sfx` | optional `{"volume": 1.0}` – Lautstärke der Soundeffekte (0 = aus) |

## Motion Graphics (`motion/src`)
| type | props | Beispiel |
|---|---|---|
| `Header` | `day` | ROAD TO PRIME + Ladebalken, lädt von gestern auf heute |
| `Steps` | `steps`, `goal` | zählt hoch, grün bei Ziel, rot mit „Noch X gefehlt“ |
| `Calories` | `eaten`, `goal`, `meals[{name,kcal}]`, `protein` | leuchtender Ring + Mahlzeiten |
| `Challenge` | `title`, `success`, `revealAt` | GESCHAFFT (Glow) / NICHT GESCHAFFT (Shake) |
| `Calendar` | `day`, `results` ("ggrg…") | 100-Tage-Raster, grün/rot, Streak |
| `Weight` | `weights[]` | Wochen-Balken, Differenz, Gesamt seit Tag 1 |

Live-Vorschau/Feintuning der Grafiken: `cd motion && npx remotion studio`.

## Technik
- iPhone-HDR (HLG/Dolby Vision) wird automatisch korrekt nach SDR umgewandelt.
- Jede Grafik hat passende Soundeffekte (Whoosh, Klicks, Erfolg/Fail …), synthetisiert von `grade/make_sfx.py` → `motion/public/sfx/`.
- Looks sind eigene 3D-LUTs (`grade/make_luts.py` → `grade/luts/*.cube`).
- Ton wird auf −14 LUFS normalisiert (TikTok-Standard).
- Export: H.264 High, CRF 16, AAC 320k, faststart.

## Drehtipps für beste Qualität
- Handy: **4K, 30 fps**, Hauptkamera (1×), Licht von vorne/seitlich.
- HDR darf an bleiben – die Pipeline wandelt um.
- Ton: Ansteck-Mikro oder Handy nah am Mund; ruhiger Raum.
