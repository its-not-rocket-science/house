#!/usr/bin/env python3
"""
dedupe_images.py — Delete image files marked for removal and update manifest.json

Usage:
    python scripts/dedupe_images.py delete_map.json [--dry-run]

The delete_map.json is produced by tools/dedup_images.html when you click
"Save all changes".  It contains the paths that were marked for deletion:

    {
      "173985596": [
        "data/images/173985596/photo_15.jpeg",
        "data/images/173985596/photo_16.jpeg"
      ],
      ...
    }

For each path:
  - Deletes the file from disk
  - Removes the path from that ref's photos/floorplans array in manifest.json

After running, copy the updated manifest.json into the repo and commit.
Pass --dry-run to preview changes without touching any files.
"""

import json
import sys
from pathlib import Path

MANIFEST_PATH = Path("data/images/manifest.json")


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
        print(f"ERROR: delete map not found: {map_file}")
        sys.exit(1)

    if not MANIFEST_PATH.exists():
        print(f"ERROR: manifest not found: {MANIFEST_PATH}")
        sys.exit(1)

    delete_map = load_json(map_file)
    manifest   = load_json(MANIFEST_PATH)

    if not isinstance(delete_map, dict) or not delete_map:
        print("ERROR: delete map is empty or malformed (expected a JSON object)")
        sys.exit(1)

    total_paths = sum(len(v) for v in delete_map.values())
    print(f"Delete map: {len(delete_map)} propert{'y' if len(delete_map)==1 else 'ies'}, "
          f"{total_paths} file{'' if total_paths==1 else 's'} to remove")
    if dry_run:
        print("── DRY RUN (no files will be changed) ──")
    print()

    deleted_files = 0
    missing_files = 0
    removed_manifest = 0
    skipped_refs = 0

    for ref, paths in delete_map.items():
        ref = str(ref)
        entry = manifest.get(ref)
        if not entry:
            print(f"  ⚠  Ref '{ref}' not in manifest — skipping")
            skipped_refs += 1
            continue

        name = entry.get("name", ref)
        print(f"  {ref}  {name}")

        for path in paths:
            fp = Path(path)

            # Delete from disk
            if fp.exists():
                print(f"    🗑  Delete {path}")
                if not dry_run:
                    fp.unlink()
                deleted_files += 1
            else:
                print(f"    ℹ  Not on disk (already gone?): {path}")
                missing_files += 1

            # Remove from manifest arrays
            removed = False
            for key in ("photos", "floorplans"):
                arr = entry.get(key, [])
                if path in arr:
                    print(f"    ✂  Remove from manifest {key}[]")
                    if not dry_run:
                        entry[key] = [p for p in arr if p != path]
                    removed_manifest += 1
                    removed = True
            if not removed:
                print(f"    ℹ  Not found in manifest arrays: {path}")

        print()

    if dry_run:
        print("── DRY RUN summary ──")
        print(f"  Would delete {deleted_files} file(s) from disk")
        print(f"  Would skip {missing_files} already-missing file(s)")
        print(f"  Would remove {removed_manifest} path(s) from manifest arrays")
        if skipped_refs:
            print(f"  Would skip {skipped_refs} unknown ref(s)")
        print()
        print("Run without --dry-run to apply changes.")
    else:
        save_json(MANIFEST_PATH, manifest)
        print("── Done ──")
        print(f"  Deleted {deleted_files} file(s) from disk")
        if missing_files:
            print(f"  Skipped {missing_files} already-missing file(s)")
        print(f"  Removed {removed_manifest} path(s) from manifest arrays")
        if skipped_refs:
            print(f"  Skipped {skipped_refs} unknown ref(s)")
        print(f"  Manifest saved → {MANIFEST_PATH}")
        print()
        print("Next: commit the updated manifest.json and push.")


if __name__ == "__main__":
    main()
