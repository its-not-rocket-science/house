python scripts\fix_postcodes.py
python scripts\neighbourhood_quality.py --force
python scripts\update_broadband.py --refresh --force
python scripts\fetch_allotments.py --skip-existing
python scripts\enrich_comps_epc.py
python scripts\rescore_priorities.py
