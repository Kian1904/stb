#!/usr/bin/env python3
"""STB canvas mode v0.3 — screenshot-diff navigation for Flutter/canvas apps.

Some apps (Flutter, libGDX, Unity, custom canvas views) expose *zero*
interactive accessibility nodes: uiautomator/AT-SPI see one empty View and
that's it. For those, STB navigates by tapping a grid of screen coordinates,
screenshoting before/after each tap, and comparing consecutive frames with
PIL pixel-diff. A tap that changes the screen registers a new screen.

Output is a uimap JSON compatible with the rest of the STB pipeline
(bridge -> appmap -> clone-plan -> scaffold -> verify). Canvas elements get
role "canvas_tap", name "canvas:N", and pos = [x, y].

Usage:
    python3 stb/canvas_mode.py <package> [--max-taps N] [--out uimap.json]
    python3 stb/canvas_mode.py --app xfce4-mouse-settings --max-taps 20   (native GTK fallback, via xdotool)

Environment:
    DISPLAY=:1          needed for native-GTK apps under Xvfb
    STB_ADB_SERIAL      adb target (default: localhost:5555 / auto)
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

from PIL import Image, ImageChops, ImageStat

ADB_SERIAL = os.environ.get("STB_ADB_SERIAL", "localhost:5555")
GRID_COLS = 8
GRID_ROWS = 10
DIFF_THRESHOLD = 20.0   # mean abs pixel difference (ImageChops/Stat, 0..255)
TAP_SETTLE = 2.5         # seconds to wait after a tap before screenshoting
# GL games (Shattered Pixel Dungeon etc.) render via SurfaceView: most of
# the frame is dark and changes are localized; a high threshold + fast
# settle reads every transition as "dead". Slower + sensitive works.
SWIPE_SETTLE = 1.5       # seconds to wait after a swipe before screenshoting
MAX_CONSECUTIVE_DEAD = 24  # stop after N taps that change nothing
# NOTE: grid order is row-major (top rows first). Game title screens put
# their only button at the BOTTOM — dead-count must survive the whole
# upper grid before giving up, or the bottom rows are never reached.
SCREEN_DIR = os.path.join(tempfile.gettempdir(), "stb_canvas_screens")


def _run(cmd, timeout=30):
    return subprocess.run(cmd, capture_output=True, timeout=timeout,
                          text=True, errors="replace")


def _adb(*args, timeout=30):
    serial = ADB_SERIAL
    out = _run(["adb", "-s", serial, "shell", *args], timeout)
    return out.stdout or out.stderr


def _adb_exec_out(*args, timeout=30):
    """Run adb exec-out (raw bytes, no shell escaping issues)."""
    return subprocess.run(["adb", "-s", ADB_SERIAL, "exec-out", *args],
                          capture_output=True, timeout=timeout)


def screenshot_png():
    """Return current screen as PIL Image via adb screencap -> pull."""
    tmp_remote = "/sdcard/stb_screencap.png"
    _adb("screencap", tmp_remote, timeout=30)
    local = os.path.join(tempfile.gettempdir(), "stb_screencap.png")
    r = _run(["adb", "-s", ADB_SERIAL, "pull", tmp_remote, local], 20)
    if r.returncode != 0 or not os.path.exists(local) or os.path.getsize(local) == 0:
        raise RuntimeError(f"screencap pull failed: {r.stderr[:200]}")
    return Image.open(local).convert("RGB")


def diff_score(a, b):
    """Mean absolute pixel difference between two same-size images (0..255)."""
    if a.size != b.size:
        return 1e9  # different size = definitely changed
    diff = ImageChops.difference(a, b)
    stat = ImageStat.Stat(diff)
    return sum(stat.mean) / 3.0


def tap(x, y):
    _adb("input", "tap", str(x), str(y))


def launch(package):
    """Launch an Android package via monkey-ish am start (resolve launcher first)."""
    out = _adb("cmd", "package", "resolve-activity",
               "--brief", "-c", "android.intent.category.LAUNCHER", package)
    activity = None
    for line in out.splitlines():
        if package in line and "/" in line:
            activity = line.split()[-1]
            break
    if not activity:
        activity = f"{package}/.{package.split('.')[-1]}"
    _adb("am", "start", "-n", activity)
    time.sleep(2.0)


def grid_points(w, h):
    # bottom-up row order: Android UIs concentrate actionable buttons in
    # the lower half (title screens, dialogs, bottom nav bars) — reaching
    # them before exhausting the dead-count on the static top half
    pts = []
    for gy in range(GRID_ROWS - 1, -1, -1):
        y = int(h * (gy + 0.5) / GRID_ROWS)
        for gx in range(GRID_COLS):
            x = int(w * (gx + 0.5) / GRID_COLS)
            pts.append((x, y))
    return pts


def sig_of(elements):
    blob = "|".join(f"{e['role']}:{e['name']}:{e['pos'][0]},{e['pos'][1]}"
                    for e in elements)
    return hashlib.sha1(blob.encode()).hexdigest()[:12]


def wait_render_stable(max_wait=60.0, settle=3.0):
    """Software-GL games need long cold starts (Mindustry ~25s). The boot
    splash is STATIC — two identical captures too early would mistake it
    for a settled UI. So: wait for stability, then keep waiting while the
    screen keeps CHANGING again (splash -> menu transition), and only
    settle when a stable state persists through a re-check."""
    deadline = time.time() + max_wait
    prev = screenshot_png()
    stable = 0
    while time.time() < deadline:
        time.sleep(settle)
        cur = screenshot_png()
        if diff_score(prev, cur) < DIFF_THRESHOLD:
            stable += 1
            if stable >= 2:
                return cur
        else:
            stable = 0
        prev = cur
    return prev


def canvas_traverse(package, max_taps):
    """Traverse an Android canvas app via screenshot-diff. Returns uimap dict."""
    launch(package)
    before = wait_render_stable()
    w, h = before.size
    pts = grid_points(w, h)

    screens = []
    tried = set()
    taps = 0
    screen_idx = 0

    def capture_and_register(title_prefix, tap_xy=None):
        nonlocal screen_idx
        os.makedirs(SCREEN_DIR, exist_ok=True)
        img = screenshot_png()
        path = os.path.join(SCREEN_DIR, f"{package}_screen{len(screens)}.png")
        img.save(path)
        els = [{"role": "canvas_tap",
                "name": f"{title_prefix} screen",
                "pos": [w // 2, h // 2]}]
        if tap_xy:
            els.append({"role": "canvas_tap", "name": f"canvas@{tap_xy[0]},{tap_xy[1]}",
                        "pos": list(tap_xy)})
        sig = sig_of(els)
        screen = {
            "sig": sig,
            "title": title_prefix,
            "elements": els,
            "screenshot": path,
        }
        screens.append(screen)
        screen_idx += 1
        return sig, img

    cur_sig, cur_img = capture_and_register(f"{package} screen 0")
    log_lines = [f"[screen 0] {cur_sig} ('{package} screen 0')"]
    i = 0
    dead = 0
    while taps < max_taps and i < len(pts) and dead < MAX_CONSECUTIVE_DEAD:
        x, y = pts[i]
        i += 1
        key = f"{x},{y}"
        if key in tried:
            continue
        tried.add(key)
        tap(x, y)
        taps += 1
        log_lines.append(f"[tap {taps}/{max_taps}] canvas_tap 'canvas@{x},{y}' "
                         f"@ ({x}, {y})")
        time.sleep(TAP_SETTLE)
        after = screenshot_png()
        score = diff_score(cur_img, after)
        if score > DIFF_THRESHOLD:
            # new screen
            new_sig, cur_img = capture_and_register(
                f"{package} screen {len(screens)}", tap_xy=(x, y))
            log_lines.append(f"  -> new screen {new_sig} "
                             f"('{package} screen {len(screens) - 1}')")
            els = [{"role": "canvas_tap", "name": f"canvas@{x},{y}",
                    "pos": [x, y]}]
            # mark this tap as interactive on the NEW screen
            screens[-1]["elements"] = els
            cur_sig = new_sig
            dead = 0
        else:
            dead += 1
            # dead zone: try a swipe to escape static screen
            if dead >= MAX_CONSECUTIVE_DEAD and taps < max_taps:
                _run(["adb", "-s", ADB_SERIAL, "shell", "input",
                      "swipe", str(w // 2), str(int(h * 0.8)),
                      str(w // 2), str(int(h * 0.3))], 20)
                time.sleep(SWIPE_SETTLE)
                after = screenshot_png()
                score = diff_score(cur_img, after)
                if score > DIFF_THRESHOLD:
                    new_sig, cur_img = capture_and_register(
                        f"{package} screen {len(screens)}", tap_xy=None)
                    screens[-1]["elements"] = [{"role": "canvas_tap",
                                                "name": "swipe escape",
                                                "pos": [w // 2, h // 2]}]
                    cur_sig = new_sig
                    dead = 0
                else:
                    break  # truly stuck
    return {
        "package": package,
        "platform": "android-canvas",
        "screen_count": len(screens),
        "taps_performed": taps,
        "screens": screens,
        "log_lines": log_lines,
        "generated": datetime.now(timezone.utc).isoformat() + "Z",
    }


def native_traverse(app_hint, max_taps):
    """Fallback for native GTK/X11 apps: xdotool tap grid + scrot."""
    pts = []
    # screen size from xdotool
    r = _run(["xdotool", "getdisplaygeometry"])
    w = h = 0
    for line in r.stdout.splitlines():
        if line.startswith("dimension:"):
            w, h = (int(v) for v in line.split()[1].split("x"))
            break
    if not w:
        w, h = 1440, 900
    pts = grid_points(w, h)

    screens = []
    tried = set()
    taps = 0

    def active_title():
        r = _run(["xdotool", "getactivewindow", "getwindowname"])
        return r.stdout.strip() or "unknown"

    cur_title = active_title()
    screens = [{"sig": "native-0", "title": cur_title,
                "elements": [{"role": "canvas_tap", "name": "root",
                              "pos": [w // 2, h // 2]}]}]
    i = 0
    while taps < max_taps and i < len(pts):
        x, y = pts[i]
        i += 1
        key = f"{x},{y}"
        if key in tried:
            continue
        tried.add(key)
        _run(["xdotool", "mousemove", str(x), str(y), "click", "1"])
        taps += 1
        time.sleep(TAP_SETTLE)
        new_title = active_title()
        if new_title != cur_title:
            screens.append({"sig": f"native-{len(screens)}",
                            "title": new_title,
                            "elements": [{"role": "canvas_tap",
                                          "name": f"canvas@{x},{y}",
                                          "pos": [x, y]}]})
            cur_title = new_title
    return {
        "package": app_hint,
        "platform": "native-canvas",
        "screen_count": len(screens),
        "taps_performed": taps,
        "screens": screens,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="STB canvas mode v0.3 — screenshot-diff navigation")
    ap.add_argument("target", help="Android package name OR native app hint")
    ap.add_argument("--max-taps", type=int, default=60)
    ap.add_argument("--out", required=True, help="uimap JSON output path")
    ap.add_argument("--app", action="store_true",
                    help="treat target as a native GTK app hint (xdotool path)")
    args = ap.parse_args(argv)

    if args.app:
        result = native_traverse(args.target, args.max_taps)
    else:
        result = canvas_traverse(args.target, args.max_taps)

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    if not args.app and "log_lines" in result:
        log_path = args.out.rsplit(".json", 1)[0] + "_traversal.log"
        with open(log_path, "w") as f:
            f.write("\n".join(result["log_lines"]) + "\n")
        print(f"traversal log: {log_path}")
    print(f"canvas mode done: {result['screen_count']} screens, "
          f"{result['taps_performed']} taps -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
