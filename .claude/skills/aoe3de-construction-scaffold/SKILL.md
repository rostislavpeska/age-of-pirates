---
name: aoe3de-construction-scaffold
description: "Choose, attach and check the shared bamboo scaffold of an AoE3 DE building site: which model stands at each construction step, which size fits the walls, special cases (docks, wonders, rice paddy). Use when wiring or reviewing the construction stages of a building or wonder."
---

# The scaffold of an AoE3 DE building site

**The scaffold is never part of the building model.** It is a separate model of the game. The building's animfile names it,
the engine shows it, and nothing turns or scales it. Our work is one construction model (`_con`) and the right names in the XML.
What belongs in `_con` itself: [aoe3de-building-states](../aoe3de-building-states/SKILL.md), section 4.

## 1. The four steps

`<logic type="BuildingCompletion">` holds the steps; each names a `<submodel>`.

| Step | Main model (component) | Attached to it | What a player sees |
|---|---|---|---|
| `p0` | `asi_NxN_stage1` | nothing | low bamboo fence, piles of material |
| `p33` | `asi_NxN_stage2` | `asi_NxN_frame` | high fence, bare timber frame of a house |
| `p66` | our `_con` | `asi_NxN_stage2` | our unfinished building in the high fence |
| `p100` | finished building | flags, smoke | |

All files: `buildings\asian_civs\construction\`. The last step in XML:

```xml
<submodel>korean_x_construction_03<attachment>scaffold<component>scaffold<assetreference type="GrannyModel">
        <file>buildings\asian_civs\construction\asi_4x4_stage2</file></assetreference></component>
      <anim>Idle<component>scaffold</component></anim></attachment>
  <component>korean_x_site<assetreference type="GrannyModel"><file>buildings\korean_x\korean_x_con</file></assetreference>
    <decal>... the ground of the site ...</decal>
    <attach a="scaffold" frombone="ATTACHPOINT" tobone="ATTACHPOINT" syncanims="0" /></component>
  <anim>Idle<component>korean_x_site</component></anim></submodel>
```

- `ATTACHPOINT` is the origin of a model, not a bone. No scaffold and no construction model has a bone of that name; that is no defect.
- **Main model or attachment:** the 17 wonders of the game do it the other way round at `p66` (scaffold is the main model, `_con`
  attached). Both ways work. The ground picture belongs to the main model.
- **The shared timber frame stands only at `p33`.** At `p66` our own roof frame takes its place.
- **Give every step a ground picture.** A step without one shows the bare map for a third of the work. The game itself leaves it out
  at `p66` in 20 of its Asian chains, so it is a matter of looks, not an error. Usual: `2x2_construction_decal` in the
  size of the fence at `p0` and `p33`, the building's own ground at `p66`.
- Keep "construction" in the names of these submodels. Checks use it to tell the ground of the site from the ground of the building.

## 2. The size

Measure the **walls of `_con` between 0.3 and 3.6 m** high, not the roof and not the obstruction radius. Take the smallest fence that
leaves at least 0.65 m on each side (middle of both sides). Same size at every step, otherwise the fence jumps.

| Walls, longer side | Fence | Fence inside, X x Z |
|---|---|---|
| up to 5.2 m | 2x2 | 6.5 x 6.6 |
| up to 7.2 m | 3x3 | 8.6 x 8.6 |
| up to 9.2 m | 4x4 | 10.9 x 10.5 |
| up to 11.3 m, wonders only | 5x5, with the frame `asi_4x4_frame` | 12.7 x 12.6 |
| up to 15.8 m on X and 11.3 m on Z, wonders only | 5x7 | 17.1 x 12.6 |
| up to 15.4 m, wonders only | 7x7 | 16.7 x 16.8 |

- An ordinary Asian building of the game never goes above 4x4. A market or stable with walls of 10 to 11 m keeps 4x4 and its walls cut
  through the bamboo.
- There is no 5x5 frame, no 3x5, 4x5, 6x6 or 7x9, and no `asi_*_stage3`. The long side of 5x7 lies on X and cannot be turned.
- Europeans have other sets (`constructions\NxN_stage1` to `stage3`), native peoples `nat_*`.

The rule gives the size the game itself uses in 83 of 95 measured Asian chains. The rest: villages, sacred fields, one Indian monastery and
two castles stand tighter in the game, two castles and the Torii Gates looser. Sizes and measurements: [references/measured.md](references/measured.md).

## 3. Special cases

- **Dock:** `constructions\dock_stage1` and `dock_stage2`, wood that reaches 2.2 m under water; no timber frame; no ground picture before `p66`.
- **Rice paddy:** 2x2 beside a field of 16 x 16 m; `p66` also attaches `paddy_con`, `ROOT` to `ROOT`.
- **Great Buddha:** a stage of its own instead of a roof frame: pedestal and half the body, posts inside, the head on the ground, 7.1 of 12.4 m.
- **Agra Fort:** own `asi_7x7_agra_stage1` and `_frame`, then the common `asi_7x7_stage2`. The only construction model of the game with
  scaffold pictures in its own mesh. Do not copy that.
- **A slim tower** may take one size less; the bamboo then runs through its foot (Japanese Fortified Castle).
- **Walls, gates and native houses** have no steps at all. Forts, churches and mines use other steps (`p25`, `p50`, `p75`): read the
  donor's file first.
- **Every age look has its own full chain.** `p0` and `p33` may share submodels, `p66` names the `_con` of that age.

## 4. Check it

```bash
python .claude/skills/aoe3de-construction-scaffold/scripts/scaffold_check.py --art MOD/art buildings/korean_x/korean_x.xml
python .claude/skills/aoe3de-construction-scaffold/scripts/scaffold_check.py --art AOP/art --art ADDON/art --only korean buildings/asian_civs/castle/castle.xml
python .claude/skills/aoe3de-construction-scaffold/scripts/scaffold_check.py --game buildings/asian_civs/bansho/bansho.xml
```

About a second. It prints each step with its models and ground, the walls and the free space on every side. **FAIL** (exit 1): a model or
submodel that does not exist, an attachment that is not defined or never used, bamboo inside our own model. **LOOK**: another size
fits better, the fence changes size, a step without ground, the shared frame still there at `p66`. A LOOK is a question, not a fault:
decide with a picture of `_con` inside the fence, seen from above and from the player's angle.

Then: `attachment_check.py` (**aoe3de-model-attachments**), the ground check of the project, and in the game one slow build through
every step.

## 5. Known limits

- Nothing here was watched in the running game (27 December 2026); all of it is read from files.
- Unknown: what `bone_construction_hammer_01` and the other work bones do, where the sound of building comes from, and whether main model
  or attachment moves the hit-point bar.
- Compressed models are not measured; the check says so.

Audit record `2026-12-27-claude-opus-5.6-scaffold-01`. Related: **aoe3de-building-states**, **aoe3de-model-attachments**, **aoe-xml**,
**aoe3de-model-test-unit**.
