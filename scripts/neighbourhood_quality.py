#!/usr/bin/env python3
"""
neighbourhood_quality.py
------------------------
For each active property, fetch neighbourhood quality indicators from free public APIs
and add them as individual 'Neighbourhood' category scorecard items.

Sources (all free, no API key required):
  1. data.police.uk  — street-level crime counts (last 12 months)
  2. postcodes.io    — postcode → lat/lng + LSOA code
  3. deprivation.communities.gov.uk — IMD 2025 decile (England) or WIMD 2019 (Wales)
  4. Overpass API (OpenStreetMap) — nearby amenities within 1km radius

Scorecard items added (cat = "Neighbourhood"):
  - Crime rate         0=very high, 1=high, 2=moderate, 3=low
  - Deprivation        0=most deprived decile 1-2, 1=3-4, 2=5-7, 3=8-10 (least deprived)
  - Local amenities    0=very limited, 1=limited, 2=reasonable, 3=good
  - GP / healthcare    0=none within 3km, 1=1 within 3km, 2=2-3, 3=4+

Incremental: properties whose scorecards already contain ANY 'Neighbourhood' item
are skipped unless --force is passed.

Usage:
  python3 scripts/neighbourhood_quality.py
  python3 scripts/neighbourhood_quality.py --force          # re-scan all
  python3 scripts/neighbourhood_quality.py --ref 166496951  # single property
  python3 scripts/neighbourhood_quality.py --dry-run        # print scores, don't save
"""

import json
import time
import argparse
import sys
import math
from pathlib import Path
from datetime import datetime, timedelta

try:
    import requests
except ImportError:
    print("ERROR: requests not installed. Run: pip install requests --break-system-packages")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
PROPERTIES_FILE = REPO_ROOT / "data" / "properties.json"
SCORECARDS_FILE = REPO_ROOT / "data" / "scorecards.json"

# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "house-search-tool/1.0 (private research)"})

def _get(url, params=None, retries=3, delay=2.0):
    """GET with retry and polite delay."""
    for attempt in range(retries):
        try:
            r = SESSION.get(url, params=params, timeout=25)
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After", 10))
                print(f"    Rate limited — waiting {wait}s")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if attempt < retries - 1:
                time.sleep(delay * (attempt + 1))
            else:
                raise
    return None


# ---------------------------------------------------------------------------
# 1. Crime data — data.police.uk
# ---------------------------------------------------------------------------
def get_available_crime_months():
    """Return the most recent months available on data.police.uk."""
    try:
        r = _get("https://data.police.uk/api/crimes-street/dates")
        if r and r.status_code == 200:
            payload = r.json()
            # API returns list of {"date": "YYYY-MM"} objects
            if isinstance(payload, list) and payload:
                if isinstance(payload[0], dict):
                    dates = [d["date"] for d in payload]
                else:
                    dates = [str(d) for d in payload]
                dates = sorted(set(dates), reverse=True)
                return dates[:12]
    except Exception:
        pass
    return []


def get_crime_count(lat, lng, months):
    """Return total crime count and breakdown for a lat/lng over given months."""
    total = 0
    categories = {}
    for month in months:
        try:
            r = _get(
                "https://data.police.uk/api/crimes-street/all-crime",
                params={"lat": lat, "lng": lng, "date": month},
            )
            if r and r.status_code == 200:
                crimes = r.json()
                total += len(crimes)
                for c in crimes:
                    cat = c.get("category", "other")
                    categories[cat] = categories.get(cat, 0) + 1
            time.sleep(0.3)  # polite rate limiting
        except Exception as e:
            print(f"    Crime API error for {month}: {e}")
    return total, categories


def crime_score(total_crimes, months_fetched):
    """
    Score crime rate 0–3.
    Benchmarks (12 months, ~1 mile radius):
      >400  → 0 (very high)
      201-400 → 1 (high)
      101-200 → 2 (moderate)
      ≤100  → 3 (low)
    Scale proportionally if fewer months fetched.
    """
    if months_fetched == 0:
        return None, "Could not fetch crime data"
    # Annualise if fewer than 12 months
    annualised = total_crimes * (12 / months_fetched)
    if annualised > 400:
        score, label = 0, f"Very high ({int(annualised)}/yr est.)"
    elif annualised > 200:
        score, label = 1, f"High ({int(annualised)}/yr est.)"
    elif annualised > 100:
        score, label = 2, f"Moderate ({int(annualised)}/yr est.)"
    else:
        score, label = 3, f"Low ({int(annualised)}/yr est.)"
    return score, label


