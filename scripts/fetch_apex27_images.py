"""
Fetch images and floorplan for Gwyn Street, Alltwen (apex27 ref 885144).
Run from repo root: python scripts\fetch_apex27_images.py
"""
import os, sys, json, hashlib, urllib.request

REF       = "apex27_885144"
N_PHOTOS  = 39   # images 0..38
PHOTO_URL = "https://movingyou-property-details.apex27.co.uk/885144/images/{n}/large"
FLOORPLAN_URL = "https://fs-05.apex27.co.uk/data_4f1b/listing_885144_0002_d3c1b3b6.jpg"
MANIFEST  = os.path.join("data", "images", "manifest.json")

out_dir = os.path.join("data", "images", REF)
os.makedirs(out_dir, exist_ok=True)

def download(url, dest):
    print(f"  {os.path.basename(dest)} <- {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
        with open(dest, "wb") as f:
            f.write(data)
        return data
    except Exception as e:
        print(f"    ERROR: {e}")
        return None

# --- Download photos ---
photos = []
seen_hashes = set()
photo_num = 1
for n in range(N_PHOTOS):
    dest = os.path.join(out_dir, f"photo_{photo_num:02d}.jpg")
    data = download(PHOTO_URL.format(n=n), dest)
    if data:
        h = hashlib.md5(data).hexdigest()
        if h in seen_hashes:
            print(f"    duplicate — skipping")
            os.remove(dest)
        else:
            seen_hashes.add(h)
            photos.append(f"data/images/{REF}/photo_{photo_num:02d}.jpg")
            photo_num += 1

# --- Download floorplan ---
floorplans = []
fp_dest = os.path.join(out_dir, "floorplan_01.jpg")
data = download(FLOORPLAN_URL, fp_dest)
if data:
    floorplans.append(f"data/images/{REF}/floorplan_01.jpg")

# --- Update manifest ---
if os.path.exists(MANIFEST):
    with open(MANIFEST) as f:
        manifest = json.load(f)
else:
    manifest = {}

manifest[REF] = {"name": "Gwyn Street, Alltwen", "photos": photos, "floorplans": floorplans}

with open(MANIFEST, "w") as f:
    json.dump(manifest, f, indent=2)

print(f"\nDone: {len(photos)} photos, {len(floorplans)} floorplan(s) saved to data/images/{REF}/")
print(f"Manifest updated.")
