# Modding conventions: decide these alone

The usual practice of the modding community and of this mod. Read it before a release, a public branch or a new asset:
a case that stands here is decided, so nobody asks the owner again. Decided 30 December 2026. This is practice, not
legal advice.

## Do it, no question

| Case | What we do |
|---|---|
| Voices and sounds from other games | Used, also in public branches and releases. The source game stays in the file name (`..._AoE2.wav`). |
| Files of the original game, unchanged | Referenced by their path in the game, never copied (`AGENTS.md` rule 2). |
| Pictures of the original game, edited | Allowed as an own file under an own name, for a unit of our own. |
| A model of the original game, shape unchanged, with our own painting | Allowed under an own name for a distinct unit (`AGENTS.md` rule 2). |
| Unfinished work on a public branch, for the team | Allowed for content that already belongs to this mod: quietly, no pull request, no release, no post. |
| The note for such a team test | Says: keep it quiet, ideas are welcome, bugs go to the team channel and never to the public one. Everybody installs the same packed file. |
| Test units and marked test lines | Stay on the branch, never in a release zip (skill `mod-deploy-check`). |
| Languages without a translation | English text; the release does not wait for it. |

Before anything becomes public, without asking: search the added files for device paths, passwords, private notes,
quotes and addresses, and take them out.

## Ask once

| Case | Why |
|---|---|
| A model of the original game with a changed shape | Not decided yet. |
| A model, texture or map of another modder | Ask the maker first, then name them in the credits. |
| The name of a real person on the website | Only with their yes (skill `aoe3de-website-update`). |
| Content of a private mod, for the first time in public | It cannot be taken back. |
| The release itself, a post, an announcement | The owner presses the button and chooses the day. |
| Anything that costs money, new voice recordings included | The owner decides, and only the owner pays. |

The mod is free, and nothing in it is sold: the
[Game Content Usage Rules](https://www.xbox.com/developers/rules) of the publisher are for noncommercial work.

## A case that is missing here

1. Look at what this mod already does in public. The same thing again needs no question.
2. It can be undone: take the usual way and say so in the report.
3. It cannot be undone: ask once, with a recommendation.
4. Write the answer into this list in the same work, so that it is asked only once.
