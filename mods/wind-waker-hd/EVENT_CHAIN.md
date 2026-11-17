# WWHD: event → haptics chain (overview)

Game event → hook (source) → data → effect (effects chat). Details: `PLAN.md`, `catalog/EVENTS.md`.

**Sources:** **C** collision hook, **D** damage reaction, **A** animation sound, **S** sound tap (done), **V** game rumble (done), **K** environment state, **P/B** Link/boat actor state, **L** Link action hook.

## Link (body-centred)
| Event | Type | Source | Data |
|---|---|---|---|
| Sword swing / spin attack | impulse | A, S | swing type |
| Sword hits (+ material: flesh/metal/stone/wood) | impulse | **C** | target, material, direction |
| Parry / blocked / shield gets hit | impulse | **C** (attack meets shield) | strength, direction |
| Damage taken | impulse | P (HP change) + C | strength, direction of the attacker |
| Bow: draw, release, arrow hits | continuous → impulse | S/P, C | draw time, hit position |
| Hookshot / grappling hook | impulse + continuous | S | latch, pull |
| Landing / falling | impulse | P + ground | fall height, material |
| Footsteps (later, "maybe") | impulse | A + ground | material |
| **Boat:** speed, waves, sail, rudder, cannon | continuous + impulse | **B**, S | speed, wave height, sail state |
| **Action change** (ladder, climbing, hanging, pushing, rolling, rope, swimming, sliding, crawling…) | state + duration | **L** = action hook `commonProcInit` | action name, start/end |
| Rhythm inside the action (rungs, climbing grips, steps) | impulse | A (animation sounds) | per step |
| Stairs / slope | derived | A + height change + ground | up/down, material |

### Link actions (hook L, done: `commonProcInit(proc)` canonical `023DFDD8` / EU `023DFDDC`, previous action `mCurProc` +0x65F0; 218 ids, groups in `catalog/link_proc.tsv`)
| Group | Actions (excerpt) |
|---|---|
| Ladder | `LadderUpStart/Move/UpEnd`, `LadderDownStart/End` |
| Climb / hang | `ClimbUpStart`, `ClimbMoveUpDown/Side`, `HangStart/Move/Climb/Up`, `HangWallCatch` |
| Push / pull / carry | `PushMove`, `PullMove`, `GrabUp/Throw/Put`, `GrabHeavyWait` |
| Jump / roll / land | `FrontRoll(Crash)`, `SideRoll`, `BackJump(Land)`, `Land`, `LandDamage`, `Fall` |
| Rope / Deku Leaf | `RopeSwing`, `RopeUp/Down`, `FanGlide`, `FanSwing` |
| Slide / ice / swim | `SlideFront/Back(Land)`, `IceSlip…`, `SwimMove/Up/Wait` |
| Sneak / crawl | `CrawlStart/Move/End`, `WHide…` (pressed against the wall) |
| Combat actions | `JumpCut`, `CutRoll`, `SideStep`, `NockBackEnd`, `LargeDamageWall` |

## Enemy (world, with direction)
| Event | Type | Source | Data |
|---|---|---|---|
| Heavy step / stomp | impulse | **A** + actor size | distance, size (`scale`) |
| Roar / loud call | impulse | A/S (enemy `CV_` sounds) | distance, volume |
| Attack (strike, bite, grab) | impulse | C (attack active), A | direction |
| Takes damage / dies | impulse | **D** | strength |
| Boss phases (transformation, collapse, sand dive) | sequence | S, **V** | per boss (16 boss actors) |

## Environment (world or global)
| Event | Type | Source | Data |
|---|---|---|---|
| Rain / thunderstorm | continuous | **K** (rain intensity) + S | intensity |
| Thunder / lightning | impulse | S | distance |
| Wind | continuous | K (wind direction/strength) | direction |
| Earthquake / ground rumble | continuous | V + S (`JINARI`) | intensity |
| Explosions, things breaking, doors | impulse | S (+ C) | distance, direction |

## Shared systems (where most enemy/combat sounds come from)
| System | What it does | Meaning for us |
|---|---|---|
| **Collision** (`d_cc_uty`, collision objects have a hit-sound field `mSe` at +0x1C, for attacker and target) | plays the hit sound by attack type × hit material | **one** hook gives every hit: who, what, with what, where, direction |
| **Damage reaction** (`c_damagereaction.cpp`, `enemy_seStart`) | shared hit/death reaction for many enemies | enemy takes damage / dies, with actor |
| **Animation sounds** (`JAIZelAnime::startAnimSound`) | sounds tied to animation frames: footsteps, stomps, roars, swings | the hook gives the actor + sound ID; this is where "large enemy stomps" comes from |

## Hook order (by coverage per hook)
1. **Link action hook**: one hook, all 167 actions, very cheap.
2. **Collision hook**: all hits, parry, shield.
3. Animation sounds with actor + size (stomps, roars, steps).
4. Damage reaction, boat state, environment state.

Notes: enemy `CV_` sounds (roars) count as "yes"; only Link/NPC speech stays "no". Stairs = derived event (own idea). Addresses here are EU (decomp); hooks need canonical ones (`tools/recomp/builds.py`).
