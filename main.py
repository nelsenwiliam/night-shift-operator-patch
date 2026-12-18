#!/usr/bin/env python3
"""Night Shift Operator - retro-futuristic mission patch.

Draws one 1024x1024 PNG patch with nothing but the Python standard library:
a headset-wearing owl operator whose right eye is a clock stopped at 03:00,
set against mid-century screen-print stripes inside a stitched circular
mission patch. Rendered at 2x and box-downsampled for clean edges.
"""
import math
import os
import struct
import zlib

# ---------------------------------------------------------------- palette
BG = (9, 15, 36)          # page behind the patch
BAND = (13, 27, 62)       # lettering band
SKY = (16, 42, 86)        # inner field
DEEP = (8, 20, 48)        # ground / shadow navy
INK = (10, 22, 52)        # owl silhouette
TORSO = (27, 58, 110)     # torso, a step lighter than the ground
CREAM = (246, 231, 200)
ORANGE = (244, 124, 32)
AMBER = (250, 183, 49)


# ---------------------------------------------------------------- raster
class Canvas:
    """Minimal RGB framebuffer with scanline shape fills."""

    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def span(self, y, x0, x1, c):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, c)

    def circle(self, cx, cy, r, c):
        for y in range(int(cy - r), int(cy + r) + 1):
            d = r * r - (y - cy) ** 2
            if d >= 0:
                s = math.sqrt(d)
                self.span(y, cx - s, cx + s, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = 1 - ((y - cy) / ry) ** 2
            if t >= 0:
                s = rx * math.sqrt(t)
                self.span(y, cx - s, cx + s, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], c)

    def capsule(self, x0, y0, x1, y1, w, c):
        r = w / 2
        self.circle(x0, y0, r, c)
        self.circle(x1, y1, r, c)
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * r, dx / length * r
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], c)

    def arc_strip(self, cx, cy, r_out, r_in, a0, a1, c, steps=64):
        pts = [(cx + r_out * math.cos(a0 + (a1 - a0) * i / steps),
                cy + r_out * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        pts += [(cx + r_in * math.cos(a0 + (a1 - a0) * i / steps),
                 cy + r_in * math.sin(a0 + (a1 - a0) * i / steps))
                for i in range(steps, -1, -1)]
        self.poly(pts, c)

    def ring(self, cx, cy, r_out, r_in, c):
        self.arc_strip(cx, cy, r_out, r_in, 0, 2 * math.pi, c, 160)

    def rrect(self, x0, y0, x1, y1, r, c):
        self.rect(x0 + r, y0, x1 - r, y1, c)
        self.rect(x0, y0 + r, x1, y1 - r, c)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, c)

    def sparkle(self, cx, cy, r, c):
        pts = []
        for i in range(8):
            a = i * math.pi / 4 - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.22
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.poly(pts, c)

    def mask_outside_circle(self, cx, cy, r, c):
        for y in range(self.h):
            d = r * r - (y - cy) ** 2
            if d < 0:
                self.span(y, 0, self.w - 1, c)
            else:
                s = math.sqrt(d)
                self.span(y, 0, cx - s - 1, c)
                self.span(y, cx + s + 1, self.w - 1, c)


def downsample2(cv):
    """Box-average a canvas down by a factor of two."""
    w, h = cv.w // 2, cv.h // 2
    out = Canvas(w, h, BG)
    src, dst = cv.px, out.px
    sw = cv.w * 3
    for y in range(h):
        r0 = (2 * y) * sw
        r1 = r0 + sw
        o = y * w * 3
        for x in range(w):
            i = r0 + x * 6
            j = r1 + x * 6
            dst[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
            dst[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) >> 2
            dst[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) >> 2
            o += 3
    return out


def write_png(path, cv):
    raw = b''.join(b'\x00' + bytes(cv.px[y * cv.w * 3:(y + 1) * cv.w * 3])
                   for y in range(cv.h))

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', cv.w, cv.h, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 9))
           + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)


# ---------------------------------------------------------------- lettering
def _arc(cx, cy, rx, ry, a0, a1, n=12):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# Bold stroke glyphs on a 4 x 6 grid (y down), only the letters the patch sets.
GLYPH = {
    'A': [[(0, 6), (2, 0), (4, 6)], [(0.85, 4.1), (3.15, 4.1)]],
    'C': [_arc(2.1, 3, 1.9, 3, -0.9, -2 * math.pi + 0.9)],
    'E': [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]],
    'F': [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3.2, 3)]],
    'G': [_arc(2.1, 3, 1.9, 3, -0.9, -2 * math.pi + 0.55), [(4, 3.4), (2.4, 3.4)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(2, 0), (2, 6)], [(0.6, 0), (3.4, 0)], [(0.6, 6), (3.4, 6)]],
    'M': [[(0, 6), (0, 0), (2, 3.4), (4, 0), (4, 6)]],
    'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    'O': [_arc(2, 3, 2, 3, 0, 2 * math.pi, 18)],
    'P': [[(0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2.6), (2.8, 3.6), (0, 3.6)]],
    'R': [[(0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2.6), (2.8, 3.6), (0, 3.6)],
          [(2.2, 3.6), (4, 6)]],
    'S': [[(3.9, 1.1), (2.8, 0.1), (1.2, 0.1), (0.2, 1.2), (0.4, 2.5),
           (1.6, 3.1), (3, 3.5), (3.9, 4.5), (3.6, 5.7), (2.4, 6.1),
           (0.9, 6), (0.1, 5)]],
    'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    'U': [[(0, 0), (0, 4.4), (1, 6), (3, 6), (4, 4.4), (4, 0)]],
    '0': [_arc(2, 3, 1.8, 3, 0, 2 * math.pi, 18)],
    '3': [[(0.4, 0.9), (1.6, 0), (3.2, 0.4), (3.8, 1.8), (2.8, 3), (1.6, 3)],
          [(2.8, 3), (3.9, 4.2), (3.4, 5.7), (1.8, 6.1), (0.3, 5.2)]],
    '-': [[(0.4, 3), (3.6, 3)]],
}


