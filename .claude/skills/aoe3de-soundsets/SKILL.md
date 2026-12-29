---
name: aoe3de-soundsets
description: "Wire and diagnose AoE3 DE soundsets, per-unit sounds and civilization voices, and make a generated character voice with its checks. Use for silent units, wrong voices, ship voices (a soldier line mixed with the ship sound), generating or cutting voice lines, the chat lines of a computer leader (chatsets.xml), or importing and checking new sound assets."
---

# AoE3DE soundsets and unit sounds

Two layers. A **soundset** is a named list of WAV files; a **sound file** (`<proto>_snds.xml`) says which soundset
a unit plays for each event. Defining a soundset changes nothing in game until a sound file names it.

| Layer | Vanilla | In the mod |
|---|---|---|
| soundset definitions | `Sound/soundsets.xml`, `soundsetsde.xml`, `soundsetsx.xml`, `soundsetsy.xml` (Sound.bar) | additive `sound/soundsetsde.mods.xml`, root `<soundsetdefmods>` - add new sets here |
| per-proto sound file | `Sound/<proto lower case>_snds.xml` | `sound/<proto lower case>_snds.xml`: a full copy replaces vanilla's |
| audio | `Sound/<folder>/<name>.wav` in Sound.bar (e.g. `ypack\JapaneseVillagerM_Select1.wav`) | `sound/<folder>/<name>.wav` |

Read vanilla with the `bar-extract` skill: `bartool.py cat Sound/ypsettlerjapanese_snds.xml.XMB`,
`bartool.py cat Sound/soundsetsy.xml.XMB`. Never copy a vanilla WAV into the mod: name it by its path.

## Soundset definition

```xml
<soundset name="zpKoreanVillagerM_Select" volume="0.7000" maxnum="4" distance="1.0000">
  <sound filename="korean\Koreans_Villager_Male_Select_1_AoE2.wav" volume="1.0000">
  </sound>
</soundset>
```
- `filename` is relative to `sound/`, backslashes, extension included. One `<sound>` per variant; the game picks one.
- Copy the attributes of the vanilla family you mirror. Vanilla villager voices (`JapaneseVillagerM_*`) use
  volume 0.7, maxnum 4, distance 1.
- New sets go to `sound/soundsetsde.mods.xml` (additive). AoP's full copies of `soundsets.xml`, `soundsetsx.xml`
  and `soundsetsy.xml` are legacy overrides that go stale with every patch (the `vanilla-merge` skill): do not
  add to them. The additive file holds AoP's `American_Estate` (played by a power in game) and
  `zpGermanTankAcknowledge`.
- Names are case-exact and unique across all soundset files; prefix mod sets with `zp`.

## Sound file (`<proto>_snds.xml`)

```xml
<protounitsounddef>
  <protounit name="ypSettlerJapanese">
    <soundtype name="Select">
      <variationlogic>            <!-- the unit's model variation: villagers 0 = male, 1 = female -->
        <choice name="0"><soundset name="JapaneseVillagerM_Select" /></choice>
        <choice name="1"><soundset name="JapaneseVillagerF_Select" /></choice>
      </variationlogic>
    </soundtype>
    <soundtype name="Acknowledge">
      ... <targetlogic>           <!-- what the order targets -->
            <choice name="default">...</choice>   <choice name="enemy">...</choice>
            <choice name="build">...</choice>     <choice name="Huntable">...</choice>
            <choice name="Tree">...</choice>      <choice name="AbstractMine">...</choice>
            <choice name="AbstractFarm">...</choice> <choice name="AbstractFruit">...</choice>
            <choice name="AbstractResourceCrate">...</choice>
          </targetlogic>
```
- Sound types seen: `Select`, `Acknowledge`, `Grunt`, `Death`, `Creation`, `Exists`, `SelectSecondary`.
- Logic nodes nest freely: `variationlogic`, `targetlogic`, `civlogic`, `techlogic`.
- **`civlogic`** picks by the owner's civ name (`<choice name="Japanese">`). `<choice name="none">` is the
  fallback for every unlisted civ (vanilla `degunboat_snds.xml`); an empty `<choice name="Nature" />` is silence.
  This is how one shared proto speaks per civ: vanilla `settler_snds.xml` gives the `Settler` French, British,
  Swedish ... voices; `ypfishingboatasian_snds.xml` splits Japanese / Chinese / Indian boats.
