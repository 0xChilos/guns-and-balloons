"""The composition of the "Guns and Balloons: Director's Cut" emblem and its layer build.

Layout is in design units on a DESIGN_W x DESIGN_H canvas (the art direction reference's composition,
rebuilt): "Guns" over a large ring gear that frames a gothic window with a rose window and spires,
a small "and" between two spear rods (the right one runs to the rim of a spoked wheel), "Balloons"
defining the width, brass pipes on both sides that turn into a rail under it, a skull medallion in
the middle of the rail, dark iron mechanisms in the backing, and "Director's Cut" under the emblem.

`build()` renders every layer at the canvas resolution and returns them as RGBA texel arrays, back to
front, plus the turning gears' axles.
"""
import numpy as np
from scipy import ndimage

from . import materials, ornaments as orn, raster, typography as ty
from .ornaments import IVORY, BRASS, BRONZE, IRON, BLOOD, BACKING
from .typography import G

DESIGN_W, DESIGN_H = 1000, 830

LC = dict(sx=0.88, sy=1.10)  # lowercase of the main words: condensed and taller
GUNS = [G('G', 1.0, 1.25, 0.05), G('u', kern=-0.02, **LC), G('n', kern=-0.01, **LC), G('s', kern=-0.01, **LC)]
BALLOONS = [G('B', 1.0, 1.25, 0.05), G('a', kern=-0.03, **LC), G('l', 0.88, 1.16, kern=-0.01),
            G('l', 0.88, 1.16, kern=-0.02), G('o', kern=-0.01, **LC), G('o', kern=-0.02, **LC),
            G('n', kern=-0.01, **LC), G('s', kern=-0.01, **LC)]
AND = [G('a'), G('n', kern=-0.01), G('d', kern=-0.01)]
SUBTITLE = [G(ch) for ch in "Director's Cut"]
X_HEIGHT = 0.528  # UnifrakturCook x-height (em)
D_HEIGHT = 0.704  # ascender of "d" (em)
CAP = 0.750       # capital height (em)

