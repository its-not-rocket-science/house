#!/usr/bin/env python3
"""
enrich_comps_epc.py — Add EPC data (bedrooms, floor area, built form) to sold comps

Reads data/sold_comps.json, looks up each comp in local EPC CSV files downloaded from
https://get-energy-performance-data.communities.gov.uk/, and adds:
  - beds:       number of habitable rooms
  - floor_area: total floor area m²
  - built_form: Detached / Semi-Detached / Mid-Terrace / End-Terrace etc.
  - epc_type:   House / Flat / Bungalow / Maisonette / Park home

No API calls — works entirely from local CSV files.

Usage:
    python scripts/enrich_comps_epc.py
        → loads all data/lr_cache/epc_*.csv files

    python scripts/enrich_comps_epc.py data/lr_cache/epc_all.csv
        → loads a single combined CSV

    python scripts/enrich_comps_epc.py file1.csv file2.csv ...
        → loads multiple named CSVs

    python scripts/enrich_comps_epc.py --ref 170609783
        → enrich only one property ref (for testing)

Download area CSVs from:
    https://get-energy-performance-data.communities.gov.uk/
    Select: Domestic EPC → filter by local authority → download
    Save to data/lr_cache/ and add that folder to .gitignore
"""

import csv
import glob
import json
import re
import sys
from pathlib import Path
from collections import defaultdict

COMPS_PATH   = Path("data/sold_comps.json")
EPC_CSV_GLOBS = [
    "data/lr_cache/epc_*.csv",
    "data/lr_cache/certificates-*.csv",
]
OUT_PATH     = Path("data/sold_comps.json")


# ---------------------------------------------------------------------------
# Load EPC CSVs into a postcode index
# ---------------------------------------------------------------------------

def load_epc_index(csv_paths: list[Path]) -> dict:
    """
    Returns dict keyed by normalised postcode (no spaces, upper) →
    list of dicts with address1, address2, beds, floor_area, built_form, epc_type
    """
    index = defaultdict(list)
    total = 0
    for csv_path in csv_paths:
        count = 0
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pc = row.get("postcode", "").strip().replace(" ", "").upper()
                if not pc:
                    continue
                index[pc].append({
                    "address1":   row.get("address1", "").strip(),
                    "address2":   row.get("address2", "").strip(),
                    "beds":       row.get("number_habitable_rooms", "").strip(),
                    "floor_area": row.get("total_floor_area", "").strip(),
                    "built_form": row.get("built_form", "").strip(),
                    "epc_type":   row.get("property_type", "").strip(),
                })
                count += 1
        print(f"  {csv_path.name}: {count:,} records")
        total += count
    print(f"  Total: {total:,} EPC records across {len(index):,} postcodes\n")
    return index


# ---------------------------------------------------------------------------
# PAON extraction and matching
# ---------------------------------------------------------------------------

def extract_paon_from_address(address: str) -> str:
    """
    Extract house number/name from a Land Registry address string.
    e.g. "6, TRAFALGAR ROAD, BOURNEMOUTH" → "6"
         "FLAT 3, 10 HIGH STREET, ..."    → "FLAT 3"
    """
    parts = [p.strip() for p in address.split(",")]
    return parts[0] if parts else address.strip()


def normalise(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower().strip())


def extract_number(s: str) -> str | None:
    m = re.match(r"(\d+)", s.strip())
    return m.group(1) if m else None


def match_epc_row(epc_rows: list, paon: str) -> dict | None:
    """
    Find the best matching EPC row for a given PAON.
    Priority: exact (0) > numeric prefix (1) > contains (2)
    """
    norm_paon = normalise(paon)
    paon_num  = extract_number(norm_paon)

    best_score = 99
    best_row   = None

    for row in epc_rows:
        for field in ("address1", "address2"):
            addr = normalise(row[field])
            if not addr:
                continue
            if addr == norm_paon:
                return row  # exact — can't do better
            if paon_num and extract_number(addr) == paon_num:
                score = 1
            elif norm_paon and (norm_paon in addr or addr in norm_paon):
                score = 2
            else:
                continue
            if score < best_score:
                best_score = score
                best_row   = row

    return best_row


def extract_epc_fields(row: dict) -> dict:
    fields = {}
    if row.get("beds"):
        try:
            fields["beds"] = int(float(row["beds"]))
        except ValueError:
            pass
    if row.get("floor_area"):
        try:
            fields["floor_area"] = float(row["floor_area"])
        except ValueError:
            pass
    built = row.get("built_form", "")
    if built and built.lower() not in ("", "not recorded", "unknown"):
        fields["built_form"] = built
    epc_type = row.get("epc_type", "")
    if epc_type:
        fields["epc_type"] = epc_type
    return fields


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Parse args
    ref_filter = None
    csv_args = []
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == "--ref" and i + 1 < len(sys.argv):
            ref_filter = sys.argv[i + 1]
            i += 2
        else:
            csv_args.append(sys.argv[i])
            i += 1

    # Find CSV files
    if csv_args:
        csv_paths = [Path(p) for p in csv_args]
    else:
        csv_paths = []
        for pattern in EPC_CSV_GLOBS:
            csv_paths.extend(Path(p) for p in sorted(glob.glob(pattern)))
        csv_paths = sorted(set(csv_paths))

    if not csv_paths:
        print(f"ERROR: No EPC CSV files found.")
        print(f"Download from https://get-energy-performance-data.communities.gov.uk/")
        print(f"and save to data/lr_cache/epc_<area>.csv")
        sys.exit(1)

    missing = [p for p in csv_paths if not p.exists()]
    if missing:
        for p in missing:
            print(f"ERROR: File not found: {p}")
        sys.exit(1)

    if not COMPS_PATH.exists():
        print(f"ERROR: {COMPS_PATH} not found — run fetch_sold_comps.py first")
        sys.exit(1)

    print(f"Loading EPC data from {len(csv_paths)} file(s):")
    epc_index = load_epc_index(csv_paths)

    with open(COMPS_PATH, encoding="utf-8") as f:
        data = json.load(f)

    total_comps   = 0
    total_enriched = 0
    total_props   = 0

    for ref, prop in data.items():
        if ref_filter and ref != ref_filter:
            continue

        comps = prop.get("comps", [])
        if not comps:
            continue

        total_props += 1
        enriched_this = 0

        for comp in comps:
            total_comps += 1
            pc      = comp.get("postcode", "").replace(" ", "").upper()
            address = comp.get("address", "")
            paon    = extract_paon_from_address(address) if address else comp.get("paon", "")

            if not pc or not paon:
                continue

            epc_rows = epc_index.get(pc, [])
            if not epc_rows:
                continue

            matched = match_epc_row(epc_rows, paon)
            if not matched:
                continue

            fields = extract_epc_fields(matched)
            if fields:
                comp.update(fields)
                enriched_this += 1
                total_enriched += 1

        pct = round(enriched_this / len(comps) * 100) if comps else 0
        print(f"  {ref}: {enriched_this}/{len(comps)} comps enriched ({pct}%)")

    print(f"\nDone: {total_enriched}/{total_comps} comps enriched across {total_props} properties")

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Saved → {OUT_PATH}")


if __name__ == "__main__":
    main()