- **`techlogic`**: `<choice name="none">` plus tech names, last active wins (vanilla Mexican settlers switch to
  American voices with `DEHCREVMXEmpresarioContracts`).

### Give a new civ its own voices on a shared proto

1. Define the civ's soundsets in `sound/soundsetsde.mods.xml` (mirror the vanilla family name by name).
2. Copy the vanilla `<proto>_snds.xml` into `sound/` unchanged, then wrap each leaf soundset in
   `<civlogic><choice name="none">vanilla</choice><choice name="<civ>">new</choice></civlogic>`. Every other civ
   keeps the vanilla voice through `none`.
3. A full copy shadows vanilla: after a DE patch, diff it against the new vanilla file. An additive
   `<proto>_snds.mods.xml` (root `<protounitsounddefmods>`) is reported on the official forum but NOT verified in
   this project - test one file in game before relying on it.

## Audio format

- PCM WAV, 16-bit, mono, 22050 Hz: every voice the mod imported (`sound/korean`, `sound/aboriginal`, ...).
- Vanilla's own WAVs are scrambled: ffmpeg cannot decode them (2026-10-08), the reader inside Resource Manager can
  (`soundUtils.DecryptSound`, 2026-12-28; a small .NET 8 program can call it without opening a window). They come out as
  PCM 16-bit, mono, 44.1 kHz. Read them only to measure, on this PC: never into the repo, a web page or a generator.
  "What the game does" below has the numbers, so a new measurement is rarely needed.
- Match loudness against an existing mod import. The AoE2 DE voices need no gain change: the AoP Korean soldier lines (2024)
  are plain conversions and play at vanilla level.
- A generated or trimmed line is not a conversion. Its loudness is in the WAV samples. Do not
  raise a soundset `volume` to make a generated line catch an AoE2 line: that turns both up and the
  gap stays. The Korean monk sets were left at 0.88 after a file gain could not pass the revived
  peak (2026-10-13). The owner rejected that and required the rest of the gain in the file
  (2026-10-14).
  Peak-matching and integrated LUFS both failed on that voice. A linear gain on every monk line,
  AoE2 and generated, also failed: the loudest 200 ms moved together and the words stayed behind.
  On the generated lines the loudest 200 ms was already near the AoE2 monk lines, while the median
  of the speech windows sat 4 to 8 dB lower (Attack 1: loudest 200 ms −15.7, speech body −27.2).
  Lift that body in the generated file only. Leave the AoE2 file at the level a plain conversion
  already has. Hold the peak at or under −1 dBFS with a limiter, because a linear gain clips the
  revived line (peak −0.1 dB) before the words get there. Do not run `loudnorm`. The 2026-10-14
  pass used `compand` then `alimiter` and brought the eleven generated bodies from about −20 to
  −27 dB into −17 to −20 dB, with the loudest 200 ms rising only about 1 dB.
- A ritual voice stays one calm sentence, with no exclamation. Two Korean monk passes were rejected (2026-10-13). Brian at speed 0.95, stability 0.4 and style 0.35 on shouted phrases sounded fast and angry. Bill at speed 0.76, stability 0.75 and style 0 sounded mechanical: high stability flattens the voice, style 0 removes the breath, and a low speed time-stretches it. An English premade voice speaking Korean adds to that. This key cannot clone the AoE2 monk or add a Korean library voice (`voices_write` is missing). Leave stability near the middle and speed near 1. Style carried too far on a shouted phrase sounded angry (0.35). Style held at 0.18, so the prepared claim line would land cleanly, left it with no feeling (owner, 2026-10-13). The feeling and the cut are different controls: style around 0.3, plus the unspoken sentence, carries the feeling; the pause after the sentence is what makes the cut clean. Play the take beside the AoE2 monk lines before treating the setting as the voice. Leave the AoE2 recording itself unchanged.

## Make a character voice

A character is nine lines: Select, Move and Attack, three each. `scripts/voice_tool.py` does the mechanical part and stops
at each end. Its first lines show the commands and the voice file; a run without a pass is not a pass.

