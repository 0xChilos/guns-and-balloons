"""Mechanical and gothic ornaments of the title logo, drawn as lit height fields.

Each function paints one part into a raster.Layer: a dark rim first (so overlapping parts of one
layer stay separate, as a pixel artist would outline them), then the part's material with light from
the upper left. Shapes are built from analytic masks in design units; heights are in texels, so a
bevel reads as one or two texels at any candidate resolution.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from . import raster

# Material ids (see materials.py).
IVORY, BRASS, BRONZE, IRON, BONE, GLASS, BLOOD, BACKING, RIM = range(1, 10)

METAL = dict(ambient=0.05, diffuse=0.76, spec=0.42, shininess=20.0)


def coarse(c):
    """True when a part is drawn on the coarse ornament grid (fewer, bigger texels): then it is shaded
    flat (lit edge / face / shadow edge) and its small details are left out, so it survives the
    pixelation instead of turning to noise."""
    return getattr(c, 'coarse', False)


def _polar(box, cx, cy):
    xx, yy = box.grid()
    dx, dy = xx - cx, yy - cy
    return dx, dy, np.hypot(dx, dy), np.arctan2(dy, dx)


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def shade(c, parts, mask_shape, light_kw=METAL, ao=0.55, noise=None):
    """Height field from (mask, base_texels, bevel_texels, profile) parts, lit. Returns (union, inten)."""
    h = np.zeros(mask_shape, np.float32)
    union = np.zeros(mask_shape, bool)
    for mask, base, bev, prof in parts:
        if mask is None or not mask.any():
            continue
        hp = base * c.ss + raster.bevel(mask, bev * c.ss, prof)
        h = np.where(mask, np.maximum(h, hp), h)
        union |= mask
    inten = raster.light(h, **light_kw)
    if ao:
        inten *= raster.cavity(h, 1.2 * c.ss, ao)
    if noise is not None:
        inten += noise
    return union, np.clip(inten, 0, 1)


def paint_with_rim(layer, box, mask, mat, inten, rim_texels=0.75):
    """Paints a part with a dark rim around it (separates it from parts of the same layer behind)."""
    c = layer.c
    if rim_texels > 0:
        r = max(1, int(round(rim_texels * c.ss)))
        rim = ndimage.binary_dilation(mask, iterations=r) & ~mask
        layer.paint(box, rim, RIM, 0.0)
    layer.paint(box, mask, mat, inten)


# --- Gears -------------------------------------------------------------------------------------------

def gear_masks(box, g):
    """Masks of a gear's parts: rim with teeth, spokes or web, hub, and the dark axle hole."""
    cx, cy = g['centre']
    dx, dy, r, th = _polar(box, cx, cy)
    th = th - np.radians(g.get('phase', 0.0))
    n = g['teeth']
    r_tip, r_root = g['r'], g['r'] - g.get('tooth_depth', g['r'] * 0.17)
    r_rim = r_root - g.get('rim', g['r'] * 0.19)
    pitch = 2 * np.pi / n
    local = _wrap(th - pitch * np.round(th / pitch))  # angle to the nearest tooth centre
    t = np.clip((r - r_root) / max(r_tip - r_root, 1e-3), 0, 1)
    half = (0.31 * (1 - t) + 0.20 * t) * (2 * np.pi * r_root / n)
    teeth = (r >= r_root - 0.5) & (r <= r_tip) & (np.abs(local) * r <= half)
    rim = (r <= r_root) & (r >= r_rim)
    style = g.get('style', 'spokes')
    r_hub = g.get('hub', g['r'] * 0.30)
    hub = r <= r_hub
    inner = None
    if style == 'spokes':
        k = g.get('spokes', 6)
        w = g.get('spoke_w', g['r'] * 0.16)
        bend = g.get('bend', 0.0)
        tt = np.clip((r - r_hub) / max(r_rim - r_hub, 1e-3), 0, 1)
        ang = th - bend * np.sin(np.pi * tt)
        sp = 2 * np.pi / k
        loc = _wrap(ang - sp * np.round(ang / sp) - np.radians(g.get('spoke_phase', 0.0)))
        taper = w * (1.15 - 0.35 * tt)
        inner = (np.abs(loc) * r <= taper / 2) & (r < r_rim + 1) & (r > r_hub * 0.5)
    elif style == 'holes':
        web = r < r_rim + 0.5
        m = g.get('holes', 5)
        rh = g.get('hole_r', (r_rim - r_hub) * 0.36)
        rc = (r_rim + r_hub) / 2
        holes = np.zeros(r.shape, bool)
        for i in range(m):
            a = 2 * np.pi * i / m + np.radians(g.get('phase', 0.0) + g.get('spoke_phase', 0.0))
            holes |= np.hypot(dx - rc * np.cos(a), dy - rc * np.sin(a)) <= rh
        inner = web & ~holes
    elif style == 'solid':
        inner = r < r_rim + 0.5
    # 'ring': nothing inside the rim.
    axle = r <= g.get('axle', r_hub * 0.32)
    return dict(teeth=teeth | rim, inner=inner, hub=hub & ~axle, axle=axle, r=r, dx=dx, dy=dy, r_rim=r_rim,
                r_root=r_root, r_hub=r_hub, th=th)


