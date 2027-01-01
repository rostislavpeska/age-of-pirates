# data XML - the compiled family

Every `data/*.xml` here has a `.xml.xmb` twin (22/22); `data/abilities/*.xml` too; `data/tactics/*.tactics` are plain
(only one has a twin). Rule: rebuild the twin of every file that HAS one, never add a twin where none exists unless told.

## Files and what lives in them

| file | records | keyed by | notes |
|---|---|---|---|
| `protomods.xml` | `<unit id name>` protounits (units, buildings, wagons, sockets, projectiles) | `id` + `dbid` (same number) | fields: `animfile`, `tactics`, `icon`/`portraiticon` (`resources\art\...png` under `data/wpfg`), `displaynameid`/`editornameid`/`rollovertextid`/`shortrollovertextid`, `obstructionradiusx/z`, `placementfile`, `deadreplacement`, `unittype`*, `flag`*, `train`/`tech` (command panel), `command` (abilities). Semantics: [shared XML reference](../../aoe3de-reference/references/data_xml_guide.md), ProtoUnits sections |
| `techtreemods.xml` | `<tech name type>` with `<prereqs>` + `<effects>` | `name` | effect grammar: guide lines 1333-2146; shadow techs (`type="Normal"` + `<flag>Shadow</flag>`) are the mod's on/off switches; consulate/sequester clone blocks are marked with comments |
| `protounitcommandmods.xml` | `<protounitcommand name>` (abilities, mode switches, unit-panel buttons) | `name` | referenced from a proto's `<command page column>`; UI functions: [UI commands](../../aoe3de-reference/references/command_list.md) |
| `abilities/abilitymods.xml`, `abilities/powermods.xml` | ability / power definitions (charged actions, area effects) | `name` | both have twins |
| `tactics/*.tactics` | protoactions + anim names per tactic | file name | the proto's `<tactics>` names the file; every `<anim>` a tactic needs must exist in the animfile (`docs/anim_reference_findings.md`) |
| `strings/english/stringmods.xml` | `<string _locid>` | `_locid` | two marked sections: REWRITES (vanilla ids, translated per language in `strings/_rewrites/<lang>.xml`) and NEW STRINGS (mod ids 400001-400290, 500001+, copied 1:1). `scripts/tools/stringsync.py --build` writes all languages |
| `nuggetmods.xml`, `civmods.xml`, `politicianmods.xml`, `unittypes.xml`, `traderoutes.xml`, `traderoutedefs.xml`, `mapspecifictechmods.xml`, `maptypemods.xml`, `gatheringplacedata.xml`, `battle.xml`, `firepit.xml`, `homecityvenetians.xml`, `randomnamemods.xml`, `unittransform.xml`, `waterbodies2.xml`, `clifftypes2.xml`, `ambienteffects.xml`, `tacticdisplay.xml`, `uitraderoutedlg.xml` | one family each | see file | traderoute names and other identifier text: ONE line (whitespace trap) |
| `placementrules/*.xml` | building placement rules | file name | vanilla `buildinglarge.xml` etc. are in the archive; the mod adds `_city` variants |
| `wpfg/` | UI xaml + icon pngs | path | icons are referenced from protos as `resources\art\...` |

## Data editing standards

1. **Placement.** Append above the first long TEST or commented section, using the markers below.
   If a record uses one of the ten settings in the [protected order](top-records.md), or has
   no effect at the normal position, check placement before proceeding. Preserve the existing order.
   Button swaps alone do not establish a placement requirement. Below the protected section,
   116 technologies already pair `CommandRemove` with `CommandAdd`.
2. **Numbers.** Read the current file. Take the next free number in the real sequence, checking
   the whole file for collisions. For units use the highest occupied unit ID plus one and match
   `id` and `dbid`. Reserved ranges start at 22000 for units, 60000 for technologies and
   600000 for texts. Leave existing IDs in place.
3. **Names.** Start new internal names with `zp` and the group, such as `zpNat` for natives or
   `zpSPC` for special content. Keep shipped names even if their spelling or style differs.
4. **Comments.** Explain why in one or two lines. Leave old records in Git history. Omit
   personal remarks and machine paths.
5. **Verification.** Rebuild the affected twins using the [family commands](../SKILL.md).
   Attach the output of `python scripts/tools/same_as_before.py` to each change.
   It compares additive XML and English strings against HEAD. Use `--base REV` for another
   commit, or pass two XML paths for a single pair. Repeat `--allow NAME` for planned
   records (use the numeric text ID for a string). Review shifts separately. A stale
   twin fails even when the record was announced.

## Ids and ranges