LAYOUT = {
    'guns': dict(x=140, baseline=340, width=492),
    'balloons': dict(x=30, baseline=628, width=832),
    'and': dict(cx=452, baseline=386),
    # "Director's Cut" under the whole emblem, centred on the main words, `gap` below the medallion.
    'subtitle': dict(gap=13),
    # The big ring gear behind "Guns", framing the gothic window; it turns slowly.
    # Tooth counts follow one pitch (4.87 units per tooth) where gears mesh; spoke and hole counts divide
    # the tooth count, so every gear repeats after a short turn (its flipbook loops). Gears are drawn at
    # half the title's texel density (ORNAMENT_DENSITY), so teeth and spokes are few and heavy.
    # The window sits inside the ring's opening (2026-11-29: it used to run under the rim): its head
    # and sides clear the rim, the rose window close to the ring's centre.
    'ring_gear': dict(centre=(452, 196), r=152, teeth=30, tooth_depth=19, rim=22, style='ring', hub=0, axle=0,
                      bolts=0, turn=4.0, depth=1),
    'window': dict(cx=452, spring_y=252, width=150, frame=14, bottom=340, rose_centre=(452, 168), rose_r=38,
                   lancet_spring=278, mullion=10, foils=6, crockets=3, crocket_r=6.0, hood=7, hood_gap=5, sharp=0.8,
                   tracery=4.6, finial=6),
    # Pinnacles, left to right; they rise from behind the letters, uneven heights on purpose.
    'spires': [dict(x=222, base=236, top=70, width=42, crockets=2, cross=True),
               dict(x=294, base=214, top=118, width=32, crockets=1),
               dict(x=348, base=250, top=96, width=30, crockets=2),
               dict(x=556, base=250, top=104, width=30, crockets=2),
               dict(x=622, base=236, top=84, width=40, crockets=2, cross=True),
               dict(x=684, base=236, top=146, width=30, crockets=1)],
    # Small parts in darker bronze, so they sit back and do not compete with the large gears.
    # Still gears. The small one beside the ring gear stays still (2026-11-29: one moving gear behind "Guns").
    'gears_static': [dict(centre=(635, 174), r=48.7, teeth=10, style='holes', holes=5, phase=31, mat='bronze'),
                     dict(centre=(236, 676), r=40, teeth=9, style='spokes', spokes=3, bend=0.5, mat='bronze')],
    'gears_turning': {
        # Every turning gear turns clockwise (2026-11-29), one per place: the ring behind "Guns", the
        # gear left of "Guns", the wheel, the gear right of "Balloons", the skull's ring.
        'Gear_Left': dict(centre=(84, 322), r=66, teeth=12, style='spokes', spokes=4, spoke_w=14, turn=14.0, depth=1),
        # A real gear train (2026-11-29): the wheel drives the idler, the idler drives the gear right of
        # "Balloons". One tooth pitch (35.9 units on the pitch circle, tooth depth 17) for all three, so
        # the teeth interlock; neighbours turn opposite ways at speeds in the inverse ratio of their
        # teeth; phases are solved so the teeth sit in each other's gaps (TRAIN, mesh_phase).
        'Gear_Wheel': dict(centre=(716, 366), r=100, teeth=16, style='spokes', spokes=4, spoke_w=19, hub=32,
                           turn=9.0, depth=1),
        'Gear_Idler': dict(centre=(828, 424), r=43.3, teeth=6, tooth_depth=17, style='spokes', spokes=3, spoke_w=11,
                           turn=-9.0 * 16 / 6, depth=1),
        'Gear_Right': dict(centre=(905, 445), r=54.2, teeth=8, tooth_depth=17, style='holes', holes=4,
                           turn=9.0 * 16 / 8, depth=1),
    },
    # Pipes: polylines (design units), radius, flanges (x, y, angle of the pipe).
    'pipes': [dict(points=[(84, 322), (40, 364), (22, 424), (22, 610), (40, 656), (200, 656)], radius=12,
                   flanges=[(22, 432, 90), (22, 600, 90), (58, 656, 0), (196, 656, 0)]),
              dict(points=[(905, 445), (905, 612), (880, 656), (700, 656)], radius=12,
                   flanges=[(905, 530, 90), (862, 656, 0), (704, 656, 0)]),
              dict(points=[(196, 656), (700, 656)], radius=10, flanges=[(330, 656, 0), (566, 656, 0)])],
    'rods': [dict(x0=166, x1=398, y=366, radius=4.2, point='left', point_len=34, point_w=13, knots=[300],
                  knot_w=13, spike=22, collars=[222, 392]),
             dict(x0=508, x1=626, y=366, radius=4.2, point=None, knots=[566], knot_w=13, spike=22,
                  collars=[514, 620])],
    'medallion': dict(centre=(447, 662), r=56, teeth=14, well=40, skull=46, turn=7.0, depth=1),
    # Drips: (word, glyph index, x as a fraction of the glyph's width, length in design units, width).
    'drips': [('balloons', 0, 0.20, 56, 14), ('balloons', 2, 0.50, 34, 11), ('guns', 0, 0.40, 28, 11)],
    # Short spear rods either side of "Director's Cut" (gap to the text, length).
    'subtitle_rods': dict(gap=12, length=58, radius=2.8),
    # Dark iron mechanisms inside the backing.
    'iron_gears': [dict(centre=(300, 420), r=86, teeth=20, style='spokes', spokes=5),
                   dict(centre=(590, 470), r=72, teeth=18, style='holes', holes=6),
                   dict(centre=(150, 212), r=56, teeth=14, style='spokes', spokes=4),
                   dict(centre=(780, 200), r=50, teeth=12, style='holes', holes=5),
                   dict(centre=(452, 520), r=60, teeth=16, style='spokes', spokes=6),
                   dict(centre=(860, 600), r=40, teeth=10, style='solid')],
}


# Texel density of the ornaments relative to the lettering: they are drawn on a grid of 2 x 2 title
# texels (the scene's own texel size at the logo's scale), the backing fill on 4 x 4. The lettering
# keeps the fine grid so "and" and "Director's Cut" stay readable.
ORNAMENT_DENSITY = 2
BACKING_BLOCK = 4
MATERIAL_NAMES = {'brass': BRASS, 'bronze': BRONZE, 'iron': IRON}


