#!/usr/bin/env python3
"""
fetch_sold_comps.py — Fetch comparable sold properties near each listing

Downloads HM Land Registry Price Paid yearly CSVs and filters locally.
Much faster and more reliable than the SPARQL endpoint.

CSVs are cached in data/lr_cache/ so subsequent runs are instant.

Output: data/sold_comps.json

Usage:
    python scripts/fetch_sold_comps.py              # all active properties
    python scripts/fetch_sold_comps.py 170609783    # single ref
    python scripts/fetch_sold_comps.py --years 3    # last N years (default 3)
    python scripts/fetch_sold_comps.py --refresh    # re-download cached CSVs
"""

import csv
import io
import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

PROPERTIES_PATH = Path("data/properties.json")
OUTPUT_PATH     = Path("data/sold_comps.json")
CACHE_DIR       = Path("data/lr_cache")

BASE_URL = "https://price-paid-data.publicdata.landregistry.gov.uk"

# CSV columns (no header row in the file)
# https://www.gov.uk/guidance/about-the-price-paid-data
COL_TXID     = 0
COL_PRICE    = 1
COL_DATE     = 2
COL_POSTCODE = 3
COL_TYPE     = 4   # D=Detached S=Semi T=Terraced F=Flat O=Other
COL_NEW      = 5   # Y/N
COL_TENURE   = 6   # F=Freehold L=Leasehold
COL_PAON     = 7   # primary addressable object name (house number/name)
COL_SAON     = 8   # secondary (flat/unit)
COL_STREET   = 9
COL_LOCALITY = 10
COL_TOWN     = 11
COL_DISTRICT = 12
COL_COUNTY   = 13

MAX_COMPS    = 20
PRICE_RANGE  = 0.45   # ±45%


def download_year(year: int, refresh: bool = False) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dest = CACHE_DIR / f"pp-{year}.csv"
    if dest.exists() and not refresh:
        print(f"    Using cached {dest.name} ({dest.stat().st_size // 1_000_000}MB)")
        return dest
    url = f"{BASE_URL}/pp-{year}.csv"
    print(f"    Downloading {url} …", end="", flush=True)
    urllib.request.urlretrieve(url, dest)
    print(f" done ({dest.stat().st_size // 1_000_000}MB)")
    return dest


def postcode_district(postcode: str) -> str:
    return postcode.strip().split()[0].upper() if postcode else ""


def load_rows_for_districts(csv_path: Path, districts: set, year: int) -> dict:
    """
    Read a yearly CSV and return { district: [row, ...] }
    Only keep rows whose postcode district is in `districts`.
    """
    result = {d: [] for d in districts}
    with open(csv_path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) < 14:
                continue
            pc = row[COL_POSTCODE].strip().strip('"')
            dist = postcode_district(pc)
            if dist in districts:
                result[dist].append(row)
    return result


def find_comps(rows: list, asking: int, date_from: str) -> list:
    price_min = int(asking * (1 - PRICE_RANGE))
    price_max = int(asking * (1 + PRICE_RANGE))
    comps = []
    for row in rows:
        try:
            price = int(row[COL_PRICE].strip('"'))
        except ValueError:
            continue
        date = row[COL_DATE].strip('"')[:10]
        if date < date_from:
            continue
        if not (price_min <= price <= price_max):
            continue
        if row[COL_NEW].strip('"').upper() == "Y":
            continue   # skip new builds
        paon   = row[COL_PAON].strip('"')
        saon   = row[COL_SAON].strip('"')
        street = row[COL_STREET].strip('"')
        town   = row[COL_TOWN].strip('"')
        pc     = row[COL_POSTCODE].strip('"')
        ptype  = row[COL_TYPE].strip('"')
        tenure = row[COL_TENURE].strip('"')
        addr_parts = [p for p in [saon, paon, street, town] if p]
        comps.append({
            "address":   ", ".join(addr_parts),
            "postcode":  pc,
            "price":     price,
            "date":      date,
            "prop_type": ptype,
            "tenure":    tenure,
        })
    # Sort most recent first, cap at MAX_COMPS
    comps.sort(key=lambda c: c["date"], reverse=True)
    return comps[:MAX_COMPS]


