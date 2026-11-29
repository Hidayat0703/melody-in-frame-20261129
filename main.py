#!/usr/bin/env python3
"""Melody in Frame — SYMPHONY Prelude entry.

Renders one framed image of my "Your Melody" section: the eight notes
derived on-chain from my wallet's Prelude registration, with the
Melody No. (my Prelude Pass number) shown large and legible.

The melody is a public, deterministic function of the wallet address
(the SYMPHONY Open Score recipe, locked 2026-11-22):
  h = keccak-256 of the 20 raw address bytes
  note i = SCALE[h[i] mod 10], SCALE = C-major pentatonic, two octaves
  note i lasts 0.5 beat if h[8+i] is even, else 1 beat (1 beat = 0.45 s)
For this wallet the recipe and the registry agree on:
  wallet  0xE5C77F3e1be4f1Faee9407d299271A1A41a208ab
  notes   A4 E4 C4 E5 G5 G5 D5 C4   beats 1, 1/2, 1/2, 1, 1, 1, 1/2, 1
  Melody No. 723 (Prelude Pass tokenId, PreludeRegistry on BNB Chain)

Pure standard library: the picture is rasterised here and written as a
PNG with zlib/struct. Run:  python3 main.py
Output: $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png),
1024x1024, deterministic — two runs write identical bytes.
"""

import os
import struct
import zlib
from binascii import crc32

from fontdata import FONTS, glyph_bitmap

# ---------------------------------------------------------------- data
WALLET = "0xE5C77F3e1be4f1Faee9407d299271A1A41a208ab"
MELODY_NO = 723
# (name, diatonic index with C4 = 0, beats) — index drives staff height
NOTES = [
    ("A4", 5, 1.0),
    ("E4", 2, 0.5),
    ("C4", 0, 0.5),
    ("E5", 9, 1.0),
    ("G5", 11, 1.0),
    ("G5", 11, 1.0),
    ("D5", 8, 0.5),
    ("C4", 0, 1.0),
]

# ---------------------------------------------------------------- palette
INK_TOP = (20, 26, 46)
INK_BOT = (10, 13, 24)
PANEL = (23, 29, 49)
PANEL_EDGE = (44, 53, 82)
CHIP = (24, 30, 52)
CREAM = (243, 234, 216)
GOLD = (201, 162, 39)
GOLD_SOFT = (176, 148, 74)
MUTED = (154, 163, 178)
FAINT = (120, 130, 152)
STAFF_LINE = (96, 106, 134)

SS = 2                      # supersampling factor
W = H = 1024                # final size
CW, CH = W * SS, H * SS     # canvas size


