#!/usr/bin/env python3
"""
fetch_allotments.py — Find nearby allotments for each property via OpenStreetMap

Queries the Overpass API for allotment sites (landuse=allotments) within
RADIUS_KM of each property, computes distances, and writes an 'allotments'
field to each property in data/properties.json.

Output per property:
  allotments: [
    {
      "name":     "Elm Road Allotments",
      "distance_km": 1.2,
      "operator": "Bristol City Council",   # if tagged
      "osm_id":   123456,
      "lat": 51.45, "lng": -2.60
    },
    ...
  ]

Usage:
    python scripts/fetch_allotments.py           # all properties
    python scripts/fetch_allotments.py 170609783 # single ref
    python scripts/fetch_allotments.py --radius 8 # custom radius in km (default 5)

Run on your local machine — Overpass API is not reachable from the cloud session.
"""

import json
import math
import sys
import time
from pathlib import Path

import requests as _requests

PROPS_PATH   = Path("data/properties.json")
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
RADIUS_KM    = 5
MAX_RESULTS  = 5      # nearest N allotments to store per property
SLEEP        = 1.5    # seconds between Overpass requests (be polite)


# ---------------------------------------------------------------------------
# Haversine distance
# ---------------------------------------------------------------------------

def haversine_km(lat1, lng1, lat2, lng2) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlng / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ---------------------------------------------------------------------------
# Overpass query
# ---------------------------------------------------------------------------

def fetch_allotments(lat: float, lng: float, radius_m: int) -> list[dict]:
    """
    Returns list of allotment sites near (lat, lng) within radius_m metres.
    Tries multiple Overpass mirrors with retries on failure.
    """
    query = f"""
[out:json][timeout:25];
(
  way[landuse=allotments](around:{radius_m},{lat},{lng});
  relation[landuse=allotments](around:{radius_m},{lat},{lng});
);
out center tags;
"""
    last_err = None
    headers = {"User-Agent": "house-search-tool/1.0 (private research)"}

    for url in OVERPASS_URLS:
        for attempt in range(2):
            try:
                r = _requests.post(url, data={"data": query},
                                   headers=headers, timeout=35)
                r.raise_for_status()
                result = r.json()

                sites = []
                for el in result.get("elements", []):
                    tags   = el.get("tags", {})
                    center = el.get("center", {})
                    if not center:
                        continue
                    sites.append({
                        "name":     tags.get("name", ""),
                        "operator": tags.get("operator", tags.get("operator:en", "")),
                        "osm_id":   el.get("id"),
                        "lat":      center["lat"],
                        "lng":      center["lon"],
                    })
                return sites
            except Exception as e:
                last_err = e
                if attempt == 0:
                    print(f"    Retrying ({url.split('/')[2]})…")
                    time.sleep(3)
        print(f"    Mirror failed: {url.split('/')[2]}")

    raise RuntimeError(f"All mirrors failed: {last_err}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    radius_km = RADIUS_KM
    ref_filter = None

    skip_existing = False
    args = sys.argv[1:]
    i = 0
    positional = []
    while i < len(args):
        if args[i] == "--radius" and i + 1 < len(args):
            radius_km = float(args[i + 1])
            i += 2
        elif args[i] == "--skip-existing":
            skip_existing = True
            i += 1
        else:
            positional.append(args[i])
            i += 1
    if positional:
        ref_filter = positional[0]

    radius_m = int(radius_km * 1000)

    if not PROPS_PATH.exists():
        print(f"ERROR: {PROPS_PATH} not found")
        sys.exit(1)

    with open(PROPS_PATH, encoding="utf-8") as f:
        props = json.load(f)

    updated = 0
    for prop in props:
        ref = str(prop.get("ref", ""))
        if ref_filter and ref != ref_filter:
            continue

        if skip_existing and prop.get("allotments") is not None:
            continue

        lat = prop.get("lat")
        lng = prop.get("lng")
        if not lat or not lng:
            print(f"  {ref}: no lat/lng — skipping")
            continue

        name = prop.get("name", ref)
        print(f"  {name} ({ref}) — querying {radius_km}km radius…")

        try:
            sites = fetch_allotments(lat, lng, radius_m)
        except Exception as e:
            print(f"    ERROR: {e}")
            time.sleep(SLEEP)
            continue

        # Add distance and sort
        for s in sites:
            s["distance_km"] = round(haversine_km(lat, lng, s["lat"], s["lng"]), 2)
        sites.sort(key=lambda s: s["distance_km"])
        sites = sites[:MAX_RESULTS]

        # Clean up empty strings
        for s in sites:
            if not s["name"]:
                s["name"] = "(unnamed allotment)"
            if not s["operator"]:
                del s["operator"]

        prop["allotments"] = sites

        if sites:
            nearest = sites[0]
            print(f"    {len(sites)} sites found — nearest: {nearest['name']} ({nearest['distance_km']}km)")
        else:
            print(f"    No allotments within {radius_km}km")

        updated += 1

        # Save after each property so progress isn't lost on error
        with open(PROPS_PATH, "w", encoding="utf-8") as f:
            json.dump(props, f, indent=2)

        time.sleep(SLEEP)

    print(f"\nDone — updated {updated} properties → {PROPS_PATH}")


if __name__ == "__main__":
    main()
