"""
Reset all downloaded images so rightmove_image_scraper.py re-fetches everything.

Run from the root of your cloned house repo:
    python scripts/reset_images.py

This deletes:
  - All data/images/<ref>/ folders and their contents
  - data/images/manifest.json

It does NOT touch data/properties.json or data/scorecards.json.
After running, re-run:
    python scripts/rightmove_image_scraper.py
"""

import shutil
import json
from pathlib import Path

IMAGES_DIR = Path("data/images")
MANIFEST   = IMAGES_DIR / "manifest.json"

def main():
    if not IMAGES_DIR.exists():
        print("data/images/ does not exist — nothing to reset.")
        return

    # Count what we're about to delete
    ref_dirs = [d for d in IMAGES_DIR.iterdir() if d.is_dir()]
    total_files = sum(len(list(d.iterdir())) for d in ref_dirs)

    print(f"About to delete {len(ref_dirs)} listing folders ({total_files} files) and manifest.json")
    confirm = input("Type YES to confirm: ").strip()
    if confirm != "YES":
        print("Aborted.")
        return

    deleted_dirs = 0
    for d in ref_dirs:
        shutil.rmtree(d)
        deleted_dirs += 1

    if MANIFEST.exists():
        MANIFEST.unlink()
        print(f"Deleted manifest.json")

    print(f"Deleted {deleted_dirs} listing folders.")
    print("Now run:  python scripts/rightmove_image_scraper.py")

if __name__ == "__main__":
    main()