# ---------------------------------------------------------------------------
# 2. Postcode lookup — postcodes.io
# ---------------------------------------------------------------------------
def lookup_postcode(postcode):
    """Return dict with lat, lng, lsoa, country, and raw result for IMD lookup."""
    try:
        r = _get(f"https://api.postcodes.io/postcodes/{postcode.replace(' ', '')}")
    except Exception:
        return None
    if not r or r.status_code != 200:
        return None
    result = r.json().get("result", {})
    return {
        "lat": result.get("latitude"),
        "lng": result.get("longitude"),
        "lsoa": result.get("codes", {}).get("lsoa") or result.get("lsoa"),
        "country": result.get("country", ""),
        "admin_district": result.get("admin_district", ""),
        "_raw": result,  # retained for IMD lookup to avoid a second API call
    }


# ---------------------------------------------------------------------------
# 3. Deprivation — IMD 2025 (England) / WIMD via postcodes.io
# ---------------------------------------------------------------------------
def get_deprivation_decile(postcode, country, pc_result=None):
    """
    Return IMD decile (1=most deprived, 10=least deprived) for the postcode.
    Source: postcodes.io index_of_multiple_deprivation field.

    For England: returns an IMD rank (integer, 1=most deprived, ~32,844=least deprived).
                 We convert to decile: ceil(rank * 10 / 32844).
    For Wales:   postcodes.io returns a Welsh IMD rank out of ~1,909 LSOAs.
                 Same conversion: ceil(rank * 10 / 1909).

    Note: deprivation.communities.gov.uk/api/postcode/ returns 404 for all postcodes
    (the IoD 2025 API endpoint appears not to be publicly accessible). postcodes.io
    is used as the sole source.
    """
    import math
    postcode_clean = postcode.replace(" ", "").upper()

    try:
        if pc_result is not None:
            result = pc_result
        else:
            r = _get(f"https://api.postcodes.io/postcodes/{postcode_clean}")
            if not r or r.status_code != 200:
                return None, "postcodes.io lookup failed"
            result = r.json().get("result", {})

        imd = result.get("index_of_multiple_deprivation")
        # postcodes.io returns imd as a plain integer rank (1=most deprived)
        if imd is None:
            return None, "IMD data not available for this postcode"

        rank = int(imd) if isinstance(imd, (int, float)) else None
        if rank is None:
            return None, "IMD data format unexpected"

        if "Wales" in country or country == "Wales":
            # Welsh IMD: ~1,909 LSOAs total
            total_lsoas = 1909
            source = "Welsh IMD via postcodes.io"
        else:
            # English IMD 2019: 32,844 LSOAs total
            # (postcodes.io still uses IMD 2019 rankings)
            total_lsoas = 32844
            source = "English IMD via postcodes.io"

        # Decile: 1=most deprived (lowest ranks), 10=least deprived (highest ranks)
        decile = max(1, min(10, math.ceil(rank * 10 / total_lsoas)))
        return decile, source

    except Exception as e:
        print(f"    postcodes.io IMD error: {e}")

    return None, "Deprivation data unavailable"


def deprivation_score(decile):
    """
    Score deprivation 0–3.
    Decile 1-2 (most deprived)  → 0
    Decile 3-4                   → 1
    Decile 5-7                   → 2
    Decile 8-10 (least deprived) → 3
    """
    if decile is None:
        return None, "Could not fetch deprivation data"
    if decile <= 2:
        return 0, f"IMD decile {decile}/10 — most deprived areas"
    elif decile <= 4:
        return 1, f"IMD decile {decile}/10 — below average"
    elif decile <= 7:
        return 2, f"IMD decile {decile}/10 — average area"
    else:
        return 3, f"IMD decile {decile}/10 — least deprived areas"


# ---------------------------------------------------------------------------
# 4. Amenities — Overpass API (OpenStreetMap)
# ---------------------------------------------------------------------------
# Use multiple mirrors in order; first to succeed wins
# kumi.systems consistently times out — omitted
OVERPASS_MIRRORS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]

