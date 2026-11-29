# Title logo generator

Builds the layered "Guns and Balloons: Director's Cut" main menu logo. Everything is generated: the
lettering from `fonts/UnifrakturCook-Bold.ttf` (SIL OFL 1.1) with logo adjustments, every ornament as a
lit height field, reduced once to a texel grid with limited colour ramps. `reference/LogoConcept.png` is
the art-direction reference only; nothing is cut out of it.
Full reference: [docs/tech/title-logo.md](../../../docs/tech/title-logo.md).

```
pip install -r requirements.txt
python make_title_logo.py --background <menu screenshot> --gif     # candidates + chosen width
python make_title_logo.py --only --no-write --width 384            # try another density, write nothing
```

| File | Contents |
| --- | --- |
| `make_title_logo.py` | CLI, `CONFIG` (palette, density, depth, dithering, backing, flipbooks), outputs |
| `logo/compose.py` | `LAYOUT` (composition in design units), lettering glyph lists, layer build, backing |
| `logo/typography.py` | Word setting, face shading, extrusion / outline / shadow |
| `logo/ornaments.py` | Gears, gothic window, pinnacles, pipes, spear rods, skull, drips |
| `logo/raster.py`, `logo/materials.py` | Light, reduction to texels, colour ramps |
| `layout.json` | Written by the generator: canvas, layer offsets, flipbook frames; read by the editor import |

Outputs: `Content/UI/TitleLogo/Logo_*.png` (then run `py "Scripts/Editor/import_title_logo.py"` in the
editor), `Saved/TitleLogo/candidates/w<width>/` (`Logo_Combined.png`, `Preview.png`, `Animation.gif`),
`Saved/TitleLogo/master/` (4x master per layer, for paint-overs).
