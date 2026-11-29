"""Raster core of the title logo generator.

Everything is drawn in design units (the composition's own coordinate space) onto a master grid that is
`ss` x `ss` master pixels per final texel. Shapes are binary at master resolution; each master pixel
carries a material id and a light intensity (0-1) computed from a height field. `reduce()` turns a
master layer into texels: the dominant material of each ss x ss block, its mean intensity, and a hard
alpha edge (no soft edges, no bilinear look). `colorize()` maps intensity to the material's limited
colour ramp, with ordered dithering only where the material asks for it.
"""
import numpy as np
from scipy import ndimage

BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Material:
    """A limited colour ramp, dark to light. Intensity 0-1 picks a ramp entry; `dither` (0-1) is the
    amplitude of ordered dithering between neighbouring entries (0 = clean bands)."""

    def __init__(self, name, ramp, dither=0.0, gamma=1.0):
        self.name = name
        self.ramp = np.array([hex_rgb(c) for c in ramp], np.uint8)
        self.dither = dither
        self.gamma = gamma


class Canvas:
    """Design space (W x H units) mapped onto `tw` texels across, `ss` master pixels per texel."""

    def __init__(self, design_w, design_h, texels_w, ss=4):
        self.W, self.H = float(design_w), float(design_h)
        self.tw = int(texels_w)
        self.th = int(round(design_h * texels_w / design_w))
        self.ss = int(ss)
        self.mw, self.mh = self.tw * self.ss, self.th * self.ss
        self.k = self.mw / self.W          # master px per design unit
        self.t = self.tw / self.W          # texels per design unit

    def px(self, v):
        return v * self.k

    def box(self, x0, y0, x1, y1, pad=2):
        """Master-pixel bounding box of a design-space rectangle, clipped to the canvas."""
        bx0 = max(0, int(np.floor(x0 * self.k)) - pad)
        by0 = max(0, int(np.floor(y0 * self.k)) - pad)
        bx1 = min(self.mw, int(np.ceil(x1 * self.k)) + pad)
        by1 = min(self.mh, int(np.ceil(y1 * self.k)) + pad)
        return Box(bx0, by0, max(bx0 + 1, bx1), max(by0 + 1, by1), self.k)


class Box:
    """A master-pixel rectangle; `grid()` gives the design-space coordinates of its pixel centres."""

    def __init__(self, x0, y0, x1, y1, k):
        self.x0, self.y0, self.x1, self.y1, self.k = x0, y0, x1, y1, k

    @property
    def sl(self):
        return (slice(self.y0, self.y1), slice(self.x0, self.x1))

    @property
    def shape(self):
        return (self.y1 - self.y0, self.x1 - self.x0)

    def grid(self):
        yy, xx = np.mgrid[self.y0:self.y1, self.x0:self.x1].astype(np.float32)
        return (xx + 0.5) / self.k, (yy + 0.5) / self.k


class Layer:
    """One output texture at master resolution: material id (0 = empty) and intensity per pixel."""

    def __init__(self, canvas, name):
        self.c = canvas
        self.name = name
        self.mat = np.zeros((canvas.mh, canvas.mw), np.uint8)
        self.inten = np.zeros((canvas.mh, canvas.mw), np.float32)

    def paint(self, box, mask, mat_id, inten):
        m = self.mat[box.sl]
        i = self.inten[box.sl]
        m[mask] = mat_id
        i[mask] = inten[mask] if isinstance(inten, np.ndarray) else inten

    def erase(self, box, mask):
        self.mat[box.sl][mask] = 0

    def darken(self, box, mask, factor):
        i = self.inten[box.sl]
        i[mask] *= factor


# --- Height fields and light ----------------------------------------------------------------------

LIGHT = np.array([-0.52, -0.72, 0.62], np.float32)
LIGHT /= np.linalg.norm(LIGHT)
HALF = LIGHT + np.array([0, 0, 1], np.float32)
HALF /= np.linalg.norm(HALF)


def inside_distance(mask):
    """Distance (master px) from each inside pixel to the shape's edge."""
    if not mask.any():
        return np.zeros(mask.shape, np.float32)
    return ndimage.distance_transform_edt(np.pad(mask, 1)).astype(np.float32)[1:-1, 1:-1]


def bevel(mask, width_px, profile='chisel'):
    """Height of a bevelled plateau: rises over `width_px` from the edge, flat inside (height in px)."""
    d = inside_distance(mask)
    if profile == 'round':
        t = np.clip(d / max(width_px, 1e-3), 0, 1)
        return (np.sqrt(1 - (1 - t) ** 2) * width_px).astype(np.float32)
    return np.minimum(d, width_px)