# Amenity types we care about, grouped
AMENITY_GROUPS = {
    "supermarket":  '[amenity=supermarket],[shop=supermarket]',
    "convenience":  '[shop=convenience]',
    "pharmacy":     '[amenity=pharmacy]',
    "pub_cafe":     '[amenity~"^(pub|bar|cafe|restaurant)$"]',
    "park":         '[leisure~"^(park|nature_reserve|common)$"]',
    "train_station": '[railway=station]',
    "bus_stop":     '[highway=bus_stop]',
}

GP_QUERY_TYPES = '[amenity~"^(doctors|clinic|health_centre)$"]'


def _overpass_count(lat, lng, radius_m, amenity_filter):
    """Count OSM nodes/ways of a given type within radius_m of lat/lng."""
    query = f"""
[out:json][timeout:20];
(
  node{amenity_filter}(around:{radius_m},{lat},{lng});
  way{amenity_filter}(around:{radius_m},{lat},{lng});
);
out count;
"""
    for mirror in OVERPASS_MIRRORS:
        try:
            r = SESSION.post(mirror, data={"data": query}, timeout=22)
            r.raise_for_status()
            data = r.json()
            count = data.get("elements", [{}])[0].get("tags", {}).get("total", 0)
            return int(count)
        except Exception as e:
            print(f"    Overpass error ({mirror.split('/')[2]}, {amenity_filter[:25]}...): {e}")
            time.sleep(0.5)
    return None  # None means "failed", not "zero"


def _overpass_batch(lat, lng):
    """
    Single Overpass query fetching all amenity types at once.
    Returns a dict of {tag_value: count} or None on total failure.
    """
    # One query covering everything we need within 3km (GP) and 1km (amenities)
    query = f"""
[out:json][timeout:30];
(
  node[amenity=supermarket](around:1000,{lat},{lng});
  way[amenity=supermarket](around:1000,{lat},{lng});
  node[shop=supermarket](around:1000,{lat},{lng});
  node[shop=convenience](around:1000,{lat},{lng});
  node[amenity=pharmacy](around:1000,{lat},{lng});
  node[amenity=pub](around:1000,{lat},{lng});
  node[amenity=bar](around:1000,{lat},{lng});
  node[amenity=cafe](around:1000,{lat},{lng});
  node[amenity=restaurant](around:1000,{lat},{lng});
  node[leisure=park](around:1000,{lat},{lng});
  way[leisure=park](around:1000,{lat},{lng});
  node[leisure=nature_reserve](around:1000,{lat},{lng});
  node[railway=station](around:1000,{lat},{lng});
  node[highway=bus_stop](around:1000,{lat},{lng});
  node[amenity=doctors](around:3000,{lat},{lng});
  node[amenity=clinic](around:3000,{lat},{lng});
  node[amenity=health_centre](around:3000,{lat},{lng});
);
out tags;
"""
    for mirror in OVERPASS_MIRRORS:
        mirror_host = mirror.split('/')[2]
        for attempt in range(2):  # retry each mirror once on 5xx
            try:
                r = SESSION.post(mirror, data={"data": query}, timeout=30)
                r.raise_for_status()
                elements = r.json().get("elements", [])
                # Categorise by tag
                counts = {
                    "supermarket": 0, "convenience": 0, "pharmacy": 0,
                    "pub_cafe": 0, "park": 0, "train_station": 0, "bus_stop": 0,
                    "gp": 0,
                }
                for el in elements:
                    tags = el.get("tags", {})
                    a = tags.get("amenity", "")
                    s = tags.get("shop", "")
                    l = tags.get("leisure", "")
                    h = tags.get("highway", "")
                    r2 = tags.get("railway", "")
                    if a == "supermarket" or s == "supermarket": counts["supermarket"] += 1
                    elif s == "convenience":                      counts["convenience"] += 1
                    elif a == "pharmacy":                         counts["pharmacy"] += 1
                    elif a in ("pub","bar","cafe","restaurant"):  counts["pub_cafe"] += 1
                    elif l in ("park","nature_reserve","common"): counts["park"] += 1
                    elif r2 == "station":                         counts["train_station"] += 1
                    elif h == "bus_stop":                         counts["bus_stop"] += 1
                    elif a in ("doctors","clinic","health_centre"): counts["gp"] += 1
                return counts
            except Exception as e:
                if attempt == 0:
                    print(f"    Overpass {mirror_host} attempt 1 failed — retrying ({e})")
                    time.sleep(3.0)
                else:
                    print(f"    Overpass batch error ({mirror_host}): {e}")
        time.sleep(1.0)
    return None


