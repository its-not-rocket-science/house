"""priorities.py — shared scoring priorities (Dec 2026). Imported by update_broadband.py and rescore_priorities.py.
Mum's needs changed: a separate annexe matters LESS provided she has a non-bedroom indoor room to smoke in;
a downstairs toilet is a MUST."""
ANNEXE_WEIGHT = 0.35        # all 'Annexe' items and 'Smoke separation' items
WC_WEIGHT = 3.0             # Downstairs toilet
SMOKING_WEIGHT = 2.0        # Indoor smoking space (non-bedroom)
GARDEN_WEIGHT = 1.5        # "Garden size" (bigger preferred)
LONDON_WEIGHT = 2.0        # "London move (2 households)" - ease of moving two households from London
GARDEN_LABEL = "Garden size"
LONDON_LABEL = "London move (2 households)"
NO_WC_PENALTY = -25         # applied in ranking when a downstairs toilet is confirmed absent

def weight(s):
    if s.get("label") == "Downstairs toilet": return WC_WEIGHT
    if s.get("label") == "Indoor smoking space": return SMOKING_WEIGHT
    if s.get("label") == GARDEN_LABEL: return GARDEN_WEIGHT
    if s.get("label") == LONDON_LABEL: return LONDON_WEIGHT
    if s.get("cat") in ("Annexe", "Smoke separation"): return ANNEXE_WEIGHT
    return 1.0

def wpct(scores):
    mx = sum(weight(s) * 3 for s in scores)
    return round(sum(weight(s) * s["score"] for s in scores) / mx * 100) if mx else 0

def req_penalty(scores):
    return NO_WC_PENALTY if any(s.get("label") == "Downstairs toilet" and s["score"] == 0 for s in scores) else 0
