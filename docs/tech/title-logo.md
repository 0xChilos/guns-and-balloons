# Title logo (technical)

> **Status:** Refinement pass imported and checked in game (PIE, 2753 x 1259): one gear per place, the wheel / idler / right gear meshing as a gear train, cursor above the logo. The item list following the logo's bottom is built and checked in a capture (CONTINUE just under the logo) | **Updated:** 2026-11-29

Design: [features/ui-menus.md](../features/ui-menus.md) (main menu layout). Decision: [decisions.md](../decisions.md) (2026-11-29).

## What it is
"Guns / and / Balloons" in heavy gothic lettering on a gothic-industrial emblem, with "Director's Cut": a generated, layered game asset. Nothing is cut out of the concept art (`Scripts/Art/title_logo/reference/LogoConcept.png` is the art-direction reference only). The lettering is set from a font with logo adjustments; every ornament is drawn by the generator as a lit height field and reduced once to a texel grid with limited colour ramps (the PS1 look).

It is a **screen-space** UMG widget over the 3D menu panel, so the scene's grading and the PS1 filter (`MI_OilyDepths`) never touch it. Every layer is a plain texture at full opacity; in game the letters render as baked (checked on the previous pass: 98.8 % of the title's texels within 2/255 of the texture).

## Why the previous logo was replaced
- It was the concept art cut out of its sky and pixelated a second time: the concept's own pixel grid, AI-art grunge and muted, greenish-tan letters came with it.
- 256 x 207 texels in a small box: "and" and "Director's Cut" lost their letter shapes.
- In PIE captures from an unfocused editor it looked even darker and see-through, but that capture was taken mid-reveal: the editor throttles Play to ~3 fps in the background, and the reveal clock is clamped per frame (see Verification).

## Pieces
| Piece | What it does |
| --- | --- |
| `Scripts/Art/title_logo/make_title_logo.py` | Generator CLI and `CONFIG` (palette, density, depth, dithering). Writes `Content/UI/TitleLogo/Logo_*.png`, `layout.json`, candidates and the master (dev time only: Pillow, NumPy, SciPy, `requirements.txt`) |
| `logo/compose.py` | The composition (`LAYOUT`, design units on a 1000 x 830 canvas), `ORNAMENT_DENSITY`, `BACKING_BLOCK`, the layer build |
| `logo/typography.py` | Lettering: glyph-by-glyph setting, face shading, extrusion / outline / shadow on the texel grid |
| `logo/ornaments.py` | Gears, gothic window, pinnacles, pipes, spear rods, skull, drips (flat shading and fewer details on the coarse grid) |
| `logo/raster.py`, `logo/materials.py` | Height-field light, reduction to texels, colour ramps |
| `fonts/UnifrakturCook-Bold.ttf` | SIL OFL 1.1 (`UnifrakturCook-OFL.txt`), unmodified; only rasterised into textures |
| `Scripts/Editor/import_title_logo.py` | In the editor: (re)imports the textures (nearest, no mips, UI group, UserInterface2D, sRGB, clamp, never streamed), writes `Canvas`, `Layers` and `VisualCentre` of `DA_TitleLogo` from `layout.json` (keeps every other setting), deletes stale `Logo_*` textures |
| `Scripts/Editor/capture_title_logo_pie.py` | Plays MainMenu, takes a screenshot with UI, stops Play |
| `UTitleLogoAsset` / `DA_TitleLogo` | The layers and all designer settings (below) |
| `UTitleLogoWidget` | Places the layers pixel-exact, runs the flipbooks and the reveal; added by `AMainMenuScreen` (`TitleLogoClass`, Z order `TitleLogoZOrder`) |
| `UMenuCursorWidget` | The menu's arrow cursor in screen space above the logo (Z order `CursorZOrder`); `AMainMenuScreen` hides the panel's own cursor while it is used (`bScreenSpaceCursor`) |

## Layers (back to front)
`Backplate` (Backing) · `GothicArch` · `Gears_Static` · `Gear_Large` · `Gear_Left` · `Gear_Wheel` · `Gear_Idler` · `Gear_Right` · `Pipes` · `Title_Shadow` (Shadow, translucent) · `Title` (with "and") · `Accents` (spear rods) · `Gear_Skull` · `Skull` · `Subtitle` (with its rods). Each still layer is trimmed to its content and placed by its texel offset; each `Gear_*` is a flipbook sheet. `Logo_Combined` is the flattened preview / fallback.