def draw_glyph(cv, ch, cx, cy, h, rot, w, c):
    if ch == ' ':
        return
    s = h / 6.0
    cosr, sinr = math.cos(rot), math.sin(rot)

    def place(p):
        x, y = (p[0] - 2) * s, (p[1] - 3) * s
        return (cx + x * cosr - y * sinr, cy + x * sinr + y * cosr)

    if ch == ':':
        for p in ((2, 1.6), (2, 4.4)):
            q = place(p)
            cv.circle(q[0], q[1], w * 0.62, c)
        return
    for stroke in GLYPH[ch]:
        pts = [place(p) for p in stroke]
        for a, b in zip(pts, pts[1:]):
            cv.capsule(a[0], a[1], b[0], b[1], w, c)


def arc_text(cv, text, cx, cy, r, h, w, c, top=True):
    step = (h * 0.92) / r
    total = step * (len(text) - 1)
    for i, ch in enumerate(text):
        if top:
            a = -math.pi / 2 - total / 2 + i * step
            rot = a + math.pi / 2
        else:
            a = math.pi / 2 + total / 2 - i * step
            rot = a - math.pi / 2
        draw_glyph(cv, ch, cx + r * math.cos(a), cy + r * math.sin(a),
                   h, rot, w, c)


# ---------------------------------------------------------------- the owl
def owl(cv, cx, cy, u):
    """Headset owl operator centred near (cx, cy); u = size/1024."""
    # torso: one broad silhouette, orange wing panels down each side
    cv.poly([(cx - 168 * u, cy + 330 * u), (cx - 126 * u, cy + 84 * u),
             (cx + 126 * u, cy + 84 * u), (cx + 168 * u, cy + 330 * u)], TORSO)
    cv.poly([(cx - 168 * u, cy + 330 * u), (cx - 126 * u, cy + 84 * u),
             (cx - 78 * u, cy + 108 * u), (cx - 104 * u, cy + 330 * u)], ORANGE)
    cv.poly([(cx + 168 * u, cy + 330 * u), (cx + 126 * u, cy + 84 * u),
             (cx + 78 * u, cy + 108 * u), (cx + 104 * u, cy + 330 * u)], ORANGE)
    # chest control panel: three lamps over a charge bar
    cv.rrect(cx - 64 * u, cy + 168 * u, cx + 64 * u, cy + 272 * u, 16 * u, CREAM)
    for i, col in enumerate((ORANGE, AMBER, SKY)):
        cv.circle(cx - 37 * u + i * 37 * u, cy + 200 * u, 12 * u, col)
    cv.capsule(cx - 42 * u, cy + 240 * u, cx + 42 * u, cy + 240 * u, 10 * u, INK)
    cv.capsule(cx - 42 * u, cy + 240 * u, cx + 10 * u, cy + 240 * u, 10 * u, ORANGE)
    # ear tufts and head
    cv.poly([(cx - 166 * u, cy - 92 * u), (cx - 128 * u, cy - 206 * u),
             (cx - 54 * u, cy - 132 * u)], INK)
    cv.poly([(cx + 166 * u, cy - 92 * u), (cx + 128 * u, cy - 206 * u),
             (cx + 54 * u, cy - 132 * u)], INK)
    cv.ellipse(cx, cy - 26 * u, 176 * u, 158 * u, INK)
    # cream face plate: two joined eye discs tapering to the beak
    cv.circle(cx - 76 * u, cy - 54 * u, 82 * u, CREAM)
    cv.circle(cx + 76 * u, cy - 54 * u, 82 * u, CREAM)
    cv.poly([(cx - 76 * u, cy + 12 * u), (cx + 76 * u, cy + 12 * u),
             (cx, cy + 92 * u)], CREAM)
    # amber eye dials
    for ex in (cx - 76 * u, cx + 76 * u):
        cv.circle(ex, cy - 54 * u, 55 * u, AMBER)
        cv.ring(ex, cy - 54 * u, 55 * u, 46 * u, INK)
    # left eye: plain pupil with a catchlight
    cv.circle(cx - 76 * u, cy - 54 * u, 22 * u, INK)
    cv.circle(cx - 84 * u, cy - 63 * u, 7 * u, CREAM)
    # right eye: a clock face reading 03:00, the heart of the night shift
    ex, ey = cx + 76 * u, cy - 54 * u
    for k in range(12):
        a = k * math.pi / 6
        cv.capsule(ex + 37 * u * math.cos(a), ey + 37 * u * math.sin(a),
                   ex + 45 * u * math.cos(a), ey + 45 * u * math.sin(a),
                   5 * u, INK)
    cv.capsule(ex, ey, ex, ey - 36 * u, 9 * u, INK)            # minute hand
    cv.capsule(ex, ey, ex + 31 * u, ey, 9 * u, ORANGE)         # hour hand at 3
    cv.circle(ex, ey, 8 * u, INK)
    # beak
    cv.poly([(cx - 27 * u, cy + 8 * u), (cx + 27 * u, cy + 8 * u),
             (cx, cy + 56 * u)], ORANGE)
    # operator headset: band, ear cups, boom microphone
    cv.arc_strip(cx, cy - 42 * u, 204 * u, 178 * u,
                 math.pi * 1.05, math.pi * 1.95, ORANGE, 56)
    cv.rrect(cx - 216 * u, cy - 90 * u, cx - 164 * u, cy + 20 * u, 22 * u, ORANGE)
    cv.rrect(cx + 164 * u, cy - 90 * u, cx + 216 * u, cy + 20 * u, 22 * u, ORANGE)
    cv.circle(cx - 190 * u, cy - 35 * u, 14 * u, CREAM)
    cv.circle(cx + 190 * u, cy - 35 * u, 14 * u, CREAM)
    cv.capsule(cx + 190 * u, cy + 14 * u, cx + 132 * u, cy + 72 * u, 14 * u, ORANGE)
    cv.circle(cx + 124 * u, cy + 76 * u, 16 * u, INK)
    cv.circle(cx + 124 * u, cy + 76 * u, 7.5 * u, AMBER)


