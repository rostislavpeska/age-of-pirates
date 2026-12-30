# Age of Pirates: shared agent instructions

This folder IS the live mod: the game loads it directly. Every byte here ships in the portal zip.

## Any XML -> read `.claude/skills/aoe-xml/SKILL.md` first, verify with `python .claude/skills/aoe-xml/scripts/xmlcheck.py`

## Hard rules

1. **Runtime XML is CRLF.** Any XML the engine parses from this folder at run time - animfiles (`art/**/*.xml`),
   `*.material`, `sound/**/*_snds.xml`, `*.lgt`, `*.tactics` - must have CRLF line endings. An LF-only file is
   **silently ignored**: the unit places, the decal draws, the model never renders, no error anywhere
   (2026-09-17, ten game restarts lost). The Write tool writes LF. After writing any such file run
   `python scripts/tools/check_art_eol.py` (`--fix` converts); the PostToolUse hook in `.claude/settings.json`
   converts automatically, `.gitattributes` keeps checkouts CRLF. When a model "does not appear" in game,
   check line endings **first**. One rule for every file the game reads (`art`, `data`, `game`, `randmaps`,
   `sound`): CRLF on disk, LF in git. Compare copies by content, never by bytes: `git hash-object
   --path=<repo path> <copy>` equals `git rev-parse HEAD:<repo path>` whatever the copy's line endings (a GitHub
   download is LF). An LF-only difference is not a content change: LF map scripts load (vanilla ships 199 of them).
2. **Never duplicate game assets.** Textures, models, decals, particles, sounds the game already ships are
   referenced by their archive path (`homecity\british\british_tol\textures\british_tol_matA_BaseColor` in a
   `.material`, `buildings\fort\west_fort_decal` in an animfile) - never copied under `art/` or `sound/`, not
   even renamed. Only content the mod itself made is a file here.
   **Exception (owner 2026-10-09): a distinct unit made as a retexture of a vanilla unit** may clone the vanilla
   gr2 under its own name (extracted with `bartool extract --in-repo`, the one case rule 3 allows), with its own
   `.material` and mod-made textures. The clone never changes shape: vanilla geometry, UVs and vertex data stay
   exactly as shipped (internal names may be renamed, `gr2_rename.py`; the skeleton may be replaced by another vanilla
   unit's skeleton whose joints sit at the same places, `gr2_reskeleton.py`, e.g. an infantry body on a rider
   skeleton); the retexture works within the vanilla silhouette. Vanilla textures it still uses are referenced by archive path, never copied. Not for a look that a
   `materialvariant` of the same unit would do.
3. **Vanilla extractions never enter the repo.** `bartool extract` only into the session scratchpad
   (skill `bar-extract`); the tool refuses in-repo targets.
4. **`data/*.xml` edits are inert until the `.xml.xmb` twin is rebuilt**
   (`python .claude/skills/aoe3de-bar-archives/scripts/xmbc.py check|build data/<file>.xml`); commit both.
   Art and sound XML stay plain - no twins there.
5. **New records go at the end of real content**, directly above the file's first long TEST/commented
   section, ids continuing the real sequence (protomods: the highest id in use + 1, read from the file;
   never a number copied from a doc - "21160+" stood here and 21160 was reused, CI red 2026-10-17).
   A test hook in a shipped file (a map script, a production record) carries an `// AOP-TEST-ONLY: <what, who/when>`
   comment (`<!-- -->` in XML) on its lines; the release check and `make_zip.py` refuse any beta or prod zip with
   one (owner 2026-10-19; skill `mod-deploy-check`).
6. **Backslashes in the Bash tool collapse** (`\\` loses a level even in quoted heredocs). Write scripts that
   contain Windows paths with the Write tool and build the character from `chr(92)`.

   **Editor names of new units:** `ZP Unit Name`, wonders `ZP WON - Unit Name`, test benches `ZP TEST - Unit Name`,
   never `zzTEST`; a changed vanilla unit keeps its vanilla name (owner 2026-12-27: `docs/editor_naming_convention.md`).

