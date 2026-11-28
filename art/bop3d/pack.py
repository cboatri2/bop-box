"""Pack Bop's rendered frames (bop.py) into the app's sprite strips and manifest.

Each layer/clip becomes one horizontal strip of frames, cropped to the area that layer ever draws in (a face layer
is a small box, not a whole frame), as WebP with alpha. The manifest says where each crop sits in the full frame.

Run:  blender -b -P art/bop3d/pack.py -- --frames /tmp/bop3d/frames --out src/assets/bop3d
Needs cwebp (brew install webp).
"""
import bpy, json, os, subprocess, sys
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
FRAMES = arg("--frames", "/tmp/bop3d/frames")
OUT = arg("--out", "src/assets/bop3d")
QUALITY = arg("--quality", "84")

CLIPS = {"idle": (40, 20), "bop": (20, 20), "sleep": (36, 12)}   # keep in step with bop.py
PX, BOX = 2, [-20, -44, 160, 168]                                # px per SVG unit; frame box in SVG units
HIDES_HEADPHONES = ["santa"]

def load(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32); img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return np.flipud(a.reshape(h, w, 4))                         # Blender rows run bottom-up

def save_png(arr, path):
    h, w, _ = arr.shape
    img = bpy.data.images.new("strip", w, h, alpha=True)
    img.pixels.foreach_set(np.flipud(arr).ravel())
    img.filepath_raw = path; img.file_format = "PNG"; img.save()
    bpy.data.images.remove(img)

os.makedirs(OUT, exist_ok=True)
sheets = {}
for kind in sorted(os.listdir(FRAMES)):
    kd = os.path.join(FRAMES, kind)
    if not os.path.isdir(kd): continue
    for variant in sorted(os.listdir(kd)):
        for clip in sorted(os.listdir(os.path.join(kd, variant))):
            d = os.path.join(kd, variant, clip)
            n = CLIPS[clip][0]
            files = [os.path.join(d, f"{i:03d}.png") for i in range(n)]
            if not all(os.path.exists(f) for f in files):
                print("SKIP (unfinished)", d); continue
            frames = [load(f) for f in files]
            for f in frames:                     # clear near-invisible specks so the crop stays tight
                f[f[:, :, 3] < 3 / 255] = 0
            alpha = np.max([f[:, :, 3] for f in frames], axis=0)
            ys, xs = np.nonzero(alpha > 0)
            if len(xs) == 0:
                print("SKIP (empty)", d); continue
            H, W = alpha.shape
            x0, x1 = max(0, xs.min() - 2), min(W, xs.max() + 3)
            y0, y1 = max(0, ys.min() - 2), min(H, ys.max() + 3)
            strip = np.concatenate([f[y0:y1, x0:x1] for f in frames], axis=1)
            name = f"{kind}-{variant}-{clip}"
            png = os.path.join("/tmp", name + ".png"); webp = os.path.join(OUT, name + ".webp")
            save_png(strip, png)
            subprocess.run(["cwebp", "-quiet", "-q", QUALITY, "-alpha_q", "90", "-m", "6", png, "-o", webp], check=True)
            os.remove(png)
            sheets[f"{kind}/{variant}/{clip}"] = {"file": name + ".webp", "x": int(x0), "y": int(y0), "w": int(x1 - x0), "h": int(y1 - y0)}
            print("PACKED", name, x1 - x0, "x", y1 - y0, os.path.getsize(webp) // 1024, "KB", flush=True)

manifest = {
    "px": PX, "box": BOX,
    "clips": {k: {"frames": n, "fps": fps} for k, (n, fps) in CLIPS.items()},
    "hidesHeadphones": HIDES_HEADPHONES,
    "sheets": sheets,
}
with open(os.path.join(OUT, "manifest.json"), "w") as f:
    json.dump(manifest, f, indent=1, sort_keys=True)
print("MANIFEST", len(sheets), "sheets")
