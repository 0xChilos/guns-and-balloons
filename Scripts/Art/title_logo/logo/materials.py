"""Colour ramps of the title logo's materials (dark to light), from the art direction palette:
ivory-gold letters, burgundy depth, mechanical brass, aged bronze architecture, blackened iron in the
backing. The letters are the brightest thing in the logo; ornaments stay a step darker and less
saturated so they never compete with the title."""
from .raster import Material
from .ornaments import IVORY, BRASS, BRONZE, IRON, BONE, GLASS, BLOOD, BACKING, RIM


def build(cfg):
    p = cfg['palette']
    return {
        # Letter faces, aged parchment: old-gold lower edges -> parchment surface (two tones, lighter at the
        # top) -> thin bright upper edges. Six tones only, a light dither between neighbouring tones.
        IVORY: Material('ivory', [p['gold_dark'], p['gold_mid'], p['gold'], p['surface_low'], p['surface'],
                                  p['highlight']], dither=cfg['face_dither']),
        # Mechanical brass: restrained highlights (never brighter than the letters' gold).
        BRASS: Material('brass', ['#140D07', '#24170B', '#3A2512', p['bronze'], '#7D5226', p['brass'], '#B07A3A',
                                  '#C6924B', '#D7AA62'], dither=cfg['ornament_dither']),
        # Aged bronze (the gothic architecture): darker and cooler than the gears, so it sits behind.
        BRONZE: Material('bronze', ['#0C0906', '#17110B', '#241A10', '#352617', '#4A3420', p['bronze'], '#7A5530',
                                    '#93693D', '#A88050'], dither=cfg['ornament_dither']),
        # Blackened iron: the shadowed mechanisms inside the backing.
        IRON: Material('iron', ['#070908', '#0C0F0D', '#121613', '#1A1E1A', '#23251F', '#2E2D25', '#3B362B'],
                       dither=cfg['backing_dither']),
        BONE: Material('bone', ['#1E140C', '#5A4430', '#94795A', '#C8B08A', '#E8D8B4'], dither=0.0),
        # Stained glass of the rose window: a dim ember glow, the one warm-red light in the ornaments.
        GLASS: Material('glass', ['#150605', '#2C0A08', p['burgundy_dark'], '#621813', p['burgundy'], '#97341F',
                                  '#B9562A'], dither=cfg['ornament_dither']),
        # Burgundy accents: drips, jewels, embers.
        BLOOD: Material('blood', ['#1E0705', p['burgundy_dark'], '#5C1713', p['burgundy'], '#952B24', '#B5443A',
                                  '#D46A57'], dither=0.0),
        BACKING: Material('backing', ['#050706', '#090C0A', p['backing'], '#141B17', '#19211C'], dither=cfg['backing_dither']),
        RIM: Material('rim', [p['outline_ornament']], dither=0.0),
    }