def gear_bolts(g, texels_per_unit):
    """Bolts on a gear's hub: none on hubs under 5 texels; otherwise the largest count (at most 6)
    that keeps the gear's symmetry, so it still repeats after a short turn."""
    if 'bolts' in g:
        return g['bolts']
    hub = g.get('hub', g['r'] * 0.30)
    if hub * texels_per_unit < 5:
        return 0
    sym = _symmetry(g, bolts=None)
    return max([b for b in range(3, 7) if sym % b == 0] or [0])


def _symmetry(g, bolts):
    n = g['teeth']
    style = g.get('style', 'spokes')
    if style == 'spokes':
        n = np.gcd(n, g.get('spokes', 6))
    elif style == 'holes':
        n = np.gcd(n, g.get('holes', 5))
    if bolts:
        n = np.gcd(n, bolts)
    return int(n)


def gear_period(g, texels_per_unit, with_bolts=True):
    """Smallest turn (degrees) after which the gear looks the same."""
    return 360.0 / _symmetry(g, gear_bolts(g, texels_per_unit) if with_bolts else 0)


def gear(layer, g, rng, mat=BRASS, rim_texels=0.75):
    c = layer.c
    cx, cy = g['centre']
    depth = g.get('depth', 0)
    R = g['r'] + 3 + (depth + 1) / c.t
    box = c.box(cx - R, cy - R, cx + R, cy + R, pad=4)
    m = gear_masks(box, g)
    bev = g.get('bevel', 1.0)
    parts = [(m['teeth'], 1.0, bev, 'chisel')]
    if m['inner'] is not None:
        parts.append((m['inner'], 0.0, bev * 0.9, 'round'))
    parts.append((m['hub'], 1.5, bev, 'round'))
    union, inten = shade(c, parts, box.shape, ao=0.0 if coarse(c) else 0.7)
    # The spokes / web sit deeper than the rim: a step darker, so the gear reads as a heavy casting.
    if m['inner'] is not None:
        recess = m['inner'] & ~m['teeth'] & ~m['hub']
        inten = np.where(recess, inten * g.get('recess', 0.78), inten)
    # Groove around the middle of the rim, bolts on the hub, a dark axle.
    r = m['r']
    groove = np.abs(r - (m['r_rim'] + m['r_root']) / 2) <= 0.6 / c.t
    if g.get('groove', not coarse(c)) and (m['r_root'] - m['r_rim']) * c.t >= 4:
        inten = np.where(groove & m['teeth'], inten * 0.55, inten)
    bolts = 0 if coarse(c) else gear_bolts(g, c.t)
    if bolts:
        rb = m['r_hub'] * 0.62
        for i in range(bolts):
            a = 2 * np.pi * i / bolts + np.radians(g.get('phase', 0.0))
            d = np.hypot(m['dx'] - rb * np.cos(a), m['dy'] - rb * np.sin(a))
            dome = d <= max(0.9 / c.t, m['r_hub'] * 0.14)
            inten = np.where(dome, np.clip(0.95 - (m['dx'] - rb * np.cos(a) + m['dy'] - rb * np.sin(a)) * c.t * 0.35, 0.1, 1.0), inten)
    union = union | m['axle']
    inten = np.where(m['axle'], 0.04, inten)
    # Wear: darker patina in soft patches. It turns with the gear and repeats with the gear's
    # symmetry, so the frames of a turning gear neither flicker nor jump when the loop restarts.
    k = 2 * np.pi / np.radians(gear_period(g, c.t, not coarse(c)))
    th, rr = m['th'], m['r'] * c.t
    seed = (g['centre'][0] * 0.37 + g['centre'][1] * 0.11) % 6.283
    pat = 0.5 + 0.30 * np.sin(k * th + rr * 0.45 + seed) + 0.20 * np.sin(2 * k * th - rr * 0.8 + 2 * seed)
    if not coarse(c):
        inten = inten * (1 - 0.18 * np.clip((pat - 0.55) * 4, 0, 1))
    if depth:
        # Thickness: the gear's side, `depth` texels down and to the right, in deep shade.
        d = int(round(depth * c.ss))
        side = np.zeros_like(union)
        side[d:, d:] = union[:-d, :-d]
        side &= ~union
        layer.paint(box, side, mat, 0.16)
    paint_with_rim(layer, box, union, mat, inten, rim_texels)
    return union, box


