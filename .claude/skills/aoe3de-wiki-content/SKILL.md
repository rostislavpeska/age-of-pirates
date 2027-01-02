---
name: aoe3de-wiki-content
description: "Pair the files of an AoE3 DE mod with what a website, wiki or handbook shows: every map, native people, politician, unit, building, technology and card with its name, picture, numbers and links, as one JSON file that knows no template. Use it to fill or refresh a page, to decide what deserves a page and what is only a line or a name, to find where a fact on a page comes from, or to see which pages are out of date after a change in the mod."
---

# From the game files to the content of a website

One command reads the mod and writes one file with everything a page can say, and how the things belong together. The file knows
nothing about a design. A new template reads the same file; only the small part that draws a page is written again.

## The rule

**No fact is typed into a page.** A page shows what stands in the facts file, or what a person wrote in the hand-written file.

1. The facts file has it: show it.
2. It is a fact and the file lacks it: extend the script, write the file again, then show it.
3. It is a text (an introduction, history, advice): it goes into the hand-written file, under the id of its thing.
4. The page and the file disagree: the file is right, or the script has a mistake. Never mend the page alone.

## Commands

```powershell
python .claude/skills/aoe3de-wiki-content/scripts/wiki_data.py --mod <folder> --nation <Civ> --hand <by_hand.json> --out <facts.json>
python .claude/skills/aoe3de-wiki-content/scripts/wiki_data.py --mod <folder> --nation <Civ> --hand <by_hand.json> --check <facts.json>
python .claude/skills/aoe3de-wiki-content/scripts/wiki_data.py --mod <folder> --show <id>
```

- `--mod` names a folder that holds `data/`; give it once for each mod, **the mod with the highest priority first**. `--nation` can be
  repeated or left out; it adds the nation, its home city and its cards. `--hand` is optional.
- `--check` ends with 0 when the file is current, with 1 when the mod changed since: it lists what is new, gone or changed, by id. Those
  are the pages to look at. It ends with 2 when the original game is not on this machine.
- `--show` prints one thing with every link from and to it. Start there when a page looks wrong.
- The lines "look at" at the end are questions for a person. Read them each time.
- About 15 seconds for the whole mod with two nations. The original game is read from its archives; nothing is extracted.

## What gets a page, a line, or only a name

The script decides this (`show`). It follows from one question: what does a player meet, and who made it?

| `show` | What | On the website |
|---|---|---|
| `page` | what a player meets and the mod made: nation, home city, map, natives, politician, unit, ship, building, wonder | a page, a card in lists, a search result |
| `line` | what only does something for its owner: technology, home city card, the one expansion of natives, a wagon that builds one building | a line on the page of its `owner`; the search opens that page at that line |
| `name` | everything from the original game | its name and picture where it is mentioned; no page, no search result, no numbers |

So the website tells about the mod and never grows into a guide to the original game.

**The owner of a line**, the first that fits: a card belongs to its home city; what a politician brings, to the politician; what natives
research, to the natives; what a building or unit of the mod researches, to that page; what changes exactly one thing of the mod, to that thing;
a wagon that builds one building, to the building; else the nation.