def coarse(c, density=ORNAMENT_DENSITY):
    """A canvas over the same design space with `density` x `density` title texels per texel."""
    k = raster.Canvas(DESIGN_W, DESIGN_H, c.tw // density, c.ss)
    k.coarse = density > 1
    return k


def upscale(rgba, c, density=ORNAMENT_DENSITY):
    """Texels of a coarse canvas as blocks on the title's grid (nearest), cropped / padded to it."""
    big = rgba.repeat(density, 0).repeat(density, 1)[:c.th, :c.tw]
    return np.pad(big, ((0, c.th - big.shape[0]), (0, c.tw - big.shape[1]), (0, 0)))


# Driver -> driven pairs of the gear train (meshing gears, opposite directions).
TRAIN = [('Gear_Wheel', 'Gear_Idler'), ('Gear_Idler', 'Gear_Right')]


def mesh_phase(driver, driven, step=0.25):
    """Phase (degrees) of `driven` that puts its teeth in `driver`'s gaps where they meet: the one,
    within one tooth pitch, with the least overlap of their teeth around the contact point. As both
    then turn at speeds in the inverse ratio of their teeth, they stay meshed."""
    c = raster.Canvas(DESIGN_W, DESIGN_H, DESIGN_W * 4, 1)   # 4 px per design unit
    (x1, y1), (x2, y2) = driver['centre'], driven['centre']
    d = np.hypot(x2 - x1, y2 - y1)
    t = (driver['r'] - driver.get('tooth_depth', driver['r'] * 0.17) / 2) / d
    px, py = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
    box = c.box(px - 24, py - 24, px + 24, py + 24, pad=0)
    a = orn.gear_masks(box, driver)['teeth']
    best = None
    pitch = 360.0 / driven['teeth']
    for ph in np.arange(0, pitch, step):
        overlap = (a & orn.gear_masks(box, dict(driven, phase=ph))['teeth']).sum()
        if best is None or overlap < best[0]:
            best = (overlap, [ph])
        elif overlap == best[0]:
            best[1].append(ph)
    # The middle of the best range: the most clearance on both sides.
    return float(np.median(best[1]))


def lowest_ink(word, x):
    """Lowest design-space y of a word's ink in the column at design x (or None)."""
    k = word.box.k
    col = int(round(x * k)) - word.box.x0
    if col < 0 or col >= word.mask.shape[1]:
        return None
    ys = np.nonzero(word.mask[:, col])[0]
    return None if len(ys) == 0 else (ys.max() + word.box.y0) / k


def build(tw, cfg, font_path, ss=4):
    c = raster.Canvas(DESIGN_W, DESIGN_H, tw, ss)
    mats = materials.build(cfg)
    rng = np.random.default_rng(cfg['seed'])
    L = LAYOUT
    out = {}
    pivots = {}

    # --- Typography ---------------------------------------------------------------------------------
    density = cfg['title_density']
    tg = c if density == 1 else coarse(c, density)
    g = L['guns']
    guns = ty.Word(tg, font_path, GUNS, g['x'], g['baseline'], width=g['width'])
    b = L['balloons']
    balloons = ty.Word(tg, font_path, BALLOONS, b['x'], b['baseline'], width=b['width'])
    x_height = guns.em * X_HEIGHT * LC['sy']
    and_em = cfg['and_scale'] * x_height / D_HEIGHT
    a = L['and']
    andw = ty.Word(c, font_path, AND, a['cx'], a['baseline'], em=and_em, centre=True)
    words = {'guns': guns, 'balloons': balloons, 'and': andw}

    title = raster.Layer(tg, 'Title')
    for w in (guns, balloons):
        title.paint(w.box, w.mask, IVORY, ty.face_intensity(tg, w, rng, **cfg['face']))
    and_l = raster.Layer(c, 'And')
    and_l.paint(andw.box, andw.mask, IVORY, ty.face_intensity(c, andw, rng, **cfg['subtitle_face']))
    ext_units = cfg['letters']['extrusion_depth'] / c.t
    main_x0 = min(guns.bounds[0], balloons.bounds[0])
    main_x1 = max(guns.bounds[2], balloons.bounds[2])
    main_cx = (main_x0 + main_x1) / 2
    for wname, gi, fx, length, width in L['drips']:
        w = words[wname]
        bx = w.glyph_boxes[gi]
        x = bx[0] + (bx[2] - bx[0]) * fx
        y = lowest_ink(w, x)
        if y is not None:
            orn.drip(title, x, y + ext_units * 0.5, length, width, rng)

    # --- Ornaments (on the coarse grid) ---------------------------------------------------------------
    k = coarse(c)
    arch = raster.Layer(k, 'GothicArch')
    orn.gothic_window(arch, L['window'], rng)
    for s in L['spires']:
        orn.spire(arch, s, rng)

    static = raster.Layer(k, 'Gears_Static')
    for gg in L['gears_static']:
        orn.gear(static, gg, rng, mat=MATERIAL_NAMES[gg.get('mat', 'brass')])

    # Turning gears: each on its own layer; frames of its flipbook are rendered on demand (gear_frame).
    turning = {'Gear_Large': dict(L['ring_gear'])}
    turning.update({name: dict(gg) for name, gg in L['gears_turning'].items()})
    # The gear train: each driven gear's phase puts its teeth in its driver's gaps.
    for driver, driven in TRAIN:
        turning[driven]['phase'] = mesh_phase(turning[driver], turning[driven])

    pipes = raster.Layer(k, 'Pipes')
    for p in L['pipes']:
        orn.pipe(pipes, p['points'], p['radius'], rng, flanges=p['flanges'])

    accents = raster.Layer(k, 'Accents')
    for r in L['rods']:
        orn.spear_rod(accents, r, rng)

    med = L['medallion']
    mg = dict(centre=med['centre'], r=med['r'], teeth=med['teeth'], style='ring', rim=med['r'] - med['well'] - 9,
              hub=0, axle=0, bolts=0, tooth_depth=9)
    turning['Gear_Skull'] = dict(mg, turn=med['turn'])
    skull_l = raster.Layer(c, 'Skull')
    orn.disc(skull_l, med['centre'][0], med['centre'][1], med['well'], orn.IRON, 0.55, 0.25)
    orn.skull(skull_l, med['centre'][0], med['centre'][1] + 1, med['skull'], rng)

    # --- Subtitle -----------------------------------------------------------------------------------
    sub_em = cfg['subtitle_scale'] * x_height / CAP
    rail_y = L['pipes'][2]['points'][0][1]
    rail_r = L['pipes'][2]['radius']
    medal_bottom = med['centre'][1] + med['r']
    sub_base = max(medal_bottom, rail_y + rail_r) + L['subtitle']['gap'] + sub_em * CAP
    sub = ty.Word(c, font_path, SUBTITLE, main_cx, sub_base, em=sub_em, centre=True)
    sub_l = raster.Layer(c, 'Subtitle')
    sub_l.paint(sub.box, sub.mask, IVORY, ty.face_intensity(c, sub, rng, **cfg['subtitle_face']))
    # Short spear rods either side, points outward (no sign or frame around the text).
    sr = L['subtitle_rods']
    ry = sub_base - sub_em * X_HEIGHT * 0.5
    sx0, sx1 = sub.bounds[0], sub.bounds[2]
    sub_rods = raster.Layer(c, 'Subtitle_Rods')
    for side, a0, a1 in ((-1, sx0 - sr['gap'] - sr['length'], sx0 - sr['gap']), (1, sx1 + sr['gap'], sx1 + sr['gap'] + sr['length'])):
        orn.spear_rod(sub_rods, dict(x0=a0, x1=a1, y=ry, radius=sr['radius'], point='left' if side < 0 else 'right',
                                     point_len=22, point_w=8, knots=[], collars=[a1 - 2 if side < 0 else a0 + 2]), rng)

    # --- To texels ----------------------------------------------------------------------------------
    def tex(layer):
        t = raster.reduce(layer)
        return t, raster.colorize(t, mats)

    def tex_coarse(layer):
        return upscale(tex(layer)[1], c)

    t_title = raster.reduce(title)
    simplify_faces(t_title, cfg['face_block'], cfg['face_block_inner'])
    rgba_title = raster.colorize(t_title, mats)
    # On a coarse grid the depth, outline and shadow are counted in its (bigger) texels.
    lcfg = dict(cfg['letters'])
    if density > 1:
        lcfg['extrusion_depth'] = max(2, int(round(lcfg['extrusion_depth'] / density)))
        lcfg['shadow_offset'] = tuple(max(1, int(round(v / density))) for v in lcfg['shadow_offset'])
    letters, shadow = ty.build_letters(rgba_title, t_title.mat == IVORY, t_title.mat == BLOOD, lcfg)
    if density > 1:
        letters, shadow = upscale(letters, c, density), upscale(shadow, c, density)
    # "and": small letters, so no face blocks or dither and a shallower depth.
    t_and = raster.reduce(and_l)
    rgba_and = raster.colorize(t_and, materials.build(dict(cfg, face_dither=0.0)))
    and_letters, and_shadow = ty.build_letters(rgba_and, t_and.mat == IVORY, np.zeros_like(t_and.mat, bool),
                                               dict(cfg['letters'], **cfg['and_letters']))
    letters = raster.over(letters, and_letters)
    shadow = raster.over(shadow, and_shadow)
    t_sub, rgba_sub = tex(sub_l)
    sub_cfg = dict(cfg['letters'], **cfg['subtitle_letters'])
    subtitle, sub_shadow = ty.build_letters(rgba_sub, t_sub.mat == IVORY, np.zeros_like(t_sub.mat, bool), sub_cfg)

    out['GothicArch'] = tex_coarse(arch)
    out['Gears_Static'] = tex_coarse(static)
    for name, gg in turning.items():
        out[name] = gear_frame(c, gg, mats, 0.0)
        pivots[name] = dict(centre=gg['centre'], r=gg['r'], speed=gg.get('turn', 0.0),
                            period=orn.gear_period(gg, k.t), spec=gg)
    out['Pipes'] = tex_coarse(pipes)
    out['Title_Shadow'] = raster.over(shadow, sub_shadow)
    out['Title'] = letters
    out['Accents'] = tex_coarse(accents)
    out['Skull'] = tex(skull_l)[1]
    out['Subtitle'] = raster.over(tex(sub_rods)[1], subtitle)

    # --- Backing ------------------------------------------------------------------------------------
    out = dict([('Backplate', backing(c, out, cfg, mats, rng))] + list(out.items()))
    cast_shadows(c, out, turning, cfg['ornament_shadow'])
    order = ['Backplate', 'GothicArch', 'Gears_Static', 'Gear_Large', 'Gear_Left', 'Gear_Wheel',
             'Gear_Idler', 'Gear_Right', 'Pipes', 'Title_Shadow', 'Title', 'Accents', 'Gear_Skull', 'Skull', 'Subtitle']
    layers = [(n, out[n]) for n in order]
    # The logo's visual centre (texels on the canvas): the middle of the main words, which the widget
    # lines up with the menu column.
    y0 = min(guns.bounds[1], balloons.bounds[1])
    y1 = max(guns.bounds[3], balloons.bounds[3])
    pivots['_visual_centre'] = (main_cx * c.t, (y0 + y1) / 2 * c.t)
    return c, layers, pivots, mats


def gear_frame(c, gg, mats, turn_deg):
    """RGBA texels of a turning gear on the full canvas (drawn on the coarse grid), turned by
    `turn_deg` (positive = clockwise). The light stays where it is: every frame is lit from the upper left."""
    k = coarse(c)
    lay = raster.Layer(k, 'gear')
    orn.gear(lay, dict(gg, phase=gg.get('phase', 0.0) + turn_deg), None, mat=MATERIAL_NAMES[gg.get('mat', 'brass')])
    return upscale(raster.colorize(raster.reduce(lay), mats), c)


def cast_shadows(c, out, turning, cfg):
    """Depth between the ornament planes: the foreground parts (turning gears, pipes, spear rods) cast
    a hard shadow, offset down-right, on the background ones (gothic window, small static gears) and
    the backing. A gear's shadow is its rim and hub (round, so it stays right while the gear turns)."""
    dx, dy = cfg['offset']
    fg = np.zeros((c.th, c.tw), bool)
    for name in ('Pipes', 'Accents'):
        fg |= out[name][..., 3] > 0
    yy, xx = np.mgrid[0:c.th, 0:c.tw].astype(np.float32) + 0.5
    for gg in turning.values():
        cx, cy = gg['centre'][0] * c.t, gg['centre'][1] * c.t
        r = np.hypot(xx - cx, yy - cy)
        rim = gg['r'] - gg.get('tooth_depth', gg['r'] * 0.17) - gg.get('rim', gg['r'] * 0.19)
        fg |= ((r <= gg['r'] * c.t) & (r >= rim * c.t)) | (r <= gg.get('hub', gg['r'] * 0.30) * c.t)
    shadow = raster.shift(fg, dx, dy) & ~fg
    for name in ('Backplate', 'GothicArch', 'Gears_Static'):
        rgba = out[name]
        m = shadow & (rgba[..., 3] > 0)
        rgba[m, :3] = (rgba[m, :3].astype(np.float32) * cfg['darken']).astype(np.uint8)


def simplify_faces(tex, block, inner_distance=2.5):
    """PS1-style texture simplification of the letter faces: away from the edges (texels further in
    than `inner_distance`), the surface light is averaged over `block` x `block` texels, so it steps in
    blocks like a low-resolution texture rather than a smooth gradient."""
    if block <= 1:
        return
    face = tex.mat == IVORY
    inner = ndimage.distance_transform_edt(np.pad(face, 1))[1:-1, 1:-1] > inner_distance
    h, w = face.shape
    hh, ww = (h + block - 1) // block * block, (w + block - 1) // block * block
    inten = np.pad(np.where(inner, tex.inten, 0), ((0, hh - h), (0, ww - w)))
    cnt = np.pad(inner.astype(np.float32), ((0, hh - h), (0, ww - w)))
    s = inten.reshape(hh // block, block, ww // block, block).sum((1, 3))
    n = cnt.reshape(hh // block, block, ww // block, block).sum((1, 3))
    avg = (s / np.maximum(n, 1)).repeat(block, 0).repeat(block, 1)[:h, :w]
    tex.inten = np.where(inner, avg, tex.inten).astype(np.float32)


def backing(c, out, cfg, mats, rng):
    """The emblem's own dark backing: follows the silhouette of everything on it (not a panel), with
    blackened iron mechanisms in it, darker cavities, and a dithered fade at its edge."""
    solid = np.zeros((c.th, c.tw), bool)
    for name, rgba in out.items():
        if name == 'Title_Shadow':
            continue
        solid |= rgba[..., 3] > 0
    pad = cfg['backing']['pad'] * c.t
    close = cfg['backing']['close'] * c.t
    # Dilate by pad, then close by `close` (fills gaps between parts, keeps the outer silhouette).
    dist_out = ndimage.distance_transform_edt(~solid)
    region = dist_out <= pad
    grown = ndimage.distance_transform_edt(~region) <= close
    region = ndimage.distance_transform_edt(np.pad(grown, 2))[2:-2, 2:-2] > close
    region = ndimage.binary_fill_holes(region)
    # Iron mechanisms at half resolution (stronger simplification), then upscaled 2x.
    k = coarse(c)
    iron = raster.Layer(k, 'Iron')
    for gg in LAYOUT['iron_gears']:
        orn.gear(iron, gg, rng, mat=IRON, rim_texels=0.5)
    rgba_iron = upscale(raster.colorize(raster.reduce(iron), mats), c)
    # Base fill: darkest at the rim and in the cavities, a touch lighter towards the middle.
    depth = ndimage.distance_transform_edt(region)
    inten = np.clip(depth / (18 * c.t * 3), 0, 1) * 0.5 + 0.15
    noise = raster.value_noise((c.th, c.tw), 6, rng, 2)
    inten += (noise - 0.5) * 0.25
    tl = raster.TexLayer(np.where(region, BACKING, 0).astype(np.uint8), inten.astype(np.float32), 'Backplate')
    base = raster.colorize(tl, mats)
    # Blocks of BACKING_BLOCK texels for the fill (coarser than the ornaments).
    b = BACKING_BLOCK
    base = base[::b, ::b].repeat(b, 0).repeat(b, 1)[:c.th, :c.tw]
    base = np.pad(base, ((0, c.th - base.shape[0]), (0, c.tw - base.shape[1]), (0, 0)))
    base[~region] = 0
    rgba = raster.over(base, np.where(region[..., None], rgba_iron, 0).astype(np.uint8))
    # Dithered fade at the edge: the outer texels of the backing thin out in an ordered pattern.
    fade = cfg['backing']['fade_texels']
    if fade > 0:
        t = np.clip(depth / fade, 0, 1)
        bayer = np.tile(raster.BAYER4, (c.th // 4 + 1, c.tw // 4 + 1))[:c.th, :c.tw]
        bayer2 = bayer[::2, ::2].repeat(ORNAMENT_DENSITY, 0).repeat(ORNAMENT_DENSITY, 1)
        bayer2 = np.pad(bayer2, ((0, max(0, c.th - bayer2.shape[0])), (0, max(0, c.tw - bayer2.shape[1]))), mode='edge')[:c.th, :c.tw]
        keep = t > bayer2
        rgba[region & ~keep] = 0
    opacity = cfg['backing']['opacity']
    rgba[..., 3] = (rgba[..., 3].astype(np.float32) * opacity).astype(np.uint8)
    return rgba
