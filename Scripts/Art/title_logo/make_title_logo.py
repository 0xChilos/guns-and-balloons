"""Builds the layered "Guns and Balloons: Director's Cut" title logo (docs/tech/title-logo.md).

Everything is generated: the gothic lettering is set from UnifrakturCook Bold (SIL OFL 1.1, fonts/)
with logo lettering adjustments, and every ornament (gears, gothic window, spires, pipes, spear rods,
skull medallion, drips, the dark backing) is drawn as a lit height field. Nothing is cut out of the
reference art. The PS1 look is one reduction to a texel grid with limited colour ramps (logo/raster.py).

Outputs:
  Content/UI/TitleLogo/Logo_<Layer>.png  the chosen candidate's layers (each trimmed to its content;
                                         offsets on the shared canvas in layout.json)
  Content/UI/TitleLogo/Logo_Combined.png all layers flattened (preview / fallback)
  Scripts/Art/title_logo/layout.json     canvas size, layer order, offsets, kinds, gear axles/speeds
  Saved/TitleLogo/candidates/<W>x<H>/    every candidate resolution: Logo_Combined.png and, with
                                         --background, Preview.png (placed as the widget places it)
  Saved/TitleLogo/master/                the high-resolution master (the chosen candidate at 4x, no
                                         reduction) for paint-overs

Needs Pillow, NumPy and SciPy (dev time only, requirements.txt).
Usage: python make_title_logo.py [--background menu.png] [--width 384] [--candidates 320,384,448,512,640,768]
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from logo import compose, raster  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
FONT = os.path.join(HERE, 'fonts', 'UnifrakturCook-Bold.ttf')
CONTENT = os.path.join(ROOT, 'Content', 'UI', 'TitleLogo')
SAVED = os.path.join(ROOT, 'Saved', 'TitleLogo')

CONFIG = {
    # Texels across the design canvas (before trimming). The pixelation intensity: fewer = bigger texels.
    'output_width': 362,
    'candidate_widths': [290, 362, 384, 448, 512],
    'seed': 1997,
    # Art direction palette (adjustable; see docs/tech/title-logo.md).
    'palette': {
        # Letters: aged parchment, not yellow gold (2026-11-29 review: keep the contrast, less luminous
        # and saturated). Warm (R > G > B) everywhere: never grey, never green.
        'highlight': '#F3DDB0',       # bright letter highlights
        'surface': '#DDC394',         # primary letter surface (upper part of each word)
        'surface_low': '#D0B37F',     # primary letter surface (lower part)
        'gold': '#BC955D',            # secondary golden shading
        'gold_mid': '#A87A45',
        'gold_dark': '#94632E',       # dark golden shading
        'brass': '#99652E',           # mechanical brass
        'bronze': '#62401F',          # aged bronze
        'burgundy': '#6E2A20',        # burgundy accents (drips, jewels, glass)
        'burgundy_dark': '#45180F',   # dark burgundy
        'outline': '#190D09',         # letter outline
        'outline_ornament': '#0A0705',
        'backing': '#101613',         # decorative backing
    },
    'and_scale': 0.40,        # height of "and" (with its ascender) / main lowercase height
    'subtitle_scale': 0.37,   # capital height of "Director's Cut" / main lowercase height (+23 %, 2026-11-29)
    'face': dict(bevel_texels=1.6, wear=0.8, grain=0.0, gradient=0.20, mottle=0.06),
    'face_block': 2,          # letter surfaces vary in blocks of 2 x 2 texels (PS1 texture simplification)
    'face_block_inner': 2.5,  # ...only further in than this many texels (the bevel keeps single texels)
    'title_density': 1,       # 2 = the main words on the ornaments' coarse grid
    'face_dither': 0.25,      # ordered dither between neighbouring face tones (restrained)
    'subtitle_face': dict(bevel_texels=1.0, wear=0.0, grain=0.0, gradient=0.12),
    'letters': dict(extrusion_depth=5, extrusion_dir=(0.45, 1.0),
                    extrusion_ramp=['#30100C', '#45180F', '#60251D', '#773326'],
                    outline='#190D09', outline_texels=1, outline_square=False,
                    shadow='#050303', shadow_alpha=0.55, shadow_offset=(3, 4)),
    'subtitle_letters': dict(extrusion_depth=2, shadow_offset=(1, 2)),
    'and_letters': dict(extrusion_depth=3, shadow_offset=(2, 2)),
    'ornament_dither': 0.15,   # ordered dithering between ramp steps on brass/bronze (0 = clean bands)
    'backing_dither': 0.7,
    'backing': dict(pad=9, close=26, fade_texels=3, opacity=1.0),
    'gear_step_texels': 1.0,   # flipbook: travel of a gear's rim per frame, in texels
    # Foreground ornaments' hard shadow on the background ones (texels, RGB factor).
    'ornament_shadow': dict(offset=(2, 2), darken=0.5),
    'pixelation': 'light',
    'gear_max_frames': 48,
}


# Pixelation presets, compared at in-game size (docs/tech/title-logo.md): each overrides CONFIG.
PIXELATION = {
    # Letters on the fine grid with block-stepped surfaces; ornaments 2 x 2, backing 4 x 4.
    'original': dict(),
    # Light: the whole letter face steps in 2 x 2 blocks (bevel too), slightly more dither.
    'light': dict(face_block_inner=0.5, face_dither=0.35, ornament_dither=0.3),
    # Moderate: "Guns" / "Balloons" on the ornaments' 2 x 2 grid (stepped silhouettes, depth and outline);
    # "and" and "Director's Cut" stay on the fine grid to stay readable.
    'moderate': dict(title_density=2, face_block=1, face_dither=0.3, ornament_dither=0.3),
}


def preset(name):
    return dict(CONFIG, **PIXELATION[name], pixelation=name)


def trim_box(rgba, pad=0):
    ys, xs = np.nonzero(rgba[..., 3] > 0)
    if len(xs) == 0:
        return (0, 0, 1, 1)
    return (max(0, xs.min() - pad), max(0, ys.min() - pad), min(rgba.shape[1], xs.max() + 1 + pad),
            min(rgba.shape[0], ys.max() + 1 + pad))


def flatten(layers):
    h, w = layers[0][1].shape[:2]
    acc = np.zeros((h, w, 4), np.uint8)
    for _, rgba in layers:
        acc = raster.over(acc, rgba)
    return acc


def preview(combined, background, out_path, box=(0.01, 0.01, 0.40, 0.56)):
    """The logo over a menu screenshot, fitted like UTitleLogoWidget (aspect kept, whole texels when
    within 10 %)."""
    bg = Image.open(background).convert('RGBA')
    W, H = bg.size
    bw, bh = (box[2] - box[0]) * W, (box[3] - box[1]) * H
    s = min(bw / combined.shape[1], bh / combined.shape[0])
    whole = max(1, round(s))
    if abs(whole - s) <= s * 0.1 and whole <= s:
        s = whole
    size = (int(round(combined.shape[1] * s)), int(round(combined.shape[0] * s)))
    logo = Image.fromarray(combined).resize(size, Image.NEAREST)
    pos = (int(round(box[0] * W + (bw - size[0]) / 2)), int(round(box[1] * H + (bh - size[1]) / 2)))
    bg.alpha_composite(logo, pos)
    bg.convert('RGB').save(out_path)
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--background', help='main menu screenshot without a logo, for previews')
    ap.add_argument('--width', type=int, default=CONFIG['output_width'], help='texels across the design canvas')
    ap.add_argument('--candidates', help='comma-separated candidate widths (default from CONFIG)')
    ap.add_argument('--only', action='store_true', help='build only --width (no other candidates)')
    ap.add_argument('--no-write', action='store_true', help='do not write the Content textures')
    ap.add_argument('--gif', action='store_true', help='also write an animated preview of the chosen width')
    ap.add_argument('--pixelation', default=CONFIG['pixelation'], choices=sorted(PIXELATION) + ['all'],
                    help='pixelation preset (all = build each for comparison; writes Content only for CONFIG\'s)')
    args = ap.parse_args()
    names = sorted(PIXELATION) if args.pixelation == 'all' else [args.pixelation]

    widths = [args.width] if args.only else sorted(set(
        [int(w) for w in args.candidates.split(',')] if args.candidates else CONFIG['candidate_widths']) | {args.width})
    for tw, name in [(w, n) for w in widths for n in names]:
        cfg = preset(name)
        c, layers, gears, mats = compose.build(tw, cfg, FONT)
        centre = gears.pop('_visual_centre')
        combined = flatten(layers)
        x0, y0, x1, y1 = trim_box(combined, pad=1)
        folder = os.path.join(SAVED, 'candidates', 'w%03d_%s' % (tw, name))
        os.makedirs(folder, exist_ok=True)
        Image.fromarray(combined[y0:y1, x0:x1]).save(os.path.join(folder, 'Logo_Combined.png'))
        note = ''
        if args.background:
            s = preview(combined[y0:y1, x0:x1], args.background, os.path.join(folder, 'Preview.png'))
            note = ', %.2f screen px per texel on the preview' % s
        print('candidate %d %s: %dx%d texels%s' % (tw, name, x1 - x0, y1 - y0, note))
        if tw == args.width:
            if not args.no_write and (len(names) == 1 or name == CONFIG['pixelation']):
                write_outputs(c, layers, gears, mats, (x0, y0, x1, y1), combined, centre)
                master(tw, cfg)
            if args.gif:
                write_gif(c, layers, gears, mats, (x0, y0, x1, y1), os.path.join(folder, 'Animation.gif'))


def flipbook(c, name, gear, mats):
    """Frames of a turning gear over one symmetry period (it then looks the same, so the loop is
    seamless), about one texel of travel at the rim per frame. Returns (frames, fps)."""
    period = gear['period']
    speed = gear['speed']
    if not speed:
        return None, 0.0
    r_tex = gear['r'] * c.t
    step = np.degrees(CONFIG['gear_step_texels'] / r_tex)
    n = int(np.clip(round(period / step), 4, CONFIG['gear_max_frames']))
    sign = 1.0 if speed > 0 else -1.0
    frames = [compose.gear_frame(c, gear['spec'], mats, sign * i * period / n) for i in range(n)]
    return frames, n * abs(speed) / period


def sprite_box(c, gear, x0, y0):
    """Square box centred on a gear's axle (canvas texels), with its exact pivot inside."""
    cx, cy = gear['centre']
    px, py = cx * c.t - x0, cy * c.t - y0
    r = int(np.ceil(gear['r'] * c.t)) + 2 + 2 * (gear['spec'].get('depth', 0) + 1)
    bx0, by0 = int(round(px)) - r, int(round(py)) - r
    return (bx0, by0, bx0 + 2 * r, by0 + 2 * r), ((px - bx0) / (2 * r), (py - by0) / (2 * r))


