#!/usr/bin/env python3
"""
dedupe_images.py — Remove duplicate image folders and clean manifest.json

Usage:
    python scripts/dedupe_images.py dedup_map.json [--dry-run]

The dedup_map.json file is produced by tools/dedup_images.html.
It maps  { "removeRef": "keepRef", ... }

For each entry:
  - Deletes the image folder at data/images/{removeRef}/ (if it exists)
  - Removes the {removeRef} entry from data/images/manifest.json

Pass --dry-run to preview changes without touching any files.
"""

import json
import shutil
import sys
from pathlib import Path

MANIFEST_PATH = Path("data/images/manifest.json")
IMAGES_DIR    = Path("data/images")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    map_file = Path(args[0])
    dry_run  = "--dry-run" in args

    if not map_file.exists():
        print(f"ERROR: dedup map not found: {map_file}")
        sys.exit(1)

    if not MANIFEST_PATH.exists():
        print(f"ERROR: manifest not found: {MANIFEST_PATH}")
        sys.exit(1)

    dedup_map = load_json(map_file)
    manifest  = load_json(MANIFEST_PATH)

    if not isinstance(dedup_map, dict) or not dedup_map:
        print("ERROR: dedup map is empty or malformed (expected a JSON object)")
        sys.exit(1)

    print(f"Dedup map: {len(dedup_map)} entr{'y' if len(dedup_map)==1 else 'ies'}")
    if dry_run:
        print("── DRY RUN (no files will be changed) ──")
    print()

    deleted_folders = 0
    removed_manifest = 0
    skipped = 0

    for remove_ref, keep_ref in dedup_map.items():
        remove_ref = str(remove_ref)
        keep_ref   = str(keep_ref)

        keep_name   = manifest.get(keep_ref,   {}).get("name", keep_ref)
        remove_name = manifest.get(remove_ref, {}).get("name", remove_ref)

        print(f"  DUPLICATE: {remove_ref}  ({remove_name})")
        print(f"  CANONICAL: {keep_ref}  ({keep_name})")

        # Validate keep_ref exists in manifest
        if keep_ref not in manifest:
            print(f"  ⚠  WARNING: keep ref '{keep_ref}' not found in manifest — skipping\n")
            skipped += 1
            continue

        # 1. Delete image folder
        folder = IMAGES_DIR / remove_ref
        if folder.exists() and folder.is_dir():
            contents = list(folder.iterdir())
            print(f"  🗑  Delete folder {folder}/ ({len(contents)} file(s))")
            if not dry_run:
                shutil.rmtree(folder)
            deleted_folders += 1
        else:
            print(f"  ℹ  Folder {folder}/ does not exist (nothing to delete)")

        # 2. Remove from manifest
        if remove_ref in manifest:
            print(f"  ✂  Remove '{remove_ref}' from manifest.json")
            if not dry_run:
                del manifest[remove_ref]
            removed_manifest += 1
        else:
            print(f"  ℹ  '{remove_ref}' not in manifest (already removed?)")

        print()

    if dry_run:
        print(f"── DRY RUN summary ──")
        print(f"  Would delete {deleted_folders} folder(s)")
        print(f"  Would remove {removed_manifest} manifest entr{'y' if removed_manifest==1 else 'ies'}")
        if skipped:
            print(f"  Would skip {skipped} due to missing keep ref")
        print()
        print("Run without --dry-run to apply changes.")
    else:
        # Save updated manifest
        save_json(MANIFEST_PATH, manifest)
        print(f"── Done ──")
        print(f"  Deleted {deleted_folders} folder(s)")
        print(f"  Removed {removed_manifest} manifest entr{'y' if removed_manifest==1 else 'ies'}")
        if skipped:
            print(f"  Skipped {skipped} due to missing keep ref")
        print(f"  Manifest saved → {MANIFEST_PATH}")
        print()
        print("Remember to commit the updated manifest.json and push to Paul's repo.")


if __name__ == "__main__":
    main()