- Protos: mod ids start at 20000 (`zp*`).
  Vanilla protoy ids are 0-~5000 (`scripts/source/protoy.xml`); re-declaring one needs `mergeMode='replace'`.
- Strings: vanilla tops out at 300366; mod NEW STRINGS 400001-400290 (legacy) and 500001+. Display
  name, editor name (`ZP Unit Name`, `ZP WON - ...`, `ZP TEST - ...`: `docs/editor_naming_convention.md`), long rollover, short rollover are separate ids.
- Test content: 90001+ / 990001+ live in `playground/`, never in the shipped files.

## Insertion points (verbatim markers)

- `protomods.xml`: the line `  <!--TEST AND TEMPORARY CONTENT-->` - insert the new `<unit>` block
  directly above it, after the `</unit>` of the last real record.
- `techtreemods.xml`: `<!--TEST TECHS-->`. Blocks that must stay grouped are fenced with
  `<!--CONSULATE CLONES-->` ... `<!--END CONSULATE CLONES-->`, `<!--SEQUESTER CLONES-->`, `<!--Legendary Natives names
  - add all new natives to the list below-->`, `<!--Native upgrade techs activation-->` - a new native goes INTO the
  lists those comments name, not only above TEST TECHS.
- `strings/english/stringmods.xml`: after the last real `_locid` of NEW STRINGS, before the
  `<!-- Christmas Strings added by AssertiveWall -->` block.
- Keep the [protected prefixes](top-records.md) in order. The tables distinguish observations from patterns.
  `protomods.xml` keeps its single `mergeMode='replace'` override (`CommunityPlaza`) inside the TEST block on purpose.

## Cross-references a proto drags along (the checker resolves each)

`animfile` -> `art/<path>` (mod) or `Art/<path>.xmb` (archive) | `tactics` -> `data/tactics/<file>` or archive
`Data/tactics/<file>.xmb` | `icon`, `portraiticon`, `minimapicon` -> `data/wpfg/<path>` / archive `Data/wpfg/...` or
`Art/ui/...` | `*nameid`, `*textid` -> a `_locid` in english stringmods (mod range) or a vanilla id (<= 300366) |
`placementfile` -> `data/placementrules/` or archive | sounds -> `sound/<proto lowercase>_snds.xml` (mod) or archive
`Sound/<proto lowercase>_snds.xml.xmb`; each `<soundset name>` in it -> `sound/soundsets*.xml` or the vanilla soundset
files | `deadreplacement`, `train`, `tech`, `command`, `unittype` -> names that exist (mod or vanilla).

## Overrides

A vanilla record is replaced whole with `<unit mergeMode='replace' id="1710" name="CommunityPlaza">`; a partial
change is not possible - copy the vanilla record from `scripts/source/protoy.xml` (or `bar-extract cat`) and edit.
After a game patch, `vanilla-merge` finds overrides that silently dropped records the patch added.

## Proven patterns - find them by BEHAVIOUR, never ask for a unit name first

The user describes what a unit does in game ("the convertible harbour shows a plain banner while gaia"), not its
proto name. Find the mechanism by grepping `protomods.xml` for the behaviour's tags and listing every proto that
carries them; pick the record that matches the description, copy its lines verbatim. Ask for a name only after the
grep found nothing. (2026-09-24: I guessed `zpSPCPortCenter` from the word "harbour" - wrong unit, wasted a round.)

### Capturable building flag: plain team-colour banner while gaia, the owner's civ flag once captured

Reference record: `zpTradingPostCaptureNaval` (20579). The two lines that do it:

```xml
    <portraiticon>...</portraiticon>
    <civflagoverride>objects\flags\teamcolor_flag</civflagoverride>   <!-- the banner to show instead of the civ flag -->
    ...
    <flag>ApplyFlagOverrideIfGaia</flag>                                <!-- ...but only while the owner is gaia -->
```

- Guide: `CivFlagOverride` = flag texture used instead of the current civ's flag; `ApplyFlagOverrideIfGaia` = apply
  that override only while the unit belongs to gaia. BOTH are needed: 38 mod protos carry the flag without an
  override and it does nothing there; 15 carry the pair (all `teamcolor_flag`), 1 uses `objects\flags\italian`.
- Without the pair a gaia-owned building shows gaia's own flag - the pirate flag (seen on `zpAcademyReward`, the
  academy nugget reward, 2026-09-24; the pair was added to it the same day).
- Find: `grep -n "ApplyFlagOverrideIfGaia\|civflagoverride" data/protomods.xml`. `ColorTransformNonGaia` is NOT this
  (guide: minimap icon colour after conversion from gaia).
- `protomods` loads at game start: rebuild the twin, full restart before the test.