def get_amenities(lat, lng):
    """
    Return amenity counts within 1km, GP count within 3km.
    Returns (amenity_weighted, gp_count, details_dict).
    Uses a single batch query; falls back to per-type queries if batch fails.
    """
    print(f"    Sending batch Overpass query...")
    try:
        counts = _overpass_batch(lat, lng)
    except Exception:
        counts = None

    if counts is None:
        print(f"    Batch query failed — Overpass unavailable")
        return None, None, {}

    details = {k: v for k, v in counts.items() if k != "gp"}
    gp_count = counts["gp"]
    total = sum(details.values())
    print(f"    Overpass OK: {counts}")
    return total, gp_count, details


def amenity_score(total, details):
    """
    Score general amenities 0–3 based on what's within 1km.
    Returns (None, note) if data was unavailable.
    """
    if details is None or total is None:
        return None, "Amenity data unavailable (Overpass API down)"

    # Cap noisy counts: bus stops and pub/cafes can be abundant without indicating quality
    # Caps: bus_stop at 3, pub_cafe at 5, convenience at 3, park at 3
    weighted = (
        min(details.get("supermarket", 0), 3) * 3 +
        min(details.get("convenience", 0), 3) * 2 +
        min(details.get("pharmacy", 0), 2) * 2 +
        min(details.get("pub_cafe", 0), 5) * 1 +
        min(details.get("park", 0), 3) * 1 +
        min(details.get("train_station", 0), 2) * 3 +
        min(details.get("bus_stop", 0), 3) * 1
    )

    if weighted >= 12:
        score, label = 3, f"Good local amenities (weighted score {weighted})"
    elif weighted >= 6:
        score, label = 2, f"Reasonable amenities nearby (weighted score {weighted})"
    elif weighted >= 2:
        score, label = 1, f"Limited amenities — rural/suburban (weighted score {weighted})"
    else:
        score, label = 0, f"Very limited amenities — rural (weighted score {weighted})"

    return score, label


def gp_score(gp_count):
    """Score GP/healthcare access 0–3. Returns (None, note) if unavailable."""
    if gp_count is None:
        return None, "GP data unavailable (Overpass API down)"
    if gp_count >= 4:
        return 3, f"{gp_count} GP/health centres within 3km"
    elif gp_count >= 2:
        return 2, f"{gp_count} GP/health centres within 3km"
    elif gp_count == 1:
        return 1, "1 GP/health centre within 3km"
    else:
        return 0, "No GP/health centres found within 3km"