# --- Pipes -------------------------------------------------------------------------------------------

def _rounded_polyline(points, radius, steps=10):
    """Polyline with its inner corners rounded by circular fillets of `radius`."""
    pts = [np.array(p, np.float64) for p in points]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, cpt = pts[i - 1], pts[i], pts[i + 1]
        u = (a - b) / np.linalg.norm(a - b)
        v = (cpt - b) / np.linalg.norm(cpt - b)
        ang = np.arccos(np.clip(np.dot(u, v), -1, 1))
        if ang > np.pi - 1e-3:
            out.append(b)
            continue
        tlen = min(radius / np.tan(ang / 2), np.linalg.norm(a - b) * 0.5, np.linalg.norm(cpt - b) * 0.5)
        p0, p1 = b + u * tlen, b + v * tlen
        for s in np.linspace(0, 1, steps):
            # Quadratic Bezier through the corner (close to a circular fillet, no kinks).
            q = (1 - s) ** 2 * p0 + 2 * (1 - s) * s * b + s ** 2 * p1
            out.append(q)
    out.append(pts[-1])
    return out


def _centreline_distance(c, box, points):
    """Distance (design units) from each pixel of `box` to a polyline."""
    im = Image.new('1', (box.x1 - box.x0, box.y1 - box.y0), 1)
    pts = [((x * c.k) - box.x0, (y * c.k) - box.y0) for x, y in points]
    ImageDraw.Draw(im).line(pts, fill=0, width=1)
    seed = np.asarray(im, bool)
    return ndimage.distance_transform_edt(seed).astype(np.float32) / c.k


