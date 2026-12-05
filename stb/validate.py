#!/usr/bin/env python3
"""STB ground-truth validation: compare a STB UI map against real app source.

Platform-aware:
- Android uimap (platform absent/`android`): checks screens against
  AndroidManifest.xml activities + optional drawer items in strings.xml.
- Native uimap (`platform: native:*` / `macos-ax` / `windows-uia`):
  no Android manifest exists — validates structurally: element coverage,
  per-screen consistency, and (if a bridge/appmap JSON is supplied via
  --bridge) label consistency between uimap and appmap.

Both modes print a SUMMARY with counts; exit 0 always (report-only tool).
"""
import argparse
import json
import os
import re
import sys
import unicodedata

DEFAULT_UIMAP = os.path.expanduser(
    "~/.hermes/cache/scratch/stb_run/uimap_org.schabi.newpipe.json")
UI_MAP = os.environ.get("STB_UIMAP", DEFAULT_UIMAP)
SRC = os.environ.get("STB_SOURCE", os.path.join(os.path.expanduser("~"),
                                                "stb", "newpipe-src"))
PKG = os.environ.get("STB_PACKAGE", "org.schabi.newpipe")


def norm(x):
    x = unicodedata.normalize("NFKC", x).replace("\u2019", "'").lower()
    return x.strip()


NATIVE_PLATFORMS = ("macos-ax", "windows-uia", "linux-x11-atspi")


def uimap_platform(b):
    """Detect uimap platform from the JSON itself."""
    p = b.get("platform", "")
    if p:
        return p
    pkg = b.get("package", "")
    if pkg.startswith("native:"):
        return "native"
    # Android uimaps have focus like "pkg/Activity" and elements with text/desc
    s0 = (b.get("screens") or [{}])[0]
    if "/" in (s0.get("focus") or ""):
        return "android"
    return "android"


def is_native(platform):
    return (str(platform).startswith("native")
            or str(platform) in NATIVE_PLATFORMS)


def element_text(e):
    """Return the display text of an element regardless of uimap dialect."""
    return ((e.get("text") or e.get("desc") or e.get("name")
             or e.get("label") or "")).strip()


def validate_android(b, src):
    """Original NewPipe-style ground truth: manifest activities + drawer."""
    stb = set()
    for s in b["screens"]:
        for e in s["elements"]:
            t = element_text(e)
            if t:
                stb.add(t)
    stb_n = {norm(x) for x in stb}

    print("=" * 60)
    print("GROUND TRUTH 1: Manifest activities")
    print("=" * 60)
    mpath = os.path.join(src, "app/src/main/AndroidManifest.xml")
    if not os.path.exists(mpath):
        print(f"  (manifest not found at {mpath} — skipped)")
        ok = drift = 0
        never = set()
        acts = set()
    else:
        m = open(mpath).read()
        acts = set(re.findall(r'<activity[^>]*android:name="([^"]+)"', m))
        norm_acts = set()
        for a in acts:
            if a.startswith("."):
                norm_acts.add(PKG + a)
            elif a.startswith(PKG):
                norm_acts.add(a)
            else:
                norm_acts.add(PKG + "." + a)
        visited = set()
        ok = drift = 0
        for s in b["screens"]:
            comp = s["focus"]
            if "/" in comp:
                cpkg, ccls = comp.split("/", 1)
            else:
                cpkg, ccls = None, comp
            if cpkg == PKG:
                if ccls.startswith(PKG):
                    cname = PKG + ccls[len(PKG):]
                else:
                    cname = PKG + "." + ccls.split(".")[-1]
                inman = cname in norm_acts or PKG + "." + ccls.split(".")[-1] in norm_acts
                visited.add(cname)
                if inman:
                    ok += 1
                    print(f"  screen {s['id']}: {ccls.split('.')[-1]} -> MANIFEST-OK")
                else:
                    print(f"  screen {s['id']}: {ccls} -> CHECK")
            else:
                drift += 1
                print(f"  screen {s['id']}: {comp[:55]} -> (other app / drift)")
        never = {a for a in norm_acts
                 if a.split(".")[-1] not in {v.split(".")[-1] for v in visited}}
        print(f"\n  Verified in-manifest screens: {ok}")
        print(f"  Drift screens (other apps): {drift}")
        print(f"  Manifest activities NOT visited ({len(never)}):")
        for a in sorted(never):
            print(f"    - {a.split('.')[-1]}")

    print()
    print("=" * 60)
    print("GROUND TRUTH 2: Drawer/tab items (heuristic string check)")
    print("=" * 60)
    # Only check items actually present in the uimap corpus; report coverage
    # against common drawer labels — no NewPipe hardcode, purely indicative.
    common = ["Subscriptions", "What's New", "Bookmarked Playlists",
              "Downloads", "History", "Settings", "About", "Live", "Search",
              "Open Drawer"]
    seen = 0
    hits = []
    for k in common:
        hit = norm(k) in stb_n or any(norm(k) in x for x in stb_n)
        seen += bool(hit)
        hits.append((k, hit))
        print(f"  {'✓ seen' if hit else '✗ missed'}: {k}")
    print(f"\n  Common drawer item coverage: {seen}/{len(common)}")

    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"  Screens mapped: {len(b['screens'])}")
    print(f"  In-manifest verification: {ok} screens correct")
    print(f"  Common UI items seen: {seen}/{len(common)}")
    print(f"  Known gaps: {drift} drift screens")
    return {"platform": "android", "screens": len(b["screens"]),
            "manifest_ok": ok, "drift": drift, "items": seen}


