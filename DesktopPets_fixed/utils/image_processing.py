"""Image helpers: background removal, trimming and pixel-art conversion."""
from collections import deque
from PIL import Image


def remove_light_background(img, brightness_min=170, saturation_max=40):
    """Make the light grey/white background transparent.

    Starts at the image border and spreads inwards through light, colourless
    pixels. It stops at the dark outline, so whites INSIDE the character
    (eyes, teeth, bun) are kept.
    """
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()

    def is_background(x, y):
        r, g, b, a = px[x, y]
        if a < 10:
            return True
        return min(r, g, b) >= brightness_min and (max(r, g, b) - min(r, g, b)) <= saturation_max

    seen = bytearray(w * h)
    queue = deque()
    for x in range(w):
        queue.append((x, 0))
        queue.append((x, h - 1))
    for y in range(h):
        queue.append((0, y))
        queue.append((w - 1, y))

    while queue:
        x, y = queue.popleft()
        if not (0 <= x < w and 0 <= y < h):
            continue
        i = y * w + x
        if seen[i]:
            continue
        seen[i] = 1
        if not is_background(x, y):
            continue
        px[x, y] = (0, 0, 0, 0)
        queue.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return img


def trim(img):
    """Crop away fully transparent borders."""
    box = img.getchannel("A").getbbox()
    return img.crop(box) if box else img


def pixelate(img, target_height=96, colors=32):
    """Shrink to a small size, limit the palette, make alpha 1-bit.

    Aspect ratio is always preserved (no stretching).
    """
    img = trim(img.convert("RGBA"))
    w, h = img.size
    tw = max(1, round(w * target_height / h))
    small = img.resize((tw, target_height), Image.BOX)
    alpha = small.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    rgb = small.convert("RGB").quantize(
        colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE
    ).convert("RGB")
    rgb.putalpha(alpha)
    return rgb
