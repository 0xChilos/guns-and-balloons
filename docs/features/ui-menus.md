# UI, menus and the navigation panel

> **Status:** In progress (main menu: scene done, widget in progress; pause menu: built, not yet tested in game; death screen: built, checked in PIE; gameplay music: built and compiled, not yet heard in game) · **Owner:** Rostik · **Updated:** 2026-11-28

## Why
As little non-diegetic interface as possible. During play, information comes from the gauges in the basket.

## Main menu
Level launch is a reusable Blueprint/C++ `StartLevel` method on the game-instance launch subsystem. Any menu can supply the shared setup and an optional destination map; the method validates it, carries it across travel and starts the level. The main menu uses this same method.
| Item | Action |
| --- | --- |
| Continue | Continue the last run (disabled until there are saves) |
| New Run | Start a new run: the first level (Forest) opens right away |
| Credits | Authors: Oleksii Nahorniak, Ivan Luzhanskyi, Ivan Petrenko, Rostyslav Ivliev |
| Options | On/off switches (below) |
| Quit | Quit the game |

- **Background:** its own level `MainMenu` with the in-game balloon (`SK_Balloon`) slowly bobbing and swaying, seen through the same filter as the game (`MI_OilyDepths`).
- **The menu is filtered too:** it is a panel in the 3D scene in front of the camera, not an overlay, so it gets the same low resolution, dither and grain.
- **Layout:** top left, the title logo (2026-11-29, generated): **Guns** / a small **and** between two spear rods / **Balloons** in heavy gothic lettering (warm ivory-gold faces, burgundy depth, near-black outline) on a gothic-industrial emblem: a large ring gear framing a gothic window with a rose window and pinnacles behind **Guns**, brass gears and pipes, a rail under **Balloons** with a skull medallion, and **Director's Cut** centred under the whole emblem, between two short spear rods. It is drawn in screen space over the menu panel, so the filter does not grade it; its PS1 look is baked into its textures ([tech/title-logo.md](../tech/title-logo.md)). Six gears turn (stepped flipbooks): the ring, the left gear and the skull ring clockwise, and a gear train on the right (the wheel drives a small idler, which drives the gear right of **Balloons**; neighbours turn opposite ways), and when the menu opens it fades in while settling into place, then the subtitle. The item list sits below it on the left, with no box: the items float on a soft dark haze from the left edge; a small `V1.0 RELEASE` sits bottom right (from the project version).
- **Feel:** a hovered item eases right, warms to the stove/searchlight colour, and gets a small marker and an underline that draws itself; nothing snaps. The menu fades in when the level opens.
- **Sounds:** from one steampunk-clock recording (`Main_Menu_Button_Click`): a click plays its high tick, moving the cursor onto a row plays its lower, quieter tock (once per row entered; not on the disabled Continue). Silent while SFX is off.
- **Music:** `Main_Menu_OST` plays quietly in a loop for as long as the menu is open, fading in when the level opens. Switching Music off fades it out; switching it on starts it again from the top.
- **Mouse only:** hovering an item selects it, LMB confirms. No keyboard navigation. The cursor is drawn inside the menu so it is filtered too.
- **Options:** three switches, each flipped by a click and saved for the player at once: **Music** ON/OFF, **SFX** ON/OFF, **Tutorial** YES/NO (all on by default). SFX already mutes the menu click and Music the menu and gameplay music; there is no tutorial yet, and when it is added it must honour its switch.
- **Returning to the menu** (Quit to Menu, end of run) reloads the `MainMenu` level; the run's state is lost unless it was saved.
- **Level setup:** the New Run setup page was removed (2026-11-15); runs use `UBalloonRunSubsystem::LevelOptions` with the run's biome. The launch settings remain: Biome (Forest/Field/City/Desert), Cycle (fixed Day/Night), Flight Height (m), Level Width (m), and Distance to Nemesis (m behind the route start). The same setup is available under the Level Generator's **Start Options** (enable **Use Start Options**). A menu launch takes precedence over editor settings and is consumed once. Numeric defaults and UI ranges are prototype tuning: height 100 m (0-1000), width 600 m (1-2000), nemesis distance 250 m (0-5000). Enemy, obstacle, item and fog densities use authored config/environment settings and are not launch controls. Existing spawn switches still apply.

