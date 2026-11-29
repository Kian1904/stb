#!/usr/bin/env python3
"""Show macOS See uimap summary."""
import json
import sys

path = "/tmp/mac_textedit_uimap.json"
try:
    d = json.load(open(path))
except FileNotFoundError:
    print("NO_UIMAP_PRODUCED")
    sys.exit(0)

print("platform:", d.get("platform"))
print("screens:", d.get("screen_count"))
print("taps:", d.get("taps_performed"))
for s in d.get("screens", []):
    print(f"  screen {s.get('id')}: {s.get('focus')[:60]} ({len(s.get('elements', []))} elements)")