# ---------------------------------------------------------------------------
# Main scoring logic
# ---------------------------------------------------------------------------
def score_property(prop, crime_months, verbose=True):
    """
    Fetch all neighbourhood data for a property and return 4 scorecard items.
    """
    ref = prop["ref"]
    name = prop["name"][:45]
    postcode = prop.get("postcode", "")
    lat = prop.get("lat")
    lng = prop.get("lng")

    if verbose:
        print(f"\n{'='*60}")
        print(f"  {name}  [{ref}]")
        print(f"  Postcode: {postcode}  Lat: {lat}  Lng: {lng}")

    items = []
    details_log = {}

    # --- Postcode lookup (get country for IMD routing, reuse for IMD call) ---
    country = "England"  # default
    pc_raw = None
    if postcode:
        pc_data = lookup_postcode(postcode)
        if pc_data:
            if pc_data.get("lat") and not lat:
                lat = pc_data["lat"]
            if pc_data.get("lng") and not lng:
                lng = pc_data["lng"]
            country = pc_data.get("country", "England")
            pc_raw = pc_data.get("_raw")  # pass to IMD lookup to avoid duplicate call
            if verbose:
                print(f"  Country: {country}")
        time.sleep(0.3)

    # --- 1. Crime ---
    if lat and lng:
        if verbose:
            print(f"  Fetching crime data ({len(crime_months)} months)...")
        try:
            total_crimes, crime_cats = get_crime_count(lat, lng, crime_months)
            sc, note = crime_score(total_crimes, len(crime_months))
            details_log["crime_total"] = total_crimes
            details_log["crime_months"] = len(crime_months)
            details_log["crime_categories"] = crime_cats
            if verbose:
                print(f"  Crime: {total_crimes} crimes → score {sc} ({note})")
        except Exception as e:
            sc, note = None, f"Crime data error: {e}"
            if verbose:
                print(f"  Crime: ERROR — {e}")
    else:
        sc, note = None, "No coordinates available"

    items.append({
        "cat": "Neighbourhood",
        "label": "Crime rate",
        "score": sc if sc is not None else 1,
        "note": note,
        "resolved": sc is not None,
        "_details": details_log.get("crime_categories", {})
    })

    # --- 2. Deprivation ---
    if verbose:
        print(f"  Fetching deprivation data...")
    try:
        decile, imd_source = get_deprivation_decile(postcode, country, pc_result=pc_raw)
        ds, dnote = deprivation_score(decile)
        details_log["imd_decile"] = decile
        details_log["imd_source"] = imd_source
        if verbose:
            print(f"  Deprivation: decile {decile} ({imd_source}) → score {ds} ({dnote})")
    except Exception as e:
        ds, dnote = None, f"Deprivation data error: {e}"
        if verbose:
            print(f"  Deprivation: ERROR — {e}")
    time.sleep(0.3)

    items.append({
        "cat": "Neighbourhood",
        "label": "Deprivation index",
        "score": ds if ds is not None else 1,
        "note": dnote,
        "resolved": ds is not None,
    })

    # --- 3. Amenities + GP (single batch Overpass query) ---
    if lat and lng:
        if verbose:
            print(f"  Fetching amenity data (OSM Overpass)...")
        try:
            amenity_total, gp_count, amenity_details = get_amenities(lat, lng)
            as_, anote = amenity_score(amenity_total, amenity_details)
            gs, gnote = gp_score(gp_count)
            details_log["amenities"] = amenity_details
            if verbose:
                print(f"  Amenities: → score {as_} ({anote})")
                print(f"  GPs: → score {gs} ({gnote})")
        except Exception as e:
            as_, anote = None, f"Amenity data error: {e}"
            gs, gnote = None, f"GP data error: {e}"
            if verbose:
                print(f"  Amenities: ERROR — {e}")
    else:
        as_, anote = None, "No coordinates available"
        gs, gnote = None, "No coordinates available"

    # Score of 1 (neutral/unknown) when data unavailable; resolved=False flags for re-run
    items.append({
        "cat": "Neighbourhood",
        "label": "Local amenities (1km)",
        "score": as_ if as_ is not None else 1,
        "note": anote,
        "resolved": as_ is not None,
    })

    items.append({
        "cat": "Neighbourhood",
        "label": "GP / healthcare access (3km)",
        "score": gs if gs is not None else 1,
        "note": gnote,
        "resolved": gs is not None,
    })

    # Store raw details on first item for reference
    items[0]["_raw"] = details_log

    return items


# ---------------------------------------------------------------------------
# Scorecard update helpers
# ---------------------------------------------------------------------------
def recalculate_overall_pct(scores):
    total = sum(s["score"] for s in scores if s.get("score") is not None)
    max_possible = len(scores) * 3
    return round((total / max_possible) * 100) if max_possible > 0 else 0