| Parameter | Value | Note |
| --- | --- | --- |
| Camera framing | location (-3000, -750, 520), pitch 2°, FOV 50° | TBD, tune by eye |
| Balloon facing | yaw −76° | The propeller faces away from the camera, hidden behind the basket |
| Time of day | night: moon 0.65 lux (cool), sky light 0.15, teal distance fog; night sky with stars and a moon disc (`MI_MenuNightSky`) | Menu only. TBD |
| Menu atmosphere | volumetric fog on (scattering 0.6, extinction ×2, from 15 m to 200 m) | Menu only; gameplay levels keep volumetric fog off. TBD |
| Searchlights | 2 narrow beams (4° cone, 3000 cd) from behind the camera, out of frame, grazing the balloon | Soft light on part of the balloon, never full. TBD |
| Background | `SM_Factory_B` ×2 (chimney smoke), `SM_JammerTower`, 11 × `SM_Pine_Tall_B`, 150–250 m away | Hidden in the smoke: only the upper parts (chimneys, pine tops, mast) show. TBD |
| Smoke | 12 Local Fog Volumes, faintly glowing: a low band along the horizon and banks around the background | Swallows the bases; static. TBD |
| Title | logo 352 x 280 texels at whole screen pixels per texel (2x at 1080p and 1440p, 4x at 2160p: 52 % of the height at 16:9), top margin 3 %, left margin at least 2.5 %, its lettering centred over the menu column where the margin allows; antique-parchment letters, ornaments on the scene's texel size; "and" 40 % and "Director's Cut" 37 % of the main lowercase height, centred under the emblem; with the logo the items start just under its bottom edge (16 rows; at most y 610, was 480). The arrow cursor is drawn above the logo. All parameters in [tech/title-logo.md](../tech/title-logo.md) | `DA_TitleLogo` (placement, look, animation), `Scripts/Art/title_logo/make_title_logo.py` CONFIG (art). TBD, tune by eye |
| Menu colours | `AMainMenuScreen` Brightness 0.45 | Balances the unlit menu against the scene's exposure. TBD |
| Click / hover sound | high tick: from 0.09 s, 0.34 s long; low tock: from 1.12 s, 0.24 s long; 0.04 s fade each | `UMainMenuWidget` ClickSound / HoverSound. TBD, tune by ear |
| Menu music | volume 0.25 (the track is mastered at about −14 LUFS), 2 s fade-in, 0.75 s fade-out | `AMainMenuPlayerController` MusicVolume, MusicFadeIn, MusicFadeOut. TBD, tune by ear |
| Balloon bob | 15 cm, 8 s period | TBD |
| Balloon roll / yaw sway | 1.5° / 12 s, 3° / 24 s | TBD |

## Pause menu
Esc (or P) pauses the game; the same key, or Return to Game, resumes it.

| Item | Action |
| --- | --- |
| Return to Game | Close the menu and unpause |
| Quit to Main Menu | Reload the `MainMenu` level; the run is lost |
| Leave the Game | Quit the game |

- **Not a level:** a filtered panel in front of the player's camera, spawned in the gameplay level, so the frozen moment stays behind it and the run's state is kept.
- **Look:** the main menu's font, rows, hover, sounds and pixel cursor, with less detail: a centred **PAUSE MENU** title with a thin rule under it at the top, the three items centred below it, no haze, no version label. The crosshair is hidden while paused.
- **Background:** the whole screen is smoke, but see-through: three layers of swirling smoke drift and rise at different speeds over the frozen frame, slowly thickening and thinning. No part is ever clear, it is a little denser towards the edges, and the game stays visible through it everywhere.
- **Mouse only**, like the main menu. In the editor Esc stops Play In Editor, so use P there.
- **Hint:** during play a small key cap `[P] PAUSE` sits in the bottom-right corner, filtered like the menus. It is bright for the first 10 s, then dims but stays; hidden while the menu is open.

