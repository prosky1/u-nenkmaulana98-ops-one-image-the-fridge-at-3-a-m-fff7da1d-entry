#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Draws a single 1024x1024 PNG of the inside of a fridge at 3 a.m., where the
food is living its secret night life:
  - top shelf: the milk carton standing guard, eggs asleep beside it
  - middle shelf (the focal joke): the leftovers holding an emergency meeting
    around a tiny plate, one container mid-speech with its lid raised
  - bottom shelf: the cake, pretending it was never touched, with a big bite
    already taken out of it
No words carry the joke. A small analog clock on the back wall reads 3:00.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W = H = 1024
OUT = "/output/entry.png"


# ---------------------------------------------------------------- helpers
def vgrad(w, h, top, bottom):
    """Vertical RGB gradient as an RGB image."""
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    top = np.array(top, dtype=np.float32)[None, None, :]
    bottom = np.array(bottom, dtype=np.float32)[None, None, :]
    arr = (top * (1.0 - t) + bottom * t).astype(np.uint8)
    return Image.fromarray(np.repeat(arr, w, axis=1), "RGB")


def radial_glow(size, center, radius, color, peak=200):
    """Soft radial glow on a transparent layer."""
    layer = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(layer)
    steps = 48
    for i in range(steps, 0, -1):
        r = radius * i / steps
        a = int(peak * (1.0 - i / steps) ** 2)
        d.ellipse([center[0] - r, center[1] - r, center[0] + r, center[1] + r],
                  fill=a)
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    glow = Image.new("RGB", (size, size), color)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(glow, (0, 0), layer)
    return out


def rrect(d, box, rad, **kw):
    d.rounded_rectangle(box, radius=rad, **kw)


