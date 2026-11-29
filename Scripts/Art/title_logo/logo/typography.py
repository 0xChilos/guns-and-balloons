"""Gothic lettering of the title logo.

The words are set glyph by glyph from a blackletter font (UnifrakturCook Bold, SIL OFL 1.1) with
per-glyph lettering adjustments, as a logo letterer would redraw them: oversized initials (G, B) that
drop below the baseline, condensed and taller lowercase, taller ascenders, hand-set kerning.

The letter face is shaded at master resolution (a chisel bevel lit from the upper left: thin bright
upper edges, dark-gold lower edges, a clean ivory surface with wear only near the edges). The depth is
built afterwards on the texel grid (`build_letters`), so it steps cleanly: burgundy extrusion down and
to the right, a dark burgundy drop shadow, and a near-black outline around the whole.
"""
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

from . import raster


@dataclass
class G:
    """One glyph of a word: horizontal / vertical scale, baseline drop (em) and kerning before it (em)."""
    ch: str
    sx: float = 1.0
    sy: float = 1.0
    dy: float = 0.0
    kern: float = 0.0


_FONTS = {}


def _font(path, size):
    key = (path, int(size))
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(path, int(size))
    return _FONTS[key]


def set_word(font_path, glyphs, em_px, tracking=0.0):
    """Sets a word at `em_px` master px per em. Returns (mask, baseline_row, glyph boxes); the mask's
    column 0 is the word's left edge, glyph boxes are (x0, y0, x1, y1) in mask pixels."""
    pieces = []
    x = 0.0
    for g in glyphs:
        size = max(4, int(round(em_px * g.sy)))
        f = _font(font_path, size)
        x += g.kern * em_px
        l, t, r, b = f.getbbox(g.ch, anchor='ls')
        w, h = r - l + 6, b - t + 6
        im = Image.new('L', (w, h), 0)
        ImageDraw.Draw(im).text((-l + 3, -t + 3), g.ch, font=f, fill=255, anchor='ls')
        if abs(g.sx - 1.0) > 1e-3:
            im = im.resize((max(1, int(round(w * g.sx))), h), Image.LANCZOS)
        a = np.asarray(im, np.float32) / 255
        ox = x + (l - 3) * g.sx
        oy = (t - 3) + g.dy * em_px
        pieces.append((a, ox, oy))
        x += f.getlength(g.ch) * g.sx + tracking * em_px
    x0 = min(p[1] for p in pieces)
    y0 = min(p[2] for p in pieces)
    x1 = max(p[1] + p[0].shape[1] for p in pieces)
    y1 = max(p[2] + p[0].shape[0] for p in pieces)
    W, H = int(np.ceil(x1 - x0)) + 2, int(np.ceil(y1 - y0)) + 2
    acc = np.zeros((H, W), np.float32)
    boxes = []
    for a, ox, oy in pieces:
        cx, cy = int(round(ox - x0)), int(round(oy - y0))
        h, w = a.shape
        acc[cy:cy + h, cx:cx + w] = np.maximum(acc[cy:cy + h, cx:cx + w], a)
        ys, xs = np.nonzero(a > 0.5)
        boxes.append((cx + xs.min(), cy + ys.min(), cx + xs.max() + 1, cy + ys.max() + 1) if len(xs) else None)
    mask = acc > 0.5
    # Trim empty columns so column 0 is the ink's left edge.
    cols = np.nonzero(mask.any(0))[0]
    left = cols[0]
    mask = mask[:, left:cols[-1] + 1]
    boxes = [None if bx is None else (bx[0] - left, bx[1], bx[2] - left, bx[3]) for bx in boxes]
    return mask, int(round(-y0)), boxes


def word_width(font_path, glyphs, em, tracking=0.0):
    """Ink width of a word in design units at `em` design units per em."""
    probe, _, _ = set_word(font_path, glyphs, 400, tracking)
    return probe.shape[1] * em / 400


class Word:
    """A word placed on the canvas: its master-resolution mask in a canvas box, plus glyph boxes in
    design units. `x` is the ink's left edge, or its centre with `centre=True`."""

    def __init__(self, canvas, font_path, glyphs, x, baseline, width=None, em=None, tracking=0.0, centre=False):
        c = canvas
        if em is None:
            # Fit the word to `width` design units.
            em = width / word_width(font_path, glyphs, 1.0, tracking)
        if centre:
            x -= word_width(font_path, glyphs, em, tracking) / 2
        self.em = em
        mask, base, boxes = set_word(font_path, glyphs, em * c.k, tracking)
        px0 = int(round(x * c.k))
        py0 = int(round(baseline * c.k)) - base
        h, w = mask.shape
        # Clip to the canvas.
        cx0, cy0 = max(0, px0), max(0, py0)
        cx1, cy1 = min(c.mw, px0 + w), min(c.mh, py0 + h)
        self.box = raster.Box(cx0, cy0, cx1, cy1, c.k)
        self.mask = mask[cy0 - py0:cy1 - py0, cx0 - px0:cx1 - px0]
        self.glyph_boxes = [None if b is None else ((b[0] + px0) / c.k, (b[1] + py0) / c.k,
                                                   (b[2] + px0) / c.k, (b[3] + py0) / c.k) for b in boxes]
        ys, xs = np.nonzero(self.mask)
        self.bounds = ((xs.min() + cx0) / c.k, (ys.min() + cy0) / c.k, (xs.max() + cx0 + 1) / c.k,
                       (ys.max() + cy0 + 1) / c.k)


