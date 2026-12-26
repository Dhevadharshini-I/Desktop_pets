"""Cut animation frames out of the sprite sheets and write a manifest.

Run from the project folder:  python -m utils.slice_sheets
(The finished frames are already included, so you only need this if you
change the sheets or the FRAME_PICKS / ANIMATIONS tables below.)
"""
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent
SHEET_DIR = ROOT / "source_images" / "sheets"
TARGET_BODY_HEIGHT = 96      # idle pose is scaled to this many pixels tall
PALETTE_COLORS = 64

# sheet key -> normalised file name (letters+digits only, lower case)
SHEET_FILES = {
    "C": "chibicatgirldesktoppetspritesheet3",
    "D": "purplecatgirlpixelartspritesheet",
}

# Which detected sprite (id on that sheet) becomes which named frame.
# id numbers come from left-to-right, top-to-bottom detection on each sheet.
# (sheet, id, optional half "L"/"R" for sprites that touch each other)
FRAME_PICKS = {
    "maomao": {                       # grumpy green cat  (sheet C)
        "_ref": ("C", 3),
        "idle": ("C", 3), "idle2": ("C", 10),
        "angry": ("C", 11), "angry2": ("C", 4), "yell": ("C", 5),
        "cry": ("C", 19), "surprised": ("C", 18), "excited": ("C", 34),
        "affection": ("C", 17), "closed": ("C", 20),
        "sleep": ("C", 35), "sleep2": ("C", 12, "L"), "rest": ("C", 12, "R"),
        "climb": ("C", 22), "peek": ("C", 26),
    },
    "jinshi": {                       # sweet purple cat (sheet D, a few from C)
        "_ref": ("D", 0),
        "idle": ("D", 0), "walk": ("D", 1), "run": ("D", 2), "wave": ("D", 3),
        "swish": ("D", 4), "sit": ("D", 5), "sleep": ("D", 6), "cry": ("D", 7),
        "angry": ("D", 8), "excited": ("D", 9), "surprised": ("D", 10),
        "confused": ("D", 11), "sulk": ("D", 12), "hang": ("D", 13),
        "fall": ("D", 14), "sleepy": ("D", 15),
        "back": ("C", 16), "affection": ("C", 14), "peek": ("C", 23),
        "climb": ("C", 21),
    },
}
# reference sprite on sheet C for Jinshi (her idle there) so sheet scales match
SHEET_REF = {("jinshi", "C"): ("C", 7)}

# name: (loop, mirror_when_facing_left, [(frame, milliseconds, dy_pixels), ...])
ANIMATIONS = {
    "maomao": {
        "idle":      (True,  False, [("idle", 1000, 0), ("idle2", 900, 0), ("idle", 1000, 0), ("closed", 150, 0)]),
        "walk":      (True,  False, [("idle", 170, 0), ("idle2", 170, -2)]),
        "run":       (True,  False, [("idle2", 110, -4), ("idle", 110, 0)]),
        "turn":      (False, False, [("idle", 120, 0), ("closed", 220, 0), ("idle2", 120, 0)]),
        "sit":       (True,  False, [("rest", 1000, 0)]),
        "sleep":     (True,  False, [("sleep", 800, 0), ("sleep2", 800, 0)]),
        "wake_up":   (False, False, [("sleep", 400, 0), ("rest", 500, 0), ("closed", 300, 0), ("idle", 300, 0)]),
        "angry":     (True,  False, [("angry", 300, 0), ("angry2", 300, 0)]),
        "yell":      (True,  False, [("yell", 250, 0), ("angry2", 250, -2)]),
        "sad_cry":   (True,  False, [("cry", 500, 0)]),
        "surprised": (True,  False, [("surprised", 400, 0), ("surprised", 400, -3)]),
        "excited":   (True,  False, [("excited", 250, 0), ("excited", 250, -4)]),
        "shy":       (True,  False, [("affection", 700, 0), ("closed", 500, 0)]),
        "affection": (True,  False, [("affection", 600, 0), ("affection", 600, -2)]),
        "sleepy":    (True,  False, [("closed", 900, 0), ("rest", 900, 0)]),
        "peek":      (True,  False, [("peek", 800, 0)]),
        "climb_pose":(True,  False, [("climb", 400, 0), ("climb", 400, -2)]),
    },
    "jinshi": {
        "idle":      (True,  False, [("idle", 1000, 0), ("swish", 350, 0), ("idle", 1000, 0), ("swish", 350, 0)]),
        "walk":      (True,  False, [("walk", 170, 0), ("idle", 170, -2)]),
        "run":       (True,  False, [("run", 110, 0), ("walk", 110, -4)]),
        "turn":      (False, False, [("idle", 120, 0), ("back", 260, 0), ("idle", 120, 0)]),
        "sit":       (True,  False, [("sit", 1000, 0)]),
        "sleep":     (True,  False, [("sleep", 900, 0), ("sleep", 900, 1)]),
        "wake_up":   (False, False, [("sleep", 400, 0), ("sleepy", 500, 0), ("sit", 300, 0), ("idle", 300, 0)]),
        "happy":     (True,  False, [("excited", 300, 0), ("wave", 300, 0)]),
        "wave":      (True,  False, [("wave", 350, 0), ("idle", 250, 0)]),
        "angry":     (True,  False, [("angry", 350, 0), ("angry", 350, -2)]),
        "sad_cry":   (True,  False, [("cry", 500, 0)]),
        "surprised": (True,  False, [("surprised", 400, 0), ("surprised", 400, -3)]),
        "excited":   (True,  False, [("excited", 250, 0), ("excited", 250, -4)]),
        "confused":  (True,  False, [("confused", 800, 0)]),
        "curious":   (True,  False, [("sulk", 700, 0), ("confused", 700, 0)]),
        "sleepy":    (True,  False, [("sleepy", 900, 0), ("sit", 900, 0)]),
        "affection": (True,  False, [("affection", 600, 0), ("affection", 600, -2)]),
        "hang":      (True,  False, [("hang", 500, 0), ("hang", 500, 2)]),
        "fall":      (True,  False, [("fall", 300, 0)]),
        "peek":      (True,  False, [("peek", 800, 0)]),
        "climb_pose":(True,  False, [("climb", 400, 0), ("climb", 400, -2)]),
    },
}
MOVEMENT = {"maomao": {"walk_speed": 55, "run_speed": 150},
            "jinshi": {"walk_speed": 75, "run_speed": 190}}