def pipe(layer, points, radius, rng, mat=BRASS, fillet=None, flanges=(), rim_texels=0.75, caps=True):
    """A cylindrical pipe along a polyline, with flanges (bands with bolts) at given points."""
    c = layer.c
    pts = _rounded_polyline(points, fillet if fillet is not None else radius * 2.5)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = radius * 1.8
    box = c.box(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad, pad=4)
    d = _centreline_distance(c, box, pts)
    body = d <= radius
    hgt = np.sqrt(np.clip(radius ** 2 - d ** 2, 0, None)) * c.k
    fl_mask = np.zeros(body.shape, bool)
    fl_h = np.zeros(body.shape, np.float32)
    xx, yy = box.grid()
    for (fx, fy, ang) in flanges:
        # A short, wider cylinder across the pipe.
        ca, sa = np.cos(np.radians(ang)), np.sin(np.radians(ang))
        along = (xx - fx) * ca + (yy - fy) * sa
        across = -(xx - fx) * sa + (yy - fy) * ca
        fr = radius * 1.45
        m = (np.abs(along) <= radius * 0.55) & (np.abs(across) <= fr)
        fl_mask |= m
        fh = np.sqrt(np.clip(fr ** 2 - across ** 2, 0, None)) * c.k + 0.6 * c.ss
        fl_h = np.where(m, np.maximum(fl_h, fh - np.abs(along) * c.k * 0.25), fl_h)
    hgt = np.where(fl_mask, np.maximum(hgt, fl_h), hgt)
    union = body | fl_mask
    inten = raster.light(hgt, ambient=0.02, diffuse=0.80, spec=0.60, shininess=22.0, slope=1.35)
    # Core shadow: the outer quarter of the tube darkens, more on the side away from the light.
    inten = inten * (1 - 0.35 * np.clip((d / radius - 0.7) / 0.3, 0, 1))
    # Rims of the flanges in shadow, so they read as separate rings.
    if fl_mask.any():
        edge = fl_mask & ~ndimage.binary_erosion(fl_mask, iterations=max(1, c.ss // 2))
        inten = np.where(edge, inten * 0.45, inten)
    pat = raster.value_noise(box.shape, 4 * c.ss, rng, octaves=2)
    inten = inten * (1 - 0.15 * np.clip((pat - 0.5) * 4, 0, 1))
    paint_with_rim(layer, box, union, mat, np.clip(inten, 0, 1), rim_texels)
    return union, box


# --- Gothic architecture -----------------------------------------------------------------------------

def pointed_arch_mask(xx, yy, cx, spring_y, width, sharp=1.0, bottom=None):
    """Inside of a pointed arch (two circular arcs of radius sharp * width) over a rectangle."""
    R = sharp * width
    ax = cx - width / 2 + R
    bx = cx + width / 2 - R
    top = (np.hypot(xx - ax, yy - spring_y) <= R) & (np.hypot(xx - bx, yy - spring_y) <= R) & (yy <= spring_y)
    if bottom is None:
        return top
    rect = (np.abs(xx - cx) <= width / 2) & (yy >= spring_y) & (yy <= bottom)
    return top | rect


def arch_apex(spring_y, width, sharp=1.0):
    R = sharp * width
    return spring_y - np.sqrt(max(R * R - (R - width / 2) ** 2, 0))


def gothic_window(layer, a, rng):
    """The pointed arch with a rose window and two lancets (geometric tracery), glass glowing dim red."""
    c = layer.c
    cx, sy, w, bottom = a['cx'], a['spring_y'], a['width'], a['bottom']
    frame = a['frame']
    top = arch_apex(sy, w + 2 * frame, a.get('sharp', 1.0))
    box = c.box(cx - w / 2 - frame - 30, top - 30, cx + w / 2 + frame + 30, bottom + 4, pad=4)
    xx, yy = box.grid()
    outer = pointed_arch_mask(xx, yy, cx, sy, w + 2 * frame, a.get('sharp', 1.0), bottom)
    inner = pointed_arch_mask(xx, yy, cx, sy, w, a.get('sharp', 1.0), bottom)
    # Hood moulding: a thin arch over the frame with crockets along it and a finial at the apex.
    hood_w = w + 2 * frame + 2 * a.get('hood_gap', 6)
    hood_o = pointed_arch_mask(xx, yy, cx, sy, hood_w + 2 * a.get('hood', 5), a.get('sharp', 1.0), None)
    hood_i = pointed_arch_mask(xx, yy, cx, sy, hood_w, a.get('sharp', 1.0), None)
    hood = hood_o & ~hood_i & (yy <= sy)
    crockets = np.zeros(xx.shape, bool)
    R = a.get('sharp', 1.0) * (hood_w + 2 * a.get('hood', 5))
    hw = (hood_w + 2 * a.get('hood', 5)) / 2
    for side in (-1, 1):
        # Each side of a pointed arch is an arc of the circle centred on the OTHER side of the middle:
        # the left side's centre is R right of the left springer, the right side's R left of the right one.
        centre_x = cx + side * (hw - R)
        # Angles (y down) from that centre: the springer, then up over the top to the apex.
        ang0 = np.pi if side < 0 else 0.0
        apex_ang = np.arctan2(arch_apex(sy, 2 * hw, a.get('sharp', 1.0)) - sy, cx - centre_x)
        if side < 0 and apex_ang < 0:
            apex_ang += 2 * np.pi
        for t in np.linspace(0.22, 0.86, a.get('crockets', 4)):
            ang = ang0 + (apex_ang - ang0) * t
            px, py = centre_x + R * np.cos(ang), sy + R * np.sin(ang)
            crockets |= np.hypot(xx - px, yy - py) <= a.get('crocket_r', 4.5)
    apex_y = arch_apex(sy, 2 * hw, a.get('sharp', 1.0))
    fh = a.get('finial', 22)
    finial = (np.abs(xx - cx) <= 3.0) & (yy >= apex_y - fh) & (yy <= apex_y + 2)
    finial |= np.hypot(xx - cx, yy - (apex_y - fh * 0.45)) <= 6.0
    finial |= (np.abs(yy - (apex_y - fh * 0.8)) <= 2.6) & (np.abs(xx - cx) <= 8)
    # Tracery inside: a rose window in the head, two lancets under it, a central mullion.
    rc = a['rose_centre']
    rr = a['rose_r']
    dxr, dyr = xx - rc[0], yy - rc[1]
    r = np.hypot(dxr, dyr)
    thr = np.arctan2(dyr, dxr)
    tr = a.get('tracery', 2.6)
    ring = (r <= rr) & (r >= rr - a.get('rose_ring', tr * 1.6))
    foils = np.zeros(xx.shape, bool)
    nf = 4 if coarse(c) else a.get('foils', 8)
    for i in range(0 if coarse(c) else nf):
        ang = 2 * np.pi * i / nf - np.pi / 2
        fx, fy = rc[0] + (rr * 0.55) * np.cos(ang), rc[1] + (rr * 0.55) * np.sin(ang)
        d = np.hypot(xx - fx, yy - fy)
        foils |= (d <= rr * 0.30) & (d >= rr * 0.30 - tr)
    hub_ring = r <= rr * 0.22
    sp = 2 * np.pi / nf
    loc = _wrap(thr + np.pi / 2 + sp / 2 - sp * np.round((thr + np.pi / 2 + sp / 2) / sp))
    spokes = (np.abs(loc) * r <= tr * 0.5) & (r <= rr) & (r >= rr * 0.2)
    tracery = ring | foils | hub_ring | spokes
    lw = (w - a.get('mullion', 6)) / 2
    lancets = np.zeros(xx.shape, bool)
    for s in (-1, 1):
        lx = cx + s * (lw / 2 + a.get('mullion', 6) / 2)
        l_in = pointed_arch_mask(xx, yy, lx, a['lancet_spring'], lw - 5, 1.0, bottom)
        l_out = pointed_arch_mask(xx, yy, lx, a['lancet_spring'], lw + 1, 1.0, bottom)
        lancets |= l_out & ~l_in
    mullion = (np.abs(xx - cx) <= a.get('mullion', 6) / 2) & (yy >= rc[1] + rr - 2) & (yy <= bottom)
    stone = (outer & ~inner) | (inner & (tracery | lancets | mullion))
    glass = inner & ~stone
    parts = [(stone & ~(tracery | lancets | mullion), 0.8, 1.3, 'chisel'),
             (stone & (tracery | lancets | mullion), 0.3, 0.9, 'round'),
             (hood | crockets, 0.5, 1.0, 'round'), (finial, 0.8, 1.0, 'round')]
    union, inten = shade(c, parts, box.shape)
    # Glass: the rose window glows a dim ember red, brightest at its heart; the lancets stay almost
    # black, warming a little only just under the rose.
    glow = np.clip(1 - r / (rr * 1.05), 0, 1)
    g_int = 0.22 + 0.55 * glow ** 1.4 + raster.value_noise(box.shape, 2 * c.ss, rng, 2) * 0.10
    lancet_glow = np.clip(1 - (r - rr) / (rr * 0.9), 0, 1)
    g_int = np.where(r > rr, 0.02 + 0.22 * lancet_glow ** 2, g_int)
    layer.paint(box, glass, GLASS, np.clip(g_int, 0, 1))
    paint_with_rim(layer, box, union, BRONZE, inten)
    return union | glass, box


def spire(layer, s, rng, mat=BRONZE):
    """A gothic pinnacle: a buttress shaft with a blind lancet and a band of gablets, then a tall
    pyramid spire with leaf crockets up both edges and a finial (a knob, and a cross on the tallest)."""
    c = layer.c
    x, base, top, w = s['x'], s['base'], s['top'], s['width']
    shaft_top = base - (base - top) * s.get('shaft', 0.38)
    box = c.box(x - w * 1.4, top - 22, x + w * 1.4, base + 2, pad=4)
    xx, yy = box.grid()
    dx = xx - x
    shaft = (np.abs(dx) <= w / 2) & (yy >= shaft_top) & (yy <= base)
    # Band at the top of the shaft: a cornice a little wider than the shaft, with three gablets on it.
    band = (np.abs(dx) <= w * 0.62) & (yy >= shaft_top - w * 0.12) & (yy <= shaft_top + w * 0.10)
    gablets = np.zeros(xx.shape, bool)
    gw = w * 0.62 / 1.5
    for gx in (-gw, 0.0, gw):
        gh = w * (0.42 if gx == 0 else 0.30)
        ty = shaft_top - w * 0.12
        gablets |= (yy <= ty) & (yy >= ty - gh) & (np.abs(dx - gx) <= (yy - (ty - gh)) / gh * gw * 0.55)
    # Spire: from the cornice up to the tip.
    sp_base = shaft_top - w * 0.10
    t = np.clip((sp_base - yy) / max(sp_base - top, 1), 0, 1)
    half = (w * 0.46) * (1 - t) ** 0.85
    spire_m = (yy <= sp_base) & (yy >= top) & (np.abs(dx) <= half)
    # Leaf crockets: small hooked leaves along both edges, pointing up and out.
    crock = np.zeros(xx.shape, bool)
    n = 0 if coarse(c) else s.get('crockets', 3)
    cr = s.get('crocket_r', w * 0.16)
    for tc in np.linspace(0.18, 0.80, n):
        cy = sp_base - (sp_base - top) * tc
        hw = (w * 0.46) * (1 - tc) ** 0.85
        for side in (-1, 1):
            lx = x + side * (hw + cr * 0.4)
            leaf = _poly_mask(c, box, [(lx - side * cr * 0.6, cy + cr * 0.9), (lx + side * cr * 1.2, cy - cr * 0.2),
                                       (lx + side * cr * 0.9, cy - cr * 1.3), (lx - side * cr * 0.3, cy - cr * 0.4)])
            crock |= leaf
    # Finial: knob and short shaft; a cross on the tallest spires.
    knob_r = max(w * 0.16, 2.6)
    fin = (np.hypot(dx, yy - (top - knob_r * 0.6)) <= knob_r) | ((np.abs(dx) <= max(w * 0.06, 1.0)) & (yy >= top - knob_r * 4) & (yy <= top))
    if s.get('cross', False):
        fin |= (np.abs(yy - (top - knob_r * 3.0)) <= max(w * 0.06, 1.0)) & (np.abs(dx) <= knob_r * 1.3)
    # Pyramid shading: a ridge down the middle, the left face lit, the right face in shade.
    ridge = np.clip(half - np.abs(dx), 0, None) * c.k * 0.9
    h = np.where(spire_m, ridge + 0.4 * c.ss, 0)
    shaft_h = raster.bevel(shaft, 1.2 * c.ss, 'chisel') + 0.4 * c.ss
    h = np.where(shaft, np.maximum(h, shaft_h), h)
    band_h = raster.bevel(band, 0.8 * c.ss, 'round') + 1.0 * c.ss
    h = np.where(band, np.maximum(h, band_h), h)
    gab_h = np.clip(gw * 0.55 - np.abs(((dx + gw * 1.5) % gw) - gw / 2), 0, None) * c.k * 0.5 + 0.8 * c.ss
    h = np.where(gablets & ~band, np.maximum(h, gab_h), h)
    other = crock | fin
    oh = raster.bevel(other, 0.8 * c.ss, 'round') + 0.7 * c.ss
    h = np.where(other, np.maximum(h, oh), h)
    union = shaft | band | gablets | spire_m | other
    inten = raster.light(h, **METAL) * raster.cavity(h, 1.0 * c.ss, 0.45)
    # Blind lancet in the shaft (a dark pointed recess with a lit sill).
    op_w = w * 0.36
    opening = pointed_arch_mask(xx, yy, x, shaft_top + w * 0.30 + op_w, op_w, 1.0, base - w * 0.25)
    inten = np.where(opening & shaft, 0.04, inten)
    paint_with_rim(layer, box, union, mat, np.clip(inten, 0, 1))
    return union, box


# --- Rods, spears, ornaments ------------------------------------------------------------------------

def _poly_mask(c, box, pts):
    im = Image.new('1', (box.x1 - box.x0, box.y1 - box.y0), 0)
    ImageDraw.Draw(im).polygon([((x * c.k) - box.x0, (y * c.k) - box.y0) for x, y in pts], fill=1)
    return np.asarray(im, bool)


def spear_rod(layer, r, rng):
    """A decorative horizontal separator: a thin rod with a spear point, thorny knots with small red
    jewels, and ring collars."""
    c = layer.c
    x0, x1, y = r['x0'], r['x1'], r['y']
    rad = r['radius']
    point = r.get('point')  # 'left', 'right' or None
    box = c.box(min(x0, x1) - 30, y - 26, max(x0, x1) + 30, y + 26, pad=4)
    xx, yy = box.grid()
    lo, hi = min(x0, x1), max(x0, x1)
    rod = (xx >= lo) & (xx <= hi) & (np.abs(yy - y) <= rad)
    rod_h = np.sqrt(np.clip(rad ** 2 - (yy - y) ** 2, 0, None)) * c.k
    parts_mask = np.zeros(xx.shape, bool)
    parts_h = np.zeros(xx.shape, np.float32)
    jewels = np.zeros(xx.shape, bool)
    jewel_h = np.zeros(xx.shape, np.float32)

    def add(mask, bev=0.9, base=0.5, prof='chisel'):
        nonlocal parts_mask, parts_h
        hh = raster.bevel(mask, bev * c.ss, prof) + base * c.ss
        parts_h = np.where(mask, np.maximum(parts_h, hh), parts_h)
        parts_mask |= mask

    if point:
        s = -1 if point == 'left' else 1
        tip = lo if point == 'left' else hi
        L = r.get('point_len', 26)
        Wd = r.get('point_w', 9)
        base_x = tip - s * L
        pts = [(tip + s * 2, y), (base_x + s * L * 0.35, y - Wd), (base_x, y - Wd * 0.35), (base_x - s * 4, y - Wd * 0.55),
               (base_x - s * 4, y + Wd * 0.55), (base_x, y + Wd * 0.35), (base_x + s * L * 0.35, y + Wd)]
        m = _poly_mask(c, box, pts)
        # Midrib: the spear's ridge.
        add(m, bev=1.2, base=0.4)
        rib = m & (np.abs(yy - y) <= 0.8)
        parts_h = np.where(rib, parts_h + 0.5 * c.ss, parts_h)
    for kx in r.get('knots', []):
        # A thorny knot: a diamond with spikes up and down and side barbs, a jewel in the middle.
        kw = r.get('knot_w', 9)
        diamond = (np.abs(xx - kx) / kw + np.abs(yy - y) / (kw * 0.8)) <= 1
        sp = r.get('spike', 16)
        up = _poly_mask(c, box, [(kx - 2.6, y - kw * 0.5), (kx, y - sp), (kx + 2.6, y - kw * 0.5)])
        dn = _poly_mask(c, box, [(kx - 2.6, y + kw * 0.5), (kx, y + sp * 0.8), (kx + 2.6, y + kw * 0.5)])
        barbs = np.zeros(xx.shape, bool)
        for s in (-1, 1):
            barbs |= _poly_mask(c, box, [(kx + s * kw * 0.6, y - 2), (kx + s * (kw + 9), y - 7), (kx + s * (kw + 4), y),
                                         (kx + s * (kw + 9), y + 7), (kx + s * kw * 0.6, y + 2)])
        if coarse(c):
            # On the coarse grid barbs and thin spikes would only be noise: a plain diamond.
            add(diamond, bev=1.0, base=0.6)
        else:
            add(diamond | up | dn | barbs, bev=1.0, base=0.6)
        jm = np.hypot(xx - kx, yy - y) <= kw * 0.38
        jewels |= jm
        jewel_h = np.where(jm, np.sqrt(np.clip((kw * 0.38) ** 2 - (xx - kx) ** 2 - (yy - y) ** 2, 0, None)) * c.k, jewel_h)
    for cxr in r.get('collars', []):
        add((np.abs(xx - cxr) <= 2.2) & (np.abs(yy - y) <= rad * 1.9), bev=0.7, base=0.4, prof='round')
    h = np.where(parts_mask, np.maximum(parts_h, rod_h), rod_h)
    union = rod | parts_mask
    inten = raster.light(h, **METAL) * raster.cavity(h, 1.0 * c.ss, 0.4)
    paint_with_rim(layer, box, union, r.get('mat', BRONZE), np.clip(inten, 0, 1))
    if jewels.any():
        ji = raster.light(jewel_h, ambient=0.15, diffuse=0.7, spec=0.9, shininess=14.0)
        layer.paint(box, jewels, BLOOD, np.clip(ji, 0, 1))
    return union | jewels, box


# --- Skull medallion ---------------------------------------------------------------------------------

def skull(layer, cx, cy, size, rng):
    """A bone-white skull (`size` = its width) lit from the upper left, dark sockets with faint embers."""
    c = layer.c
    box = c.box(cx - size, cy - size, cx + size, cy + size, pad=4)
    xx, yy = box.grid()
    u, v = (xx - cx) / size, (yy - cy) / size
    cran = (u / 0.50) ** 2 + ((v + 0.12) / 0.44) ** 2 <= 1
    cheeks = ((np.abs(u) - 0.27) / 0.17) ** 2 + ((v - 0.12) / 0.15) ** 2 <= 1
    jaw = (np.abs(u) <= 0.30 - np.clip(v - 0.30, 0, None) * 0.5) & (v >= 0.05) & (v <= 0.47)
    jaw_round = (u / 0.30) ** 2 + ((v - 0.40) / 0.12) ** 2 <= 1
    shape = cran | cheeks | jaw | (jaw_round & (v >= 0.3))
    # Height: a dome over the cranium, a lower face plate.
    dome = np.sqrt(np.clip(1 - (u / 0.52) ** 2 - ((v + 0.12) / 0.46) ** 2, 0, None)) * size * 0.45 * c.k
    face = raster.bevel(shape, 1.0 * c.ss, 'round') + 0.3 * c.ss
    h = np.where(shape, np.maximum(dome, face), 0)
    eyes = np.zeros(xx.shape, bool)
    for s in (-1, 1):
        # Sockets: rounded, tilted a little towards the nose.
        eu = (u - s * 0.19)
        ev = (v - 0.03) - s * eu * 0.25
        eyes |= (eu / 0.145) ** 2 + (ev / 0.125) ** 2 <= 1
    nose = (np.abs(u) <= 0.065 * (1 - (v - 0.17) / 0.14) + 0.01) & (v >= 0.15) & (v <= 0.29)
    teeth_zone = (v >= 0.33) & (v <= 0.46) & (np.abs(u) <= 0.22)
    gaps = teeth_zone & (np.abs(((u + 0.22) % 0.088) - 0.044) <= 0.012)
    bite = teeth_zone & (np.abs(v - 0.395) <= 0.012)
    holes = eyes | nose
    h = np.where(holes, 0, h)
    inten = raster.light(h, ambient=0.10, diffuse=0.80, spec=0.20, shininess=10.0)
    inten *= raster.cavity(h, 1.0 * c.ss, 0.5)
    inten = np.where(holes, 0.02, inten)
    inten = np.where(gaps | bite, inten * 0.35, inten)
    paint_with_rim(layer, box, shape, BONE, np.clip(inten, 0, 1))
    # Faint embers deep in the sockets (restrained).
    embers = np.zeros(xx.shape, bool)
    for s in (-1, 1):
        embers |= np.hypot(u - s * 0.17, v - 0.05) <= 0.045
    layer.paint(box, embers & shape, BLOOD, 0.40)
    return shape, box


def disc(layer, cx, cy, r, mat, inten_centre=0.25, inten_edge=0.08, rim_texels=0.75):
    """A dark recessed disc (the medallion's well)."""
    c = layer.c
    box = c.box(cx - r, cy - r, cx + r, cy + r, pad=4)
    xx, yy = box.grid()
    d = np.hypot(xx - cx, yy - cy)
    m = d <= r
    # Lit from the upper left as a bowl: the lower right inner wall catches the light.
    inten = inten_edge + (inten_centre - inten_edge) * np.clip(1 - d / r, 0, 1)
    wall = (d >= r * 0.82) & m
    lit = ((xx - cx) + (yy - cy)) > 0
    inten = np.where(wall & lit, inten + 0.12, inten)
    paint_with_rim(layer, box, m, mat, inten, rim_texels)
    return m, box


# --- Paint drips ------------------------------------------------------------------------------------

def drip(layer, x, y_top, length, width, rng, mat=BLOOD):
    """A drip of dark red running down from a letter: a stem that thins, then a rounded bead."""
    c = layer.c
    bead_r = width * 0.62
    box = c.box(x - width * 2, y_top - 2, x + width * 2, y_top + length + bead_r + 2, pad=4)
    xx, yy = box.grid()
    t = np.clip((yy - y_top) / max(length, 1), 0, 1)
    wobble = np.sin(t * 5.0 + x) * width * 0.08
    half = width / 2 * (1 - 0.45 * np.sin(np.pi * t) ** 0.7)
    stem = (yy >= y_top) & (yy <= y_top + length) & (np.abs(xx - x - wobble) <= half)
    bead = np.hypot(xx - x - wobble, yy - (y_top + length)) <= bead_r
    tip = (yy >= y_top + length) & (yy <= y_top + length + bead_r * 1.9) & (
        np.abs(xx - x - wobble) <= bead_r * (1 - (yy - (y_top + length)) / (bead_r * 1.9)))
    m = stem | bead | tip
    # Glossy cylinder: lit on the left, a bright glint at the bead.
    dxw = (xx - x - wobble)
    hw = np.maximum(np.where(bead | tip, bead_r, half), 1e-3)
    h = np.sqrt(np.clip(1 - (dxw / hw) ** 2, 0, None)) * hw * c.k
    inten = raster.light(h, ambient=0.12, diffuse=0.62, spec=0.9, shininess=16.0)
    paint_with_rim(layer, box, m, mat, np.clip(inten, 0, 1), rim_texels=0)
    return m, box
