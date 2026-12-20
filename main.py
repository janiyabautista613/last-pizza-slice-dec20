# SPDX-License-Identifier: MIT
"""One Image: The Last Slice of Pizza.

Pure-stdlib cartoon renderer: a supersampled scanline rasterizer draws the
polite standoff around the final slice, then encodes a 1024x1024 PNG by hand.
"""
import math, os, struct, zlib

S = 2            # supersampling factor
W = H = 1024
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)

def C(hexs):
    return tuple(int(hexs[i:i+2], 16) for i in (0, 2, 4))

def blend(px, py, col, a):
    if 0 <= px < CW and 0 <= py < CH:
        i = (py * CW + px) * 3
        if a >= 1:
            buf[i:i+3] = bytes(col)
        else:
            buf[i]   = int(buf[i]   * (1-a) + col[0]*a)
            buf[i+1] = int(buf[i+1] * (1-a) + col[1]*a)
            buf[i+2] = int(buf[i+2] * (1-a) + col[2]*a)

def poly(pts, col, a=1.0):
    pts = [(x*S, y*S) for x, y in pts]
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(CH-1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1+1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]; x2, yy2 = pts[(i+1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y-yy1) * (x2-x1) / (yy2-yy1))
        xs.sort()
        for i in range(0, len(xs)-1, 2):
            xa, xb = max(0, int(xs[i])), min(CW-1, int(xs[i+1]))
            if a >= 1:
                row = bytes(col) * (xb-xa+1)
                j = (y*CW+xa)*3
                buf[j:j+len(row)] = row
            else:
                for x in range(xa, xb+1):
                    blend(x, y, col, a)

def ellipse(cx, cy, rx, ry, col, a=1.0):
    pts = [(cx+rx*math.cos(t), cy+ry*math.sin(t))
           for t in [i*math.pi/36 for i in range(72)]]
    poly(pts, col, a)

def circle(cx, cy, r, col, a=1.0):
    ellipse(cx, cy, r, r, col, a)

def line(x1, y1, x2, y2, w, col, a=1.0):
    dx, dy = x2-x1, y2-y1
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy/L*w/2, dx/L*w/2
    poly([(x1+nx, y1+ny), (x2+nx, y2+ny), (x2-nx, y2-ny), (x1-nx, y1-ny)], col, a)
    circle(x1, y1, w/2, col, a); circle(x2, y2, w/2, col, a)

def rrect(x, y, w, h, r, col, a=1.0):
    poly([(x+r, y), (x+w-r, y), (x+w, y+r), (x+w, y+h-r), (x+w-r, y+h),
          (x+r, y+h), (x, y+h-r), (x, y+r)], col, a)
    for cx, cy in [(x+r, y+r), (x+w-r, y+r), (x+r, y+h-r), (x+w-r, y+h-r)]:
        circle(cx, cy, r, col, a)

def arc(cx, cy, r, a0, a1, w, col):
    steps = max(8, int(abs(a1-a0)*r/6))
    prev = None
    for i in range(steps+1):
        t = a0 + (a1-a0)*i/steps
        p = (cx+r*math.cos(t), cy+r*math.sin(t))
        if prev: line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p

INK = C("2b2118")

def outlined_ellipse(cx, cy, rx, ry, col, w=5):
    ellipse(cx, cy, rx+w, ry+w, INK)
    ellipse(cx, cy, rx, ry, col)

def sparkle(cx, cy, r, col):
    poly([(cx, cy-r), (cx+r*0.22, cy-r*0.22), (cx+r, cy), (cx+r*0.22, cy+r*0.22),
          (cx, cy+r), (cx-r*0.22, cy+r*0.22), (cx-r, cy), (cx-r*0.22, cy-r*0.22)], col)

def sweat(x, y, s=1.0):
    poly([(x, y-16*s), (x+10*s, y+6*s), (x-10*s, y+6*s)], C("7fd4f2"))
    circle(x, y+6*s, 10*s, C("7fd4f2"))
    circle(x-3*s, y+3*s, 3*s, C("dff6ff"))

