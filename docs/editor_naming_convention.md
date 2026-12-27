# Editor names: the naming convention

**Owner's rule, 27 December 2026.** It covers the name a unit has in the Scenario Editor's object list, in Age of Pirates and in every add-on mod (Koreans and later ones). The add-ons point here and keep no copy.

## The rule

| What it is | Editor name | Example |
|---|---|---|
| **Any new unit or building** | `ZP Unit Name` | `ZP Gakgung Archer` |
| **Wonder** | `ZP WON - Unit Name` | `ZP WON - Hwaseong Fortress` |
| **Test bench** | `ZP TEST - Unit Name` | `ZP TEST - Hwaseong Fortress` |
| **Vanilla unit we only changed** | keeps its vanilla name | the Town Center stays as it is |
| **Test bench of such a vanilla unit** | `ZP TEST - Unit Name` | `ZP TEST - Korean Town Center` |

**Never `zzTEST ...` as an editor name.** Every new unit starts with `ZP`, also when it is only a test.

## How to write it

1. **`ZP` is in capitals**, followed by one space. Not `zp`, not `Zp`.
2. **`WON` and `TEST` are in capitals**, with a space, a hyphen and a space after them: `ZP TEST - `. A plain hyphen, no long dash.
3. **Unit Name is the name the player sees** (`displaynameid`), in English, with the same spelling.
4. **No other codes and no brackets.** Not `INF Jochong`, `CAV ...`, `ART ...`, `MONK ...`, `Panokseon (Korean)`.
5. **No description of the test.** Not `(construction and destruction bench)`. `TEST` already says it.
6. **Say the civilization only where the name alone would be unclear**, as on a bench of a changed vanilla building: `ZP TEST - Korean Castle`. The Gakgung Archer does not need it.
7. **Versions belong in the name**, before or after it as it reads best: `ZP TEST - Korean Industrial Castle`, `ZP TEST - Hanok A`, `ZP TEST - Hwaseong Fortress, Industrial Age`.
8. **One bench, one name.** Two benches never share an editor name; in the list they could not be told apart.
9. **A test bench of a wonder is a bench:** `ZP TEST - Haeinsa Temple`, not `ZP WON - `.

## New unit or changed vanilla unit?

- **New:** it has its own record with a name of ours (`zp...`). It gets `ZP`, even if it was copied from a vanilla unit.
- **Changed vanilla:** the record keeps the vanilla unit's own name (`TownCenter`, `Barracks`), and we changed its look or values. Leave its editor name alone.

## Where the name is stored

Four different things are easily mixed up:

| Thing | Where | Who sees it | Rule |
|---|---|---|---|
| **Editor name** | string behind `<editornameid>` | whoever builds in the Scenario Editor | **this document** |
| Display name | string behind `<displaynameid>` | the player | no `ZP`, no `TEST`: `Hwaseong Fortress` |
| Internal name | `<unit name="...">` in `protomods.xml` | only the files | `zp...`; a bench may keep `zzTEST...` |
| Art files and folders | `art/...` | only the files | not covered here |

**Do not rename internal names to follow this rule.** Maps, technologies, tests and saved scenarios find units by them. Only the text changes.

To set or change an editor name:

1. Give the unit its own string for `<editornameid>`. Do not point it at a vanilla string or at the display name.
2. Write the English text in `data/strings/english/stringmods.xml`.
3. Build the strings for all languages (skill `aoe-xml`). Without that the change does nothing.
4. Restart the game and look at the name in the editor's list.

## Older Age of Pirates names

The rule is for new units. Names that already exist, with their groups such as `ZP NAT ...`, `ZP SPC ...` and `ZP PROP ...`, stay until the owner orders a rename. They are no model for new units.

These existing names break even the simple `ZP` rule. They are listed so nobody copies them:

| Now | Units |
|---|---|
| small `zp` | `zpNatElfsGuard`, `zpDocHolliday`, `zpWyattEarp`, `zpPinkertonAgent`, `zpSocketGrinchVillage`, `assSocketNutcrackerVillage`, `zpChristmasOrganGun`, `zpTilanusGrinch`, `zpChristmasPolearm`, `zpChristmasGrenadier`, `zpXmasWaterlooHouseProp`, `zpTilanusGrinchMerc` |
| no `ZP` at all | `zpLavaDeath`, `zpNativeHousePirateCity`, `zpAntiShipGun`, `zpSocketAntiShipGun` |
| `TEST` or `Test` without the hyphen | `zpLivestockPenClone`, `zpFortGateClone`, `zpWokouDiver`, `zpWokouDiverLand`, `zpTestBlowgunner`, `zpTurtleShip`, `zpTestObjectShip` |

## Before you hand over a new unit

- [ ] The editor name starts with `ZP `, `ZP WON - ` or `ZP TEST - `.
- [ ] No `zzTEST`, no brackets, no other code words.
- [ ] The rest is the name the player sees.
- [ ] A changed vanilla unit still has its vanilla name.
- [ ] No two benches share a name.
- [ ] The strings are built for all languages.