**One thing for the player is one page**, also when the files hold two records. The script finds equal names and asks ("one thing for
the player is one page"); the answer goes under `same` in the hand-written file. Different numbers for two nations are one page
too: they stand under `nations`, and the page has a switch.

## The facts file

`{format, things: [...], links: [...], problems: [...]}`. `format` goes up when a field changes its meaning or goes.

A thing always has `id`, `kind`, `name` and `show`. `id` is `civ:`, `city:`, `map:`, `unit:` or `tech:` and the name in the files. It stays the same
when the name on the screen changes, so use it for addresses and hand-written texts. `kind` is one of `nation`, `city`, `map`, `native`, `politician`,
`unit`, `building`, `technology`, `expansion`, `card`. It has these fields only when there is something to say:

| Field | Of | Holds |
|---|---|---|
| `picture` | all | `{file, ours}`. `ours: false` is a picture of the original game: never on a public page, never in Git |
| `owner` | lines | the id of the page that tells it |
| `facts` | all but `name` | plain numbers: `cost`, `seconds`, `age`, `hitpoints`, `limit`, `speed`, `armour`, `population`, `room`, `holds`; of a map see below |
| `ages` | units, buildings | what changes at a later age, only the changed numbers |
| `attacks` | units, buildings | `kind` (`ranged`, `hand`, `building`, `charged`), `name`, `damage`, `every`, `range`, `closest`, `area`, `again`, `against: [[3, ["cavalry"]]]`, `only`, `when`, `since`, `until`, `ages` |
| `powers` | units, buildings | the big buttons: `name`, `picture`, `again`, and what an attack has |
| `nations` | units, buildings | civ id -> only what is different there |
| `says`, `does`, `later` | technologies, units | sentences of the script: what it does, and what it does at a later age |
| `help` | things of the mod | the text of its button, written by the mod |
| `texts`, `pictures`, `filters` | maps | the description as `[{head, text}]`, the pictures of the map, the filters of the lobby |
| `like`, `origin` | natives | the original natives they are made after; `new`, `extended` (original, with more of our own) or `original` |
| `variations` | natives | what one settlement shows, once for each different settlement; see below |
| `copy` | units, buildings, technologies | the record of the original game that this one only copies (`zp...Clone`): tell it like that one, by name only |
| `by_hand`, `also` | all | what a person wrote; the other records of the same thing |

Every page of one kind has the same facts, so one template fits all of them:

- **Map:** `size`, `size_with_8`, `players_at_least`, `players_at_most`, `routes` (trade routes), `rules`, `treaty`, and which animals, fish and mines there are (`hunt`, `herd`, `fish`, `whale`, `mine`, and `sunken` for what divers find). `lives` next to `facts` holds the same list with the picture of each: `{kind, unit, name, picture}`.
- **Natives:** `upgrades` (`politicians`, `expansion` or `none`), `politicians`, `technologies`, `maps`, `differs` (true when the choice depends on the map).

**A variation of natives** is `{maps, units, technologies, only_in_independence_mode, abilities, expansion, looks, elsewhere}`; a list that would be empty is missing. `only_in_independence_mode` holds the technologies that are for sale only in matches of the type Independence, where players start cut off from their home city (they wait for `DEIndependence`, which no revolution switches on): leave them out, or say so.
The same natives can offer other things on another map, and a map can roll dice about them, so read the page of natives from here, not from the links:

- One variation: no tabs. Several: one tab for each, named by hand (`by_hand`), with its `maps`.
- `looks`: thing -> `{name, help, picture}` where this settlement has another name, text or picture than the thing itself.
- `abilities`: big buttons that cast a power. `expansion`: the one big upgrade. The button that only opens the choice of a politician is not in it.
- `elsewhere`: units that these natives allow in another building, for example a boat for the Dock.
- Every variation has at least one unit and one technology, and the `maps` of all variations together are the maps of the natives. The tests hold this.

A link is `{from, how, to}` and, where they matter, `map`, `nation`, `age`, `count`, `needs`, `changes`:

| `how` | From -> to | The question it answers |
|---|---|---|
| `has` | map -> natives; nation -> unit, building | Which natives live here? What does this nation have? |
| `offers` | natives -> politician, expansion | Which allies can I pick, and on which `map`? |
| `researches` | natives, building -> technology | What can I research here? |
| `trains`, `builds` | natives, politician, building, unit -> unit, building | Where do I get it? A building with `needs` has the button only for those |
| `sends` | politician, expansion, technology, card -> unit | Who brings it, and how many? |
| `allows`, `opens` | politician, expansion, technology -> unit, building, technology | What does it make possible? |
| `improves` | technology, card, politician -> unit, building | What makes it better? |
| `card`, `city` | home city -> card; nation -> home city | Which cards are ours? |

Read a link backwards for the other page: the maps of some natives are all `has` links to them. A page never needs a list typed by hand.

## The hand-written file

`{"same": {"unit:a": ["unit:b"]}, "texts": {"map:x": <anything your template understands>}, "right": [["wrong words", "right words"]]}`

- `same`: records that are one thing for a player; the first keeps the page.
- `texts`: introductions, history, advice. The script passes them through unread as `by_hand`.
- `right`: typing mistakes in texts of the mod, corrected on the page until the mod has them right.
- The script complains when an entry fits nothing any more, so the file does not rot.

## When you draw pages from it

These hold for every template:

1. **One frame for every page, one order of questions:** name, the facts, an introduction, pictures, contents, the main part, how to get it, what makes
   it better, where to find it, others like it, history. A part without content is not there.
2. **One pattern for one kind of information**, everywhere: numbers of an attack look the same on a soldier, a ship and a tower.
3. What looks like a link is one, and leads to exactly what it names. A plain statement is a plain sentence without an icon.
4. A label names the kind of thing, never one example ("Trains", not "Soldiers": there may be ships).
5. Everything from the original game looks different from the things of the mod, because it has no page.
6. One name is one search result. Two things with one name: the page says which is which, or they belong together (`same`).
7. Names from the files stay in the files. A reader never sees a record name or a raw unit type.
8. Before you publish, run `--check`. The mod changes during a day.

## How it works out the pairs

| Script | Does |
|---|---|
| `map_script.py` | reads one map script: natives, trade routes, animals, triggers, size, for each number of players |
| `wiki_data.py` | ties maps, natives, politicians, units and technologies together; decides page, line or name; the command line |
| `aoe3de-nation-sheet` | the game with the mods on top, a nation after its start, and all sentences about effects |

- **Numbers come after the start**, never from a single record: the start of a nation runs dozens of technologies over a unit. What natives give is
  worked out for a nation of the original game, because it is the same for all.
- Natives are civs with a `subcivtype`. The natives of the first game lack that field: they are civs without a home city file that a settlement
  (`socket...`) and at least one more unit name in `subciv`. A settlement alone is a place to trade, not a people.
- A politician is a technology of the mod with the flag `YPConsulateTech`; the map or the data tells who offers it. Allies at a Consulate have the
  same flag and the same page. The one expansion of natives has the flags `NativeDance` and `YPNativeImprovement` and adds a button.
- A stand-in (`...Proxy`) that turns into the real unit is no unit. Its button has the price and the limit; when button and unit
  disagree, the smaller limit is told and the script reports it.
- **Natives and politicians give a unit, a building trains it.** Ships of natives are sold as a stand-in at the Trading Post, not at the Dock. The
  link `unit:tradingpost` `trains` the real ship says so, and its `needs` names the natives, politician or technology that puts the button there.
  A page that lists only the Dock is wrong: show the Trading Post, the natives of that settlement and who unlocks the ship. The same holds for
  any building on which a technology puts a button.
- Pair a stand-in with its unit by what the data does (the civ's `multipleblocktrain`, or the map trigger that waits for it). The name without
  `Proxy` is a good check, with another prefix for units of the original game (`zpWokouJunkProxy`, `ypWokouJunk`). `sharedbuildlimitunit` is no
  key: many flagships share the limit of one.
- What stands in an `if` of a map script does not happen in every match. The trigger then carries `sometimes`. When such triggers change the
  buttons of natives, each result is a variation of its own; the case without any result counts only when it offers as much.
- What a map script only removes, or leaves over from another map, is not told. What nobody can reach is not in the file.
- Text and data disagree: the data is told, because that is what happens in a match.

## When you extend it

- No nation, map, unit or native people is named in the scripts. A rule must come from the data.
- Add a case with invented records to `tests/small_islands.py`, never with records of the original game.
- `python -m pytest .claude/skills/aoe3de-wiki-content/tests -q`; two of the tests need the installed game and are skipped without it.
- A new sentence about an effect belongs into `aoe3de-nation-sheet` (`nation_words.py`), where both skills get it. Check the sheets of the nations after that.

## Limits

- It reads files; it does not play. A map script is read, not run: a choice that depends on chance is told as "can be there".
- **Keep the facts file out of the public repository.** It names things of the original game and says where their pictures are.
- It does not copy pictures. `file` is the path in the mod, or in the game archives for `ours: false`.
- It writes no introduction and no history. That is the work of a person.

Before this was written, these were searched and reused: `aoe3de-nation-sheet` (start of a nation, effects, sentences), `aoe3de-bar-archives` (archives). The skills
for random maps (`rm-census`, `mapcheck`) check a map for mistakes; none of them says what a reader can find on it.

Related: **aoe3de-nation-sheet** (one nation in depth), **aoe3de-multi-mod** (which mod wins), **aoe3de-bar-archives**, **native-politician**,
**extended-native**, **map-profile**.
