"""
Download static GeoJSON overlay data for the house-hunting map app.
Saves files to data/overlays/ — commit them alongside index.html.

Run from the root of your cloned house repo:
    python scripts/download_overlays.py

Requires: requests  (pip install requests)

Data sources (all OGL v3 unless noted):
  - NRW Flood Zones (rivers+sea, surface water) — DataMapWales WFS
  - NRW Historic Landfill Sites               — DataMapWales WFS
  - NRW Ancient Woodland Inventory 2021       — DataMapWales WFS
  - NRW SSSIs                                 — DataMapWales WFS
  - Cadw Listed Buildings                     — DataMapWales WFS
  - Cadw Scheduled Ancient Monuments          — DataMapWales WFS

NOTE: These are Wales-wide datasets. The app filters client-side by
proximity to each property, so we download everything once and bundle it.
"""

import json
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: 'requests' not installed. Run: pip install requests")
    sys.exit(1)

OUT_DIR = Path("data/overlays")
OUT_DIR.mkdir(parents=True, exist_ok=True)

GEOSERVER = "https://datamap.gov.wales/geoserver/ows"

LAYERS = [
    {
        "file": "flood_rivers_sea.geojson",
        "typename": "inspire-nrw:NRW_FLOODZONE_RIVERS_SEAS_MERGED",
        "desc": "NRW Flood Zones (rivers & sea)",
        "note": "OGL v3 — © Natural Resources Wales",
    },
    {
        "file": "flood_surface_water.geojson",
        "typename": "inspire-nrw:NRW_FLOODZONE_SURFACE_WATER_AND_SMALL_WATERCOURSES",
        "desc": "NRW Flood Zones (surface water)",
        "note": "OGL v3 — © Natural Resources Wales",
    },
    {
        "file": "landfill.geojson",
        "typename": "inspire-nrw:NRW_Historic_Landfill_Sites",
        "desc": "NRW Historic Landfill Sites",
        "note": "NRW Conditional Licence — © Natural Resources Wales",
    },
    {
        "file": "ancient_woodland.geojson",
        "typename": "inspire-nrw:NRW_ANCIENT_WOODLAND_INVENTORY_2021",
        "desc": "NRW Ancient Woodland Inventory 2021",
        "note": "OGL v3 — © Natural Resources Wales",
    },
    {
        "file": "sssi.geojson",
        "typename": "inspire-nrw:NRW_SSSI",
        "desc": "NRW Sites of Special Scientific Interest",
        "note": "OGL v3 — © Natural Resources Wales",
    },
    {
        "file": "listed_buildings.geojson",
        "typename": "inspire-wg:Cadw_ListedBuildings",
        "desc": "Cadw Listed Buildings",
        "note": "OGL v3 — © Cadw / Welsh Government",
    },
    {
        "file": "scheduled_monuments.geojson",
        "typename": "inspire-wg:Cadw_SAM",
        "desc": "Cadw Scheduled Ancient Monuments",
        "note": "OGL v3 — © Cadw / Welsh Government",
    },
]

def download_layer(layer):
    path = OUT_DIR / layer["file"]
    desc = layer["desc"]

    # Check if already downloaded
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            n = len(existing.get("features", []))
            if n > 0:
                print(f"  SKIP {desc} — already have {n} features")
                return True
        except Exception:
            pass  # re-download if file is corrupt

    print(f"  Downloading {desc}...")
    params = {
        "service": "WFS",
        "version": "1.0.0",
        "request": "GetFeature",
        "typename": layer["typename"],
        "outputFormat": "json",
        # No BBOX — download all Wales. Files are small enough.
    }

    try:
        r = requests.get(GEOSERVER, params=params, timeout=120, stream=True)
        r.raise_for_status()
        content = r.content
        data = json.loads(content)
        n = len(data.get("features", []))
        if n == 0:
            print(f"  WARNING: 0 features returned for {desc}")
        # Add attribution metadata
        data["_attribution"] = layer["note"]
        data["_source"] = layer["typename"]
        path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        size_kb = path.stat().st_size // 1024
        print(f"  ✓ {desc}: {n} features ({size_kb} KB)")
        return True
    except requests.exceptions.Timeout:
        print(f"  ✗ TIMEOUT for {desc}")
        return False
    except requests.exceptions.RequestException as e:
        print(f"  ✗ ERROR for {desc}: {e}")
        return False
    except json.JSONDecodeError as e:
        print(f"  ✗ JSON parse error for {desc}: {e}")
        return False


def main():
    print(f"Saving overlay GeoJSON to {OUT_DIR}/\n")
    ok, fail = 0, 0
    for layer in LAYERS:
        result = download_layer(layer)
        if result:
            ok += 1
        else:
            fail += 1

    print(f"\n{'='*50}")
    print(f"Done: {ok} succeeded, {fail} failed.")
    if fail:
        print("Re-run to retry failed downloads.")
    if ok > 0:
        print(f"\nNext steps:")
        print(f"  git add data/overlays/")
        print(f"  git commit -m 'Add static overlay GeoJSON data'")
        print(f"  git push")


if __name__ == "__main__":
    main()
