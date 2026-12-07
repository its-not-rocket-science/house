#!/usr/bin/env python3
"""
enrich_comps_epc.py — Add EPC data (bedrooms, floor area, built form) to sold comps

Reads data/sold_comps.json, looks up each comp in the local EPC CSV
(data/lr_cache/epc_bcp.csv — downloaded from get-energy-performance-data.communities.gov.uk),
matches on postcode + house number/name, and adds:
  - beds:       number of habitable rooms (best proxy for bedrooms)
  - floor_area: total floor area m²
  - built_form: Detached / Semi-Detached / Mid-Terrace / End-Terrace etc.
  - epc_type:   House / Flat / Bungalow / Maisonette / Park home

No API calls — works entirely from the local CSV.

Usage:
    python scripts/enrich_comps_epc.py              # enrich all comps
    python scripts/enrich_comps_epc.py 170609783    # single property ref
"""

import csv
import json
import re
import sys
from pathlib import Path
from collections import defaultdict

COMPS_PATH = Path("data/sold_comps.json")
EPC_CSV    = Path("data/lr_cache/epc_bcp.csv")
OUT_PATH   = Path("data/sold_comps.json")


# ---------------------------------------------------------------------------
# Load EPC CSV into a postcode index
# ---------------------------------------------------------------------------

def load_epc_index(csv_path: Path) -> dict:
    """
    Returns dict keyed by normalised postcode (no spaces, upper) →
    list of dicts with keys: address1, address2, beds, floor_area, built_form, epc_type
    """
    print(f"Loading EPC data from {csv_path} …")
    index = defaultdict(list)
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
    print(f"  Loaded {sum(len(v) for v in index.values()):,} EPC records across {len(index):,} postcodes")
    return index


# ---------------------------------------------------------------------------
# PAON matching
# ---------------------------------------------------------------------------

def normalise_paon(paon: str) -> str:
    """Lower, strip, collapse whitespace."""
    return re.sub(r"\s+", " ", paon.lower().strip())


def extract_paon_from_address(address: str) -> str:
    """
    Extract house number/name from a Land Registry address string.
    e.g. "6, TRAFALGAR ROAD, BOURNEMOUTH" → "6"
         "FLAT 3, 10 HIGH STREET, ..." → "FLAT 3"
    """
    # Strip and split on comma
    parts = [p.strip() for p in address.split(",")]
    if parts:
        return parts[0]
    return address.strip()


def extract_number(s: str) -> str | None:
    """Extract leading digits from a string, e.g. '42A High St' → '42'."""
    m = re.match(r"(\d+)", s.strip())
    return m.group(1) if m else None


def match_epc_row(epc_rows: list, paon: str) -> dict | None:
    """
    Try to find the best matching EPC row for a given PAON (house number/name).
    Match priority:
      0 — exact match on address1 or address2
      1 — numeric prefix match (paon number == address leading digits)
      2 — contains match
    Returns the best match or None.
    """
    norm_paon = normalise_paon(paon)
    paon_num  = extract_number(norm_paon)

    best_score = 99
    best_row   = None

    for row in epc_rows:
        for field in ("address1", "address2"):
            addr = normalise_paon(row[field])
            if not addr:
                continue

            # Exact
            if addr == norm_paon:
                return row  # can't do better

            # Numeric prefix
            if paon_num and extract_number(addr) == paon_num:
                score = 1
            # Contains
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
    if not EPC_CSV.exists():
        print(f"ERROR: EPC CSV not found at {EPC_CSV}")
        print("Download from: https://get-energy-performance-data.communities.gov.uk/")
        print("Filter to Bournemouth, Christchurch and Poole, save as data/lr_cache/epc_bcp.csv")
        sys.exit(1)

    if not COMPS_PATH.exists():
        print(f"ERROR: {COMPS_PATH} not found — run fetch_sold_comps.py first")
        sys.exit(1)

    # Optional: single ref filter
    ref_filter = None
    if len(sys.argv) > 1:
        ref_filter = sys.argv[1]

    epc_index = load_epc_index(EPC_CSV)

    with open(COMPS_PATH) as f:
        data = json.load(f)

    total_comps = 0
    total_enriched = 0
    total_props = 0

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
            pc = comp.get("postcode", "").replace(" ", "").upper()
            address = comp.get("address", "")
            paon = extract_paon_from_address(address) if address else comp.get("paon", "")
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

    with open(OUT_PATH, "w") as f:
        json.dump(data, f, indent=2)
    print(f"Saved → {OUT_PATH}")


if __name__ == "__main__":
    main()
