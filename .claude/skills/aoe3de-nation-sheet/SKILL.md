---
name: aoe3de-nation-sheet
description: "Read this before stating any fact about a playable AoE3 DE nation (what villagers gather, what a building shoots, limits, costs, cards), and use it to write or refresh a nation's sheet: one page worked out from the game data after the whole start has run. Also compares every soldier, cannon and warship of a nation with the original units of the same job. Use for 'can they hunt', 'does this house shoot', 'is this unit too strong', a balance table, nation documentation, or a failing nation-sheet test."
---

# Nation sheet

One command turns a nation into one page: what it really has once its start has run. A test keeps the page current.

## The rule

**Before you state a fact about a nation, read its sheet.** Never read the fact out of a single record.

1. The sheet says it: use that.
2. The sheet does not say it: extend the script, make the sheet again, then use it. Never add the line by hand.
3. The nation has no sheet: run the script and read the output. Commit a sheet only when the owner wants that nation
   documented.

Why: the record of a unit is only the beginning. The start of a nation runs dozens of technologies over it. Two mistakes
of December 2026 came from single records: "the houses shoot" (only while units are inside, from Age II), and "the
villagers hunt" (the start of the nation they are built on had set the rate to 0).

## Commands

```powershell
python .claude/skills/aoe3de-nation-sheet/scripts/nation_sheet.py <Civ> --mod <folder> --out <sheet.md>
python .claude/skills/aoe3de-nation-sheet/scripts/nation_sheet.py <Civ> --mod <folder> --check <sheet.md>
python .claude/skills/aoe3de-nation-sheet/scripts/nation_sheet.py <Civ> --mod <folder> --trace <unit or technology>
```

- `<Civ>` is the `<name>` in the civ entry. `--mod` names a folder that holds `data/`; give it once for each mod, **the
  mod with the highest priority first**. Without `--mod` you get the original game.
- `--check` ends with 0 when the sheet is current, 1 when it is older than the data (it prints the lines that differ),
  2 when the original game is not on this machine.
- `--trace` answers "where does this value come from": every effect on the unit in order, then the value and the record.
- A file name that ends in `.json` gives the same facts as data, for `--out` and for `--check`.
- One nation takes a few seconds. The original game is read straight from its archives; nothing is extracted.

## Is a unit too strong? The balance table

```powershell
python .claude/skills/aoe3de-nation-sheet/scripts/nation_balance.py <Civ> --mod <folder> --out <table.md or table.json>
python .claude/skills/aoe3de-nation-sheet/scripts/nation_balance.py <Civ> --mod <folder> --unit <unit>
```

- It changes nothing. Beside each soldier, cannon and warship it sets the original units with the same job: lowest, middle, highest,
  the closest one, and a mark where the unit lies outside all of them. Once for its first age, once for Age IV, with the level
  upgrades of that age on both sides. Then fights, one against one and with armies of equal cost.
- The unit types of the game give the job (`JOBS` in the script). A unit without a job is named at the end of the table.
- **The table is full of numbers of the original game: keep it out of Git.** About 20 seconds for a nation.
- A number that surprises you is first a question about the script. Three such cases are built in now: some attacks have several
  shots (`displayednumberprojectiles`, each does the full damage), the broadside of a ship is a power, and an attack that has to charge
  first (`chargeaction`) is no normal attack, although it has the highest priority. The sheet tells a charged attack on a line of its own.
- What it leaves out stands at the top of every table: area damage, missed shots, powers, home city cards, and how people play.
- Only two units, base values, one attack each: `scripts/tools/ttk_calc.py <unit> <unit>` of this repository. It reads the same live data.

## What belongs where

| File | Holds | Who writes it |
|---|---|---|
| the sheet | facts, worked out from the data | only the script |
| the decisions file | the owner's decisions: the date, what was decided, and why, in plain English | a person or an agent |

- Keep both in the repository that owns the nation. This skill stays free of any one nation.
- The decisions file names a number only when the number itself was the decision, and quotes nobody word for word.
- The two disagree: the data is wrong or the decision is old. Ask; do not bend the sheet.

## The same facts as data

For a website or a tool, write a `.json` file instead of reading the Markdown. The script collects the facts once and makes the
readable sheet from that data, so the two cannot differ. Nobody types a fact a second time.