DISPLAY_NAMES = {"maomao": "MaoMao", "jinshi": "Jinshi"}


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find_sheet(key):
    want = SHEET_FILES[key]
    for p in SHEET_DIR.glob("*.png"):
        if _norm(p.stem) == want:
            return p
    raise FileNotFoundError(f"Sheet '{want}' not found in {SHEET_DIR}")


def detect(sheet_path, dilate=9, min_area=3000):
    im = Image.open(sheet_path).convert("RGBA")
    arr = np.array(im)
    alpha = arr[:, :, 3] > 40
    lab, _ = ndi.label(ndi.binary_dilation(alpha, iterations=dilate))
    items = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        mask = np.zeros(alpha.shape, bool)
        mask[sl] = (lab[sl] == i) & alpha[sl]
        if mask.sum() < min_area:
            continue
        ys, xs = np.nonzero(mask)
        # order by the *grown* region (sl) so ids match the numbered overlay
        items.append({"mask": mask, "order": (round(sl[0].start / 150), sl[1].start)})
    items.sort(key=lambda d: d["order"])
    return im, items


def split_half(mask, half):
    ys, xs = np.nonzero(mask)
    x0, x1 = xs.min(), xs.max()
    third = (x1 - x0) // 3
    cols = mask.sum(axis=0)
    cut = x0 + third + int(np.argmin(cols[x0 + third: x1 - third]))
    out = mask.copy()
    if half == "L":
        out[:, cut:] = False
    else:
        out[:, :cut] = False
    return out


def body_box(mask):
    lab, n = ndi.label(ndi.binary_dilation(mask, iterations=3))
    best, best_area = None, 0
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        area = int(((lab[sl] == i) & mask[sl]).sum())
        if area > best_area:
            best, best_area = (sl, i), area
    sl, i = best
    ys, xs = np.nonzero((lab == i) & mask)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def build(name):
    picks = FRAME_PICKS[name]
    sheets = {}
    for key in {p[0] for k, p in picks.items()}:
        sheets[key] = detect(find_sheet(key))

    def get_mask(spec):
        mask = sheets[spec[0]][1][spec[1]]["mask"]
        return split_half(mask, spec[2]) if len(spec) > 2 else mask

    scales = {}
    for key in sheets:
        ref = SHEET_REF.get((name, key), picks["_ref"] if picks["_ref"][0] == key else None)
        bx0, by0, bx1, by1 = body_box(get_mask(ref))
        scales[key] = TARGET_BODY_HEIGHT / (by1 - by0)

    small = {}
    for fname, spec in picks.items():
        if fname == "_ref":
            continue
        im = sheets[spec[0]][0]
        mask = get_mask(spec)
        f = scales[spec[0]]
        ys, xs = np.nonzero(mask)
        cx0, cy0, cx1, cy1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        bx0, by0, bx1, by1 = body_box(mask)
        rgba = np.array(im).copy()
        rgba[~mask] = 0
        crop = Image.fromarray(rgba).crop((cx0, cy0, cx1, cy1))
        w, h = max(1, round(crop.width * f)), max(1, round(crop.height * f))
        crop = crop.resize((w, h), Image.BOX)
        alpha = crop.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
        anchor = (round(((bx0 + bx1) / 2 - cx0) * f), round((by1 - cy0) * f))
        small[fname] = (crop.convert("RGB"), alpha, anchor)

    # one shared palette per character -> no colour flicker between frames
    pix = b"".join(np.array(rgb)[np.array(a) > 0].tobytes() for rgb, a, _ in small.values())
    pal = Image.frombytes("RGB", (len(pix) // 3, 1), pix).quantize(
        colors=PALETTE_COLORS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)

    out_dir = ROOT / "characters" / name
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("*.png"):
        old.unlink()
    manifest = {"name": DISPLAY_NAMES[name], "frames": {}, "animations": {},
                "movement": MOVEMENT[name]}
    for fname, (rgb, alpha, anchor) in small.items():
        q = rgb.quantize(palette=pal, dither=Image.Dither.NONE).convert("RGB")
        q.putalpha(alpha)
        q.save(frames_dir / f"{fname}.png")
        manifest["frames"][fname] = {"file": f"frames/{fname}.png",
                                     "anchor": list(anchor), "size": list(q.size)}
    for aname, (loop, mirror, steps) in ANIMATIONS[name].items():
        manifest["animations"][aname] = {"loop": loop, "mirror": mirror,
                                         "steps": [list(s) for s in steps]}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"[OK] {name}: {len(small)} frames, {len(manifest['animations'])} animations")


if __name__ == "__main__":
    for character in FRAME_PICKS:
        build(character)