| Parameter | Value | Note |
| --- | --- | --- |
| Veil | dark teal, alpha 0.22 | `UPauseMenuWidget` VeilColor; only so the text reads. TBD |
| Smoke | grey (0.16, 0.17, 0.16); layers: tile 1700 / 1050 / 640 px, drift (−14, −6) / (22, −14) / (−30, −24) px/s, opacity 0.30 / 0.26 / 0.20 | SmokeColor, SmokeLayers. Together about 0.3–0.6 opaque. TBD |
| Thinnest smoke | 40 % of the densest | SmokeFloor: keeps the whole screen smoky. TBD |
| Edge smoke | up to 0.45 extra in the corners | EdgeSmoke. TBD |
| Smoke breath | −20 % over 7 s, layers out of step | SmokeBreath, SmokeBreathPeriod. TBD |
| Hint | bright 10 s, then opacity 0.4; 64 / 48 px from the corner | `UPauseHintWidget` BrightTime, DimmedOpacity, Margin. TBD |
| Layout | title at 230 px, items from 470 px (of 1080) | TitleTop, ListTop. TBD |
| Fade-in | 0.25 s | TBD |
| Keys | Esc, P | `ABalloonPlayerController` PauseKeys. TBD |

## Death screen
Shown when the engine is destroyed (`UEngineHealthComponent`: enemy hits, the airship's turrets). Team decision 2026-11-15: of three drafts (dark red smoke, blackout, silent-film title card) the title card was picked.
- **Death sequence:** the stove goes up in a big blast and the world runs at 0.3 speed for 2 s; the hands stop, the pause hint disappears, P/Esc do nothing. Then the world pauses under the screen.
- **Screen:** a silent-film title card over the frozen game, which is washed in sepia with film grain and dark corners; the grain jumps ~6 times a second (was 12); the card itself stays steady, without flicker (2026-11-15). A double line border around a dark field holds three things, all in English:
  - the title **ENGINE DESTROYED**;
  - what destroyed the engine, from the last hit: SHOT DOWN BY A TOWER CANNON, SHOT DOWN BY A CROP DUSTER, HIT BY THE AIRSHIP'S ROCKET, BLOWN UP BY A PARACHUTE MINE, HIT BY AN AA MISSILE, BROUGHT DOWN BY A FLOCK OF BIRDS, CAUGHT BY THE NEMESIS AIRSHIP (its turrets), otherwise THE ENGINE GAVE OUT;
  - two rows: **RETURN TO CHECKPOINT** and **MAIN MENU** (2026-11-15, replaced TRY AGAIN). During a run, RETURN TO CHECKPOINT goes back to the run's last checkpoint (the state at the last completed level) and opens the shop, then the failed biome is played again ([safe-zone](safe-zone.md)); a level played on its own just restarts. MAIN MENU opens the main menu; the run is lost, as with the pause menu's QUIT TO MAIN MENU. The rows take a click only after 1 s, so panicked clicking from the fight can't press one.
  - The item in hand is not drawn while a menu panel is up (death screen, pause): a gun raised to the eye sits nearer to the camera than the panel and covered the death screen (2026-11-15). The gun stays where it is; it is only hidden until the pause menu closes.
- Same font, rows, hover, sounds and pixel cursor as the other menus; mouse only. The panel is masked and dithered (PS1 stipple instead of soft transparency).
- No run statistics (decided 2026-11-15).
- **Test level:** `/Game/Scenes/DeathScreen_Test` (built by `Scripts/Editor/create_death_screen_test_level.py` from Enemies_Test): an `ADeathScreenPreview` plays the death 6 s after Play (`Delay`, `Cause`), and RETURN TO CHECKPOINT restarts the level, which shows it again. In any gameplay level the console command `DeathScreen` does the same.

| Parameter | Value | Note |
| --- | --- | --- |
| Slow motion | 2 s at 0.3 speed | `ABalloonPlayerController` DeathSlowMoTime, DeathTimeDilation. TBD |
| Blast | `NemesisFx::FineExplosion` × 2.5 at the stove | TBD |
| Click delay | 1 s | `UDeathScreenWidget` InputDelay. TBD |
| Film | grain 0.18, 6 frames/s, sepia wash | GrainOpacity, FilmFrameRate, SepiaColor. TBD |

## Gameplay music
- `Gameplay_OST` plays while the player is on the balloon: from its start on every new level (a new run, TRY AGAIN, the next level), then in a loop.
- **Silent in menus:** the main menu has its own music; the pause menu (and the shop, when it exists: any menu that takes the input) pauses it, and closing the menu resumes it where it stopped. On the engine's death it fades out and stays off over the death screen.
- Honours the Music switch.

| Parameter | Value | Note |
| --- | --- | --- |
| Gameplay music | volume 0.25, 1.5 s fade-in at level start, 1 s fade-out on death | `ABalloonPlayerController` MusicVolume, MusicFadeIn, MusicFadeOut. TBD, tune by ear |

## Navigation panel (in the basket)
The panel in front of the player, through which the [balloon is controlled](balloon-controls.md).

| Gauge | Shows | Look |
| --- | --- | --- |
| Radar | Enemy objects on the map; distance marks to the airship | Retro two-colour monitor |
| Speedometer | Current speed | Minimalist, like on old trains |

The speedometer reads the current speed from the flight component, which already includes inertia; no extra smoothing is needed. Needle position: `Clamp(CurrentSpeed / Scale, 0, 1)`. Zero on the scale is 0 cm/s, so at minimum speed the needle stays right of zero.

| Speedometer parameter | Value | Note |
| --- | --- | --- |
| `SpeedometerMaxSpeed` | 0 | 0 = use `MaxSpeed`; a positive value sets the full scale in cm/s. Needs tuning. |

**Enemies on the radar** (2026-11-15). Every enemy in the level shows: small dot = rockets, mines, AA missiles, bird flocks, beacons; larger dot = crop dusters, bombers, cannon towers, AA balloons; an oval about four times a plane dot = the nemesis airship (it filled the whole screen and hid the planes; shrunk 2026-11-15, then enlarged a little the same day). Distance is on a square-root scale, so enemies close to the balloon sit clearly off the centre icon (a crop duster 30 m away is at a third of the radius, the airship 250 m behind near the rim). This covers the C++ enemies and the team's Blueprint enemies the level generator places (BP_TurretTower, BP_Lighthouse, BP_BirdFlock, BP_RocketBalloon). An enemy leaves the radar the moment it stops being a threat, not when its wreck is gone: a plane as soon as it is shot down (it still falls for a few seconds), a cannon tower when its cannon or fuel tank blows up (the tower keeps standing), a beacon when its lamp is shot out, a bird flock when it is scared off. Checked 2026-11-15 in PIE: the dot is gone within 0.6 s for a crop duster and a tower. The team's Blueprint enemies (BP_TurretTower etc.) still drop off only when their actor is destroyed. Each enemy also drives the warning lamp:

| Enemy | Lamp orange / red within | Note |
| --- | --- | --- |
| Rocket, mine, AA missile, birds | 60 / 25 m | TBD |
| Crop duster, bomber | 200 / 80 m | TBD |
| Nemesis airship | 300 / 150 m | TBD |
| Cannon tower | 180 / 60 m | its range is 180 m. TBD |
| AA balloon | 40 / 25 m | engages within 25 m. TBD |
| Beacon / lighthouse | never | does no damage itself |

**Radar jamming.** Near a jammer tower the radar turns into static: flickering snow, torn rows, a stuttering sweep and ghost targets jumping around the screen. The real targets disappear, so the player can't tell where attacks come from. The state builds up as the balloon gets closer to the jammer (full from 25 % jammer strength, TBD) and clears when the balloon leaves its radius or the jammer is shot down. The warning lamp keeps working: it shows how close the threat is, not its direction. The jammer reaches 120 m (`BP_JammerTower.JamRadiusM`, was 250 m; TBD), so full static starts about 90 m from the tower. **Shooting the dish down** (one hit from any weapon, `DishHealth`) ends the jamming at once: the dish falls off and `RadarJam` drops to 0. Checked 2026-11-15 in PIE: `BP_JammerTower` writes `RadarJam` (0.38 at 76 m), one rifle hit on the dish takes it to 0, with two jammers the stronger one wins, and the level generator places `BP_JammerTower` in the City (`DT_City_Placement`). In the City biome the radar is jammed, see [biomes.md](biomes.md). The engine's gauges are on the engine itself, see [engine-stove.md](engine-stove.md).

## Open questions
- [ ] A detailed breakdown of the navigation panel: the full set of elements and how they look (TODO in the Director's Cut).
- [ ] Meta-progression between runs (the old `Legacy` item) is no longer in the menu; is it needed at all?
- [x] Pause menu: a filtered panel fixed to the camera (see above).
- [ ] Pause menu: should Options come back (Music/SFX/Tutorial while playing)? Left out at the user's request for now.