| Step | Do | Stop |
|---|---|---|
| 1. Script | Three acted scenes (calm, moving, fighting). Each needed line stands between two blocks of acting. | `voice_tool.py script` exits 0 |
| 2. Speaker | Two or three candidates; the owner listens and picks. A library voice must first be added to the account ("+" on its page), otherwise the API answers `voice_not_found`. | the owner's pick |
| 3. Generate | One take of one scene, then the balance (`check_subscription`), then the rest. One credit per character, mood words included. Save with `voice_tool.py save`, outside the repo. | the budget the owner set |
| 4. Cut | `voice_tool.py cut`. It reports each cut that may hold its neighbour. | every report settled by step 6 |
| 5. Length, level | A line over 1.8 s: `voice_tool.py shorten ... fit`. Then `voice_tool.py level` against the voice the units use today. | - |
| 6. Words | `speech_to_text` on the finished files, the answer into `heard`. Several lines joined in one file with a second of silence cost one call. | `voice_tool.py check` has no FAIL |
| 7. Owner | He compares versions on one page: a letter for each version, the same line side by side, text and meaning beside it. | his choice for each line |
| 8. Native speaker | Reads and hears the nine lines; name and date into `native_speaker`. | `voice_tool.py check` exits 0 |
| 9. Wire | Soundsets and sound file as above, for the character's units only. | the repo's tests |

An agent cannot hear. Say what was measured, and leave the acting to the owner.

**Several characters in one round.** One take of the three scenes with the first speaker and one take of the calm scene with
the second is enough to choose from: seven characters, 29 takes, 84 lines, about 8,800 credits with all word checks (2026-12-29).
Send at most four generations at a time. Of 14 sent at once one came back, and two that never arrived were charged.

**Measure the game before the script, not after the takes.** The first character (2026-12-28) was generated from the feeling
alone: lines came out whispered and up to 3.7 s long, and a second paid round followed. Cost of that character: 4,194
credits for 13 takes and all word checks.

### What the game does

3,504 unit lines of the base game, measured 2026-12-28. *Real voice* is the share of the line that has a tone: a test tone
1.0, noise 0.0, a whisper 0.2 to 0.4, a clear voice 0.6 to 0.9.

| Lines | Half are under | 95 of 100 | 99 of 100 | Real voice, median |
|---|---|---|---|---|
| Select | 0.56 s | 1.31 s | 1.84 s | 0.82 |
| Move (Acknowledge) | 0.58 s | 1.21 s | 1.59 s | 0.80 |
| Attack | 0.73 s | 1.43 s | 1.83 s | 0.81 |

- The game does not whisper, not even with stealth units: 2 of 100 lines are under 0.45.
- A Korean line of 6 to 7 syllables is about 1.3 s. One sentence, no second thought after it.
- The limits are flags to listen. One of the nine Korean soldier lines (Move 3, 0.38) is under the voice limit, and 6 of 100
  game lines shorter than 0.35 s: few sounds with a tone are enough for that. An exception goes into `accept` with its reason; words, format, loudness and clicks have none.

### Mood words

The word in the brackets decides whether there is a voice at all. The same speaker and the same line, real voice measured:

| Line | Quiet words | Clear words |
|---|---|---|
| Select 1 | `gruff, low` 0.31; `low, tired voice` before it 0.50; `under his breath` 0.54 | `gruff, firm, full voice` 0.74 |
| Select 2 | `whispers` 0.18; `hushed, sharp` 0.23; `alarmed whisper` 0.42 | `gruff, sharp warning, full voice` 0.55 |
| Move 3 | `hushed, tense` 0.17; `gruff, low` 0.41; `low, quiet` 0.41 | `gruff, firm, full voice` 0.64 |

- A mood can carry over: Select 1 with no word of its own, after `low, tired voice`, had 0.50. So the acting blocks count too.
- For Move 3 the story was changed together with the mood ("all hold their breath" became "all follow me"), so which of the
  two helped is not known. Change both.
- `shouting`, `roaring`, `out of breath`, `hoarse` and `gruff` keep the voice.
- Speed 1.15 did not make the lines clearly shorter. Fewer syllables do.
- Settings that gave the chosen lines on `eleven_v4`: stability 0.25 to 0.4, style 0 to 0.5. The mood words mattered more.