def light(height, ambient=0.18, diffuse=0.78, spec=0.25, shininess=18.0, slope=1.0):
    """Lambert + Blinn intensity of a height field (height in master px) under the logo's upper-left light."""
    gy, gx = np.gradient(height.astype(np.float32))
    nx, ny, nz = -gx * slope, -gy * slope, np.ones_like(gx)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / n, ny / n, nz / n
    d = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)
    s = np.clip(nx * HALF[0] + ny * HALF[1] + nz * HALF[2], 0, 1) ** shininess
    return ambient + diffuse * d + spec * s


def cavity(height, sigma_px, strength):
    """Ambient occlusion from a height field: darker where the surface sits below its surroundings."""
    blurred = ndimage.gaussian_filter(height, sigma_px)
    return 1.0 - np.clip((blurred - height) / max(sigma_px, 1e-3), 0, 1) * strength


def value_noise(shape, cell_px, rng, octaves=3):
    """Smooth value noise in 0-1 (for wear and material variation)."""
    h, w = shape
    out = np.zeros(shape, np.float32)
    amp, total = 1.0, 0.0
    cell = float(cell_px)
    for _ in range(octaves):
        gh, gw = int(h / cell) + 3, int(w / cell) + 3
        g = rng.random((gh, gw)).astype(np.float32)
        zoom = ndimage.zoom(g, cell, order=3)[:h, :w]
        if zoom.shape != shape:
            zoom = np.pad(zoom, ((0, h - zoom.shape[0]), (0, w - zoom.shape[1])), mode='edge')
        out += amp * zoom
        total += amp
        amp *= 0.5
        cell = max(cell / 2, 1.0)
    return np.clip(out / total, 0, 1)


# --- Master -> texels ------------------------------------------------------------------------------

class TexLayer:
    """A layer on the texel grid: material id (0 = empty) and mean intensity per texel."""

    def __init__(self, mat, inten, name):
        self.mat, self.inten, self.name = mat, inten, name


def reduce(layer, coverage=0.5):
    c = layer.c
    ss, th, tw = c.ss, c.th, c.tw
    best_cnt = np.zeros((th, tw), np.int32)
    best_mat = np.zeros((th, tw), np.uint8)
    best_int = np.zeros((th, tw), np.float32)
    for m in np.unique(layer.mat):
        if m == 0:
            continue
        sel = layer.mat == m
        cnt = sel.reshape(th, ss, tw, ss).sum((1, 3))
        tot = np.where(sel, layer.inten, 0).reshape(th, ss, tw, ss).sum((1, 3))
        better = cnt > best_cnt
        best_cnt = np.where(better, cnt, best_cnt)
        best_mat = np.where(better, m, best_mat).astype(np.uint8)
        best_int = np.where(better, tot / np.maximum(cnt, 1), best_int)
    total = (layer.mat > 0).reshape(th, ss, tw, ss).sum((1, 3))
    best_mat[total < coverage * ss * ss] = 0
    return TexLayer(best_mat, best_int.astype(np.float32), layer.name)


def colorize(tex, materials, dither_scale=1.0):
    """RGBA uint8 of a texel layer: each texel's intensity picks an entry of its material's ramp."""
    h, w = tex.mat.shape
    out = np.zeros((h, w, 4), np.uint8)
    bayer = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w] - 0.5
    for m in np.unique(tex.mat):
        if m == 0:
            continue
        mat = materials[m]
        sel = tex.mat == m
        n = len(mat.ramp)
        v = np.clip(tex.inten, 0, 1) ** mat.gamma * n + bayer * mat.dither * dither_scale
        idx = np.clip(np.floor(v), 0, n - 1).astype(np.int32)
        out[sel, :3] = mat.ramp[idx[sel]]
        out[sel, 3] = 255
    return out


def shift(mask, dx, dy):
    """Shifts a boolean texel mask by whole texels (no wrap)."""
    out = np.zeros_like(mask)
    h, w = mask.shape
    xs0, xs1 = max(0, -dx), min(w, w - dx)
    ys0, ys1 = max(0, -dy), min(h, h - dy)
    out[ys0 + dy:ys1 + dy, xs0 + dx:xs1 + dx] = mask[ys0:ys1, xs0:xs1]
    return out


def dilate(mask, r=1, square=False):
    if r <= 0:
        return mask.copy()
    st = np.ones((3, 3), bool) if square else ndimage.generate_binary_structure(2, 1)
    return ndimage.binary_dilation(mask, st, iterations=r)


def over(dst, src):
    """Alpha-composites RGBA uint8 `src` over `dst` (straight alpha)."""
    sa = src[..., 3:4].astype(np.float32) / 255
    da = dst[..., 3:4].astype(np.float32) / 255
    oa = sa + da * (1 - sa)
    rgb = (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    return np.concatenate([np.clip(rgb + 0.5, 0, 255), oa * 255 + 0.5], -1).astype(np.uint8)