## Art direction
- **Typography:** UnifrakturCook Bold, chosen over Pirata One, Grenze Gotisch, Texturina, UnifrakturMaguntia and New Rocker (all OFL; compared side by side) for its stroke weight and distinctive G and B. Lettering adjustments (`GUNS`, `BALLOONS` in `compose.py`): initials 1.25x, dropped 0.05 em; lowercase 0.88 wide x 1.10 tall; "ll" 1.16 tall; kerning per pair. "Balloons" sets the width. "and" = 40 % and "Director's Cut" capitals = 30 % of the main lowercase height.
- **Letter colour (aged ivory / antique parchment, final refinement):** highlight `#F3DDB0`, surface `#DDC394` (upper part of each word) / `#D0B37F` (lower), shading `#BC955D` / `#A87A45` / dark gold `#94632E`; extrusion `#773326` lip, `#60251D`, `#45180F`, `#30100C`; outline `#190D09`. Strong luminance contrast against the dark backing; warm everywhere (R > G > B), never grey or green.
- **Letter build:** near-black outline `#190D09` (1 texel) · translucent drop shadow (3, 4) texels · burgundy extrusion 5 texels down-right (3 for "and", 2 for the subtitle) · chisel bevel 1.6 texels lit from the upper left · six face tones; on "Guns" / "Balloons" the whole face (bevel included) varies in 2 x 2 texel blocks with a light ordered dither (the `light` pixelation preset) · chips and hairline cracks only near edges.
- **Ornaments on the scene's texel size:** drawn on a grid of 2 x 2 title texels (`ORNAMENT_DENSITY`: 4 screen px at 1080p, like the filtered scene), the backing fill on 4 x 4 (`BACKING_BLOCK`); the skull stays on the fine grid to stay readable. On that grid they are shaded flat (lit edge / face / shadow edge, no ambient-occlusion noise or patina) and their small details are left out (no bolts, grooves or crockets; the rose window is a ring with a cross of tracery).
- **Ornament weight:** large gears have deep teeth (0.17 r), thick rims (0.19 r), big hubs (0.30 r) and few heavy spokes (wheel 16 teeth / 4 spokes, left gear 12 / 4), the spokes a step darker than the rim (a heavy casting); the large gears (ring, wheel, left, right, skull ring) have thickness: a dark side face 1 coarse texel down-right; small gears and spear rods are darker bronze so they sit back; pipes are thicker (radius 12 / 10) with a core shadow along their edges and collars at their elbows and joints. The foreground parts (turning gears, pipes, rods) cast a hard shadow (2, 2) texels down-right on the background ones (window, static gears, backing). On the coarse grid the spear-rod knots are plain diamonds.
- **Ring gear and window:** the gothic window sits inside the ring gear's opening (ring r 152, centre (452, 196); window springing at y 252, 150 wide, rose window r 38 at y 168), clear of the rim by ~9 units all round, so the gear frames the window. The hood's crockets follow the hood's outer arc on both sides (an earlier version put them on the wrong arcs, off the hood).
- **Composition:** asymmetric on purpose (pinnacle heights, gears left vs right, drips on the left half, subtitle on the right). Mechanical parts connect: the small bronze gear sits against the ring gear (same 4.87-unit pitch; it stays still), the right spear rod runs to the wheel's rim, the pipes join the gears and turn into the rail.
- **PS1 adaptation:** one reduction from a 4x master: dominant material per texel, hard alpha edge, ramps of 5-9 colours, light ordered dithering (ornaments 0.15, letter faces 0.25, backing 0.7), the backing's edge a 3-texel dithered fade. No scanlines, blur, warping or noise across the letters.