### Pauses and cuts

- `[long pause]` after every block. In 13 takes it became 0.57 to 1.6 s; a pause between two sentences was mostly under
  0.53 s. `<break>` is for `eleven_multilingual_v2` only.
- The last block is acting too. A line at the end of the file had 0.15 s of quiet and could not be cut.
- When two blocks run together, a cutter that only counts pieces picks another pause and looks right. With the pauses of the
  13 takes closed to 0.07 s one by one, the first version noticed 11 of 71, the present one all 71.
- The words are the last word: one shortened line was heard as "one animal" in place of "one shot" and was dropped.
- `shorten ... fit` closes the pauses inside a line to 0.12 s and then speeds it up by at most a tenth. Check the words again
  after it: nine of ten lines kept them, one was heard with another first word and went back to its longer version.
- `speech_to_text` writes the standard form of a dialect ending, and one of two endings that sound the same. Such a line
  stays a FAIL until a native speaker has heard it.
- Words louder than the mean of the reference pass up to its loudest line: a short line that is loud from end to end cannot
  have quiet words, and one of the three soldier Move lines is 5.5 dB over their mean.
- `speech_to_text` reads files only from the folder its server allows, and writes `[laughs]` into the text; the gate ignores
  what is in brackets.

## Leader chat lines

What a computer leader says and writes to a player ("your army is small", "may I resign?"). Read from the files 2026-12-29; two
workshop mods with a talking leader of their own use the same route.

1. `game/ai/personalities/<leader>.personality` names a set: `<chatset>zpKing</chatset>`.
2. The set stands in `game/ai/chatsets.xml`: `<Chatset name="zpKing">`, in it `<Tag type="AIChat" name="ToEnemyIntro"
   priority="Background">` with one or more `<Sentence>` of `<String>`, `<Sound>chats\name.mp3</Sound>`, `<StringID>`. Several
   sentences: the game picks one. `ToEnemyMayIResign` and the resign tags to an ally have `priority="Emergency"`.
3. The sound is `sound/chats/name.mp3`, the text on the screen comes from the string table by its number.
4. The AI script decides when a tag is sent and to whom: search `sendStatement(` and the tag's constant in `game/ai/core`. Write a
   line only after reading its trigger: `ToEnemyHeAdvancesAhead` is said when he ages up first, not when he is richer.

- **`chatsets.xml` is one whole file.** No additive name for it was found in the program, so a mod ships a full copy with its set
  added. Build that copy from the installed game with a script and keep it out of git (43,500 lines of the game's text). It goes
  stale with each game update, and of two active mods with the file only one counts.
- A tag that is missing from the set is silence, no error.
- A leader who met the player before sends mostly no greeting. For a test use a leader the player never met, or change the
  difficulty.

Make the lines with `voice_tool.py` and `"kind": "leader"` in the voice file (its first lines show how). Same steps as a
character, with these differences: whole sentences in place of eight syllables, `level ... --leader` writes the MP3, and `check`
holds length, voice and loudness against 240 chat lines of six leaders of the game:

| | Half | 95 of 100 | Limit in the tool |
|---|---|---|---|
| Length | 6.1 s | under 9.7 s | 12.2 s (99 of 100), about 24 words |
| Real voice | 0.77 | over 0.63 | 0.60 (99 of 100) |
| Loudest 200 ms | -11.9 dB | -20.6 to -7.0 | -12.8 +- 1 |
| Words (speech body) | -23.2 dB | -30.2 to -14.4 | -26.5 to -20.5 |

The game's leaders differ by 13 dB among themselves, so the target is the level of the newer ones (Christian, Garibaldi,
Sobieski: -13 / -24), the same for every line of one leader. Format of the game: MP3, mono, 44.1 kHz, 80 kbit/s.

A round of 64 lines (2026-12-29): eleven scenes of six or seven lines, one take each, then two small retakes; about 10,800 credits,
all English words right in the first take. What the retakes were for:
- A line that is loud from end to end has words over the limit. `level` lowers its softer syllables a little; when the check still
  fails, record it again with a slower, calmer mood word.