class Canvas:
    def __init__(self):
        self.buf = bytearray(CW * CH * 3)

    def _idx(self, x, y):
        return (y * CW + x) * 3

    def blend_px(self, x, y, color, alpha):
        if 0 <= x < CW and 0 <= y < CH:
            i = self._idx(x, y)
            if alpha >= 1.0:
                self.buf[i:i + 3] = bytes(color)
            elif alpha > 0.0:
                b = self.buf
                b[i] = int(b[i] * (1 - alpha) + color[0] * alpha)
                b[i + 1] = int(b[i + 1] * (1 - alpha) + color[1] * alpha)
                b[i + 2] = int(b[i + 2] * (1 - alpha) + color[2] * alpha)

    def fill_all_gradient(self, top, bot):
        for yy in range(CH):
            t = yy / (CH - 1)
            c = bytes((int(top[0] + (bot[0] - top[0]) * t),
                       int(top[1] + (bot[1] - top[1]) * t),
                       int(top[2] + (bot[2] - top[2]) * t)))
            row = c * CW
            i = yy * CW * 3
            self.buf[i:i + CW * 3] = row

    def rect(self, x, y, w, h, color, alpha=1.0):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        for yy in range(max(0, y0), min(CH, y1)):
            for xx in range(max(0, x0), min(CW, x1)):
                self.blend_px(xx, yy, color, alpha)

    def rounded_rect(self, x, y, w, h, r, color, alpha=1.0, outline=0.0):
        x0, y0 = int((x - 2) * SS), int((y - 2) * SS)
        x1, y1 = int((x + w + 2) * SS), int((y + h + 2) * SS)
        cx0, cy0, cx1, cy1 = x + r, y + r, x + w - r, y + h - r
        for yy in range(max(0, y0), min(CH, y1)):
            fy = (yy + 0.5) / SS
            qy = min(max(fy, cy0), cy1)
            dyy = fy - qy
            rem = r * r - dyy * dyy
            if rem < 0:
                continue
            span = rem ** 0.5
            xa = int((cx0 - span) * SS); xb = int((cx1 + span) * SS)
            if outline:
                # draw only the two edge runs of this row
                for xx in range(max(0, xa), min(CW, xb)):
                    fx = (xx + 0.5) / SS
                    qx = min(max(fx, cx0), cx1)
                    d = ((fx - qx) ** 2 + dyy * dyy) ** 0.5
                    if abs(d - r) <= outline / 2:
                        self.blend_px(xx, yy, color, alpha)
            else:
                for xx in range(max(0, xa), min(CW, xb)):
                    self.blend_px(xx, yy, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        y0 = int(min(ys) * SS); y1 = int(max(ys) * SS)
        n = len(pts)
        for yy in range(max(0, y0), min(CH, y1)):
            fy = (yy + 0.5) / SS
            nodes = []
            for i in range(n):
                ax, ay = pts[i]; bx, by = pts[(i + 1) % n]
                if (ay <= fy < by) or (by <= fy < ay):
                    nodes.append(ax + (fy - ay) / (by - ay) * (bx - ax))
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                xa = int(nodes[k] * SS); xb = int(nodes[k + 1] * SS)
                for xx in range(max(0, xa), min(CW, xb)):
                    self.blend_px(xx, yy, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=1.0):
        import math
        if rot == 0.0:
            y0 = int((cy - ry) * SS); y1 = int((cy + ry) * SS)
            for yy in range(max(0, y0), min(CH, y1)):
                fy = (yy + 0.5) / SS - cy
                rem = 1.0 - (fy / ry) ** 2
                if rem < 0:
                    continue
                span = rx * rem ** 0.5
                xa = int((cx - span) * SS); xb = int((cx + span) * SS)
                for xx in range(max(0, xa), min(CW, xb)):
                    self.blend_px(xx, yy, color, alpha)
            return
        cr, sr = math.cos(rot), math.sin(rot)
        x0 = int((cx - rx - 2) * SS); x1 = int((cx + rx + 2) * SS)
        y0 = int((cy - ry - 2) * SS); y1 = int((cy + ry + 2) * SS)
        for yy in range(max(0, y0), min(CH, y1)):
            fy = (yy + 0.5) / SS - cy
            for xx in range(max(0, x0), min(CW, x1)):
                fx = (xx + 0.5) / SS - cx
                u = fx * cr + fy * sr
                v = -fx * sr + fy * cr
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                    self.blend_px(xx, yy, color, alpha)

    def line(self, x1, y1, x2, y2, wdt, color, alpha=1.0):
        hw = wdt / 2
        x0 = int((min(x1, x2) - hw - 2) * SS); x1b = int((max(x1, x2) + hw + 2) * SS)
        y0 = int((min(y1, y2) - hw - 2) * SS); y1b = int((max(y1, y2) + hw + 2) * SS)
        dx, dy = x2 - x1, y2 - y1
        seg2 = dx * dx + dy * dy
        for yy in range(max(0, y0), min(CH, y1b)):
            fy = (yy + 0.5) / SS
            for xx in range(max(0, x0), min(CW, x1b)):
                fx = (xx + 0.5) / SS
                if seg2 == 0:
                    t = 0.0
                else:
                    t = max(0.0, min(1.0, ((fx - x1) * dx + (fy - y1) * dy) / seg2))
                px, py = x1 + t * dx, y1 + t * dy
                if (fx - px) ** 2 + (fy - py) ** 2 <= hw * hw:
                    self.blend_px(xx, yy, color, alpha)

    # ------------------------------------------------------------ text
    def text_width(self, font, text, size, tracking=0.0):
        s = size / font["em"]
        total = sum(font["glyphs"].get(ch, font["glyphs"][" "])["adv"] * s for ch in text)
        return total + tracking * max(0, len(text) - 1)

    def draw_text(self, font_name, x, y_base, size, color, text,
                  tracking=0.0, align="left", alpha=1.0):
        font = FONTS[font_name]
        s = size / font["em"]
        wtot = self.text_width(font, text, size, tracking)
        if align == "center":
            x = x - wtot / 2
        elif align == "right":
            x = x - wtot
        asc_top = y_base - font["asc"] * s
        pen = x
        for ch in text:
            g, raw = glyph_bitmap(font, ch)
            if g is None:
                g = font["glyphs"][" "]
            if raw is not None and g["w"]:
                self._blit_glyph(raw, g, pen + g["x0"] * s, asc_top + g["y0"] * s, s, color, alpha)
            pen += g["adv"] * s + tracking
        return pen

    def _blit_glyph(self, raw, g, dx, dy, s, color, alpha):
        gw, gh = g["w"], g["h"]
        # destination box on the supersampled canvas
        X0 = dx * SS; Y0 = dy * SS
        X1 = (dx + gw * s) * SS; Y1 = (dy + gh * s) * SS
        ix0, iy0 = int(X0), int(Y0)
        ix1, iy1 = int(X1 + 0.999), int(Y1 + 0.999)
        for yy in range(max(0, iy0), min(CH, iy1)):
            # source row (bilinear)
            v = ((yy + 0.5) - Y0) / max(1e-9, (Y1 - Y0)) * gh - 0.5
            v0 = int(v); fv = v - v0
            for xx in range(max(0, ix0), min(CW, ix1)):
                u = ((xx + 0.5) - X0) / max(1e-9, (X1 - X0)) * gw - 0.5
                u0 = int(u); fu = u - u0
                acc = 0.0
                for oy in (0, 1):
                    sy = min(gh - 1, max(0, v0 + oy))
                    wy = (1 - fv) if oy == 0 else fv
                    base = sy * gw
                    for ox in (0, 1):
                        sx = min(gw - 1, max(0, u0 + ox))
                        wx = (1 - fu) if ox == 0 else fu
                        acc += raw[base + sx] * wx * wy
                a = acc / 255.0 * alpha
                if a > 0.004:
                    self.blend_px(xx, yy, color, a)

    def downsample_png(self):
        out = bytearray(W * H * 3)
        for yy in range(H):
            for xx in range(W):
                i = ((yy * SS) * CW + xx * SS) * 3
                o = (yy * W + xx) * 3
                for c in range(3):
                    tot = (self.buf[i + c] + self.buf[i + 3 + c] +
                           self.buf[i + CW * 3 + c] + self.buf[i + CW * 3 + 3 + c])
                    out[o + c] = tot // 4
        return bytes(out)


def png_bytes(rgb, w, h):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------------------------------------------------------- scene
def build():
    cv = Canvas()
    cv.fill_all_gradient(INK_TOP, INK_BOT)

    # soft glow behind the staff panel
    cv.ellipse(512, 475, 480, 190, (38, 46, 74), alpha=0.38)

    # double gold frame
    cv.rounded_rect(26, 26, W - 52, H - 52, 18, GOLD, outline=3.0)
    cv.rounded_rect(37, 37, W - 74, H - 74, 13, GOLD_SOFT, outline=1.2, alpha=0.8)

    # header
    cv.draw_text("SANSB", 512, 108, 31, GOLD, "S Y M P H O N Y", align="center")
    cv.draw_text("SANS", 512, 138, 20, MUTED, "RHAPSODY No. 1  ·  SEASON 1", align="center")
    cv.line(362, 152, 662, 152, 1.4, GOLD_SOFT, alpha=0.9)

    # title
    cv.draw_text("SERIFB", 512, 248, 96, CREAM, "Your Melody", align="center")

    # melody number badge
    bx, by, bw, bh = 262, 270, 500, 74
    cv.rounded_rect(bx, by, bw, bh, 37, (18, 22, 40), alpha=1.0)
    cv.rounded_rect(bx, by, bw, bh, 37, GOLD, outline=2.2)
    label = "Melody No. "
    lw = cv.text_width(FONTS["SERIFB"], label, 50)
    nw = cv.text_width(FONTS["SERIFB"], str(MELODY_NO), 50)
    startx = 512 - (lw + nw) / 2
    cv.draw_text("SERIFB", startx, by + 52, 50, CREAM, label)
    cv.draw_text("SERIFB", startx + lw, by + 52, 50, GOLD, str(MELODY_NO))

    # ------------------------------------------------ staff panel
    px, py, pw, ph = 64, 366, 896, 238
    cv.rounded_rect(px, py, pw, ph, 16, PANEL)
    cv.rounded_rect(px, py, pw, ph, 16, PANEL_EDGE, outline=1.6)

    staff_x0, staff_x1 = 108, 916
    step = 13.0                       # one diatonic step, px
    top_line_y = 408.0                # F5 (index 10)

    def note_y(idx):
        return top_line_y + (10 - idx) * step

    for k in range(5):                # staff lines: indices 2,4,6,8,10
        y = note_y(2 + 2 * k)
        cv.line(staff_x0, y, staff_x1, y, 1.6, STAFF_LINE)
    cv.line(staff_x0, note_y(10), staff_x0, note_y(2), 2.6, GOLD_SOFT)  # opening barline

    xs = [168 + i * 102 for i in range(8)]
    heads = []
    for (name, idx, beats), x in zip(NOTES, xs):
        y = note_y(idx)
        heads.append((x, y, idx, beats))
        if idx <= 0:                  # ledger line for C4
            cv.line(x - 24, y, x + 24, y, 1.6, STAFF_LINE)
        if idx >= 12:                 # (not needed for this melody)
            cv.line(x - 24, note_y(12), x + 24, note_y(12), 1.6, STAFF_LINE)

    # stems; the beamed eighth pair (notes 2 and 3) shares one beam, so
    # their stems are cut to a gently sloped beam line instead of a
    # fixed length
    stem_len = 76
    beam_top1 = heads[1][1] - 84            # beam height at note 2's stem
    beam_top2 = heads[1][1] - 74            # slight rise toward note 3
    for j, (x, y, idx, beats) in enumerate(heads):
        up = idx < 6
        sx = x + 13.5 if up else x - 13.5
        if j == 1:
            sy2 = beam_top1
        elif j == 2:
            sy2 = beam_top2
        else:
            sy2 = y - stem_len if up else y + stem_len
        cv.line(sx, y, sx, sy2, 3.4, CREAM)
        heads[j] = (x, y, idx, beats, sx, sy2, up)
    # beam: one filled quad along the two stem tops
    (_, _, _, _, bsx1, bsy1, _), (_, _, _, _, bsx2, bsy2, _) = heads[1], heads[2]
    cv.polygon([(bsx1 - 1.7, bsy1), (bsx2 + 1.7, bsy2),
                (bsx2 + 1.7, bsy2 + 11), (bsx1 - 1.7, bsy1 + 11)], CREAM)
    # flag on the lone down-stem eighth note (note 7, D5): a filled
    # curved pennant hanging from the stem's lower end
    fx, fy = heads[6][4], heads[6][5]
    flag = [(fx, fy), (fx + 3, fy - 30), (fx + 8, fy - 40),
            (fx + 17, fy - 44), (fx + 19, fy - 34), (fx + 14, fy - 24),
            (fx + 7, fy - 16), (fx + 3, fy - 6), (fx, fy - 2)]
    cv.polygon(flag, CREAM)

    # note heads on top of stems, then names under the staff
    for (name, idx, beats), (x, y, _i, _b, _sx, _sy, _up) in zip(NOTES, heads):
        cv.ellipse(x, y, 15.5, 10.5, CREAM, rot=-0.32)
        cv.draw_text("SANSB", x, py + ph - 16, 27, CREAM, name, align="center")

    # ------------------------------------------------ note chips
    chip_y, chip_h, chip_w, gap = 640, 118, 100, 8
    x_start = (W - (8 * chip_w + 7 * gap)) / 2
    for i, (name, idx, beats) in enumerate(NOTES):
        cx = x_start + i * (chip_w + gap)
        cv.rounded_rect(cx, chip_y, chip_w, chip_h, 12, CHIP)
        cv.rounded_rect(cx, chip_y, chip_w, chip_h, 12, PANEL_EDGE, outline=1.2)
        cv.draw_text("SANSB", cx + chip_w / 2, chip_y + 34, 19, GOLD,
                     str(i + 1), align="center")
        cv.draw_text("SANSB", cx + chip_w / 2, chip_y + 76, 38, CREAM,
                     name, align="center")
        dur = "1 beat" if beats == 1.0 else "\u00bd beat"
        cv.draw_text("SANS", cx + chip_w / 2, chip_y + 103, 19, MUTED,
                     dur, align="center")

    # ------------------------------------------------ annotation
    cv.draw_text("SANS", 512, 812, 24, (185, 194, 212),
                 "Eight notes derived on-chain from Prelude Pass No. 723 — one melody per wallet.",
                 align="center")
    cv.draw_text("SANS", 512, 848, 22, FAINT,
                 "Registered on BNB Chain  ·  C-major pentatonic  ·  Tempo: 1 beat = 0.45 s",
                 align="center")

    # ------------------------------------------------ footer
    cv.line(212, 892, 812, 892, 1.2, GOLD_SOFT, alpha=0.8)
    cv.draw_text("SANSB", 512, 934, 22, GOLD,
                 "SYMPHONY ($OPUS) — RHAPSODY No. 1", align="center")
    cv.draw_text("SANS", 512, 968, 20, MUTED,
                 "Prelude Pass No. 723  ·  symphony-opus.pages.dev", align="center")

    return png_bytes(cv.downsample_png(), W, H)


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    data = build()
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (path, len(data)))


if __name__ == "__main__":
    main()