def crop(rgba, box):
    """`box` out of `rgba`, transparent where it leaves the image."""
    bx0, by0, bx1, by1 = box
    out = np.zeros((by1 - by0, bx1 - bx0, 4), np.uint8)
    sx0, sy0 = max(0, bx0), max(0, by0)
    sx1, sy1 = min(rgba.shape[1], bx1), min(rgba.shape[0], by1)
    out[sy0 - by0:sy1 - by0, sx0 - bx0:sx1 - bx0] = rgba[sy0:sy1, sx0:sx1]
    return out


def write_outputs(c, layers, gears, mats, canvas_box, combined, centre):
    """Writes the chosen candidate: each still layer trimmed to its content, each turning gear as a
    flipbook sheet; their places on the shared canvas go to layout.json (read by the editor import)."""
    x0, y0, x1, y1 = canvas_box
    os.makedirs(CONTENT, exist_ok=True)
    entries = []
    for name, rgba in layers:
        canvas = rgba[y0:y1, x0:x1]
        if not (canvas[..., 3] > 0).any():
            continue
        entry = dict(name=name, texture='Logo_%s' % name, kind=kind_of(name), frames=1, columns=1, fps=0.0)
        if name in gears:
            box, pivot = sprite_box(c, gears[name], x0, y0)
            frames, fps = flipbook(c, name, gears[name], mats)
            frames = [crop(f[y0:y1, x0:x1], box) for f in frames] if frames else [crop(canvas, box)]
            cols = int(np.ceil(np.sqrt(len(frames))))
            rows = int(np.ceil(len(frames) / cols))
            fh, fw = frames[0].shape[:2]
            img = np.zeros((rows * fh, cols * fw, 4), np.uint8)
            for i, f in enumerate(frames):
                img[(i // cols) * fh:(i // cols + 1) * fh, (i % cols) * fw:(i % cols + 1) * fw] = f
            entry.update(frames=len(frames), columns=cols, fps=round(fps, 4), size=[fw, fh],
                         pivot=[round(pivot[0], 5), round(pivot[1], 5)], period=round(gears[name]['period'], 4),
                         speed=gears[name]['speed'])
        else:
            box = trim_box(canvas)
            img = canvas[box[1]:box[3], box[0]:box[2]]
            entry.update(size=[int(img.shape[1]), int(img.shape[0])])
        entry['offset'] = [int(box[0]), int(box[1])]
        Image.fromarray(img).save(os.path.join(CONTENT, entry['texture'] + '.png'))
        entries.append(entry)
    Image.fromarray(combined[y0:y1, x0:x1]).save(os.path.join(CONTENT, 'Logo_Combined.png'))
    layout = dict(canvas=[int(x1 - x0), int(y1 - y0)], design_width=compose.DESIGN_W, texels_per_unit=float(c.t),
                  visual_centre=[round(centre[0] - x0, 2), round(centre[1] - y0, 2)],
                  textures=['Logo_Combined'] + [e['texture'] for e in entries], layers=entries)
    with open(os.path.join(HERE, 'layout.json'), 'w') as f:
        json.dump(layout, f, indent=1)
    print('wrote %d layers (%s) to %s' % (len(entries), ', '.join(
        '%s%s' % (e['name'], ' x%d' % e['frames'] if e['frames'] > 1 else '') for e in entries), CONTENT))


def master(tw, cfg):
    """The high-resolution master for paint-overs: the same composition at 4x the texel density
    (Saved/TitleLogo/master/, one PNG per layer plus the flattened logo)."""
    c, layers, _, _ = compose.build(tw * 4, cfg, FONT, ss=2)
    combined = flatten(layers)
    x0, y0, x1, y1 = trim_box(combined, pad=4)
    os.makedirs(os.path.join(SAVED, 'master'), exist_ok=True)
    Image.fromarray(combined[y0:y1, x0:x1]).save(os.path.join(SAVED, 'master', 'Logo_Master.png'))
    for name, rgba in layers:
        Image.fromarray(rgba[y0:y1, x0:x1]).save(os.path.join(SAVED, 'master', 'Logo_%s.png' % name))


def write_gif(c, layers, gears, mats, canvas_box, path, seconds=6.0, rate=10, scale=2):
    """The logo with its gears turning as in the game (each flipbook at its own frame rate)."""
    x0, y0, x1, y1 = canvas_box
    books = {name: flipbook(c, name, g, mats) for name, g in gears.items()}
    images = []
    for i in range(int(seconds * rate)):
        t = i / rate
        acc = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
        for name, rgba in layers:
            if name in books and books[name][0]:
                frames, fps = books[name]
                rgba = frames[int(t * fps) % len(frames)]
            acc = raster.over(acc, rgba[y0:y1, x0:x1])
        bg = np.zeros_like(acc)
        bg[...] = (40, 58, 52, 255)
        img = Image.fromarray(raster.over(bg, acc)[..., :3])
        images.append(img.resize((img.width * scale, img.height * scale), Image.NEAREST))
    images[0].save(path, save_all=True, append_images=images[1:], duration=int(1000 / rate), loop=0)
    print('wrote', path)


def kind_of(name):
    if name == 'Backplate':
        return 'Backing'
    if name.startswith('Gear_'):
        return 'Gear'
    if name == 'Title_Shadow':
        return 'Shadow'
    if name == 'Title':
        return 'Title'
    if name == 'Subtitle':
        return 'Subtitle'
    return 'Decoration'


if __name__ == '__main__':
    main()
