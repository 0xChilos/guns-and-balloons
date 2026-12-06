# Nemesis airship and enemies

> **Status:** In progress (airship, turrets, rockets, bomber, mines, crop duster, biome enemies, AA gun: C++ prototype; some enemies still use placeholder cubes) · **Owner:** Vano · **Updated:** 2026-12-06

## Why
Constant pressure that drives the player forward. The distance to the airship is the main measure of danger.

## How it works
- A big airship **always pursues** the player. It **cannot be destroyed**.
- It flies **along the balloon's trail** at the **balloon's speed without fuel** (the minimum). It catches up only when the balloon actually flies slower: stuck against an obstacle, braking with the wings, etc.
- **No ramming.** If the balloon is closer than the turret distance, **the turrets kill the player**: the run ends. Closer than the warning distance, the turrets turn towards the balloon.
- **The attack type depends on the distance** to the balloon. The attacks are the same on every level.

| Band | Attack |
| --- | --- |
| Turrets (closest) | Death |
| D1 | Rockets |
| D2 | Bomber (one) drops mines on parachutes |
| D3 (farthest) | Crop dusters with guns |

- **Damage** hits the basket and is taken from the engine's health (see [engine-stove.md](engine-stove.md)).

## Enemies
| Enemy | Behaviour | Counter |
| --- | --- | --- |
| Rocket | Fixed trajectory (a curve) to an intercept point; not guided, doesn't self-detonate. Damages only on a direct hit on the basket + slows the balloon | Dodge (change course/speed) or shoot it down with one shot |
| Bomber | One; takes a position ahead of and above the balloon and never changes it until shot down. Drops parachute mines from the left wing, from under the fuselage, then from the right wing, around the balloon's course | Shoot it down (the wing engines are visible from behind) or fly around the mines |
| Parachute mine | Descends slowly | Fly around it or shoot it |
| Crop duster | Launches from the airship, takes a position to the right or left of the balloon (a random side; the free one if the picked side is taken) and never changes side or distance until shot down; fires at the basket | Hit the engine or the fuselage. The engine sticks out about 1.9 m ahead of the nose (lengthened twice on 2026-12-06 to make it easier to see); the engine casing is wider than the body, and three bent exhaust pipes per side, spaced apart, curve out from its lower part and up, and cough fire while it runs (2026-12-06; no smoke), so the eye goes to the engine. A body hit that does not down the plane leaves a hole, throws splinters, makes the plane jink sideways and rock slowly, like a plane shoved by a gust, each swing smaller, before it flies back to its slot, and the body smokes grey, more with every hit |

Planes don't change altitude. They never fly through the balloon, other enemies (the airship, towers, beacons, AA guns) or each other: at their height a plane flies around them, and planes keep a gap between them. Enemies shoot straight at the basket, with no correction for bullet drop. Biome enemies (tower cannon, beacon, birds, patrols, AA gun) are described in [biomes.md](biomes.md).

## Damage to the engine
The engine has **100 HP**. Values from the team's damage table (2026-11-15), in the code; still prototype values (TBD), to be tuned after playtests.

| Enemy | Damage per hit | How often | Max per cycle | Hits to kill |
| --- | --- | --- | --- | --- |
| Airship turrets | Instant death | When the basket is within 30 m of the airship | — | — |
| Rocket | 25 + the balloon slows by 20% for 3 s | One every 10 s, at most 2 in the air | 25 | 4 |
| Parachute mine (bomber) | 30, the same anywhere within a 4 m radius | One every 7–10 s | 30 | 4 |
| Bomber | No direct damage, only through mines | — | — | — |
| Crop duster (also lava patrols) | 3 per bullet | A burst of 6 every 4 s (0.5 s warning before each burst) | 18 per burst | 34 bullets, ≈ 6 full bursts |
| Tower cannon (desert) | 12 | One shell every 5 s (aims 2 s, reloads 3 s). Destroyed by 1 shot at its fuel tank or 4 / 3 / 2 hits on the cannon (revolver / shotgun / rifle) | 12 | 9 |
| AA gun (all biomes) | 50 per homing missile | One missile at a time, the next 5 s after the last is gone (1 s warm-up before the first); only within its 25 m radius, the missile blows up harmlessly when the balloon leaves it | 50 | 2 missiles |
| Bird flock (field) | 3 per bird; 0 once scared off | A bird is gone after it hits; one active flock at a time | 15 per flock | ≈ 7 flocks |
| Beacon (desert) | None | Calls one crop duster when it spots the balloon, then one more every 12 s while it keeps the balloon in its beam and fewer than 3 crop dusters attack | — | — |

**Crop duster limits** (team decision 2026-11-15, cooldowns raised 2026-12-06, TBD): at most **3 crop dusters attack at once** on the map, whoever sent them. The airship launches its own one at a time, the next 25 s later, at most 2 of its own. A beacon adds one when it spots the balloon and, while it keeps it in its red beam, one more 12 s after there is room. A patrol is one crop duster and joins the attack only while fewer than 3 are attacking.

Bullets and shells (crop duster, tower cannon) count only if they pass within 1.3 m of the basket's centre. Rockets and AA missiles need a direct hit; a mine hits everything within its radius.

## Parameters
| Parameter | Value | Note |
| --- | --- | --- |
| Airship speed | = the balloon's minimum speed | `MinSpeed` from `UBalloonFlightComponent` |
| Turret / warning distance | 30 m / 50 m | Prototype, from the airship's nose to the basket |
| D1 / D2 / D3 | 30–100 m / 100–220 m / > 220 m | Prototype |
| Rocket: speed, damage, slowdown | 25 m/s, 25, −20% for 3 s | Prototype |
| Rockets: cooldown / limit | 10 s / 2 | Prototype (was 7 s) |
| Bomber: cooldown / limit | 30 s / 1 | Prototype (was 18 s; 2026-12-06, level too hard) |
| Airship crop dusters: cooldown / own limit | 25 s / 2 | Prototype (was 15 s; 2026-12-06, level too hard) |
| Beacon: crop duster call cooldown | 12 s | Prototype (was 7 s; 2026-12-06, level too hard) |
| Hits to shoot down a plane | Engine: 1 from any weapon. Fuselage: revolver 4, shotgun 3 (one shot = one hit), rifle 2 | Decision 2026-11-14 |
| Mines in the air at once | 3 | Prototype |
| Mine damage radius | 4 m | Prototype (was 8 m, then 5 m) |
| Engine health | 100 (the balloon's shared health, also repaired by the wrench; 2026-12-06) | TBD, prototype |
| Airship height above the balloon's trail | 15 m | Prototype |

## Dependencies
[Balloon controls](balloon-controls.md), [Stove engine](engine-stove.md), [Weapons](weapons.md), [Safe zone](safe-zone.md) (the airship tows the balloon), [Biomes](biomes.md) (biome enemies). Technical: [tech/nemesis-airship.md](../tech/nemesis-airship.md).

## Open questions
- [ ] The rocket's slowdown doesn't take the balloon below `MinSpeed`, so at minimum speed it has no effect and the airship doesn't catch up. Let the slowdown go below the minimum?
- [ ] How does the story explain the enemy airship towing the balloon in the safe zone?
