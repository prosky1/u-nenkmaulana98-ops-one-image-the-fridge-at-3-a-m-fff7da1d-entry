#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. -- v2.

HOW LOW CAN THE KETCHUP GO?

One frame, one joke, no words: at 3 a.m. the food is playing limbo. A giant
red ketchup bottle arches backward under a celery-stick limbo bar (held up by
a pickle jar on the left and a jam jar on the right) while an egg, a yogurt
tub and a little pickle watch, all eyes on the bottle. The milk carton sleeps
in the dark background. A small clock on the back wall reads 3:00.

Why this instead of the v1 leftovers meeting: the field is saturated with
poker nights, cake alibis and meetings, while limbo is a single unmistakable
silhouette at thumbnail size -- one big red arch under a bar -- told by the
food itself, with zero text.

Technical note (this is what v1 got wrong): v1 imported numpy and Pillow and
its server grade run died with exit 1. The grader runs
`python3 -P -s /bot/main.py` in a pinned image, so v2 uses the STANDARD
LIBRARY ONLY -- no third-party imports at all -- and ships its own tiny PNG
encoder (zlib + struct). One file, deterministic, exit 0.
"""
import binascii
import math
import os
import struct
import zlib

W = H = 1024
OUT = "/output/entry.png"


# ------------------------------------------------------------------ canvas
class Canvas:
    """An RGB canvas backed by one bytearray; shapes are scanline spans."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def hspan(self, y, x0, x1, rgb):
        """Fill one horizontal span [x0, x1) on row y (clipped, C speed)."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        n = x1 - x0
        self.px[(y * self.w + x0) * 3:(y * self.w + x1) * 3] = bytes(rgb) * n

    def vgrad(self, top, bottom):
        """Vertical gradient, top colour to bottom colour."""
        for y in range(self.h):
            t = y / max(1, self.h - 1)
            rgb = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.hspan(y, 0, self.w, rgb)

    def rect(self, x0, y0, x1, y1, rgb):
        for y in range(max(0, y0), min(self.h, y1)):
            self.hspan(y, x0, x1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        """Filled ellipse, centre (cx, cy), radii (rx, ry)."""
        if rx <= 0 or ry <= 0:
            return
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.hspan(y, int(cx - dx), int(cx + dx) + 1, rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def poly(self, pts, rgb):
        """Filled polygon (scanline edge intersections)."""
        if len(pts) < 3:
            return
        ymin = max(0, min(p[1] for p in pts))
        ymax = min(self.h - 1, max(p[1] for p in pts))
        n = len(pts)
        for y in range(ymin, ymax + 1):
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hspan(y, int(xs[i]), int(xs[i + 1]) + 1, rgb)

    def rrect(self, x0, y0, x1, y1, rad, rgb):
        """Filled rounded rectangle."""
        rad = max(0, min(rad, (x1 - x0) // 2, (y1 - y0) // 2))
        self.rect(x0 + rad, y0, x1 - rad, y1, rgb)
        self.rect(x0, y0 + rad, x1, y1 - rad, rgb)
        for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                       (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
            self.ellipse(cx, cy, rad, rad, rgb)

    def thick_line(self, x0, y0, x1, y1, w, rgb):
        """A thick line drawn as overlapping circles along the segment."""
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(length / max(2, w // 3)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t),
                        max(1, w // 2), rgb)

    def arc(self, cx, cy, r, a0, a1, rgb, w=4):
        """An arc (angles in degrees, 0 = east, going clockwise on screen)."""
        steps = max(4, int(abs(a1 - a0) * r / 90))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)),
                        max(1, w // 2), rgb)

    def glow(self, cx, cy, radius, rgb, peak):
        """Soft radial glow, alpha-blended onto the canvas."""
        x0 = max(0, cx - radius)
        x1 = min(self.w, cx + radius)
        y0 = max(0, cy - radius)
        y1 = min(self.h, cy + radius)
        px = self.px
        w = self.w
        for y in range(y0, y1):
            dy = y - cy
            dxmax = math.sqrt(max(0, radius * radius - dy * dy))
            xa = max(x0, int(cx - dxmax))
            xb = min(x1, int(cx + dxmax))
            base = y * w * 3
            for x in range(xa, xb):
                dx = x - cx
                r = math.sqrt(dx * dx + dy * dy) / radius
                if r >= 1.0:
                    continue
                a = peak * (1.0 - r) * (1.0 - r)
                if a < 1:
                    continue
                a /= 255.0
                i = base + x * 3
                px[i] = int(px[i] + (rgb[0] - px[i]) * a)
                px[i + 1] = int(px[i + 1] + (rgb[1] - px[i + 1]) * a)
                px[i + 2] = int(px[i + 2] + (rgb[2] - px[i + 2]) * a)

    def vignette(self, strength=0.45, start=0.42):
        """Darken the corners: factor 1 inside, down to 1-strength outside."""
        px = self.px
        w, h = self.w, self.h
        cx, cy = w / 2.0, h / 2.0
        maxr = math.hypot(cx, cy)
        for y in range(h):
            dy = (y - cy) / maxr
            base = y * w * 3
            for x in range(w):
                dx = (x - cx) / maxr
                r = math.sqrt(dx * dx + dy * dy)
                if r <= start:
                    continue
                f = 1.0 - strength * (r - start) / (1.0 - start)
                i = base + x * 3
                px[i] = int(px[i] * f)
                px[i + 1] = int(px[i + 1] * f)
                px[i + 2] = int(px[i + 2] * f)

    def png_bytes(self):
        """Encode the canvas as a PNG (colour type 2, filter 0 per row)."""
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 9)

        def chunk(tag, data):
            out = struct.pack(">I", len(data)) + tag + data
            out += struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)
            return out

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ------------------------------------------------------------------ helpers
DARK = (24, 20, 18)
WHITE = (255, 255, 255)


def eyes(c, cx, cy, r, dx=0, dy=0, closed=False):
    """Two eyes; dx/dy shift the pupils (look direction)."""
    gap = int(r * 1.25)
    if closed:  # asleep: two downward curves
        for sx in (-gap, gap):
            c.arc(cx + sx, cy, r, 20, 160, DARK, max(2, r // 3))
        return
    for sx in (-gap, gap):
        c.ellipse(cx + sx, cy, r, r, WHITE)
        c.circle(cx + sx + dx, cy + dy, max(2, r * 3 // 5), DARK)


def mouth(c, cx, cy, w, kind="smile"):
    if kind == "smile":
        c.arc(cx, cy - w // 3, w, 15, 165, DARK, 3)
    elif kind == "o":  # effort / surprise
        c.ellipse(cx, cy, int(w * 0.62), int(w * 0.75), (52, 18, 18))
    elif kind == "flat":
        c.thick_line(cx - w, cy, cx + w, cy, 3, DARK)


def outline_ellipse(c, cx, cy, rx, ry, rgb, ow=5, outline=(18, 22, 34)):
    """Ellipse with a dark outline: bigger dark ellipse underneath."""
    c.ellipse(cx, cy, rx + ow, ry + ow, outline)
    c.ellipse(cx, cy, rx, ry, rgb)


def outline_rrect(c, x0, y0, x1, y1, rad, rgb, ow=4,
                  outline=(18, 22, 34)):
    c.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, rad + ow, outline)
    c.rrect(x0, y0, x1, y1, rad, rgb)


def bezier(p0, p1, p2, t):
    """Point on a quadratic Bezier curve."""
    u = 1.0 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


# -------------------------------------------------------------------- scene
def build():
    c = Canvas(W, H)
    # night inside the fridge: deep navy, a little lighter toward the shelf
    c.vgrad((20, 32, 60), (10, 17, 34))

    # side walls: dark door-frame strips with a cold inner highlight
    c.rect(0, 0, 54, H, (6, 10, 20))
    c.rect(970, 0, W, H, (6, 10, 20))
    c.rect(54, 0, 62, H, (96, 126, 168))
    c.rect(962, 0, 970, H, (96, 126, 168))

    # warm bulb glow, top centre + the bulb itself
    c.glow(512, 60, 430, (255, 208, 128), 95)
    c.rect(505, 0, 519, 36, (44, 40, 34))
    outline_ellipse(c, 512, 58, 26, 30, (255, 240, 188), 3)
    c.ellipse(512, 58, 17, 20, (255, 252, 224))

    # small analog clock on the back wall, hands at 3:00 (no text at all)
    cx, cy, cr = 884, 152, 46
    outline_ellipse(c, cx, cy, cr, cr, (232, 236, 240), 4)
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        c.thick_line(int(cx + (cr - 9) * math.sin(a)),
                     int(cy - (cr - 9) * math.cos(a)),
                     int(cx + (cr - 2) * math.sin(a)),
                     int(cy - (cr - 2) * math.cos(a)), 3, (20, 26, 38))
    c.thick_line(cx, cy, cx + cr - 16, cy, 5, (20, 26, 38))       # hour -> 3
    c.thick_line(cx, cy, cx, cy - (cr - 12), 4, (20, 26, 38))     # minute -> 12
    c.circle(cx, cy, 5, (180, 40, 40))

    # ---- background: the milk carton, asleep in the dark, top-left -------
    # deliberately dim and faceless-ish (closed eyes only): it must not
    # compete with the limbo game in the foreground.
    mx0, my0, mx1, my1 = 118, 300, 228, 512
    c.rrect(mx0, my0, mx1, my1, 8, (74, 84, 102))
    c.poly([(mx0, my0), (mx1, my0), (mx1 - 14, my0 - 42),
            (mx0 + 14, my0 - 42)], (62, 70, 88))
    c.rect(mx0, my0 + 96, mx1, my0 + 132, (52, 66, 96))  # blue band, dimmed
    eyes(c, 173, my0 + 56, 8, closed=True)
    mouth(c, 173, my0 + 82, 9, kind="flat")

    # ---- the shelf the game happens on ----------------------------------
    c.rect(62, 848, 962, 858, (210, 226, 240))
    c.rect(62, 858, 962, 872, (12, 18, 32))
    # drawer band below the shelf, kept very dark and quiet
    c.rect(54, 872, 970, H, (13, 20, 38))
    c.rect(54, 872, 970, 882, (110, 140, 182))
    c.rrect(432, 962, 592, 986, 11, (28, 40, 62))

    # ---- the two bar-holders: pickle jar (left) and jam jar (right) -----
    # left: tall pickle jar, leaning slightly inward, lid holding the bar
    outline_rrect(c, 108, 486, 246, 848, 14, (176, 200, 152), 4)
    c.rrect(102, 464, 252, 490, 8, (122, 62, 42))  # wooden lid
    for py in (530, 576, 622):
        outline_ellipse(c, 177, py, 52, 22, (104, 152, 66), 2)
    eyes(c, 177, 540, 10, dx=6, dy=1)
    mouth(c, 177, 668, 10, kind="smile")
    # right: tall jam jar, leaning slightly inward
    outline_rrect(c, 778, 486, 916, 848, 14, (176, 58, 68), 4)
    c.rrect(772, 464, 922, 490, 8, (238, 218, 128))  # pale lid
    c.rect(778, 586, 916, 636, (246, 240, 226))  # paper label band
    eyes(c, 847, 540, 10, dx=-6, dy=1)
    mouth(c, 847, 668, 10, kind="smile")

    # ---- the limbo bar: one celery stalk across both lids ---------------
    outline_rrect(c, 168, 440, 856, 470, 13, (128, 186, 96), 3)
    c.rect(168, 448, 856, 458, (168, 214, 130))  # pale top ridge

    # ---- THE KETCHUP BOTTLE: one big red arch under the bar --------------
    # Spine: base standing on the shelf, body curving up and HARD back to
    # the left, cap passing just under the celery bar. Overlapping circles
    # along a quadratic Bezier make the bend; radius tapers toward the neck
    # like a real ketchup bottle (fat base, shoulders, narrow neck).
    p0, p1, p2 = (512, 852), (392, 592), (310, 492)
    spine = [bezier(p0, p1, p2, t / 40.0) for t in range(41)]

    def radius_at(t):
        if t < 0.55:  # fat body
            return 84 - 10 * t
        if t < 0.80:  # shoulders
            return 84 - 10 * 0.55 - 26 * (t - 0.55) / 0.25
        return 52 - 20 * (t - 0.80) / 0.20  # neck

    # dark outline pass, then red body, then a pale highlight on the outer
    # (right-hand) curve so the arch reads in the dark
    for t, (sx, sy) in zip([i / 40.0 for i in range(41)], spine):
        c.circle(int(sx), int(sy), int(radius_at(t)) + 6, (18, 22, 34))
    for t, (sx, sy) in zip([i / 40.0 for i in range(41)], spine):
        c.circle(int(sx), int(sy), int(radius_at(t)), (216, 42, 46))
    for t, (sx, sy) in zip([i / 40.0 for i in range(41)], spine):
        r = radius_at(t)
        c.circle(int(sx + r * 0.45), int(sy - r * 0.12), max(3, int(r * 0.28)),
                 (255, 122, 110))
    # cap at the tip, pointing up-left just under the bar
    tipx, tipy = spine[-1]
    prevx, prevy = spine[-2]
    tx, ty = tipx - prevx, tipy - prevy
    tl = math.hypot(tx, ty) or 1.0
    tx, ty = tx / tl, ty / tl
    c.thick_line(int(tipx), int(tipy),
                 int(tipx + tx * 40), int(tipy + ty * 40), 38, (18, 22, 34))
    c.thick_line(int(tipx), int(tipy),
                 int(tipx + tx * 40), int(tipy + ty * 40), 28, (150, 28, 34))
    # white label band across the fat part of the body, turned with the
    # spine's tangent so it reads as a band wrapped around the bottle
    lx, ly = spine[17]
    ax, ay = spine[18]
    ang = math.atan2(ay - ly, ax - lx)
    ca, sa = math.cos(ang), math.sin(ang)
    hw, hh = 78, 27  # half-width along the spine, half-height across it
    corners = []
    for sx, sy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
        corners.append((lx + sx * ca - sy * sa, ly + sx * sa + sy * ca))
    c.poly([(int(x), int(y)) for x, y in corners], (246, 242, 232))
    # the bottle's face: wide eyes looking up at the bar, mouth open with
    # the effort of the bend -- on the red shoulder, clear of the label
    fx, fy = spine[27]
    eyes(c, int(fx) - 4, int(fy) - 28, 13, dx=2, dy=-4)
    mouth(c, int(fx) - 2, int(fy) + 6, 12, kind="o")

    # ---- the crowd: three watchers on the shelf, all eyes on the bottle --
    # left: an egg, leaning in, mouth open in a cheer
    outline_ellipse(c, 300, 778, 52, 68, (250, 244, 228), 4)
    eyes(c, 300, 766, 11, dx=7, dy=-2)
    mouth(c, 300, 802, 11, kind="o")
    # right: a yogurt tub, lid on, grinning at the bend
    outline_rrect(c, 690, 734, 800, 848, 12, (246, 240, 224), 4)
    c.rrect(684, 716, 806, 740, 9, (96, 140, 200))
    eyes(c, 745, 772, 10, dx=-7, dy=-2)
    mouth(c, 745, 802, 10, kind="smile")
    # far right, half-hidden behind the jam jar's base: a little pickle
    outline_ellipse(c, 902, 796, 40, 52, (110, 160, 72), 4)
    eyes(c, 902, 786, 9, dx=-6, dy=-2)
    mouth(c, 902, 812, 8, kind="smile")

    # ---- warm light pool over the game, then darken the edges ------------
    c.glow(480, 620, 370, (255, 208, 128), 34)
    c.vignette(strength=0.42, start=0.45)

    data = c.png_bytes()
    out = OUT
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as f:
            f.write(data)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        with open(out, "wb") as f:
            f.write(data)
    print("wrote", out, len(data), "bytes")
    return out


if __name__ == "__main__":
    build()