def face_intensity(canvas, word, rng, bevel_texels=1.6, wear=1.0, grain=0.035, gradient=0.10, mottle=0.0):
    """Light intensity of a word's face at master resolution (0-1 maps onto the ivory ramp).
    `mottle` is a large, soft variation (aged parchment), not noise: it only moves whole patches of the
    surface one ramp step."""
    c = canvas
    mask = word.mask
    bw = bevel_texels * c.ss
    h = raster.bevel(mask, bw)
    inten = raster.light(h, ambient=0.14, diffuse=0.80, spec=0.30, shininess=10.0)
    d = raster.inside_distance(mask)
    hh, ww = mask.shape
    # Top of each letter a little brighter than its foot (light from above, warm ivory to old gold).
    ys = np.nonzero(mask.any(1))[0]
    top, bot = ys.min(), ys.max()
    v = (np.arange(hh, dtype=np.float32)[:, None] - top) / max(1, bot - top)
    inten = inten + gradient * (0.45 - v)
    # Surface: faint grain everywhere, wear (chips, scuffs) only near the edges and corners.
    n_fine = raster.value_noise(mask.shape, 1.5 * c.ss, rng, octaves=2)
    inten = inten + (n_fine - 0.5) * grain * 2
    if mottle:
        n_big = raster.value_noise(mask.shape, 7 * c.ss, rng, octaves=2)
        inten = inten + (n_big - 0.5) * mottle * 2
    near_edge = np.clip(1 - (d - bw) / (2.2 * c.ss), 0, 1)
    n_wear = raster.value_noise(mask.shape, 2.5 * c.ss, rng, octaves=3)
    chips = (n_wear > 0.70 - 0.04 * wear) & (near_edge > 0.3) & mask
    inten = np.where(chips, inten - 0.28 * wear, inten)
    # A few hairline cracks that start at an edge and run a short way in.
    cracks = np.zeros(mask.shape, bool)
    edge_pts = np.argwhere(mask & (d > 0) & (d < 1.5))
    if len(edge_pts):
        n_cracks = int(len(edge_pts) / (60 * c.ss) * wear)
        for _ in range(n_cracks):
            y, x = edge_pts[rng.integers(len(edge_pts))]
            ang = rng.uniform(0, 2 * np.pi)
            length = rng.uniform(1.5, 4.0) * c.ss
            for s in np.linspace(0, length, int(length) + 1):
                ang += rng.normal(0, 0.25)
                yy, xx = int(y + np.sin(ang) * s), int(x + np.cos(ang) * s)
                if 0 <= yy < hh and 0 <= xx < ww and d[yy, xx] < 3.5 * c.ss:
                    cracks[yy, xx] = True
        cracks = ndimage.binary_dilation(cracks, iterations=max(1, c.ss // 3)) & mask
    inten = np.where(cracks, inten - 0.35 * wear, inten)
    return np.clip(inten, 0, 1)


def build_letters(face_rgba, face_mask, extra_mask, cfg):
    """Depth of the lettering on the texel grid.

    face_rgba: colourised faces (RGBA). face_mask: texels of the faces. extra_mask: texels of things
    that belong to the letters' body without a face (drips), already coloured in face_rgba.
    Returns (letters_rgba, shadow_rgba): the letters with extrusion and outline, and the separate drop
    shadow they cast on what lies behind them.
    """
    h, w = face_mask.shape
    depth = cfg['extrusion_depth']
    ex, ey = cfg['extrusion_dir']
    ramp = np.array([raster.hex_rgb(cc) for cc in cfg['extrusion_ramp']], np.uint8)
    # Extrusion: the face stepped down and to the right, one texel row at a time.
    order = np.full((h, w), 0, np.int32)
    body = face_mask | extra_mask
    for k in range(depth, 0, -1):
        dx, dy = int(round(k * ex)), int(round(k * ey))
        sh = raster.shift(face_mask, dx, dy)
        order[sh] = k
    extrusion = (order > 0) & ~body
    out = np.zeros((h, w, 4), np.uint8)
    # Lit lip right under the face, darker the deeper it goes.
    idx = np.clip(((order - 1) * len(ramp)) // max(1, depth), 0, len(ramp) - 1)
    idx = len(ramp) - 1 - idx
    out[extrusion, :3] = ramp[idx[extrusion]]
    out[extrusion, 3] = 255
    out[body] = face_rgba[body]
    solid = body | extrusion
    # Near-black outline around the whole letter body.
    outline = raster.dilate(solid, cfg['outline_texels'], square=cfg['outline_square']) & ~solid
    out[outline, :3] = raster.hex_rgb(cfg['outline'])
    out[outline, 3] = 255
    # Drop shadow on the machinery behind (a separate, translucent layer).
    sdx, sdy = cfg['shadow_offset']
    all_solid = solid | outline
    shadow = np.zeros((h, w), bool)
    for s in range(1, max(abs(sdx), abs(sdy)) + 1):
        f = s / max(abs(sdx), abs(sdy))
        shadow |= raster.shift(all_solid, int(round(sdx * f)), int(round(sdy * f)))
    shadow &= ~all_solid
    shadow_rgba = np.zeros((h, w, 4), np.uint8)
    shadow_rgba[shadow, :3] = raster.hex_rgb(cfg['shadow'])
    shadow_rgba[shadow, 3] = int(255 * cfg['shadow_alpha'])
    return out, shadow_rgba