def eyes(d, cx, cy, r, dx=0, dy=0, closed=False, color=(30, 24, 18)):
    """Two simple eyes. dx/dy shift the pupils (look direction)."""
    gap = r * 1.15
    if closed:  # asleep: two downward curves
        for sx in (-gap, gap):
            d.arc([cx + sx - r * 0.8, cy - r * 0.4, cx + sx + r * 0.8,
                   cy + r * 0.9], 20, 160, fill=color, width=max(2, r // 3))
        return
    for sx in (-gap, gap):
        d.ellipse([cx + sx - r, cy - r, cx + sx + r, cy + r], fill=(255, 255, 255))
        d.ellipse([cx + sx - r * 0.55 + dx, cy - r * 0.55 + dy,
                   cx + sx + r * 0.55 + dx, cy + r * 0.55 + dy], fill=color)


def mouth(d, cx, cy, w, kind="smile"):
    if kind == "smile":
        d.arc([cx - w, cy - w * 0.4, cx + w, cy + w * 0.9], 15, 165,
              fill=(30, 24, 18), width=3)
    elif kind == "o":  # speaking / surprised
        d.ellipse([cx - w * 0.55, cy - w * 0.35, cx + w * 0.55, cy + w * 0.55],
                  fill=(40, 16, 16))
    elif kind == "flat":
        d.line([cx - w, cy, cx + w, cy], fill=(30, 24, 18), width=3)


def shadow(img, box, blur=10, alpha=90):
    layer = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(layer)
    d.ellipse(box, fill=alpha)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    black = Image.new("RGB", img.size, (0, 0, 0))
    img.paste(black, (0, 0), layer)
    return img


def shelf(img, y, x0=70, x1=954):
    """A glass shelf: bright front edge + faint body."""
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([x0, y, x1, y + 10], fill=(200, 220, 235, 60))
    d.rectangle([x0, y, x1, y + 3], fill=(235, 245, 255, 170))
    d.rectangle([x0, y + 10, x1, y + 13], fill=(10, 16, 28, 160))
    return img


# ---------------------------------------------------------------- scene
def build():
    img = vgrad(W, H, (26, 42, 66), (10, 17, 32)).convert("RGBA")

    # side walls: darker door-frame strips with a cold inner highlight
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, 58, H], fill=(6, 10, 20, 255))
    d.rectangle([966, 0, W, H], fill=(6, 10, 20, 255))
    d.rectangle([58, 0, 66, H], fill=(90, 120, 160, 90))
    d.rectangle([958, 0, 966, H], fill=(90, 120, 160, 90))
    # (no vertical streaks: they read as pillars, not fridge walls)

    # warm bulb glow, top centre
    glow = radial_glow(W, (512, 46), 430, (255, 214, 130), peak=150)
    img.alpha_composite(glow)
    # bulb + short cord
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([506, 0, 518, 34], fill=(40, 36, 30, 255))
    d.ellipse([486, 26, 538, 82], fill=(255, 240, 190, 255))
    d.ellipse([494, 34, 530, 74], fill=(255, 252, 225, 255))

    # small analog clock on the back wall, hands at 3:00
    cx, cy, cr = 884, 168, 46
    d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=(232, 236, 240, 255),
              outline=(20, 26, 38, 255), width=5)
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        x0 = cx + (cr - 8) * math.sin(a)
        y0 = cy - (cr - 8) * math.cos(a)
        x1 = cx + (cr - 2) * math.sin(a)
        y1 = cy - (cr - 2) * math.cos(a)
        d.line([x0, y0, x1, y1], fill=(20, 26, 38, 255), width=3)
    d.line([cx, cy, cx + cr - 16, cy], fill=(20, 26, 38, 255), width=5)  # hour -> 3
    d.line([cx, cy, cx, cy - (cr - 12)], fill=(20, 26, 38, 255), width=4)  # min -> 12
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(180, 40, 40, 255))

    # ---------------- top shelf: milk on guard + sleeping eggs ----------
    shelf(img, 292)
    d = ImageDraw.Draw(img, "RGBA")

    # milk carton, standing tall and upright like a guard
    shadow(img, [238, 268, 352, 296], blur=8, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    rrect(d, [252, 108, 338, 292], 8, fill=(245, 247, 250, 255),
          outline=(180, 190, 205, 255), width=2)
    d.polygon([(252, 108), (338, 108), (322, 66), (268, 66)],
              fill=(228, 234, 242, 255), outline=(180, 190, 205, 255))
    d.rectangle([268, 66, 322, 80], fill=(196, 206, 220, 255))
    d.rectangle([252, 196, 338, 236], fill=(66, 120, 200, 255))  # blue band
    d.ellipse([283, 202, 307, 230], fill=(255, 255, 255, 255))  # droplet
    d.polygon([(295, 202), (303, 214), (295, 222), (287, 214)],
              fill=(255, 255, 255, 255))
    # stern guard eyes on the carton, looking right toward the meeting below
    eyes(d, 295, 158, 9, dx=3, dy=1)
    d.line([282, 182, 308, 182], fill=(30, 24, 18, 255), width=3)
    # tiny guard cap
    d.polygon([(268, 66), (322, 66), (312, 44), (278, 44)],
              fill=(40, 60, 110, 255))

    # egg carton, asleep, tilted slightly
    shadow(img, [640, 272, 830, 296], blur=8, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    rrect(d, [652, 216, 824, 292], 14, fill=(214, 190, 140, 255),
          outline=(150, 124, 78, 255), width=2)
    for i, ex in enumerate((692, 738, 784)):
        d.ellipse([ex - 20, 224, ex + 20, 258], fill=(250, 244, 228, 255),
                  outline=(200, 186, 150, 255), width=2)
    eyes(d, 738, 276, 7, closed=True)
    mouth(d, 738, 282, 8, kind="flat")

    # ---------------- middle shelf: THE MEETING ------------------------
    shelf(img, 590)
    d = ImageDraw.Draw(img, "RGBA")

    # the five leftovers sit in a tight arc around one small round table.
    # the speaker stands centre, behind the table, lid flipped open.
    def container(x, y, w, h, body, lid, lid_h=16):
        """A leftover tub with a lid."""
        shadow(img, [x - 8, y + h - 12, x + w + 8, y + h + 6], blur=7, alpha=80)
        dd = ImageDraw.Draw(img, "RGBA")
        rrect(dd, [x, y, x + w, y + h], 10, fill=body,
              outline=(30, 34, 44, 255), width=2)
        rrect(dd, [x - 4, y - lid_h, x + w + 4, y + 4], 8, fill=lid,
              outline=(30, 34, 44, 255), width=2)
        return x + w // 2, y + h // 2 + 8

    # left: spaghetti tub, leaning in toward the speaker
    cx, cy = container(148, 462, 118, 100, (232, 120, 80), (200, 90, 60))
    eyes(d, cx, cy - 8, 8, dx=6, dy=0)
    mouth(d, cx, cy + 24, 9)
    # left-back: pickle jar (green pickles visible through glass)
    shadow(img, [292, 536, 392, 580], blur=7, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    rrect(d, [298, 424, 386, 574], 12, fill=(190, 215, 170, 190),
          outline=(60, 90, 60, 255), width=2)
    rrect(d, [294, 408, 390, 432], 8, fill=(120, 60, 40, 255))
    for py in (452, 492, 532):
        d.ellipse([310, py, 374, py + 34], fill=(110, 160, 70, 255),
                  outline=(70, 110, 45, 255), width=2)
    eyes(d, 342, 462, 7, dx=5, dy=2)

    # centre: THE SPEAKER — small tub, lid flipped open high, mouth open,
    # one fork raised like a hand asking for the floor
    shadow(img, [448, 556, 580, 586], blur=7, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    rrect(d, [456, 478, 568, 572], 10, fill=(250, 238, 210, 255),
          outline=(30, 34, 44, 255), width=2)
    # lid flipped open: a real lid (110x20 rounded bar) rotated -48 deg,
    # hinged at the tub's top-left corner so it reads as an open lid
    lid = Image.new("RGBA", (120, 28), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lid)
    dl.rounded_rectangle([0, 0, 120, 28], radius=10,
                         fill=(220, 120, 90, 255), outline=(30, 34, 44, 255),
                         width=2)
    lid = lid.rotate(-48, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(lid, (372, 379))
    eyes(d, 512, 516, 10, dx=0, dy=-2)
    mouth(d, 512, 544, 11, kind="o")
    d.line([556, 492, 592, 454], fill=(210, 210, 210, 255), width=6)
    d.line([592, 454, 604, 440], fill=(210, 210, 210, 255), width=5)
    d.line([586, 460, 600, 446], fill=(210, 210, 210, 255), width=5)

    # right-back: jam jar, listening
    shadow(img, [636, 536, 736, 580], blur=7, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    rrect(d, [642, 428, 730, 574], 12, fill=(178, 60, 70, 210),
          outline=(90, 30, 35, 255), width=2)
    rrect(d, [638, 412, 734, 436], 8, fill=(240, 220, 130, 255))
    d.rectangle([642, 486, 730, 532], fill=(245, 240, 225, 255))
    eyes(d, 686, 460, 7, dx=-5, dy=2)
    mouth(d, 686, 508, 8)

    # right: rice tub, leaning in toward the speaker
    cx, cy = container(758, 466, 112, 96, (245, 240, 225), (210, 200, 180))
    eyes(d, cx, cy - 8, 8, dx=-6, dy=0)
    mouth(d, cx, cy + 22, 9)

    # the small round table, in FRONT of the speaker, big enough to read as
    # the meeting's table, with one cookie and a crumb trail leading to it
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([404, 560, 620, 594], fill=(240, 240, 235, 255),
              outline=(190, 190, 180, 255), width=2)
    d.ellipse([488, 568, 540, 590], fill=(214, 170, 90, 255))  # one cookie
    d.ellipse([502, 574, 510, 582], fill=(120, 70, 30, 255))
    d.ellipse([518, 576, 526, 584], fill=(120, 70, 30, 255))
    for (x, y, r) in ((628, 584, 4), (656, 588, 3), (684, 588, 4)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=(214, 170, 90, 255))

    # ---------------- bottom shelf: the cake ---------------------------
    shelf(img, 836)
    d = ImageDraw.Draw(img, "RGBA")

    # bottle lying on its side, asleep, on the left
    shadow(img, [150, 812, 330, 838], blur=8, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    rrect(d, [168, 748, 318, 812], 26, fill=(90, 140, 90, 255),
          outline=(50, 90, 50, 255), width=2)
    d.polygon([(318, 758), (348, 770), (348, 790), (318, 802)],
              fill=(60, 100, 60, 255))
    d.rectangle([168, 772, 196, 788], fill=(240, 235, 220, 255))
    eyes(d, 232, 780, 8, closed=True)

    # THE CAKE: on a plate at the right, turned away, one big bite gone
    # from its front-right corner — the bite is a notch cut INTO the cake,
    # painted in the dark wall colour so it reads as missing cake.
    shadow(img, [648, 812, 892, 838], blur=8, alpha=80)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([668, 790, 872, 834], fill=(240, 240, 235, 255),
              outline=(190, 190, 180, 255), width=2)
    # cake body: pink frosting, chocolate layers. THE BITE is built into
    # the cake's own outline: a quarter-circle notch scooped out of the
    # top-right corner, so it can only read as missing cake.
    bite_arc = [(816, 700), (818, 712), (825, 721), (835, 728), (846, 730)]
    cake = [(706, 700)] + bite_arc + [(846, 790), (706, 790)]
    d.polygon(cake, fill=(245, 180, 200, 255), outline=(160, 90, 110, 255))
    d.rectangle([706, 742, 846, 762], fill=(120, 70, 45, 255))
    # cherry on top
    d.ellipse([762, 676, 792, 706], fill=(200, 30, 50, 255))
    d.line([777, 676, 792, 660], fill=(60, 120, 60, 255), width=3)
    # crumbs fallen from the bitten corner onto the plate
    for (x, y, r) in ((850, 800, 4), (862, 812, 3), (840, 814, 3)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=(245, 180, 200, 255))
    # cake's nervous eyes, glancing sideways toward the meeting
    eyes(d, 742, 722, 8, dx=-5, dy=0)
    mouth(d, 742, 748, 7, kind="flat")
    # fork lying flat beside the plate, as if hastily dropped
    d.line([622, 820, 668, 800], fill=(210, 210, 210, 255), width=5)
    d.line([668, 800, 684, 794], fill=(210, 210, 210, 255), width=4)
    d.line([664, 806, 680, 800], fill=(210, 210, 210, 255), width=4)

    # ---------------- bottom drawer: carrot + cheese peeking -----------
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([58, 872, 966, 1000], fill=(14, 22, 40, 255))
    d.rectangle([58, 872, 966, 884], fill=(120, 150, 190, 120))
    # drawer handle slot
    d.rounded_rectangle([432, 924, 592, 946], radius=11,
                        fill=(30, 42, 64, 255), outline=(90, 115, 150, 255),
                        width=2)
    # carrot tip + eyes peeking over the drawer edge, left of centre
    d.polygon([(296, 872), (348, 872), (322, 824)], fill=(235, 130, 40, 255))
    d.polygon([(312, 832), (304, 804), (314, 830)], fill=(70, 140, 70, 255))
    d.polygon([(328, 832), (336, 804), (326, 830)], fill=(70, 140, 70, 255))
    eyes(d, 322, 850, 8, dx=0, dy=-2)
    # a cheese wedge peeking on the right side of the drawer
    d.polygon([(700, 872), (796, 872), (796, 820)], fill=(245, 210, 90, 255),
              outline=(180, 140, 40, 255))
    for (x, y) in ((744, 852), (770, 840), (724, 862)):
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(200, 150, 40, 255))
    eyes(d, 754, 846, 7, dx=0, dy=-2)

    # ---------------- vignette: darken the edges, keep the meeting lit -
    vig = Image.new("L", (W, H), 0)
    dv = ImageDraw.Draw(vig)
    dv.ellipse([-220, -220, W + 220, H + 220], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(160))
    dark = Image.new("RGB", (W, H), (4, 7, 14))
    base = img.convert("RGB")
    base.paste(dark, (0, 0), Image.eval(vig, lambda v: 255 - v))

    # warm light pool over the meeting shelf
    pool = radial_glow(W, (512, 470), 330, (255, 210, 120), peak=42)
    base = Image.alpha_composite(base.convert("RGBA"), pool).convert("RGB")

    # save
    out = OUT
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        base.save(out, "PNG", optimize=True)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        base.save(out, "PNG", optimize=True)
    print("wrote", out, os.path.getsize(out), "bytes")
    return out


if __name__ == "__main__":
    build()
