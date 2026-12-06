#!/usr/bin/env python3
"""Turn my species photo folders into web images for the site.

Folder layout (on my Mac):  <species-dir>/<Common Name>/*.jpg
picks.json maps a folder name to the featured photo and its crop:
  {"Black-winged Kite": {"file": "PODI2410-19.jpg", "cx": 0.52, "cy": 0.55, "w": 0.4}, ...}
  cx, cy = bird position as a fraction of the frame; w = crop width as a fraction of the frame (3:2 crop).
  Use null to keep the site's existing featured photo and send every file to the gallery.

Writes to <out>/photos/<slug>.jpg (1600 px) + <slug>-sm.jpg (640 px), and
<out>/gallery/<slug>/NN.jpg (1600 px) + NN-t.jpg (360 px) + gallery/manifest.json.
Copy photos/ into assets/photos/, gallery/<slug>/ into assets/gallery/, and gallery/manifest.json to data/gallery.json.

Usage: python3 tools/process_photos.py --species-dir "…/1 - website/Species" --picks picks.json --out _web_exports/site
"""
import argparse, json, os, re
from PIL import Image, ImageOps

FIX = {"Collard Kingfisher": "collared-kingfisher"}

def slug(s):
    return FIX.get(s) or re.sub(r"[^a-z0-9]+", "-", s.lower().replace("'", "")).strip("-")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--species-dir", required=True)
    ap.add_argument("--picks", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    picks = json.load(open(a.picks))
    os.makedirs(os.path.join(a.out, "photos"), exist_ok=True)
    manifest = {}
    for sp in sorted(os.listdir(a.species_dir)):
        d = os.path.join(a.species_dir, sp)
        if not os.path.isdir(d):
            continue
        s, p = slug(sp), picks.get(sp)
        if p:
            im = ImageOps.exif_transpose(Image.open(os.path.join(d, p["file"]))).convert("RGB")
            W, H = im.size
            cw = p["w"] * W; ch = cw / 1.5
            if ch > H:
                ch = H; cw = ch * 1.5
            x0 = min(max(p["cx"] * W - cw / 2, 0), W - cw); y0 = min(max(p["cy"] * H - ch / 2, 0), H - ch)
            c = im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
            for size, suffix, q in ((1600, "", 82), (640, "-sm", 80)):
                t = c.copy(); t.thumbnail((size, size))
                t.save(os.path.join(a.out, "photos", f"{s}{suffix}.jpg"), quality=q, optimize=True, progressive=True)
        gd = os.path.join(a.out, "gallery", s); os.makedirs(gd, exist_ok=True)
        items = []
        for f in sorted(x for x in os.listdir(d) if x.lower().endswith((".jpg", ".jpeg"))):
            if p and f == p["file"]:
                continue
            im = Image.open(os.path.join(d, f)); ex = im.getexif()
            dt = ex.get_ifd(0x8769).get(36867) or ex.get(306) or ""
            im = ImageOps.exif_transpose(im).convert("RGB")
            name = f"{len(items) + 1:02d}"
            big = im.copy(); big.thumbnail((1600, 1600))
            big.save(os.path.join(gd, name + ".jpg"), quality=78, optimize=True, progressive=True)
            t = im.copy(); t.thumbnail((360, 360)); t.save(os.path.join(gd, name + "-t.jpg"), quality=74, optimize=True)
            items.append({"src": name, "w": big.width, "h": big.height, "date": dt[:10].replace(":", "-") if dt else ""})
        manifest[s] = items
    json.dump({k: v for k, v in manifest.items() if v}, open(os.path.join(a.out, "gallery", "manifest.json"), "w"), indent=1)
    print(f"{len(manifest)} species, {sum(len(v) for v in manifest.values())} gallery photos")

if __name__ == "__main__":
    main()
