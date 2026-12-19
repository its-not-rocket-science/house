#!/usr/bin/env python3
"""fix_postcodes.py — replace outward-code-only postcodes (e.g. 'BN10', 'SA14') with the nearest full postcode,
using postcodes.io reverse geocoding on the property's lat/lng. Run from repo root. Idempotent.
The listing coordinates for these are APPROXIMATE, so the postcode is only 'nearby' — replace by hand if you
know the real one. Afterwards re-run: energy_assessment (delete the property's energy first), neighbourhood_quality
--force, update_broadband.py --force."""
import json, re, urllib.request
from pathlib import Path
F = Path("data/properties.json")
P = json.loads(F.read_text(encoding="utf-8"))
FULL = re.compile(r"^[A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2}$")
n = 0
for p in P:
    pc = (p.get("postcode") or "").strip().upper()
    if FULL.match(pc) or not (p.get("lat") and p.get("lng")): continue
    try:
        url = f"https://api.postcodes.io/postcodes?lon={p['lng']}&lat={p['lat']}&limit=1"
        r = json.load(urllib.request.urlopen(url, timeout=15))
        new = r["result"][0]["postcode"]
    except Exception as e:
        print(f"  ✗ {p['name'][:45]}: {e}"); continue
    print(f"  {p['name'][:50]:<50} {pc or '-':<6} → {new}  (approx)")
    p["postcode"] = new; p["postcode_approx"] = True; n += 1
F.write_text(json.dumps(P, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Updated {n}.")