7. **AI changes never change what the AI contests without the owner's approval.** That covers sockets, Trading
   Posts, natives, bridges, objectives, forward bases, targets and where defences stand. Propose, don't commit. Map-
   specific AI code lives only where `scripts/aitest/tests` (`APPROVED_LONDON_CODE`) lists the owner's approval. Run
   `python -m pytest scripts/aitest/tests -q` before every AI commit. Start every AI change with the
   `ai-edit` skill; see `docs/ai_scripting_guidelines.md` rule 13. **Mod AI code lives only in
   `game/ai/core/aipiraterules.xs`**; the other core files stay the adopted core byte for byte
   (`.claude/skills/ai-edit/references/mod-ai-architecture.md`).

8. **Images an agent makes never go into the repo.** Screenshots, captures, renders, previews, plots and test
   captures are written to the session scratchpad (or a tool's own temp folder), never next to code, docs or
   tests. `.gitignore` ignores png/jpg/jpeg/bmp/gif/webp everywhere except `art/` and `data/wpfg/` (runtime
   assets), `docs/images/` and `docs/assets/` (curated docs images) and `.claude/skills/` (tool assets); an image
   enters one of those only on the user's word. Tests do not depend on screenshots in the repo: build the image
   in the test or skip when the capture is absent. Never add a one-off ignore line for a new image folder - the
   rule already covers it.

9. **Deleting from a PRODUCTION record needs the owner's approval.** Removing a production tech, proto, trigger
   or other record, removing an effect or line from it, or moving it (which deletes it from its place): name the
   exact deletion and get a yes first. Exempt: TEST records (made only to prove something) and records created
   in the same session, when the intent is clearly to wipe out that mess. An approved deletion is made exactly
   and alone; a suspected further fix is proposed, never bundled in. Read the tests that pin the record first:
   they encode its dependencies (2026-09-27: the London side setup techs were moved unasked, and their order
   dependency on the generic setup was missed).

10. **The billed image-harness route is Claude-only.** GPT, Codex, Astra and Gemini agents generate images natively
   and must never call its CLI or n8n webhook: those calls are billed to the owner's API accounts. Claude Code
   uses that route (the client refuses outside Claude Code). Owner, 2026-10-12: the shared layout-painting method
   in `.claude/skills/image-harness` may also be used with GPT native image generation; this does not authorize
   the billed route or bypassing its guard.

11. **Screen control is announced first.** Before any agent or subagent takes the screen - mouse or keyboard
   automation, driving the game or any GUI app, desktop screenshots or screen recording, computer-use / browser
   control tools, a GUI (non-background) Blender - it warns the owner in chat: what it will control, why and for
   how long, and waits for his go when he may be at the machine. Background work (`blender -b`, file tools,
   COM/API calls without UI) is not screen control. Owner, 2026-09-28: "always warn when activating screen control".
   A coordinator passes this rule into every subagent prompt that could touch the screen.

12. **Observable or it did not happen.** Owner, 2026-09-29: "No observability = 99% chance of failure". Long work
   (workflows, background agents, bakes, renders) follows these rules:
   - **Start:** say what runs, why, and a rough finish time; say it again when the time slips.
   - **Every finished step:** a short status (done / running / waiting, with the time of each agent's last
     action) plus the pictures that step made, sent to the owner as it lands. Nothing waits for the end, and there
     is at least one status every 30 min.
   - **"Done" means visible:** in the owner's Blender through the publish step, or pictures in chat. Files on
     disk alone are not a result.
     - A Blender delivery is proven only by the live viewer's readback. `blender-uv-observability`
       `live_publish.py` exits 0 and writes `LIVE_READBACK.json`.
     - Exit 4 = "published, NOT delivered" plus the reason.
     - A handoff asking for his review carries that readback: `handoff.py` and the library publisher refuse it
       otherwise (owner 2026-10-09: "this handoff contract should be unbreakable").
   - **No silent waits or stalls:** an agent that waits (memory gate, render, lock) logs why. The coordinator
     reports any agent idle for more than 15 min and any gate that holds with nothing running.
   - **Live links are watched:** while the owner's Blender is driven, a watchdog checks the MCP port and a drop is
     reported at once. Live changes stay small (register R9 in `blender-mcp-safety`).
   - **Paid or external calls are counted:** image harness generations and similar calls keep their provenance
     JSON, and every report counts them (n8n stores no successful harness runs).
   - **Stops are announced:** stopping or relaunching a workflow, a denied permission, a crash or a blocked step
     is reported with its reason and the decision needed. Nothing is dropped silently.

13. **Late instructions go through the inbox; launches are capped and P0 first.** Owner, 2026-09-29: "prevent firing
   too many agents", "ABSOLUTE priorities for CRITICAL tasks". (`tasks.py` = the task engine in `$AOP_TASKS_DIR`:
   `python scripts/tools/local_env.py get AOP_TASKS_DIR`.)
   - **Inbox:** a late detail is `tasks.py note <TASK> "text"`, never a restart or a prompt edit. Every agent reads
     only its unread notes at each step start (Claude: they arrive with the next tool result; others run
     `tasks.py inbox <TASK> --unread --reader <name>`), never re-reads old ones, and its final report says
     `NOTES APPLIED: <numbers>` or `none`. A coordinator runs `tasks.py bind-run <TASK> <run-id>` right after a launch
     and `--unbind` when the run ends (bindings expire 24 h after the last bind-run).
   - **Launches:** at most 2 jobs at once, counted over every session of this project: workflows, background AND
     foreground agents, launches just allowed; Codex and other agents take a slot with `python
     .claude/hooks/launch_gate.py --claim "<job>" --by <agent> [--task <ID>]` and `--release <id>` it. While an open
     P0 bug exists a launch declares `task: <P0 id>` (a mention does not count). Resume (`resumeFromRunId`), never
     relaunch or rename; a real fresh start says `fresh-run: <reason>` and is reported. Only the owner turns it off.
     This cap counts workflows and spawned agents (subagents) only, not sessions (owner, 2026-10-18:
     "Workflows+subagents only").
   - **Sessions:** at most 6 working sessions + 1 coordinator at once on this PC, all agent families counted (owner,
     2026-10-18: "6 workers + 1 coordinator"). Running sessions finish; the cap applies to new launches. A session
     starts another session only on the owner's yes. Same rule in Blendify AGENTS.md.
   - **Enforcement is live only once the owner registered the hooks** (`.claude/hooks/settings_entries.json` into
     `.claude/settings.json`); `python .claude/hooks/harness_status.py` says whether it is. Until then every agent
     follows this rule by hand.
   - **Exports:** no model reaches the owner's game test before `python scripts/havok/gr2_lint.py --profile <building>
     <folder>` exits 0 (a SKIP exits 2: never `--no-dll` or `--allow-skip` for this gate); a defect found in game
     first becomes a lint check. The lint holds two hard floors on every model:
     - the universal UV density floor (`texel_density`,
       `.claude/skills/blender-architecture-texturing/references/uv-density-floor.md`);
     - the AoP texture ceiling of the model's owner-confirmed class (`texture_budget`: small 1x2048, medium
       2048 + 1024, large 2x2048; `gr2_lint_profiles.json`).
     Korean TC: `python "$AOP_KOREAN_REPO/research/Texturing_11/Claude_CP2/gates/uv_gate.py"` exits 0 first
     (`python scripts/tools/local_env.py get AOP_KOREAN_REPO`; exit 1 = stop and report; the `--profile korean_tc`
     lint runs it as check `uv_lineage`).

14. **Report harness/process defects, never work around them silently.** Owner, 2026-09-30: "it MUST NEVER happen
   again". A lost version, a misfiring gate or tool, a rule you cannot keep: `tasks.py report --by <you> --kind
   harness|bug|regression|process|data-loss --severity S0..S3 --title "..." --what "..." [--evidence <absolute paths,
   ids>]` (the CLI is the way; `POST /api/incidents` only when the optional task app runs, tasks README "Reporting an
   incident"). It prints the INC id; S0/S1 open a P0 task. The coordinator investigates; the reporter continues its task.

15. **One source of truth: no duplicates of separate mods in AoP.** A separate mod or project (the Koreans add-on
   `../age-of-pirates-koreans`, any future civ add-on) lives only in its own repository. Never create a copy, mirror,
   source folder, export pipeline or second version of it inside AoP unless the owner explicitly requests a merge
   and confirms it. A duplicate you find is reported (rule 14), not followed. **Skills have registered owners:** generic skills live in private Blendify;
   AoE3 adapters and AoP policy live here; project entries live in their project.
   Consumer discovery links expose those sources without copying them. **Project-specific documentation stays in the project's own repo**
   (Korean plan, audit, design and research stay in the Korean repositories, never in AoP). Owner, 2026-10-08:
   "One source of truth!!! NEVER TWO!!!". The earlier all-skills-in-AoP placement was superseded by the owner's
   13 October Blendify split; "Korean specific documentation stays
   in korean repo" (INC-170).
   **Temporary (owner 2026-10-09): ALL Korean content lives in `../age-of-pirates-koreans`, AoP keeps none** -
   civ records AND the Korean building models, textures, 3D test benches, their sounds and test maps. Owner: "It
   should contain them. All Korean stuff should be there", "temporary. We will merge, but not now". Until the owner
   orders the merge, new Korean work goes there; AoP keeps only the generic skills and tools.
   Exception (owner 2026-10-09): `zpKoreanBombard` is AoP gameplay and stays in AoP, with the Korean soldier voices it
   uses (`sound/korean/`, the `Korean_Soldier_*` soundsets).
   Exception (owner 2026-12-27): the Hongyipao cannon's art lives here once, in `art/units/korean_hongyipao/` and
   `data/wpfg/resources/art/units/korean_hongyipao/`. `zpKoreanBombard` and the add-on's own cannon both show these files:
   never copy, move or delete them without changing the add-on in the same delivery. The cannon's earlier look,
   `art/units/revolution/cetbang/korean_bombard.*`, stays as the way back.
   Exception (owner 2026-10-10 castle, 2026-10-11 "follow pattern" for every building): an animfile AoP overrides
   (today `art/buildings/asian_civs/castle/castle.xml` and `consulate/consulate.xml`) carries the Korean branch itself,
   because AoP has mod priority 1 and an add-on copy would never show (inert without the add-on; models in the add-on,
   which ships no copy; `xmlcheck.py` `COMPANION_ART`). Refresh them only with the add-on's
   `python tools/korean_visuals.py --write-aop`; never delete them. Skill: `aoe3de-multi-mod`.

16. **Breaking a pattern of the original game needs the owner's informed yes first.** Owner, 2026-12-29: more room in the Korean
   house was hung on the improvement Selective Breeding by a misreading, then built, merged and installed. The order had meant a
   home city card. This rule covers only these two cases:
   - an improvement, card, unit or building of the original gets an effect it does not have in the original;
   - an effect hangs on a technology that has nothing to do with it, so that a player cannot expect it there.
   Before the build say in one plain sentence which record would carry the effect, what a player expects of it, and which card or
   improvement of our own could carry it instead. Then wait for a yes to exactly that. An order that fits two records is read back
   by name first. A yes to the wish is not a yes to the carrier.
   No question is needed when an original improvement reaches a building of ours with exactly the effect it has in the original, or
   when something new gets its own card or improvement. The Koreans add-on checks this in `tests/test_korean_homecity.py`.

## Where things are

- Modding conventions: `docs/modding_conventions.md`. Voices from other games, edited pictures, public test branches,
  credits: what is decided there is never asked again; a new answer is added there.
- Skills: `.claude/skills/` - `bar-extract` (vanilla files, XML<->XMB), `aoe-building-pipeline` (buildings,
  materials, textures), `gr2-granny-edit` (byte-level .gr2 edits: `scripts/havok/gr2_*.py`), `mod-deploy-check`
  (pre-zip audit), `game-startup` (never kill the game; launch only on instruction).
- Tools: `scripts/tools/check_art_eol.py`, `scripts/havok/ddt_dxt1.py` (DXT1 .ddt with mips),
  `scripts/havok/gr2_editmesh.py` (in-place vanilla model edits - the converter route loses large faces in game).
- Koreans add-on: a separate mod and repository, `../age-of-pirates-koreans`, the single source of truth for every
  Korean civ record, tool and test (owner 2026-10-08: never a second copy, source folder or export here). AoP stays
  Korean-free (`scripts/tools/tests/test_no_korean_civ_in_aop.py`); workflow and merge strategy in that repo's
  `README.md`, open work in its `AUDIT.md`.

## Local environment (every agent, every device)

Device-specific paths live only in ignored local files. Tracked code, docs and skills hold examples and paths relative
to the repo or to a local variable (`$AOP_KOREAN_REPO/research/...`); the AoE3 profile is never configured, the repo
sits at `<profile>/mods/local/age-of-pirates`. On a fresh clone, a new worktree or a new device, before other work:
`python scripts/tools/local_env.py --init` (creates each missing local file from the main checkout or its example,
never overwrites), fill in every value you can find on THIS device, and run `python scripts/tools/local_env.py` until
it exits 0. Never copy another device's paths and never guess; what the device lacks stays empty and the tools that
need it skip. `config/image-harness.local.env` holds secrets: the owner fills it. A new device path goes into a local
file and its tracked example, never into tracked files (`scripts/tools/tests/test_local_env.py` fails on one).

## 3D phase handoff and QA (every agent)

Every 3D phase (geometry, material split, UV, bake, sources, composite, review, Painter, export) ends with a
`HANDOFF.json` per `.claude/skills/blender-architecture-texturing/references/handoff-contract.md`: the next agent
consumes the canonical outputs of the latest accepted phase and never re-derives them (e.g. the material split and
its palette). Texturing iterations pass `.claude/skills/blender-high-low-baking/references/texturing-qa.md`
(numeric QA, fixed shot sheet, normal-stacking and material-consistency rules) before the owner sees them. Live
Blender work through the MCP follows `.claude/skills/blender-mcp-safety` (log first, one heavy op per call).

## Self-improvement journal (3D work)

**Mandatory process audit (owner, 13 October 2026): EVERY OpenAI/Codex/GPT and
Claude agent doing 3D work follows
`.claude/skills/workflow-journal/references/process-audit.md`, without exception.**
Before any new script, including scratch or inline helpers, log the existing-tool
search, the exact missing capability and why reuse/extension cannot suffice.
Record every failure, retry, discarded implementation, duplicate work and tool
discovery/access gap immediately through the existing task incidents and shared
journal. Each new script carries its audit record ID and each handoff includes
the audit. Never invent token counts or cost: use measured usage with provenance,
or explicit unknown; keep owner-reported monetary loss separate. This applies
to interactive work, night runs, coordinators and subagents alike.

**Partial UV review gates:** every bounded UV editing batch (including mirrored
sharing repairs and each model's AO separation) is saved and checked, then its
actual UV maps are embedded in chat before the next dependent edit. Follow
`.claude/skills/blender-uv-workflow/references/review-packet.md`. Account for every
model and shared/protected resource; unchanged pictures may be reused with source
identity. File-only delivery is insufficient. Record machine verification, chat
delivery and owner acceptance separately. Authorized continued WIP work may proceed
after delivery; silence does not grant final acceptance or a below-floor GO.

During any 3D work (modeling, UV, conjoinment, AO, atlas, baking, texturing, export - Blender or Photoshop)
every agent records lessons in the shared diary (Blendify `.local/JOURNAL.jsonl`, since the 13 October split; the
old `.claude/skills/JOURNAL.jsonl` here is a legacy record) **at the moment they happen**: an owner
correction, a failure, a confirmed method, a measurement that settles a question. Use the `workflow-journal`
skill (`python .claude/skills/workflow-journal/scripts/journal.py add ...`). Skills are improved later by
distilling open records (`journal.py digest`), on the owner's request; agent-private memory is not shared.

## Universal skill source

**Automatic capability upkeep:** before writing a new workflow implementation,
and after a confirmed gap, failure or owner correction, apply
`.claude/skills/capability-authoring/SKILL.md` without waiting for another request.
Generic mechanics belong in Blendify skills, project forms in that project's guides,
and set-specific appearance in its subproject profiles. Extend existing owners,
update discovery links and preserve failure evidence in the same work. Do not
claim an unimplemented or unreplayed capability is production-ready. For any
roof work start with `blender-roof-baking`, then the project and set profile.

When maintaining the skill system, read [its architecture](docs/skill-system-architecture.md).
It describes AoP ownership, both public repositories, sync boundaries and verification.

Generic skills are authored in private Blendify; AoE3 adapters and AoP mod skills
are authored here. Korean forms and set profiles remain in the Korean project.
The current catalog is scanned from registered physical sources, not a static index.
Set `BLENDIFY_REPO` in ignored `config/aop.local.env` and run
`python scripts/tools/setup_agent_skill_link.py`; `--check` verifies file identity,
`--search roof --json` discovers matching live instructions and dependencies.
At first skill use in a session, agents run --check and refresh if required;
the owner should not have to maintain links or a skill list manually. Report
missing repositories or conflicting copies rather than switching to old sources.

Claude reads the assembled `.claude/skills` directory. Codex and Cursor read its
ignored `.agents/skills` link. Imported packages are ignored per-skill links to the
registered owner. Edit the resolved canonical source; do not create private skill
copies here. New generic packages must be created in Blendify, not through an
unowned name in the consumer directory. Refresh after additions or reorganizations;
skill edits themselves are immediately visible. Follow the ownership architecture
in Blendify `docs/skill-system.md` and this repo's `docs/skill-system-architecture.md`.
Never recursively delete through a discovery link. Setup removes only its verified
managed link entries and refuses conflicting real directories or unexpected links.

`CLAUDE.md` and `GEMINI.md` import this file; Codex and Cursor read it directly.
Discovery paths do not configure MCP connections, permissions or installed tools.
Check the live tool connection required by the selected skill before editing assets.

For geometry use `.claude/skills/blender-architecture/SKILL.md`; for UVs and textures use
`.claude/skills/blender-architecture-texturing/SKILL.md`. Building work in this mod starts with
`.claude/skills/aoe-building-pipeline/SKILL.md`, which adds the AoP profile to the reusable workflow.
Deforming organic models (characters, riders, animals) use `.claude/skills/blender-organic-modeling/SKILL.md`; AoE3 unit facts are in `.claude/skills/aoe3de-unit-model/SKILL.md`.
For live Photoshop documents, layered edits or texture exports, read
`.claude/skills/photoshop-live-edit/SKILL.md`. It includes the tested Windows COM/JSX
connection used in this project; absence of Photoshop MCP does not rule out that route.
When the user asks to start Photoshop, run its `start_photoshop.ps1` with `-LocalConfig config/tool-paths.local.json`
(ignored, this device's application paths; `local_env.py --init` creates it from the skill-library-audit example).
Archive/XMB work starts with `.claude/skills/bar-extract/SKILL.md`, then its referenced
`aoe3de-bar-archives` tools. The reusable packages are implementations, not competing
AoP entry points. Keep AoP-specific routing out of their public instructions.

Public repositories receive only allowlisted snapshots. Use `.claude/skills/public-skill-export/SKILL.md`
or `.claude/skills/public-skill-import/SKILL.md`. Device paths live in ignored
`config/skill-sync.local.json`; initialize from its example on a new device.
Local-only converter configuration remains ignored, and tools use the installed executable
through that configuration. Do not duplicate private binaries into public skill packages.

Keep source assets outside runtime folders, preserve unrelated changes, and keep art and
`_snds` XML editable without introducing XMB twins. All agent-specific wrappers refer here;
maintain AoP policy in this file and generic rules at their Blendify owner.

For modelling versus harness-development roles and bounded repair attempts,
also follow the configured Blendify `AGENTS.md` work-role section. Modellers may
improve canonical skills. Keep the existing task list and shared diary; do not
rebuild orchestration inside an asset assignment. AoP runtime gates still apply.