- A foreign word in an English line is spoken better when the script has it in its own letters (Hangul in place of `dwijuk-bakjuk`).
  The text on the screen keeps the Latin letters. Then cut the word out alone and run
  `speech_to_text` with that language (`kor`), once alone and once in its sentence. That shows the word is understood. It accepts a
  weaker take too, so it says nothing about the accent: the line stays a FAIL until a native speaker has heard it.
- Two sessions on one account share one counter. Count your own characters too, or the difference looks like your cost.

## Prepare one short line (`eleven_multilingual_v2`)

For a single line beside an existing voice, when the model takes `previous_text` and `<break>`. A whole character is made in
long takes, above.

The feeling is in the sentence. The cut is in the pause after it. Lowering the style does not make a cleaner cut; it only flattens the line. A short line with no context also comes out flat (owner, 2026-10-09).

1. `text` is one finished sentence, ending in a period. No second sentence in the same request, and no exclamation. On a calm sentence, style around 0.3 leaves the feeling in the voice. The angry pass was that same region on a shouted phrase.
2. `previous_text` is the unspoken sentence that came before it. It is not spoken, and it is what gives a short line the weight of a longer take. For a weary line, that unspoken sentence is the weary one, so the spoken line can fall away.
3. Do not send `next_text`. A following sentence makes this one rise, and the ending sounds cut off even when the file has already gone quiet.
4. On `eleven_multilingual_v2`, end the text with a break of about 0.8 s. The model finishes the pitch into that pause, and the cut stays inside the pause. Eleven v3 and v4 do not support the break tag; use punctuation there. The weary or moved ending is the emotion, so the trim has to keep it.

```
가만히, 받아들이겠네.<break time="0.7s" />
```

5. Detect speech down to about −50 dB, so a quiet last syllable still counts. Keep about 180 ms after it. Fade that silence for about 30 ms. Do not fade the syllable.
6. Two ffmpeg passes. Put `-ss` and `-to` before `-i` and write the raw WAV, then a second pass for the fade and `volume`. One pass that seeks and fades together writes silence.
7. Lift the speech body of this line in the WAV until it matches the AoE2 lines in that voice, as in Audio format. Limit the peak. Do not match integrated LUFS, do not gain the AoE2 lines, and do not put the difference on the soundset volume.

Claim 3, review row 6 (`가만히 받아들이겠네`, 2026-10-13), was prepared so the ending would land, and the owner heard no feeling. KnockOut 1, row 7 (`숨이 잦아들겠네`), was cut wrong in the same set: the fade of that line is the feeling, and a trim into it removes both.

## Inspect a trimmed line

Run this on every generated or trimmed WAV before it is wired, and again after a recut:

```
python .claude/skills/aoe3de-soundsets/scripts/inspect_wav.py path\to\line.wav
```

`voice_tool.py check` includes it. A first syllable that ends in a stop (Korean 급-) has the same shape as a leftover: listen, or
compare the words, then record it as `"accept": {"fragment": "..."}`.

It prints one row per file: duration, `ok` or `LEADING FRAGMENT`, and a 20 ms loudness shape (`#` loud, `+` speech, `.` quiet). Exit 1 means a speech burst of 160 ms or less is separated from the rest of the line by a pause of 120 ms or more. That burst is the tail of the previous sentence. A syllable gap inside one phrase is shorter than 120 ms and is left alone.

When the owner has to hear the lines separately and name one by number, serve them with the [artifact page](../artifact-page/SKILL.md) instead of playing the folder in one sequence.

The Korean monk KnockOut 1 line (2026-10-13) was a different failure. The long take ended `힘이 빠지는군. 쓰러지겠네.` Silence detection required 80 ms of quiet, and the pause before the last word was 70 ms, so the two sentences stayed one span. That span was longer than 1.15 s, and the cut kept its last 0.95 s, which began inside the previous sentence. A new line is prepared as one sentence, above. Do not repair a merged span by keeping its last N seconds.

## Importing voices from Age of Empires II DE

1. The civ's page on the Age of Empires wiki (`ageofempires.fandom.com/wiki/<Civ>`), section "In-game dialogue
   language", embeds the AoE2 DE lines as `.ogg` on `static.wikia.nocookie.net`. Fandom pages block plain HTTP
   clients: read the page in a browser and collect the `audio`/`a[href]` URLs ending in `.ogg`; the CDN files
   download with `curl -A "Mozilla/5.0"`. Downloads go to their own new folder in the session scratchpad.
