# Subway Surfers on redroid — STB Evidence Pack

Game: Subway Surfers v1.118.0 (World Tour: Buenos Aires), Unity IL2CPP.
APK: archive.org `subway-surf-1-118-0-minAPI16-arm-buenos-aires-2.apk` (94MB).
Libs: `libil2cpp.so` (24MB) + `libunity.so` (14MB), **armeabi-v7a only**.

## Why this matters

Heaviest game STB has dissected: Unity engine, GPU-dependent 3D endless
runner, native ARM 32-bit code — running on an x86_64 headless VM via
redroid + libndk translation + software GL. Screenshots below are real
screencaps from the running game, not mockups. (This also proves the old
"ARM32 GLES renders black" fear wrong — Mindustry's black screen was
Mindustry-specific.)

## Setup gauntlet (all automated by coordinate taps + screenshot feedback)

Unity UI = 0 accessibility nodes, so every step is vision/coordinates:

1. **01_age_gate.png** — "When were you born?" DOB picker. Chevron taps:
   up (140,327)/(345,327), down (140,845)/(345,845); wheel order check via
   screenshot diff. Target Dec 1999, then OK at (360,1045).
2. **02_consent_checked.png** — GDPR ad-ID consent: tap checkbox (360,680)
   → "ACCEPTED" + green OK at (360,850).
3. **03_main_menu.png** — World Tour Buenos Aires menu, "Tap to play".

## Gameplay evidence

4. **04_gameplay_start.png** — run started (score 44, x1, 0 coins).
5. **05_gameplay_run.png** — mid-run on center track, trains on side tracks.
6. **06_gameplay_barrier.png** — red/white barrier approaching, still stable
   (no crash across 3 caps 6s apart).

## Canvas-mode traversal

`canvas_mode.py com.kiloo.subwaysurf --max-taps 60` → 3 screens / 29 taps
(title/menu, loading screen with tip banner, DOB re-capture). Gameplay
transition needs the scripted setup above first — a fresh force-stop loses
the DOB/consent state, so the traversal starts from the age gate. Lesson:
canvas traversal of setup-gated games should run the scripted setup between
launch and the grid sweep.

## Related games (same session)

- `../anarch_menu.png` — Anarch RE (SDL3, ARM32 forced via
  `install --abi armeabi-v7a`): menu rendered, gameplay reached (canvas
  traversal 2 screens / 47 taps).
- `../shattered_title.png`, `../shattered_hero_select.png` — Shattered
  Pixel Dungeon (GL/Java): title → hero select via canvas mode.