## Pixelation presets
`--pixelation original | light | moderate | all` (`PIXELATION` in `make_title_logo.py`), compared in PIE at in-game size (`Saved/TitleLogo/screenshots/compare_*.png`): **original** (letter faces in 2 x 2 blocks away from the edges), **light** (the whole face in 2 x 2 blocks, a little more dither), **moderate** ("Guns" / "Balloons" on the ornaments' 2 x 2 grid). **light** is used: moderate loses the blackletter's fine strokes (the G's inner spur, the B's flourish) and thins the extrusion, and readability comes first.

## Resolution and placement
Candidates (design canvas 280-640 texels wide, previews at 1:1 over the menu) showed visible texels only up to ~384; from 448 up the texels vanish at 1080p. The logo must fit above the first menu item (~0.454 of the height at any aspect) with a top margin, and whole screen pixels per texel keep texels square, so the canvas is **352 x 280** (design width 362, +25 % at the user's request): 2x at 1920 x 1080 (52 % of the height), 2x at 2560 x 1440 (39 %; 3x would overlap the menu), 4x at 3840 x 2160 (52 %), 2x in the 2753 x 1259 editor viewport. With the logo the main menu's items start `ListGapBelowLogo` (16) panel rows under the logo's placed bottom edge (`UTitleLogoWidget::GetPlacedBottom`), never lower than row 610 (`ListTopWithLogo`, so the last item stays on screen): row 610 at 16:9, row ~529 in the 2753 x 1259 editor viewport. The victory and pause screens keep their own list position.

Margins: top 3 % of the height, left at least 2.5 % of the width. Horizontally the logo's visual centre (the middle of "Guns" / "Balloons", `VisualCentre`) is put over the menu column's centre (`MenuColumnCentre` 0.30 of the viewport height from the left edge); at 16:9 the bigger logo reaches the 2.5 % margin first, so its centre sits ~2.5 % of the width right of the column (47 px at 1080p), at 1440p it is exact.

## Settings
`DA_TitleLogo` (runtime, independent of gameplay rendering):

| Group | Parameters |
| --- | --- |
| Placement | `BoxMin` (0.025, 0.03) (least left margin, top margin), `BoxMax` (0.5, 0.556), `Fill` 1 (overall scale), `bCentreOnMenuColumn`, `MenuColumnCentre` 0.30, `Align` (used when not centred on the menu), `bIntegerTexelScale`, `IntegerScaleTolerance` 0.06, `MaxIntegerShrink` 0.35, `SubtitleOffset` (texels), `SubtitleScale` |
| Look | `TitleTint`, `SubtitleTint`, `OrnamentTint`, `BackplateOpacity`, `ShadowOpacity`, `bShowOrnaments` |
| Animation | `GearSpeedScale`, `RevealDelay` 0.3 s, `RevealTime` 1.6 s, `RevealSteps` 6, `RevealDrop` 6 texels, `MaxFrameStep` 0.066 s |

Generator `CONFIG` (baked, needs a re-run): `palette` (all colours above), `output_width` (pixelation: fewer texels = bigger), `and_scale`, `subtitle_scale`, `pixelation` (preset), `face` (bevel, wear, gradient, mottle), `face_block`, `face_block_inner`, `face_dither`, `title_density`, `ornament_shadow`, `letters` / `and_letters` / `subtitle_letters` (`extrusion_depth`, `extrusion_dir`, outline, shadow), `ornament_dither`, `backing_dither`, `backing` (pad, close, fade, opacity), `gear_step_texels`, `gear_max_frames`. In `compose.py`: `ORNAMENT_DENSITY`, `BACKING_BLOCK`, `LAYOUT`.

## Animation
Each turning gear is a flipbook of pre-lit frames over its symmetry period (360 / gcd(teeth, spokes or holes)), ~1 texel of travel at the rim per frame, so the loop is seamless and the light stays where it is (rotating the texture would turn its highlights and shimmer). Frame rates 2.5-6 fps (stepped). Clockwise, one per place (user's direction, 2026-11-29): ring behind "Guns" 4 deg/s, gear left of "Guns" 14, skull ring 7; the small gear beside the ring is still.

**Gear train** (`TRAIN` in `compose.py`): the wheel (16 teeth, clockwise 9 deg/s) drives a 6-tooth idler (counter-clockwise 24 deg/s), which drives the 8-tooth gear right of "Balloons" (clockwise 18 deg/s). Meshing gears turn opposite ways, at speeds in the inverse ratio of their teeth; all three share one tooth pitch (35.9 units on the pitch circle, tooth depth 17) and sit at their pitch-circle distance. `mesh_phase` turns each driven gear so its teeth sit in its driver's gaps (least overlap at the contact point); over a turn the teeth never collide by more than a quarter of a texel. Directions checked on the sheets (frame 0 against a frame a third of a tooth later): all within 1 deg of the intended turn. The reveal fades the emblem in 6 steps while it settles 6 texels, then the subtitle. The lettering never moves.

## Changing the logo
1. Edit `CONFIG` (art) or `LAYOUT` / glyph lists in `compose.py` (composition, lettering).
2. `pip install -r Scripts/Art/title_logo/requirements.txt`, then `python Scripts/Art/title_logo/make_title_logo.py --background <menu screenshot> --gif`; compare `Saved/TitleLogo/candidates/w*/` (`Preview.png`, `Animation.gif`) and `Saved/TitleLogo/master/`.
3. In the editor (not in Play): `py "Scripts/Editor/import_title_logo.py"`. No C++ rebuild: layers come from `DA_TitleLogo`. Until the import has run, new textures are shown with the old layer table (misplaced layers, gear sheets cut into the wrong cells).

## Verification
`py "Scripts/Editor/capture_title_logo_pie.py" 16` (MainMenu open, not in Play): screenshot in `Saved/Screenshots/WindowsEditor/`. Wait ~16 s: an unfocused editor runs Play at ~3 fps and the reveal clock advances at most `MaxFrameStep` per frame. The widget logs its placement (`TitleLogo: viewport ..., px per texel ..., logo ... at x,y`).

## Known limits
- 1440p uses 2x (39 % of the height); a fractional 2.7x would fill the box but with uneven texels.
- The screen-space cursor is not filtered like the panel was; its colours are matched to the filtered arrow (`ScreenCursorColor`).
- `SubtitleOffset` / `SubtitleScale` move the subtitle and its rods but not the backing under them; large moves need the generator.
- `MenuColumnCentre` is measured, not linked to `UMainMenuWidget::ListPosition`; update it if the menu column moves.
- "and" and "Director's Cut" are ~15 and ~12 texels high; smaller canvases make them hard to read.