2. Convert: `ffmpeg -i X_AoE2.ogg -ac 1 -ar 22050 -c:a pcm_s16le -map_metadata -1 -fflags +bitexact sound/<lang>/X_AoE2.wav`.
3. Keep the wiki file name (`Koreans_Villager_Male_Select_1_AoE2.wav`) under `sound/<language>/`.
4. Map AoE2 lines to AoE3 soundsets:

| AoE2 villager line | AoE3 soundset (vanilla family) | AoE3 target |
|---|---|---|
| Select 1-4 | `*_Select` | Select |
| Task 1-4 | `*_Acknowledge` | default, crate |
| Attack | `*_Attack` | enemy |
| Build, Repair | `*_Build` | build |
| Hunt | `*_GatherMeat` | Huntable |
| Chop | `*_GatherWood` | Tree |
| Mine | `*_GatherCoin` | AbstractMine |
| Farm | `*_Farm` | AbstractFarm |
| Forage | `*_GatherFruit` | AbstractFruit |
| Fish | `*_Fish` (no vanilla villager target; fishing boats) | - |
| Soldier Select / Move / Attack | `<Civ>_Soldier_Select` ... | Select / Acknowledge / enemy |

Provenance: AoE2 DE and AoE3 DE are Microsoft titles; record the source page in the commit message.

## Ship voices

A ship speaks with the civ's soldier voice; the owner puts the ship-move sound behind it. Select lines stay plain; only
the order lines (Acknowledge, enemy) carry the ship sound. No Audacity needed:

```
python .claude/skills/aoe3de-soundsets/scripts/mix_ship_voice.py sound/<folder> <Civ>_Ship_Move <three soldier move lines>
```

- The ship sound comes out of the owner's earlier mixes in this mod (Blackjack, Irish, Cyprus, Berber, Greek): vanilla
  WAVs are locked in Sound.bar. `--ship-db -3` makes the ship quieter.
- Output is 44100 Hz mono like those mixes. An agent cannot hear it: send the owner a listening file before wiring.
- A new ship copied from a European or Japanese one is silent for a new civ: its `civlogic` does not list the civ. Copy the
  form of vanilla `ypatakabune_snds.xml` (no civlogic) for a ship only one civ builds.
- First use: Korean Turtle Ship, 2026-12-24, sample approved by the owner before the install.

## Checks

```
python .claude/skills/aoe-xml/scripts/xmlcheck.py sound/soundsetsde.mods.xml sound/<proto>_snds.xml
python scripts/tools/check_art_eol.py          # sound XML is runtime XML: CRLF or it is ignored
python .claude/skills/aoe3de-soundsets/scripts/inspect_wav.py sound/<folder>
python .claude/skills/aoe3de-soundsets/scripts/voice_tool.py check <voice file> --root <repo>    # a generated character
```
`xmlcheck` knows the soundsets of AoP and vanilla only: for a file of an add-on it reports the add-on's own sets as not
defined. Check those against the add-on's soundset file. `xmlcheck` verifies that every soundset a `_snds` file names exists (mod or vanilla); check that every
`filename` exists yourself. Sound XML has no `.xmb` twin. A full game restart loads sound changes.

## Examples in AoP

| What | Where |
|---|---|
| AoE2 Korean soldier voices, used by the Korean bombard native | `sound/korean/Koreans_Soldier_*_AoE2.wav`, sets `Korean_Soldier_*` in `sound/soundsetsy.xml` (2024, legacy full copy) |
| AoE2 Korean villager voices, 22 sets, defined only | the Koreans add-on repo `age-of-pirates-koreans`: files `sound/korean/`, sets `zpKoreanVillager{M,F}_*`, `zpKoreanFishingBoat*` in its `tools/korean_soundsets.xml` |
| A generated character voice, nine lines for two units | the Koreans add-on: sets `zpKoreanHunter_*`, record `tools/provenance/voices_2026-12-29/hunter.json`, test `tests/test_korean_voices.py` |
| Power start sound | `American_Estate` in `sound/soundsetsde.mods.xml`, used by `data/abilities/powermods.xml` |
