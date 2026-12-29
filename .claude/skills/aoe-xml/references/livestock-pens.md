# Livestock pens: how fattening works, and how to make a building a pen

Read from the original game's data (protoy, techtreey, `herd.tactics`) and from this mod's data on 29 December 2026. What was
calculated or not seen in a match says so.

## The rule

**The animal decides, not the building.** The pen is a bowl that never gets empty. The animal's own `Gather` action holds a list of
buildings by proto name, each with a speed in food per second. A building that is not on the list does nothing, whatever types and flags it has.

| Part | Where | What it does |
|---|---|---|
| Bowl | building: types `Resource`, `AbstractFarm`, `Food`; flags `UnlimitedSupply`, `HasGatherPoint`; `carrycapacity` Food 100, `initialresource` Food 999 | makes the building something an animal can eat from |
| Places | building: `gathererlimit` | how many animals eat at the same time (pen 10, Village 5, Shrine 4) |
| Speed | animal: `protoaction` `Gather`, one `rate type="<building>"` | food per second into the animal |
| Capacity | animal: `carrycapacity` Food | when it is full (goat 300, cow 500; both start with 50) |
| Own growth | animal: `AutoGatherFood` | every animal also grows without a pen (goat 0.2, cow 0.25) |
| Improvements | technology: `WorkRate`, action `Gather`, `unittype="<building>"`, target `Herdable` | each one names every pen; a pen it does not name gets nothing |
| Training | building: `train` | optional: the plain bowl works without it |

A plain Livestock Pen has no tactics file and no action of its own.

A type can stand in the list instead of a name: `ShrineGather` aims at `AbstractShrine` and reaches every shrine with one line.

## Houses that are also pens

The original has them. The Chinese Village (`ypVillage`) is a house for 20 with 5 places and trains goats. Its strength is held back by
technologies: `BasePercent` 0.25 from the start, 1.50 in Age III, 1.25 in Age IV. `BasePercent` always takes its part of the base, so the
steps add up and do not multiply: 25 %, then + 50 % = 75 %, then + 25 % = the full pen speed. (The same sum as at the Musketeer: + 20 %,
+ 30 % and + 50 % make 300 hitpoints out of 150.) The Iroquois and the Mexicans have the same kind of brake at the Mill and the Hacienda.

Village, Mill, Hacienda, Livestock Market, Folwark, Shrine and Sacred Field all carry the type `AbstractTypeHerdableMagnet`; the plain pens do
not. No technology, tactics file or script names it, so the program itself uses it. The flag `MagnetDoesNotLockUnits` (Hacienda) says that
animals at a magnet cannot be attacked. Give the type to every house that is a pen.

Minutes until a goat is full (50 to 300 food), calculated with its own growth added:

| Place | Speed | Minutes |
|---|---|---|
| no pen | 0 | 20.8 |
| Village, Age I and II | 0.19 | 10.8 |
| Village, Age III | 0.56 | 5.5 |
| Village, Age IV | 0.75 | 4.4 |
| Livestock Pen | 0.75 | 4.4 |

## The pens of this mod

| Building | What it is |
|---|---|
| `zpSPCTownMill` (Paris, London, Florence and other city maps) | captured, cannot be destroyed; 10 places; gives the owner's whole team 2 food per second by itself (`parisbuilding.tactics`, `autogatherteam`); a magnet; trains nothing. Every animal eats there at half its own pen speed, and every improvement that names the Livestock Pen names the mill with the same percentage: always half the pen (guard: `test_herd_pen_speeds.py`) |
| `zpSPCAztecGranary` | the same idea, 2.5 food per second, trains sheep, full pen speed |
| `zpLivestockPenClone` | a copy of the pen, full pen speed |

All 17 herd animals carry the three names in `protomods.xml`.

Known faults, nothing changed yet:

- Goat and Cow have the sheep's 0.5 at the granary (a pen is 0.75 and 1). The same fault at the mill is repaired.
- No improvement names the granary. It even sells Selective Breeding, which does nothing for the animals that eat there.
- Our records for Sheep, Goat and Cow write `GatherHacienda` without the Hacienda. If the game replaces the list, these three get nothing at a
  Mexican Hacienda. Not seen in a match; the other animals keep both. The Cow also has the sheep's numbers there (wood 0.15 instead of 0.25).

## Recipe: make a house a pen

1. Building: the bowl (types, flags, food), `gathererlimit`, the magnet type, `train` if it sells animals.
2. Every herd animal: one line with the building's name. Copy the animal's speed from `LivestockPen`, never one number for all: the speeds differ
   (sheep 0.5, goat 0.75, cow 1, yak 1.25). Write all original lines of the action again.
3. A mod that must not touch the animals' records teaches them by a hidden technology of the nation instead: `WorkRate`, `Assign` or `Override`,
   one effect per animal. The original does this for the llama at the Inca plaza (`DEAge0Inca`). With `Assign` a later percentage has no base to work on;
   with `Override` it has.
4. Brake: `BasePercent` on `Herdable` for this building, as the Village has it, in a technology of its own that runs after the speeds of step 3:
   no original technology sets a rate and a part of it at once.
5. Improvements: add the building to `SelectiveBreeding`, `HCFatterSheepTeam`, `HCStockyards`, `NatXPNavajoShepherds`,
   `YPNatUdasiNewYear` and our `zpParliamentWelshDrovers`. Without touching those records: one hidden technology for each, obtainable for the nation,
   with the improvement as its prerequisite (`techstatus`, `Active`) and the same percentage for this building. Sell `SelectiveBreeding` at the building.
6. The computer player looks for `gLivestockPenUnit`; it is set per nation in `aisetup.xs`. AI changes need the owner's word.
7. Test: walk through every unit of the type `Herdable` and compare its speed at the new building with its speed at the pen.