def main():
    args = sys.argv[1:]
    years_back = 3
    refresh    = False

    if "--years" in args:
        i = args.index("--years")
        years_back = int(args[i + 1])
        args = [a for j, a in enumerate(args) if j not in (i, i + 1)]
    if "--refresh" in args:
        refresh = True
        args = [a for a in args if a != "--refresh"]

    target_refs = set(args) if args else None

    with open(PROPERTIES_PATH, encoding="utf-8") as f:
        properties = json.load(f)

    to_process = [
        p for p in properties
        if p.get("status") == "active"
        and p.get("postcode")
        and (target_refs is None or str(p["ref"]) in target_refs)
    ]

    if OUTPUT_PATH.exists():
        with open(OUTPUT_PATH, encoding="utf-8") as f:
            existing = json.load(f)
    else:
        existing = {}

    # Which districts do we need?
    districts = {postcode_district(p["postcode"]) for p in to_process}
    print(f"Need data for {len(districts)} postcode district(s): {', '.join(sorted(districts))}")
    print()

    # Download yearly CSVs and build district lookup
    current_year = datetime.now().year
    years = list(range(current_year - years_back + 1, current_year + 1))
    date_from = f"{current_year - years_back}-01-01"

    district_rows = {d: [] for d in districts}
    for year in years:
        print(f"  Year {year}:")
        csv_path = download_year(year, refresh=refresh)
        print(f"    Scanning for {len(districts)} district(s)…", end="", flush=True)
        year_rows = load_rows_for_districts(csv_path, districts, year)
        total = 0
        for d, rows in year_rows.items():
            district_rows[d].extend(rows)
            total += len(rows)
        print(f" found {total:,} rows")
    print()

    # Now find comps for each property
    print(f"Finding comps for {len(to_process)} properties (±{int(PRICE_RANGE*100)}%, since {date_from})…\n")
    type_labels = {"D": "Det", "S": "Semi", "T": "Ter", "F": "Flat", "O": "Other"}

    for prop in to_process:
        ref    = str(prop["ref"])
        name   = prop.get("name", ref)
        asking = prop.get("price", 0)
        district = postcode_district(prop.get("postcode", ""))

        print(f"  {ref}  {name[:50]}")
        print(f"    District: {district}  Asking: £{asking:,}  "
              f"Range: £{int(asking*(1-PRICE_RANGE)):,}–£{int(asking*(1+PRICE_RANGE)):,}")

        rows  = district_rows.get(district, [])
        comps = find_comps(rows, asking, date_from)
        print(f"    Found {len(comps)} comp(s) from {len(rows):,} district sales")
        for c in comps[:4]:
            tl = type_labels.get(c["prop_type"], c["prop_type"])
            print(f"      £{c['price']:,}  {c['date']}  {tl}  {c['address'][:50]}")
        if len(comps) > 4:
            print(f"      … and {len(comps)-4} more")

        existing[ref] = {
            "ref":          ref,
            "name":         name,
            "asking_price": asking,
            "postcode":     prop.get("postcode"),
            "fetched":      datetime.now().strftime("%Y-%m-%d"),
            "years_back":   years_back,
            "date_from":    date_from,
            "comps":        comps,
        }
        print()

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)
        f.write("\n")

    hits  = sum(1 for v in existing.values() if v["comps"])
    total = sum(len(v["comps"]) for v in existing.values())
    print(f"Done. {hits}/{len(existing)} properties have comps. "
          f"{total} total sales → {OUTPUT_PATH}")
    print(f"\nNote: CSVs cached in {CACHE_DIR}/ — delete or use --refresh to re-download.")


if __name__ == "__main__":
    main()
