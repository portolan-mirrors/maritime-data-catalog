#!/usr/bin/env python3
"""Draw the catalog, subcatalog and collection icons as PNG.

    python tools/icons.py [--sheet]

One hue per group, a white glyph per collection, drawn from plain geometry
with Pillow (no third-party logos). stac-js rejects SVG icons, hence PNG.
`--sheet` also writes staging/icon-sheet.png for review.

A new collection needs an entry in GLYPHS (collection id -> glyph name);
without one it gets the group's glyph.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marcommon import CATALOG, ROOT, registry  # noqa: E402

OUT = CATALOG / "_assets" / "icons"
S = 256  # drawn at 4x, saved at 64 px
W = "white"

# One hue per group slug in tools/sources.json. A group with no entry here raises
# a KeyError in main(), which is the point: a new group picks its own hue.
HUES = {
    "catalog": "#0b3c5d",
    "maritime-zones": "#1f6fb2",
    "protected-areas": "#1b7f5e",
    "ports": "#8c4a07",
    "infrastructure": "#5b5f97",
    "shipping-traffic": "#0e7c86",
    "maritime-security": "#99303a",
    "fisheries": "#2f7a2a",
    "coast-bathymetry": "#2a5783",
    "derived": "#b8860b",
}


def anchor(d):
    """Ports, harbours and anchorages."""
    d.ellipse([110, 36, 146, 72], outline=W, width=12)
    d.rectangle([120, 72, 136, 208], fill=W)
    d.rectangle([80, 92, 176, 106], fill=W)
    d.arc([48, 110, 208, 232], 20, 160, fill=W, width=14)
    d.polygon([(48, 150), (72, 176), (36, 184)], fill=W)
    d.polygon([(208, 150), (184, 176), (220, 184)], fill=W)


def ship(d):
    """A vessel: the reader this catalog is built for."""
    d.polygon([(40, 150), (216, 150), (184, 212), (72, 212)], fill=W)
    d.rectangle([112, 60, 126, 150], fill=W)
    d.polygon([(132, 66), (196, 118), (132, 118)], fill=W)


def waves(d):
    """Coastline, water and bathymetry."""
    for y in (84, 132, 180):
        d.arc([28, y - 26, 128, y + 26], 180, 360, fill=W, width=14)
        d.arc([128, y - 26, 228, y + 26], 0, 180, fill=W, width=14)


def depth(d):
    """Bathymetric contours: nested closed curves."""
    for i, r in enumerate((104, 72, 40)):
        box = [128 - r, 128 - r * 0.8, 128 + r, 128 + r * 0.8]
        if i == 2:
            d.ellipse(box, fill=W)
        else:
            d.ellipse(box, outline=W, width=12)


def zone(d):
    """Maritime zones: a coast with offshore limits running parallel to it."""
    d.arc([-40, 20, 120, 236], 270, 90, fill=W, width=18)
    for r in (56, 108):
        d.arc([-40 - r, 20 - r * 0.6, 120 + r, 236 + r * 0.6], 290, 70, fill=W, width=10)


def leaf(d):
    """Protected areas."""
    d.polygon([(128, 32), (200, 104), (128, 224), (56, 104)], fill=W)
    d.line([(128, 48), (128, 208)], fill=HUES["protected-areas"], width=10)


def fish(d):
    """Fishing areas and effort."""
    d.polygon([(44, 128), (108, 80), (176, 80), (208, 128), (176, 176), (108, 176)], fill=W)
    d.polygon([(44, 128), (16, 92), (16, 164)], fill=W)
    d.ellipse([160, 112, 180, 132], fill=HUES["fisheries"])


def cable(d):
    """Submarine cables and their landing points."""
    d.arc([24, 60, 232, 180], 200, 340, fill=W, width=14)
    d.ellipse([20, 92, 60, 132], fill=W)
    d.ellipse([196, 92, 236, 132], fill=W)


def platform(d):
    """Offshore platforms, wind farms, oil and gas installations."""
    d.rectangle([68, 92, 188, 110], fill=W)
    d.rectangle([112, 36, 144, 92], fill=W)
    d.polygon([(80, 110), (96, 212), (76, 212)], fill=W)
    d.polygon([(176, 110), (180, 212), (160, 212)], fill=W)
    d.rectangle([24, 216, 232, 228], fill=W)


def lane(d):
    """Shipping traffic: a lane with a direction."""
    for x in (72, 128, 184):
        d.line([(x, 208), (x, 76)], fill=W, width=14)
        d.polygon([(x - 26, 84), (x + 26, 84), (x, 36)], fill=W)


def shield(d):
    """Maritime security: risk areas and incidents."""
    d.polygon([(128, 28), (212, 64), (196, 160), (128, 228), (60, 160), (44, 64)], fill=W)
    d.polygon([(128, 60), (180, 82), (170, 150), (128, 196), (86, 150), (76, 82)],
              fill=HUES["maritime-security"])


def outline(d):
    d.polygon([(52, 92), (120, 48), (210, 84), (196, 178), (110, 214), (44, 168)], outline=W, width=12)
    d.line([(80, 170), (180, 90)], fill=W, width=18)


def flag(d):
    d.rectangle([60, 36, 72, 220], fill=W)
    d.polygon([(72, 40), (200, 64), (150, 100), (200, 136), (72, 136)], fill=W)


def book(d):
    d.rectangle([56, 56, 124, 200], outline=W, width=12)
    d.rectangle([132, 56, 200, 200], outline=W, width=12)
    for y in (90, 120, 150):
        d.line([(72, y), (108, y)], fill=W, width=8)
        d.line([(148, y), (184, y)], fill=W, width=8)


def link(d):
    d.rounded_rectangle([36, 100, 140, 156], radius=28, outline=W, width=16)
    d.rounded_rectangle([116, 100, 220, 156], radius=28, outline=W, width=16)


def gap(d):
    d.ellipse([40, 60, 160, 180], outline=W, width=14)
    d.ellipse([96, 76, 216, 196], fill=W)


def grid(d):
    for i in range(3):
        for j in range(3):
            x, y = 52 + i * 54, 52 + j * 54
            d.rectangle([x, y, x + 44, y + 44], fill=W if (i + j) % 2 == 0 else None, outline=W, width=8)


def chart(d):
    for i, h in enumerate([60, 110, 160, 90]):
        d.rectangle([52 + i * 42, 210 - h, 82 + i * 42, 210], fill=W)


def globe(d):
    d.ellipse([40, 40, 216, 216], outline=W, width=12)
    d.ellipse([92, 40, 164, 216], outline=W, width=10)
    d.line([(40, 128), (216, 128)], fill=W, width=10)


GLYPH_FUNCS = {"anchor": anchor, "ship": ship, "waves": waves, "depth": depth, "zone": zone,
               "leaf": leaf, "fish": fish, "cable": cable, "platform": platform, "lane": lane,
               "shield": shield, "outline": outline, "flag": flag, "book": book, "link": link,
               "gap": gap, "grid": grid, "chart": chart, "globe": globe}

# One glyph per group slug. Every group needs an entry; a collection with no entry
# of its own in GLYPHS falls back to its group's glyph.
GROUP_GLYPH = {
    "catalog": "globe",
    "maritime-zones": "zone",
    "protected-areas": "leaf",
    "ports": "anchor",
    "infrastructure": "platform",
    "shipping-traffic": "lane",
    "maritime-security": "shield",
    "fisheries": "fish",
    "coast-bathymetry": "waves",
    "derived": "link",
}

# Per-collection glyphs: collection id -> a key of GLYPH_FUNCS. A builder adds its
# collection here when the group glyph does not say what the collection holds (a
# cable collection in `infrastructure`, a bathymetry grid in `coast-bathymetry`),
# and leaves it out when it does. Keep it alphabetical within a group.
GLYPHS: dict[str, str] = {
    # infrastructure
    # "telegeography-cables": "cable",
    # coast-bathymetry
    # "gebco-2025-grid": "depth",
    # shipping-traffic
    # "worldbank-shipping-traffic-density": "ship",
}


def draw(name: str, hue: str, glyph: str) -> Image.Image:
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, S - 4, S - 4], radius=48, fill=hue)
    GLYPH_FUNCS[glyph](d)
    out = im.resize((64, 64), Image.LANCZOS)
    out.save(OUT / f"{name}.png", optimize=True)
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    made = [draw("catalog", HUES["catalog"], "globe")]
    reg = registry()
    for g in reg["groups"]:
        made.append(draw(g["slug"], HUES[g["slug"]], GROUP_GLYPH[g["slug"]]))
    for t in reg["collections"]:
        if not t.get("built"):
            continue
        glyph = GLYPHS.get(t["id"]) or GROUP_GLYPH[t["group"]]
        made.append(draw(t["id"], HUES[t["group"]], glyph))
    if "--sheet" in sys.argv:
        sheet = Image.new("RGBA", (72 * len(made), 72), "white")
        for i, im in enumerate(made):
            sheet.paste(im, (i * 72 + 4, 4), im)
        p = ROOT / "staging" / "icon-sheet.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(p)
        print(f"wrote {p}")
    print(f"wrote {len(made)} icons to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
