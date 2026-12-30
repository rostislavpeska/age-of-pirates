---
name: aoe3de-website-update
description: "Keep the website of an AoE3 DE mod up to date: post a released changelog with addresses that never change, add new videos and live streams about the mod, refresh the game facts and check the content. Use for \"update the website\", \"update the website for version X\", new videos, a new channel, holding something back from the site, or before the site's content is published."
---

# Website update

One command reads the mod and YouTube and writes **content files** that know no template and no host; a site is built
from them elsewhere. Nothing is put online, nothing is downloaded, no video maker is written to.

**"Update the website"** = `round`. **"Update the website, version 7.4 was released today"** = `round --version 7.4
--released <that day>`. The release day is the owner's word; never take it from a file, a commit or a zip.

## Commands

Run from the mod folder. `--content` is the content folder of the website, outside the mod. On this PC
`python <consumer-root>/scripts/tools/local_env.py get AOP_WEBSITE_CONTENT` gives it (or set that environment
variable). `--mod` is the mod (default: the repository the skill is installed in). `--dry-run`, before the command name,
writes nothing.

```powershell
python .claude/skills/aoe3de-website-update/scripts/website.py --content <folder> init --name "Age of Pirates"
python .claude/skills/aoe3de-website-update/scripts/website.py --content <folder> round
python .claude/skills/aoe3de-website-update/scripts/website.py --content <folder> round --version 7.4 --released 2027-01-31 --maps zpname,zpother
```

| Part | Command |
|---|---|
| one changelog | `changelog --version 7.4 --released 2027-01-31` (changed text later: add `--update`) |
| posts from before the changelog files, once | `changelog --import <list.json>`: `address`, `title`, `released`, `body` (the form below), and optionally `version`, `maps`, `language`, `order`; an anchor for every heading or for none |
| new videos of the known channels | `videos` |
| a video or live stream someone found | `videos add <link> <link>` |
| a list from somewhere else | `videos import <list.json>`: `youtube`, `channel`, `title` or `name`, and optionally `published`, `year`, `live`, `language`, `long`, `part`, `of`, `play` |
| **which mods are on in a video, and what it shows** | `videos looked <link> alone\|apart\|together --seen "..." --leaders "..." --shows zpname` (see "Which mods are on") |
| channels | `channel list`, `channel add <page address> --language es`, `channel accept <key> --language es`, `channel reject <key>`, `channel consent <key> yes\|no` |
| what a channel speaks | `channel hear <key>`; with `--language xx` it sets it |
| game facts | `facts` (skill `aoe3de-wiki-content`, never copied) |
| everything still right | `check --links 30` |
| the files that may be shown to everyone | `export --out <folder>` |
| what the owner does not want published | `held list`, `held add <key> ...`, `held lift <key> ...` (see "Held back") |
| the finished site, before it goes live | `held scan <folder of the site>` |

Every command prints what is **new**, what **changed** and what **needs a person**, and ends with 0 (done), 2 (a person is
needed) or 1 (failed; a failed export writes nothing). Read every "needs a person" line to the owner; do not answer one for him.
One run at a time works on a content folder (`.lock`; after a crash the message names the file to delete). `init` refuses a
folder that already holds content.

## The content folder

All files are JSON, UTF-8, `"format": 1`.

