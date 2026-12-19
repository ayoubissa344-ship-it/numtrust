"""Draw the README banner and pipeline diagram as PNG (reproducible: python assets/make_assets.py)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
FONT = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
S = 2  # supersampling factor

NAVY, NAVY2 = (11, 18, 36), (17, 28, 58)
INK, MUTE, LINE = (226, 232, 240), (148, 163, 184), (51, 65, 95)
BLUE, GREEN, AMBER, VIOLET, RED, GREY = (37, 99, 235), (22, 163, 74), (217, 119, 6), (124, 58, 237), (220, 38, 38), (100, 116, 139)


def font(weight, size):
    return ImageFont.truetype(FONT.format(weight), int(size * S))


def canvas(w, h, top=NAVY, bottom=NAVY2):
    img = Image.new("RGB", (w * S, h * S), top)
    px = ImageDraw.Draw(img)
    for y in range(h * S):  # vertical gradient
        t = y / (h * S)
        px.line([(0, y), (w * S, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return img, ImageDraw.Draw(img)


def rr(d, box, r, fill=None, outline=None, width=2):
    d.rounded_rectangle([v * S for v in box], radius=r * S, fill=fill, outline=outline, width=width * S)


def text(d, xy, s, f, fill, anchor="la"):
    d.text((xy[0] * S, xy[1] * S), s, font=f, fill=fill, anchor=anchor)


def arrow(d, a, b, color=MUTE, w=3):
    d.line([(a[0] * S, a[1] * S), ((b[0] - 10) * S, b[1] * S)], fill=color, width=w * S)
    x, y = b
    d.polygon([(x * S, y * S), ((x - 14) * S, (y - 8) * S), ((x - 14) * S, (y + 8) * S)], fill=color)


def save(img, name, w, h):
    img.resize((w, h), Image.LANCZOS).save(OUT / name, optimize=True)


def banner():
    """Wordmark on the left; on the right a certificate: a curve, its tolerance band and enclosure leaves."""
    W, H = 1600, 400
    img, d = canvas(W, H, top=(10, 16, 32), bottom=(14, 22, 44))
    img = img.convert("RGBA")
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    o = ImageDraw.Draw(over)
    # plot area
    x0, x1, y0, y1 = 860, 1500, 70, 330
    f = lambda t: 0.50 + 0.30 * (t - 0.5) * (1 - 0) + 0.34 * ((t - 0.5) ** 3) * 8 - 0.26 * (t - 0.62) ** 2 * 3
    lo_t, hi_t = 0.0, 1.0
    grid = [f(i / 400) for i in range(401)]
    vmin, vmax = min(grid), max(grid)
    pad = 0.22 * (vmax - vmin)
    fy = lambda v: y1 - (v - (vmin - pad)) / ((vmax + pad) - (vmin - pad)) * (y1 - y0)
    f0 = f(0.5)
    # leaves: adaptive split, enclosure = local range plus slack proportional to width
    import math
    leaves = []

    def split(a, b, depth):
        ts = [a + (b - a) * i / 12 for i in range(13)]
        vals = [f(t) for t in ts]
        slope = max(abs(vals[i + 1] - vals[i]) for i in range(12)) * 12
        if (depth < 6 and (b - a) * slope > 0.075) or depth < 3:
            m = (a + b) / 2
            split(a, m, depth + 1); split(m, b, depth + 1)
        else:
            slack = 0.045 + 0.35 * (b - a)
            leaves.append((a, b, min(vals) - slack, max(vals) + slack, depth))
    split(lo_t, hi_t, 0)
    top = max(l[3] for l in leaves) + 0.04
    bot = min(l[2] for l in leaves) - 0.04
    for yy in (fy(top), fy(bot)):
        o.line([(x0 * S, yy * S), (x1 * S, yy * S)], fill=(34, 197, 94, 170), width=2 * S)
    for a, b, vlo, vhi, dep in leaves:
        shade = 0.45 + 0.1 * min(dep, 5)
        box_ = [(x0 + a * (x1 - x0)) * S, fy(vhi) * S, (x0 + b * (x1 - x0)) * S, fy(vlo) * S]
        o.rectangle(box_, fill=(37, 99, 235, int(255 * 0.20 * shade * 2)), outline=(147, 197, 253, 160), width=S)
    pts = [((x0 + t * (x1 - x0)) * S, fy(f(t)) * S) for t in [i / 240 for i in range(241)]]
    o.line(pts, fill=(241, 245, 249, 255), width=3 * S, joint="curve")
    cx = (x0 + 0.5 * (x1 - x0)) * S
    o.ellipse([cx - 6 * S, fy(f0) * S - 6 * S, cx + 6 * S, fy(f0) * S + 6 * S], fill=(255, 255, 255, 255))
    img = Image.alpha_composite(img, over)
    d = ImageDraw.Draw(img)
    # wordmark
    text(d, (100, 84), "numtrust", font("Bold", 92), (255, 255, 255))
    text(d, (104, 196), "Beyond Numerical Accuracy", font("SemiBold", 30), (147, 197, 253))
    d.line([(104 * S, 252 * S), (204 * S, 252 * S)], fill=(37, 99, 235), width=4 * S)
    text(d, (104, 276), "Certify that a computed value can be trusted:", font("Regular", 21), (148, 163, 184))
    text(d, (104, 308), "a proof, a witness, or an honest abstention.", font("Regular", 21), (148, 163, 184))
    img = img.convert("RGB")
    save(img, "banner.png", 2400, int(H * 2400 / W))


def card(d, x, y, w, h, title, lines, accent=None):
    rr(d, (x, y, x + w, y + h), 12, fill=(20, 30, 58), outline=LINE, width=2)
    if accent:
        rr(d, (x, y + 14, x + 7, y + h - 14), 3, fill=accent)
    tx = x + (30 if accent else 26)
    text(d, (tx, y + 24), title, font("SemiBold", 22), (241, 245, 249))
    for i, s_ in enumerate(lines):
        text(d, (tx, y + 62 + i * 25), s_, font("Regular", 16), MUTE)


def pipeline():
    W, H = 1600, 400
    img, d = canvas(W, H, top=(10, 16, 32), bottom=(14, 22, 44))
    card(d, 50, 130, 290, 140, "Specification", ["f(x), box, x\u2080", "claim: y, \u03c4, \u03c3, invariants"])
    card(d, 440, 110, 330, 180, "Certify", ["bisection of the box", "natural, mean-value and monotone", "enclosures, exact rationals"])
    outs = [("CERTIFIED", "all axes true, certificate", GREEN, 40), ("REFUTED", "an axis is false, exact witness", RED, 150), ("UNKNOWN", "budget exhausted, abstains", AMBER, 260)]
    for name, sub, col, y in outs:
        card(d, 880, y, 320, 100, name, [sub], accent=col)
        arrow(d, (770, 200), (880, y + 50), color=(100, 116, 139), w=2)
    arrow(d, (340, 200), (440, 200), color=(100, 116, 139), w=2)
    rr(d, (1290, 40, 1560, 140), 12, fill=(20, 30, 58), outline=LINE, width=2)
    text(d, (1316, 62), "Replay, no search", font("SemiBold", 21), (241, 245, 249))
    text(d, (1316, 100), "native checker", font("Regular", 16), MUTE)
    rr(d, (1290, 160, 1560, 260), 12, fill=(20, 30, 58), outline=LINE, width=2)
    rr(d, (1290, 174, 1297, 246), 3, fill=VIOLET)
    text(d, (1316, 182), "Independent replay", font("SemiBold", 21), (241, 245, 249))
    text(d, (1316, 220), "mpmath.iv, different kernel", font("Regular", 16), MUTE)
    arrow(d, (1200, 90), (1290, 90), color=GREEN, w=2)
    d.line([(1245 * S, 90 * S), (1245 * S, 210 * S)], fill=(34, 197, 94), width=2 * S)
    arrow(d, (1245, 210), (1290, 210), color=(34, 197, 94), w=2)
    save(img, "pipeline.png", 2400, int(H * 2400 / W))


if __name__ == "__main__":
    banner()
    pipeline()