def hand(x, y, ang, skin, flip=1):
    """A hovering hand: palm + four splayed fingers, pointing along ang."""
    ca, sa = math.cos(ang), math.sin(ang)
    def rot(dx, dy): return (x + dx*ca - dy*sa*flip, y + dx*sa + dy*ca*flip)
    for i, (off, ln) in enumerate([(-24, 46), (-8, 58), (8, 54), (24, 42)]):
        bx, by = rot(10, off); tx, ty = rot(10+ln, off*1.35)
        line(bx, by, tx, ty, 17, INK)
        line(bx, by, tx, ty, 12, skin)
    tx, ty = rot(2, 34*flip); ex, ey = rot(34, 52*flip)
    line(tx, ty, ex, ey, 17, INK); line(tx, ty, ex, ey, 12, skin)
    px, py = rot(-6, 0)
    ellipse(px, py, 34, 30, INK); ellipse(px, py, 29, 25, skin)

def face(cx, cy, r, skin, hair, style, look, mouth):
    # ears + head
    circle(cx-r, cy+6, r*0.22, INK); circle(cx-r, cy+6, r*0.17, skin)
    circle(cx+r, cy+6, r*0.22, INK); circle(cx+r, cy+6, r*0.17, skin)
    circle(cx, cy, r+5, INK); circle(cx, cy, r, skin)
    # hair
    if style == "cap":
        poly([(cx-r, cy-r*0.25)] + [(cx+r*math.cos(t), cy+r*0.92*math.sin(t))
             for t in [math.pi + i*math.pi/24 for i in range(25)]] +
             [(cx+r, cy-r*0.25)], hair)
        ellipse(cx+r*0.55, cy-r*0.42, r*0.62, r*0.16, hair)  # brim
    elif style == "bun":
        circle(cx, cy-r*0.95, r*0.38, INK); circle(cx, cy-r*0.95, r*0.33, hair)
        poly([(cx-r, cy-r*0.1)] + [(cx+r*math.cos(t), cy+r*0.95*math.sin(t))
             for t in [math.pi + i*math.pi/24 for i in range(25)]] +
             [(cx+r, cy-r*0.1)], hair)
        circle(cx-r*0.92, cy+r*0.35, r*0.30, hair)
        circle(cx+r*0.92, cy+r*0.35, r*0.30, hair)
    elif style == "mohawk":
        for i in range(7):
            t = math.pi + i*math.pi/6
            bx, by = cx+r*0.85*math.cos(t), cy+r*0.85*math.sin(t)
            poly([(bx-14, by+8), (bx+14, by+8), (cx+r*1.35*math.cos(t), cy+r*1.35*math.sin(t))], hair)
    else:  # curly grandpa sides + bald top shine
        for sx in (-1, 1):
            for i in range(4):
                circle(cx+sx*r*0.95, cy-r*0.45+i*r*0.30, r*0.24, hair)
        ellipse(cx-r*0.3, cy-r*0.62, r*0.34, r*0.13, C("ffffff"), 0.35)
    # cheeks
    ellipse(cx-r*0.58, cy+r*0.34, r*0.20, r*0.12, C("f2a18a"), 0.55)
    ellipse(cx+r*0.58, cy+r*0.34, r*0.20, r*0.12, C("f2a18a"), 0.55)
    # eyes, pupils dragged toward the slice / sideways at rivals
    for sx in (-1, 1):
        ex, ey = cx+sx*r*0.36, cy+r*0.02
        outlined_ellipse(ex, ey, r*0.20, r*0.24, C("ffffff"), 4)
        circle(ex+look[0]*r*0.10, ey+look[1]*r*0.12, r*0.095, INK)
        circle(ex+look[0]*r*0.10+3, ey+look[1]*r*0.12-3, r*0.03, C("ffffff"))
        # suspicious brow slanting down toward centre
        line(cx+sx*r*0.58, cy-r*0.34, cx+sx*r*0.16, cy-r*0.20, 9, INK)
    # nose
    arc(cx, cy+r*0.30, r*0.13, -0.4, 2.2, 5, C("c97e5a"))
    # mouths
    my = cy + r*0.58
    if mouth == "grit":      # polite smile through clenched teeth
        rrect(cx-r*0.34, my-r*0.10, r*0.68, r*0.24, 10, INK)
        rrect(cx-r*0.30, my-r*0.06, r*0.60, r*0.16, 8, C("ffffff"))
        for i in range(-2, 3):
            line(cx+i*r*0.12, my-r*0.06, cx+i*r*0.12, my+r*0.10, 3, INK)
        line(cx-r*0.30, my+r*0.02, cx+r*0.30, my+r*0.02, 3, INK)
    elif mouth == "o":       # shocked little O + drool
        outlined_ellipse(cx, my, r*0.13, r*0.17, C("7a3324"), 4)
        line(cx+r*0.10, my+r*0.12, cx+r*0.13, my+r*0.42, 6, C("9fdcf5"))
        circle(cx+r*0.13, my+r*0.46, 6, C("9fdcf5"))
    elif mouth == "smirk":   # fake-casual, definitely not reaching
        arc(cx, my-r*0.18, r*0.30, 0.25, 2.5, 7, INK)
        line(cx+r*0.28, my+r*0.02, cx+r*0.42, my-r*0.10, 7, INK)
    else:                    # wobble: trying not to cry
        pts = [(cx-r*0.32+i*r*0.16, my + (6 if i % 2 else -6)) for i in range(5)]
        for p, q in zip(pts, pts[1:]):
            line(p[0], p[1], q[0], q[1], 6, INK)

