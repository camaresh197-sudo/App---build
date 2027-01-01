"""Custom shadow ramps for the fight's toon shader (godot/hula/scripts/fight/toon.gd).

Each ramp is a 1D strip (128 x 8 PNG) read left to right by the facing term N.L:
  x=0.0  shadow / ambient band colour (also the base colour in cast shadow)
  x=1.0  brightest lit band
Colours are sRGB multipliers of the material's own albedo (Godot's `source_color` converts them to linear).

Usage: python tools/jake_fight/make_toon_ramps.py
"""
from PIL import Image
import os

W, H = 128, 8
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "godot", "hula", "art", "fight", "toon")

# (end_t, sRGB hex) plateaus, left to right. Keep in sync with FALLBACK in scripts/fight/toon.gd.
RAMPS = {
    # fighters, generic: 4 soft bands, deep violet shadows and a warm lit side
    "default": [(0.30, "55457f"), (0.55, "7e6fae"), (0.80, "b8abd8"), (1.0, "fff0d6")],
    # skin: 4 warm bands, rosy shadows so faces stay readable
    "skin": [(0.28, "8a5c66"), (0.52, "b97f7a"), (0.78, "e3ae94"), (1.0, "fff0d4")],
    # cloth and hair: 3 crisp bands, cool shadows
    "cloth": [(0.36, "4f4179"), (0.68, "8d7fbd"), (1.0, "fff1db")],
    # metal and visors: 5 hard bands with a hot highlight band
    "metal": [(0.24, "3c3858"), (0.46, "6d6990"), (0.68, "aaa5c8"), (0.86, "ebe4d4"), (1.0, "ffffff")],
    # arena stone, neon floor, jungle: 3 bands, punchy violet shadows
    "env": [(0.32, "544682"), (0.64, "9889c8"), (1.0, "ffefd8")],
}


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def build(bands):
    # sample the plateaus with a short linear feather between bands so the cel edge is anti-aliased
    stops = []
    for end, hx in bands:
        stops.append((end, hex_rgb(hx)))
    row = []
    feather = 0.035
    for x in range(W):
        t = x / (W - 1)
        c = stops[-1][1]
        prev_end = 0.0
        for i, (end, col) in enumerate(stops):
            if t <= end - feather or i == len(stops) - 1:
                c = col
                break
            if t < end + feather:
                nxt = stops[i + 1][1]
                u = (t - (end - feather)) / (2.0 * feather)
                u = u * u * (3.0 - 2.0 * u)
                c = tuple(round(col[k] * (1.0 - u) + nxt[k] * u) for k in range(3))
                break
        row.append(c)
    return row


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, bands in RAMPS.items():
        row = build(bands)
        img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        px = img.load()
        for x, (r, g, b) in enumerate(row):
            for y in range(H):
                px[x, y] = (r, g, b, 255)
        path = os.path.join(OUT, f"ramp_{name}.png")
        img.save(path)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