def has_neighbourhood_items(scorecard):
    """
    Returns True only if Neighbourhood items exist AND all are resolved.
    If any amenity/GP item has resolved=False, the property is re-scanned
    automatically (Overpass was down last time).
    """
    nb = [s for s in scorecard.get("scores", []) if s.get("cat") == "Neighbourhood"]
    if not nb:
        return False
    # Re-scan if any item wasn't resolved (Overpass was unavailable)
    if any(s.get("resolved") is False for s in nb):
        return False
    return True


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Neighbourhood quality scorer")
    parser.add_argument("--force", action="store_true", help="Re-scan already-scored properties")
    parser.add_argument("--ref", help="Only scan this property ref")
    parser.add_argument("--dry-run", action="store_true", help="Print scores but don't save")
    args = parser.parse_args()

    # Load data
    def _load_json(path):
        for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                with open(path, encoding=enc) as f:
                    return json.load(f)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
        raise RuntimeError(f"Could not decode {path} with any known encoding")

    properties = _load_json(PROPERTIES_FILE)
    scorecards = _load_json(SCORECARDS_FILE)

    active = [p for p in properties if p.get("status") == "active"]
    if args.ref:
        active = [p for p in active if p["ref"] == args.ref]
        if not active:
            print(f"ERROR: No active property with ref {args.ref}")
            sys.exit(1)

    # Determine which to scan
    to_scan = []
    skipped = []
    for prop in active:
        ref = prop["ref"]
        sc = scorecards.get(ref, {})
        if not args.force and has_neighbourhood_items(sc):
            skipped.append(ref)
        else:
            to_scan.append(prop)

    print(f"Properties to scan: {len(to_scan)}")
    if skipped:
        print(f"Skipping {len(skipped)} already-scored (use --force to re-scan): {', '.join(skipped)}")

    if not to_scan:
        print("Nothing to do.")
        return

    # Get available crime months once
    print("\nFetching available crime data months...")
    try:
        crime_months = get_available_crime_months()
        # Use last 6 months for speed (12 is accurate but slow — ~6 API calls per property)
        crime_months = crime_months[:6]
        print(f"Using months: {', '.join(crime_months)}")
    except Exception as e:
        print(f"WARNING: Could not fetch crime month list: {e}")

    if not crime_months:
        # Fallback: last 6 distinct months manually
        now = datetime.now()
        seen = set()
        crime_months = []
        offset = 1
        while len(crime_months) < 6:
            # Step back by whole months to avoid duplicates
            month = now.month - offset
            year = now.year
            while month <= 0:
                month += 12
                year -= 1
            key = f"{year}-{month:02d}"
            if key not in seen:
                seen.add(key)
                crime_months.append(key)
            offset += 1
        print(f"Using fallback months: {', '.join(crime_months)}")

    # Scan each property
    updated_count = 0
    for prop in to_scan:
        ref = prop["ref"]
        try:
            items = score_property(prop, crime_months, verbose=True)

            # Strip internal _raw/_details keys before saving
            clean_items = []
            for item in items:
                clean = {k: v for k, v in item.items() if not k.startswith("_")}
                clean_items.append(clean)

            if args.dry_run:
                print(f"\n  [DRY RUN] Would add {len(clean_items)} Neighbourhood items to {ref}")
                for item in clean_items:
                    print(f"    [{item['score']}/3] {item['label']}: {item['note']}")
                continue

            # Update scorecard
            if ref not in scorecards:
                scorecards[ref] = {"ref": ref, "overall_pct": 0, "scores": [], "questions": [], "red_flags": []}

            sc = scorecards[ref]
            # Remove existing Neighbourhood items
            sc["scores"] = [s for s in sc["scores"] if s.get("cat") != "Neighbourhood"]
            sc["scores"].extend(clean_items)
            sc["overall_pct"] = recalculate_overall_pct(sc["scores"])
            updated_count += 1

            print(f"\n  → Updated scorecard: overall_pct now {sc['overall_pct']}%")

        except Exception as e:
            print(f"\n  ERROR scanning {ref}: {e}")
            import traceback
            traceback.print_exc()

        time.sleep(1.0)  # Polite pause between properties

    if args.dry_run:
        print("\n[DRY RUN] No files saved.")
        return

    if updated_count == 0:
        print("\nNo properties updated.")
        return

    # Re-sort active properties by updated overall_pct
    active_props = [p for p in properties if p.get("status") == "active"]
    inactive_props = [p for p in properties if p.get("status") != "active"]

    def sort_key(prop):
        pct = scorecards.get(prop["ref"], {}).get("overall_pct", 0)
        return (-pct, prop.get("price", 999999))

    active_props.sort(key=sort_key)
    for i, prop in enumerate(active_props, 1):
        prop["rank"] = i

    # Merge and save
    all_props = {p["ref"]: p for p in properties}
    for p in active_props:
        all_props[p["ref"]] = p
    updated_properties = sorted(all_props.values(), key=lambda p: p.get("rank", 999))

    with open(PROPERTIES_FILE, "w", encoding="utf-8") as f:
        json.dump(updated_properties, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {PROPERTIES_FILE}")

    with open(SCORECARDS_FILE, "w", encoding="utf-8") as f:
        json.dump(scorecards, f, indent=2, ensure_ascii=False)
    print(f"Saved {SCORECARDS_FILE}")

    # Print new ranking
    print("\n=== UPDATED RANKING ===")
    for prop in active_props:
        ref = prop["ref"]
        pct = scorecards.get(ref, {}).get("overall_pct", 0)
        print(f"  {prop['rank']:2d}. [{pct:3d}%] {prop['name'][:50]}")


if __name__ == "__main__":
    main()