def draw():
    # ---- room: deep teal wall, warm vignette glow behind the prize ----
    for y in range(CH):
        t = y / CH
        col = (int(24+30*t), int(66+18*t), int(74+6*t))
        row = bytes(col) * CW
        buf[y*CW*3:(y+1)*CW*3] = row
    ellipse(512, 500, 470, 430, C("ffd98a"), 0.16)
    ellipse(512, 500, 340, 310, C("ffe9b0"), 0.16)
    # wall frames: a pizza portrait nobody is looking at any more
    for fx, fy in [(86, 92), (852, 92)]:
        rrect(fx, fy, 92, 92, 6, C("8a5a33")); rrect(fx+9, fy+9, 74, 74, 4, C("f7ead2"))
        circle(fx+46, fy+46, 26, C("e8a33d")); circle(fx+46, fy+46, 21, C("f6c453"))
        for dx, dy in [(-10, -8), (11, -4), (0, 12)]:
            circle(fx+46+dx, fy+46+dy, 6, C("c0392b"))
    # hanging lamp + spotlight cone onto the slice
    line(512, 0, 512, 66, 7, INK)
    poly([(452, 128), (572, 128), (540, 64), (484, 64)], C("e4572e"))
    poly([(452, 128), (572, 128), (540, 64), (484, 64)], INK, 0.0)
    ellipse(512, 130, 62, 13, C("ffb347"))
    circle(512, 134, 17, C("fff3c4"))
    poly([(462, 140), (562, 140), (800, 760), (224, 760)], C("fff0b8"), 0.20)

    # ---- the four rivals (bodies behind table) ----
    # top-left: cap guy, fake-casual smirk, eyes sliding right
    rrect(84, 372, 242, 200, 46, C("3e7cb1")); rrect(176, 348, 58, 52, 12, C("f2c49b"))
    poly([(70, 560), (110, 380), (300, 380), (330, 560)], INK, 0.0)
    face(205, 285, 92, C("f2c49b"), C("274156"), "cap", (1, 0.4), "smirk")
    sweat(112, 215, 1.1)
    # top-right: bun woman, gritted polite smile, eyes sliding left
    rrect(700, 372, 242, 200, 46, C("c94f7c")); rrect(791, 348, 58, 52, 12, C("c68642"))
    face(820, 285, 92, C("c68642"), C("3a2418"), "bun", (-1, 0.4), "grit")
    sweat(918, 205, 1.1); sweat(730, 190, 0.8)
    # centre-back kid on a chair, mohawk, shocked O, fork raised
    rrect(452, 342, 126, 140, 34, C("7fb069")); rrect(493, 322, 44, 40, 10, C("f7d7b0"))
    face(515, 268, 74, C("f7d7b0"), C("e4572e"), "mohawk", (0, 1), "o")

    # ---- table ----
    poly([(0, 1024), (0, 700), (180, 600), (844, 600), (1024, 700), (1024, 1024)], C("9c6642"))
    poly([(0, 700), (180, 600), (844, 600), (1024, 700), (1024, 742), (844, 646), (180, 646), (0, 742)], C("b57e52"))
    for i, gy in enumerate([800, 880, 960]):
        line(30, gy, 994, gy-26, 5, C("7d4f2c"), 0.6)
    ellipse(512, 790, 400, 118, C("000000"), 0.18)   # box shadow

    # ---- open pizza box, grease ghosts of slices past ----
    poly([(212, 640), (812, 640), (884, 880), (140, 880)], C("d9a066"))
    poly([(212, 640), (812, 640), (884, 880), (140, 880)], INK, 0.0)
    poly([(238, 662), (786, 662), (842, 856), (182, 856)], C("eec27f"))
    for gx, gy, gr in [(330, 730, 62), (690, 725, 58), (512, 828, 66), (300, 820, 44), (724, 822, 46)]:
        ellipse(gx, gy, gr, gr*0.42, C("d99b4e"), 0.55)
    # faint outlines where the other slices used to live
    for ang in (200, 245, 295, 340):
        t = math.radians(ang)
        x2, y2 = 512+250*math.cos(t), 758+92*math.sin(t)
        line(512, 758, x2, y2, 4, C("c98d4b"), 0.8)

    # ---- THE slice: huge, glowing, guarded like treasure ----
    ellipse(512, 738, 205, 118, C("fff3b0"), 0.55)
    # wedge: tip down, crust arc across the top
    tip = (512, 868)
    arc_pts = [(512+158*math.cos(math.radians(a)), 648+64*math.sin(math.radians(a)))
               for a in range(180, 361, 6)]
    poly([tip] + arc_pts, INK)
    arc_pts2 = [(512+147*math.cos(math.radians(a)), 648+57*math.sin(math.radians(a)))
                for a in range(180, 361, 6)]
    poly([(512, 852)] + arc_pts2, C("f6c453"))
    # sauce peeking at the edges + cheese drips
    for dx, dy, dr in [(-92, 668, 15), (96, 672, 14), (-40, 634, 12), (46, 632, 12)]:
        circle(512+dx, dy, dr, C("d64533"))
    for dx, ln in [(-112, 42), (-58, 60), (62, 54), (114, 38)]:
        x = 512+dx; y = 648 - 50*math.sqrt(max(0, 1-(dx/147)**2))
        line(x, y+8, x, y+ln, 17, C("f9d976")); circle(x, y+ln, 10, C("f9d976"))
    # one heroic cheese strand stretching toward the kid's fork
    line(512, 660, 618, 470, 7, C("f9d976"), 0.9)
    line(520, 666, 622, 478, 4, C("ffe9a8"), 0.9)
    # pepperoni + basil
    for dx, dy, dr in [(-62, 686, 23), (66, 690, 23), (0, 742, 24), (-24, 646, 18), (36, 650, 17), (0, 800, 15)]:
        circle(512+dx, dy, dr+4, C("8e2f22")); circle(512+dx, dy, dr, C("c0392b"))
        circle(512+dx-dr*0.3, dy-dr*0.3, dr*0.28, C("e06a55"))
    for dx, dy in [(-102, 714), (104, 720), (-6, 690), (44, 776), (-40, 772)]:
        ellipse(512+dx, dy, 17, 10, C("3e8914"))
    # crust
    crust = [(512+158*math.cos(math.radians(a)), 648+64*math.sin(math.radians(a)))
             for a in range(180, 361, 6)]
    crust_in = [(512+128*math.cos(math.radians(a)), 650+46*math.sin(math.radians(a)))
                for a in range(360, 179, -6)]
    poly(crust + crust_in, C("d98a3d"))
    for a in range(195, 351, 18):
        t = math.radians(a)
        circle(512+143*math.cos(t), 649+55*math.sin(t), 6, C("b96f28"))
    sparkle(330, 612, 30, C("fff3b0")); sparkle(700, 600, 36, C("fff3b0"))
    sparkle(640, 668, 20, C("ffffff")); sparkle(386, 676, 18, C("ffffff"))

    # velvet rope in front of the box: museum rules now
    for px in (196, 828):
        line(px, 884, px, 972, 13, C("8a6d1f")); circle(px, 878, 17, C("e9c46a"))
        ellipse(px, 976, 34, 10, C("8a6d1f"))
    rope = [(196+632*i/40, 892 + 52*math.sin(math.pi*i/40)) for i in range(41)]
    for p, q in zip(rope, rope[1:]):
        line(p[0], p[1], q[0], q[1], 15, C("a4133c"))
    for p, q in zip(rope, rope[1:]):
        line(p[0], p[1]-3, q[0], q[1]-3, 5, C("d64560"))

    # ---- arms + hovering hands, all frozen inches away ----
    # empty crumb plates: proof everyone already ate, and wants more
    for px, py in [(238, 586), (786, 586)]:
        ellipse(px, py, 74, 24, C("e8e2d4")); ellipse(px, py, 56, 16, C("f7f2e6"))
        for dx, dy in [(-24, -3), (6, 4), (28, -4)]:
            circle(px+dx, py+dy, 4, C("c98d4b"))
    # shirt details so torsos read as clothes, not blocks
    arc(205, 392, 34, 0.15, 2.99, 10, C("2c5d84"))
    arc(820, 392, 34, 0.15, 2.99, 10, C("a03a5f"))
    rrect(150, 470, 52, 44, 8, C("2c5d84"))
    # cap guy: fake-casual reach from the left, whistling innocence
    line(298, 478, 262, 662, 60, C("3e7cb1")); line(262, 662, 284, 702, 42, C("f2c49b"))
    hand(292, 708, math.radians(18), C("f2c49b"))
    # bun woman: hovering hand from the right, fork in the other
    line(726, 478, 764, 660, 60, C("c94f7c")); line(764, 660, 740, 700, 42, C("c68642"))
    hand(730, 706, math.radians(162), C("c68642"), flip=-1)
    # kid: fork raised like a tiny trident
    line(566, 400, 606, 458, 40, C("7fb069")); line(606, 458, 628, 490, 34, C("f7d7b0"))
    hand(632, 492, math.radians(115), C("f7d7b0"))
    line(640, 486, 622, 420, 9, C("cfd8dc"))
    for fx in (-12, 0, 12):
        line(622+fx, 420, 622+fx, 388, 6, C("cfd8dc"))
    line(610, 420, 634, 420, 7, C("cfd8dc"))
    # grandpa bottom-left corner, wobbling, napkin bib, knife+fork ready
    poly([(0, 1024), (0, 830), (150, 790), (238, 1024)], C("5e548e"))
    face(118, 742, 78, C("e8b48c"), C("e8e8e8"), "grandpa", (1, -0.2), "wobble")
    poly([(82, 828), (154, 828), (146, 922), (90, 922)], C("ffffff"))
    line(82, 828, 154, 828, 6, INK)
    sweat(196, 668, 0.9)
    # dog bottom-right: only the nose and ears made it to the table
    ellipse(918, 1006, 130, 92, C("a9744f"))
    poly([(838, 952), (884, 852), (918, 962)], C("7d5233"))
    poly([(998, 952), (972, 852), (936, 962)], C("7d5233"))
    ellipse(918, 968, 58, 42, C("c99b72"))
    ellipse(918, 944, 30, 21, C("2b2118"))
    circle(908, 937, 8, C("ffffff"), 0.7)
    for sx in (-1, 1):   # pleading eyes above the table edge
        outlined_ellipse(918+sx*62, 912, 21, 25, C("ffffff"), 4)
        circle(918+sx*62-7, 904, 10, INK); circle(918+sx*62-4, 900, 3, C("ffffff"))
        line(918+sx*86, 872, 918+sx*40, 884, 8, C("5d3d24"))
    line(918, 986, 918, 1010, 6, INK)
    arc(896, 1002, 22, 0.2, 2.6, 6, INK); arc(940, 1002, 22, 0.5, 2.9, 6, INK)
    # drool string from the dog, because of course
    line(946, 1006, 950, 1052, 6, C("9fdcf5"))

    # tension marks around the frozen hands
    for hx, hy in [(292, 708), (730, 706), (632, 492)]:
        for a in range(0, 360, 60):
            t = math.radians(a)
            line(hx+92*math.cos(t), hy+92*math.sin(t),
                 hx+110*math.cos(t), hy+110*math.sin(t), 5, C("ffffff"), 0.75)

def encode_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y*S+dy)*CW + x*S) * 3
                for dx in range(S):
                    i = base + dx*3
                    r += buf[i]; g += buf[i+1]; b += buf[i+2]
            n = S*S
            raw += bytes((r//n, g//n, b//n))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag+data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))

def main():
    draw()
    png = encode_png()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    with open(out, "wb") as f:
        f.write(png)
    print(f"wrote {out}: {W}x{H}, {len(png)} bytes")

if __name__ == "__main__":
    main()
