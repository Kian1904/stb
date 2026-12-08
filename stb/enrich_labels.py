#!/usr/bin/env python3
"""Label enrichment for canvas-mode uimaps.

Canvas traversal records taps as coordinates (canvas@x,y) because GL
surfaces expose no accessibility tree. This tool recovers human-readable
labels: OCR (tesseract TSV) over each screen's screenshot, matching OCR
words to recorded tap coordinates. Enriched uimap keeps everything the
downstream pipeline (canvas_to_bridge_format -> appmap -> scaffold)
expects, plus real element names.

Usage:
    python3 stb/enrich_labels.py <canvas_uimap.json> <out.json>
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile


def ocr_words(png_path, min_conf=40.0):
    """Run tesseract, return [(text, x, y, w, h, conf)] with word bboxes."""
    if not os.path.exists(png_path):
        return []
    with tempfile.NamedTemporaryFile(suffix=".tsv", delete=False) as tf:
        tsv = tf.name
    try:
        subprocess.run(
            ["tesseract", png_path, tsv[:-4], "--psm", "11", "tsv"],
            capture_output=True, timeout=120)
        words = []
        for i, line in enumerate(open(tsv, errors="replace")):
            if i == 0:
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) >= 12 and p[11].strip():
                try:
                    conf = float(p[10])
                except ValueError:
                    continue
                if conf >= min_conf:
                    words.append({"text": p[11], "x": int(p[6]),
                                  "y": int(p[7]), "w": int(p[8]),
                                  "h": int(p[9]), "conf": conf})
        return words
    finally:
        os.unlink(tsv)


def group_words(words, y_band=14):
    """Group words on roughly the same line into labels: 'Load' + 'Game'."""
    rows = []
    for w in sorted(words, key=lambda w: (w["y"], w["x"])):
        placed = False
        for r in rows:
            if abs(r["y"] - w["y"]) <= y_band:
                r["words"].append(w)
                r["y"] = min(r["y"], w["y"])
                placed = True
                break
        if not placed:
            rows.append({"y": w["y"], "words": [w]})
    labels = []
    for r in rows:
        ws = sorted(r["words"], key=lambda w: w["x"])
        # merge adjacent words separated by less than ~1.5 char widths
        text_parts = [ws[0]["text"]]
        x0, y0 = ws[0]["x"], ws[0]["y"]
        x1 = ws[0]["x"] + ws[0]["w"]
        h = max(w["h"] for w in ws)
        for a, b in zip(ws, ws[1:]):
            gap = b["x"] - (a["x"] + a["w"])
            if gap <= a["w"]:
                text_parts.append(b["text"])
                x1 = b["x"] + b["w"]
            else:
                labels.append({"label": " ".join(text_parts),
                               "x": x0, "y": y0,
                               "w": x1 - x0, "h": h})
                text_parts = [b["text"]]
                x0, y0 = b["x"], b["y"]
                x1 = b["x"] + b["w"]
                h = b["h"]
        labels.append({"label": " ".join(text_parts),
                       "x": x0, "y": y0, "w": x1 - x0, "h": h})
    return labels


def enrich_screen(screen, png_path):
    """Return enriched element list + screen-level OCR labels."""
    words = ocr_words(png_path)
    labels = group_words(words)
    # screen-level metadata: significant labels (area > threshold), used
    # for titles and context even when no tap matched them
    screen_labels = [lb for lb in labels
                     if len(lb["label"]) >= 3 and lb["w"] >= 40]
    els = list(screen.get("elements", []))
    for e in els:
        px, py = (e.get("pos") or [0, 0])[:2]
        name = (e.get("name") or "").strip()
        best = None
        best_d = None
        for lb in labels:
            cx = lb["x"] + lb["w"] / 2
            cy = lb["y"] + lb["h"] / 2
            d = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
            if best_d is None or d < best_d:
                best_d = d
                best = lb
        if best is not None and best_d is not None and best_d <= 60 \
                and len(best["label"].strip()) >= 3:
            e["ocr_label"] = best["label"]
            placeholder = (name.startswith("canvas@") or not name
                           or name.endswith("screen"))
            if placeholder:
                e["name"] = best["label"]
            e["ocr_conf"] = round(best_d, 1)
    return els, screen_labels


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print("usage: python3 stb/enrich_labels.py <uimap.json> <out.json>")
        return 2
    with open(argv[0]) as f:
        uimap = json.load(f)
    for s in uimap.get("screens", []):
        png = s.get("screenshot")
        if png and os.path.exists(png):
            els, slabels = enrich_screen(s, png)
            s["elements"] = els
            s["ocr_labels"] = slabels
            named = [e.get("name") for e in els
                     if e.get("name") and not e["name"].startswith("canvas@")]
            print(f"  screen: taps {len(els)}, ocr-matched {len(named)}, "
                  f"screen labels {[lb['label'] for lb in slabels][:6]}")
    with open(argv[1], "w") as f:
        json.dump(uimap, f, indent=2)
    print(f"enriched uimap -> {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
