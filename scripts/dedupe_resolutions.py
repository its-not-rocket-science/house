#!/usr/bin/env python3
"""dedupe_resolutions.py - remove lower-resolution copies of the same photo/floorplan.
Run from repo root:  python scripts/dedupe_resolutions.py [--dry-run]
Needs: pip install pillow
Images in the same ref folder with (near-)identical content and aspect ratio are
grouped; the one with the most pixels is kept, others deleted and removed from
data/images/manifest.json. Then files are NOT renumbered (gaps are fine)."""
import json, sys
from pathlib import Path
from PIL import Image
DRY = "--dry-run" in sys.argv
MAN = Path("data/images/manifest.json")
man = json.loads(MAN.read_text(encoding="utf-8"))

def sig(path):
    im = Image.open(path); w, h = im.size
    g = im.convert("L").resize((16, 16), Image.BILINEAR)
    return w, h, list(g.getdata())

def same(a, b):
    (w1, h1, g1), (w2, h2, g2) = a, b
    if abs(w1/h1 - w2/h2) > 0.03: return False
    return sum(abs(x-y) for x, y in zip(g1, g2)) / 256 < 6

removed = 0
for ref, ent in man.items():
    for key in ("photos", "floorplans"):
        paths = ent.get(key, [])
        sigs = {}
        for p in paths:
            try: sigs[p] = sig(p)
            except Exception: pass
        drop = set()
        ps = [p for p in paths if p in sigs]
        for i, p in enumerate(ps):
            if p in drop: continue
            for q in ps[i+1:]:
                if q in drop or not same(sigs[p], sigs[q]): continue
                loser = p if sigs[p][0]*sigs[p][1] < sigs[q][0]*sigs[q][1] else q
                drop.add(loser)
                print(f"{ref} {key}: drop {Path(loser).name} ({sigs[loser][0]}x{sigs[loser][1]}) dup of "
                      f"{Path(q if loser==p else p).name}")
                if loser == p: break
        if drop:
            removed += len(drop)
            if not DRY:
                for p in drop: Path(p).unlink(missing_ok=True)
                ent[key] = [p for p in paths if p not in drop]
if not DRY: MAN.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"{'Would remove' if DRY else 'Removed'} {removed} lower-resolution duplicates.")
print("NB: photo category overrides (notes.photoSections) are by position - re-check any you set.")