| File | Holds |
|---|---|
| `site.json` | `mod {name, names[]}` (patterns that name the mod in a video), `videos {feeds}`, `other_mods[]` (patterns that name other mods), `facts {mods, nations, hand, out}`, `people {agreed[], not_agreed[]}`, `first_version` (a string such as `"7.2"`, or null), `first_channels[]` (keys), optional `test_marks[]` |
| `posts/<address>.json` | one version: `address` (`version-7-3`), `version`, `title`, `released`, `language`, `maps[]` (map ids), `source`, `source_sha256`, `body[]`. An imported older post has no source fields, may have `version: null` with an address made of its name, and `order` (the higher is the later of one day) |
| `videos.json` | `videos[]`: `youtube`, `url`, `channel` (a key), `live` (true, false or null), `added`; optional `title` (YouTube's), `name` (a shorter one by hand, shown instead), `published` or `year`, `language`, `long` (`1:02:33`), `part`, `of[]` (ids of the maps, natives and units it shows); `play {mods, seen, day}` (which mods are on), `names_mods` (other mods the title or the description names); `checked`, `failed`, `gone` from the link check |
| `channels.json` | `channels[]` (`key`, `name`, `id`, `url`, `language`, `agreed` true/false/null, `heard` what YouTube heard), `proposed[]`, `rejected[]` |
| `held_back.json` | what is not published: `entries[]` (`key`, `name`, `maps`, `natives`, `units`, `technologies`, `pictures`, `videos`, `words`, `reason`, `lifted`, `decisions[]`); see "Held back" |
| `addresses.json` | every address ever issued, and a pin of what each post says: the proof for "nothing lost, no address changed" |
| `links.json` | the day each link inside a post was last asked |
| `facts/` | `facts.json` of `aoe3de-wiki-content`, unfiltered: ignored by Git, never published as it is. `facts.out` puts it elsewhere (a path from the content folder, never inside the mod) |

A post is changed only through `changelog --update`: a file edited or removed by hand fails the check and stops the next
change. Keep the content folder in its own repository, so that a lost file can be restored.

**Body of a post:** blocks in reading order. `{"type": "heading", "level": 2, "text": "Maps", "anchor": "maps"}`,
`{"type": "paragraph", "text": ...}`, `{"type": "list", "items": [{"text": ..., "items": [...]}]}`. Text is plain with
`**bold**` and `[words](https://...)`. The address of a heading is `post address + # + anchor`; a heading may also carry
`also: [...]`, older anchors the template must keep as targets.

**Which file is public:** `export` writes `posts/` without the source fields, `videos.json`, `channels.json` and, where
there is a facts file (`facts.out`, or `--facts <file>`), `facts.json` for the build. None holds anything that is held back.
`videos.json` holds `channel` as the maker's name, `channel_url`, the fields named above, and only videos whose maker said
yes, that still answer and whose live mark is known. `channels.json` holds `name`, `url` and `language` of the channels
that have such a video, **in the order of the site**: the channels of `first_channels` first, then A to Z. The first one
also stands first wherever a page shows one video per channel. An open name or handle, test content or a path of a computer
keeps a video out, and in a post stops the whole export. Build the public site from the export, never from the content
folder.

**Search:** the site's search reads `videos.json`, the same list as the video pages. A new video needs no other step.

**A build server** needs only this skill folder and Python: `export` reads the content folder and the facts file, asks
nothing on the network, writes no path of a computer, and the same content gives the same files. It builds from the export
alone, and stops when `export` or `held scan` fails.

## Held back

The owner of the site can decide that something the mod has is not published. **Held back is a decision, not a gap:** never
put it back, never report it as missing, and never lift an entry unless the owner said so.

```powershell
python .claude/skills/aoe3de-website-update/scripts/website.py --content <folder> held add <key> --name "..." --maps <id> --natives <id> --units <id> --technologies <id> --videos <id> --words "..." --reason "..." --by "..." --owner-word "..."
```

- An entry lists ids (`*` stands for the rest of a name; `--pictures` takes file paths), the words that must not appear, the
  reason, and every decision with the day, who made it and the owner's sentence. `--owner-word` quotes him; an agent never
  writes that sentence itself. Adding to an entry holds back more; `held lift <key> --by ... --owner-word "..."` is the only
  way back. An entry is never edited down or deleted by hand: `check` and `export` fail when it was.
- `export` leaves it out: the videos about it, its map ids, and the list items, paragraphs and heading sections of posts that
  name it; the rest of the post stays. In `facts.json` go the things, what they own, their pictures, every link to them and
  their ids in other lists; what they share with something else stays. The content folder keeps the full text, so lifting
  brings everything back at the same addresses.
- **The guard:** `check` and `export` fail when a word or id of the list is still in what would go out, such as the name of a
  thing that stays or the title of a post. Ask the owner whether to widen the entry or to change the text.
- `held scan <folder>` reads the finished site: it fails on a word or id in a page or a file name, and on a picture that only
  held things showed. It cannot see what a picture shows, and a related name that is not on the list passes: before the first
  export after a new entry, read what stayed.
- Reports say `held back by decision: N` and nothing more. Public files say nothing.

## Which mods are on

A video that shows this mod **together with another one in the same game** is never published: such a mix is full of
mistakes, and a reader takes them for ours. Two mods **one after the other** are fine, also in one live stream.

**No video is exported before somebody looked at it.** The title cannot decide: some name two mods and play one after the
other, some name only this mod and play both at once. In a first list of 192 videos the titles found 24 with more than one
mod; the look added ten that said nothing about it, and brought two back that play one after the other.

1. Open the video muted and look at several moments: one in every game of a live stream, and at least two in a short video.
   The score list at the top right shows the nations' flags and the leaders of the computer.
2. **A leader who is neither in the game nor in this mod comes from another mod.** `--leaders "Queen Amina, Napoleon"`
   compares the names with the English texts of the game (`aoe3de-bar-archives`) and of the mod, and refuses "alone" or
   "apart" when one is unknown. The name of a person who plays is no leader: leave it out. In a game with people only,
   look at the flags. In another language than English, look at the flags too.
3. Write the answer down with the proof: `alone` (only this mod), `apart` (other mods before or after it) or `together`
   (never shown). `--seen "12:00, 48:00: London; Queen Elizabeth, Gall"`.
4. The same look says where the video belongs: `--shows` takes the ids of the **maps and natives** in it. The loading
   screen names the map, the goals name the city. **Units** only where the title names them.

An answer stays. An import never overwrites it, and a video marked `together` does not come back with a new title.
`other_mods` in `site.json` holds patterns such as `\\bAOTW\\b`: a video that names one is marked in the report, as a reason
to look closely, never as an answer.

## Rules the tool holds

- **An address never changes.** A posted version changes only with `--update`; an address that would disappear stops it until
  `--keep old=new` names the heading that keeps it (a renamed heading keeps its old address; a removed one leads to another).
- **Version numbers begin at `first_version`.** An update from before it has only its name and day: no such number in its
  title, its headings or its address, also where the mod's official page gives it one. The import and the check refuse it.
- **A channel's language is what is spoken** (`en`, `es`, `ko`, `zxx` without words), never what a title suggests. `channel
  add` and `accept` show what YouTube hears on the newest videos (the original audio it names, else its automatic captions)
  and record it. That is a hint: it can hear words in game noise or take one language for another, so a person listens when
  they differ.
- **A version appears only with the date the owner released it.** A file that still says it is a draft or unreleased (title,
  heading, paragraph, `Draft:` bullet) is refused.
- **The address of a heading belongs to its place:** the headings above it and its own words. Two headings in the same place
  keep their addresses by what stands under them; when both changed, `--keep` decides.
- **Videos and live streams** are told apart only by YouTube's own mark. Where its lists cannot tell, the page of the video
  is asked; `live: null` (YouTube did not say) is kept and reported, and `videos add <link>` asks again. `videos import`
  takes the list's own mark as it stands.
- **A maker is YouTube's channel id**, never a name or an address: the same address with another id is proposed anew. Where the
  link check finds YouTube naming another channel, the video is not exported until a person cleared it (`other_maker`). Two
  channels of one name are told apart by their keys only.
- **All makers are equal:** the same fields for each and no ranking. The one exception to A to Z is what the site's owner puts
  into `first_channels`. A new channel is only **proposed** until a person accepts it.
- **Nothing is removed** from the content folder (holding back removes from the public files only). A video YouTube no longer shows twice, on two days, is marked `gone` and left out of the export.
- **No name without a yes.** An export never holds a maker who was not asked, a `@handle` not in `people.agreed` is
  reported, a name in `people.not_agreed` fails.
- **No test content** (`AOP-TEST`, `zzTEST`, `TODO`, ...) passes the check.

## Asking YouTube

- `videos` reads two public feeds per known channel (`/feeds/videos.xml`: all uploads, and the live streams, playlist
  `UULV<channel>`). No key and no sign-in. Each holds the newest 15 entries, so the older history comes in once with `videos import`.
- One request every 3 seconds; the first "429 too many requests" ends the run. Do not loop or retry by hand.
- **The owner should know:** YouTube's `robots.txt` disallows that feed path for crawlers. It is the feed YouTube publishes
  for feed readers, and a person starts each run. The sanctioned alternative is the YouTube Data API with a key from his
  Google account (free quota; not built). `videos.feeds: false` in `site.json` switches the reading off; `videos add` then
  stays (official oEmbed and the video's own page).
- **A new channel** is found by a person or an agent: search the web for the mod's name with `youtube`, and give each video
  link to `videos add`. The tool does not search YouTube.
- `channel add` reads a channel page without cookies (nothing is accepted on YouTube's consent screen).

## Around a release

1. `mod-deploy-check`: check and zip.
2. `mod-portal-changelog`: fill the official page's Change List; **the owner presses Submit**.
3. The Discord note (same skill); the owner posts it.
4. After the owner says the version is out: `round --version <v> --released <day> --maps <ids>`, then read him the report.

## Between releases

Videos: **once a week** (`round` without a version). The busiest channel publishes about one a day and a feed holds 15, so
two weeks without a run can miss some; a gap is reported. A person starts it, or the owner agrees to a weekly scheduled
task; none is set up here.

## Tests and limits

```text
python -m pytest .claude/skills/aoe3de-website-update/tests -q
```

Offline: an invented mod and a stand-in for YouTube. The tool writes content, not pages: the site's own repository builds them.
Known limits: a video older than a channel's feed is found only when a person brings it; a changelog line that says it is
not confirmed is reported when the version is posted, and nothing checks that the game really does what a line says. The
word filters know the common forms of a draft mark, a handle, a test mark and a path: they are a net, not a proof. A person
reads the export before it goes online.

Searched before writing: `aoe3de-bar-archives` (the texts of the game, called here), `aoe3de-wiki-content` (facts, called here), `mod-portal-changelog` (only the official page and
Discord; its flat HTML does not fit a content file), `mod-deploy-check` (the zip). The design's generators wrote one
design's TypeScript and were not reused.
