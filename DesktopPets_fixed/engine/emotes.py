"""Tiny pixel-art 'emote' pictures (hearts, sweat drops, ...) that float above a pet's head.

Pure Python (no Qt): each emote is a small grid of letters. Letters map to colours in
PALETTE and '.' is empty. A dark outline is added automatically so they match the sprites.
"""
PALETTE = {
    "P": (255, 96, 132), "R": (225, 50, 50), "B": (96, 170, 255), "Y": (255, 214, 64),
    "W": (250, 250, 250), "G": (170, 170, 185), "V": (150, 110, 220), "C": (110, 200, 230),
    "N": (90, 90, 200),
}
OUTLINE = (45, 32, 58)


def _compose(w, h, pieces):
    grid = [["."] * w for _ in range(h)]
    for x0, y0, rows in pieces:
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y0 + y][x0 + x] = ch
    return ["".join(r) for r in grid]


_STAR = ["..Y..", ".YYY.", "YYYYY", ".YYY.", ".Y.Y."]

ART = {
    "heart": [".PP.PP.", "PWPPPPP", "PPPPPPP", ".PPPPP.", "..PPP..", "...P..."],
    "anger": ["RR.RR", "R...R", ".....", "R...R", "RR.RR"],
    "sweat": ["..B.", "..B.", ".BBB", "BBWB", "BBBB", ".BB."],
    "question": [".VVV.", "V...V", "....V", "..VV.", "..V..", ".....", "..V.."],
    "dots": ["GG...GG...GG", "GG...GG...GG"],
    "stars": [a + "." + a for a in _STAR],
    "sparkle": ["..Y..", "..Y..", "YYWYY", "..Y..", "..Y.."],
    "puff": [".WWW..", "WWWWW.", ".WWWWW", "..WW.."],
    "zz": _compose(9, 6, [(5, 0, ["CCC", ".C.", "CCC"]), (0, 2, ["CCCC", "..C.", ".C..", "CCCC"])]),
    "note": ["..NN.", "..N.N", "..N..", "..N..", "NNN..", "NNN.."],
}


def build(name):
    """Return (width, height, [(x, y, (r, g, b)), ...]) including a 1-pixel outline."""
    rows = ART[name]
    h, w = len(rows), max(len(r) for r in rows)
    fill = {}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != "." and ch in PALETTE:
                fill[(x + 1, y + 1)] = PALETTE[ch]
    pixels = dict(fill)
    for (x, y) in fill:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                pixels.setdefault((x + dx, y + dy), OUTLINE)
    return w + 2, h + 2, [(x, y, c) for (x, y), c in sorted(pixels.items())]


def max_height():
    return max(build(n)[1] for n in ART)