def validate_native(b, src=None, bridge_path=None):
    """Native uimap: structural self-consistency + optional appmap cross-check."""
    print("=" * 60)
    print(f"NATIVE UIMAP VALIDATION (platform: {b.get('platform', 'native')})")
    print("=" * 60)
    screens = b.get("screens", [])
    print(f"  Screens: {len(screens)}")
    print(f"  Taps performed: {b.get('taps_performed', '?')}")

    total_el = 0
    actionable = 0
    labels = set()
    for s in screens:
        for e in s.get("elements", []):
            total_el += 1
            t = element_text(e)
            if t:
                labels.add(norm(t))
            if e.get("role") not in (None, "label", "static text", "image",
                                     "separator", "panel", "window"):
                actionable += 1
    print(f"  Elements total: {total_el} (actionable: {actionable})")
    print(f"  Unique labels: {len(labels)}")

    # per-screen sanity
    empty = [s["id"] for s in screens if not s.get("elements")]
    dup_sigs = {}
    for s in screens:
        dup_sigs.setdefault(s.get("sig"), []).append(s["id"])
    dups = {k: v for k, v in dup_sigs.items() if len(v) > 1}
    if empty:
        print(f"  WARN: empty screens: {empty}")
    if dups:
        print(f"  WARN: duplicate sigs (screen ids): "
              f"{ {k: v for k, v in list(dups.items())[:5]} }")

    # optional: cross-check against appmap/bridge if provided
    if bridge_path and os.path.exists(bridge_path):
        a = json.load(open(bridge_path))
        orig_labels = set()
        for s in a.get("screens", []):
            for e in s.get("elements", []):
                t = (e.get("label") or e.get("name") or "").strip()
                if t:
                    orig_labels.add(norm(t))
        inter = labels & orig_labels
        cov = len(inter) / len(orig_labels) if orig_labels else 0.0
        print()
        print("=" * 60)
        print("CROSS-CHECK vs AppMap")
        print("=" * 60)
        print(f"  AppMap labels: {len(orig_labels)}")
        print(f"  Uimap∩AppMap: {len(inter)} (coverage {cov:.3f})")

    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"  Platform: {b.get('platform', 'native')}")
    print(f"  Screens mapped: {len(screens)}")
    print(f"  Actionable elements: {actionable}")
    print(f"  Unique labels: {len(labels)}")
    return {"platform": "native", "screens": len(screens),
            "actionable": actionable, "labels": len(labels)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("uimap", nargs="?", default=UI_MAP)
    ap.add_argument("source_dir", nargs="?", default=SRC)
    ap.add_argument("--bridge", default=None,
                    help="appmap/bridge JSON to cross-check against (native)")
    ap.add_argument("--package", default=PKG,
                    help="Android package name (android mode)")
    args = ap.parse_args()
    b = json.load(open(args.uimap))
    platform = uimap_platform(b)
    if is_native(platform):
        validate_native(b, args.source_dir, args.bridge)
    else:
        validate_android(b, args.source_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