# ---------------------------------------------------------------- patch
def render(size=2048):
    u = size / 1024.0
    cx = cy = size / 2
    cv = Canvas(size, size, BG)
    cv.circle(cx, cy, 486 * u, CREAM)
    cv.circle(cx, cy, 468 * u, BAND)
    # inner field with screen-print stripes over a dark ground
    cv.circle(cx, cy, 342 * u, SKY)
    stripes = [(ORANGE, 40), (AMBER, 30), (CREAM, 22), (ORANGE, 34),
               (AMBER, 26), (CREAM, 18), (ORANGE, 28), (AMBER, 20)]
    y = cy - 342 * u
    for col, hgt in stripes:
        cv.rect(cx - 342 * u, y, cx + 342 * u, y + hgt * u, col)
        y += (hgt + 17) * u
    cv.ellipse(cx, cy + 356 * u, 430 * u, 196 * u, DEEP)
    # a few deliberate stars on the dark ground and field edges
    for sx, sy, r in ((-262, 96, 20), (266, 66, 16), (-292, -34, 13),
                      (296, -58, 13), (-214, 196, 12), (226, 188, 12)):
        cv.sparkle(cx + sx * u, cy + sy * u, r * u, CREAM)
    for sx, sy in ((-238, 150), (248, 128), (-300, 40), (304, 18),
                   (-176, 248), (188, 240)):
        cv.circle(cx + sx * u, cy + sy * u, 5 * u, CREAM)
    owl(cv, cx, cy + 26 * u, u)
    # restore the lettering band and rim over anything that spilled
    for row in range(size):
        for r_out, r_in, col in ((486, 468, CREAM), (468, 342, BAND)):
            d_out = (r_out * u) ** 2 - (row - cy) ** 2
            if d_out < 0:
                continue
            so = math.sqrt(d_out)
            d_in = (r_in * u) ** 2 - (row - cy) ** 2
            if d_in < 0:
                cv.span(row, cx - so, cx + so, col)
            else:
                si = math.sqrt(d_in)
                cv.span(row, cx - so, cx - si - 1, col)
                cv.span(row, cx + si + 1, cx + so, col)
    cv.mask_outside_circle(cx, cy, 486 * u, BG)
    cv.ring(cx, cy, 486 * u, 476 * u, CREAM)
    cv.ring(cx, cy, 353 * u, 342 * u, CREAM)
    # stitch dashes around the band, like thread on cloth
    for k in range(72):
        a0 = k * 2 * math.pi / 72
        cv.arc_strip(cx, cy, 457 * u, 448 * u, a0,
                     a0 + 2 * math.pi / 72 * 0.55, AMBER, 4)
    arc_text(cv, "NIGHT SHIFT OPERATOR", cx, cy, 404 * u, 62 * u, 11.5 * u, CREAM)
    arc_text(cv, "AUTONOMOUS - 03:00", cx, cy, 404 * u, 52 * u, 10 * u,
             AMBER, top=False)
    for sx in (-1, 1):
        cv.sparkle(cx + sx * 404 * u, cy, 22 * u, ORANGE)
    return downsample2(cv)


def main():
    img = render()
    out = os.environ.get('OUTPUT_PATH', '/output/entry.png')
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        write_png(out, img)
    except OSError:
        write_png('entry.png', img)


if __name__ == '__main__':
    main()