`{format, nation, title, about, sections: [{id, title, content}]}`. A `content` is a list, in reading order:

| kind | Holds |
|---|---|
| `text`, `fact` | `text`: a paragraph, or one fact as a sentence |
| `item` | a card, an upgrade, an army: `name`, `note`, `text`, `records`, `values` |
| `entry` | a building, a unit, a wonder, an age: `title`, `records`, `values`, and a `content` of its own |
| `table`, `names` | `head` and `rows`; name on the screen -> records |

- `values` holds the plain numbers (cost, seconds, hitpoints, limit, population, speed, armour) for an info box. Of a unit it is a
  list: the first is complete, a later one holds only what that `age` changes. Of a wonder: one for each age it can be built in.
- An army that stands for its soldiers has `brings` and no hitpoints of its own.
- Attacks and abilities stand only in sentences, because their conditions belong to them ("only while units are inside").
- `id` stays the same when a title changes. `format` goes up when a field changes its meaning or goes.
- The data has names, numbers and the script's own sentences, plus the help text of buttons that a mod made. No help text, picture
  or sound of the original game is in it.

## Keep it current

The repository that owns the nation has a test in its normal suite:

```python
data = Data([base_mod, this_repository])
assert Sheet(Nation(data, CIV)).text() == SHEET.read_text(encoding='utf-8'), 'make the sheet again: <command>'
```

- The sheet has no date and no path in it, so the same data gives the same text on every machine.
- Skip the test only when the game (`NoGame`) or the base mod is not on the machine. A base mod that is there but lacks
  this skill is a failure, not a skip.
- A game update or a change in the base mod makes the test fail too. That is right: the nation changed. Read the
  difference, then make the sheet again.

## How it works out a nation

| Script | Does |
|---|---|
| `nation_data.py` | the game with the mods on top; how records merge |
| `nation_state.py` | runs the start and the age-ups; `unit(name, age)` gives the values at that age |
| `nation_words.py` | turns effects and abilities into plain sentences |
| `nation_sheet.py` | collects the facts as data, makes the page from it; the command line |
| `nation_balance.py` | compares the units of a nation with the original ones; the fights |

- The civ entry names one technology for each age. Its effects run in order; one that activates another technology runs
  that one at once, whole.
- A hidden technology (`Shadow`, research time 0, no cost) fires by itself, but only when it is obtainable and its
  conditions are met.
- A technology with the flag `DEForceUnapplyIfActive` takes its effects back when a later age closes it.
- `Assign` sets a value, `Absolute` adds, `BasePercent` adds a share of the base, `Percent` multiplies what stands there.
  **`Override` sets the value and the base**, so a later `BasePercent` on a 0 stays 0.
- An ability is told with its conditions: the age in which it is switched on, units inside, the stance it needs.
- Cards, upgrades and allies are described, not applied: the page shows the nation before the player buys anything.

## When you extend it

- Look at the last section but one of the sheet, "What the script does not work out". It lists every kind of effect that
  the script met and did not turn into a sentence.
- No nation, unit or technology of one nation is named in the scripts. A rule must come from the data.
- Add a test with a few invented records in `tests/small_game.py`, never with records of the original game.
- Run the script for two or three other nations as well. It works for every playable nation of the game.
- `python -m pytest .claude/skills/aoe3de-nation-sheet/tests -q`

## Limits

- It reads data; it does not play. Special rules of single maps, treaty and other game modes are not in the sheet.
- How mods merge follows what the mods here rely on. One case rests on reading, not on a game test: a mod's `<prereqs>`
  on an existing technology is added to the old conditions.
- Whether a fact is good for the game is for the player to judge.

Before this was written, these were searched and reused where they fit: `aoe3de-bar-archives` (reads the archives),
`aoe3de-anim-viewer` `proto_resolve.py` (merges unit records). Nothing here followed a start or described a nation. Before the
balance table: `ttk_calc.py` compares two records, and nothing compared a nation with the others.

Related: **aoe3de-wiki-content** (the content of a website from the same facts), **aoe3de-new-civ** (build a nation), **aoe3de-multi-mod** (which mod wins), **aoe3de-bar-archives**,
**aoe3de-reference**.
