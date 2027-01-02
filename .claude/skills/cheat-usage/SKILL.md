---
name: cheat-usage
description: "Choose, enter and verify an AoE3 DE cheat during an authorized single-player test. Use for map inspection, faster setup or shipment diagnostics when you need to keep an uncontaminated control."
---

# Cheat usage for AoE3 DE tests

Use [aoe3-cheats](../aoe3-cheats/SKILL.md) for exact phrases, unlock requirements and evidence. This workflow covers experimental use. Single-player cheats disable challenge progress. Keep normal saves and competitive games out of the test.

## Choose a control first

List the failed or inconclusive checks before opening another match. Keep passing evidence when the build change or cheat cannot affect it. Repeat only a failed check and the smallest control needed to interpret it. For example, a speed cheat leaves normal delivery time unresolved even when the unit count is independently proven. Test timing only if it matters to the request.

| Question | Useful action | What to keep independent |
| --- | --- | --- |
| Where did a naval shipment land? | Use `mercator` to see the entire coastline. Use `X marks the spot` to keep fog. | Check owned units and the water flag separately. Visibility cannot create a valid spawn point. |
| Can a shipment arrive or a building finish? | Test `speed always wins` once after recording the starting state. | Verify arrival and count separately. Measure normal timing, gathering, AI behavior and trickle rates in a fresh unassisted match. |
| Is the test blocked by a resource or XP requirement? | Choose the smallest relevant grant from the reference. | Preserve the build marker, resource under test and earned shipments. Avoid grants when the test map already supplies them. |
| Do card counts scale with the world? | Use the controlled fixture and a second population. | Avoid conversions, spawned cheat units, naval movement cheats and instant wins. They change the question. |

## Run one intervention

1. Follow the project's screen-control rule. Check that the foreground window is the authorized game in a live skirmish. Return from the Home City to the map. Close any text field, pause menu or open chat. Pause input if the owner takes focus.
2. Capture the initial game window, build marker and relevant counts in scratch outside the repositories. For a speed test, queue a known-duration action and observe its progress first.
3. Press Enter, type one exact phrase and press Enter. From the AoP root the existing Windows harness performs that sequence.

   ```powershell
   python scripts/aitest/probe.py cheat "mercator"
   ```

   The probe sends global keys. Check foreground immediately before use. For guarded automation use the project's gamewin window identity and foreground checks before each input, with probe's `key_vk` and `type_text`. If chat is already open, the first Enter would send or close it. Inspect the current state before retrying.
4. Save the result. A printed `cheat sent` confirms only the input attempt. A phrase visible as an ordinary chat message is a failed attempt. Check the game effect before continuing. If focus was lost or the state is unclear, stop typing and inspect. Avoid sending a potential toggle twice.
5. Log the phrase, match, build, point of use, before/after evidence and conclusions affected. Use a fresh match for any affected verdict. Changing game data still requires a verified reload and a fresh independent runtime marker.

## Shipment evidence

Read the badge before sending. Capture queue acceptance, the arrival notification, and the actual change in units or resources separately. A notification alone can accompany zero units. Account for automatic villager production, starting units, population space, and prior deliveries of the same unit. For recharge, document the unavailable card, real age-up, reset and second delivery. Use the same starting counts in the unassisted control.
