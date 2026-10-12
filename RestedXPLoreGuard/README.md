# RestedXP LoreGuard — 1.0.1

A companion addon for **WoW Forever (Interface 16001)** and **RestedXP Guides**.
New Forever quests stay open for reading and manual confirmation, even when
RestedXP's automatic quest acceptance and turn-in are enabled.
All addon messages, tooltips and descriptions are in English.

## Installation

1. Close the game.
2. Extract the ZIP into your Forever client's `Interface/AddOns` folder.
   The resulting path must be `Interface/AddOns/RestedXPLoreGuard/RestedXPLoreGuard.toc`.
   When updating, replace the existing addon files.
3. Enable RestedXP Guides and RestedXP LoreGuard in the addon list.
4. Log in and enter `/rxplg status`. The expected message is:
   `Enabled. RestedXP protection ready`.

No changes to RestedXP's files or settings are required.
Questie and Forever Quest Tint do not need to be installed.
This is an independent community addon, not an official RestedXP product.

## Features

- A small **WoW Forever logo** marks RestedXP steps containing an unfinished
  new Forever quest. In the classic step window it sits outside the top-right
  corner; in V2 it sits inside to avoid scroll-area clipping.
- Hover over the logo for the **“New Forever Quest”** tooltip. The marker appears
  before talking to the NPC, follows window position and scale, and disappears
  when the relevant tasks are completed/skipped or the step changes.
  Classic steps and invisible guide conditions are not marked.
- The logo uses the client's `logo-wow-forever` atlas. Older builds without this
  atlas display a teal **F** instead.
- A larger **48 × 48 WoW Forever logo** is attached to the bottom center of the
  standard quest window, without a text banner or background. The step logo
  remains 32 × 32. If the client logo is unavailable, the quest-window logo is hidden.
- **“New Forever Quest”** appears once per quest interaction in chat.
- Acceptance, progress dialogs and reward turn-in remain manual for new quests.
- Known Classic quests retain RestedXP's normal automation.
- NPC quest lists process eligible Classic turn-ins and acceptance automatically,
  even when the same NPC also offers Forever quests. Protected quests are skipped.
  Classic turn-ins keep priority over acceptance, following RestedXP's settings.
- Guide progress continues to update after manual acceptance and turn-in.
- Missing or invalid quest IDs also pause automation, without labeling the quest
  as a confirmed new Forever quest. Greeting menus use the client's actual quest
  IDs; candidates and shared-quest events without reliable IDs remain manual.

## Commands

Settings are saved per character. `/loreguard` is an alias for `/rxplg`.

| Command | Action |
| --- | --- |
| `/rxplg` or `/rxplg status` | Check the integration and display its status |
| `/rxplg off` | Disable LoreGuard; restore normal RestedXP behavior |
| `/rxplg on` | Enable protection |
| `/rxplg id` | Show the open quest's ID and classification |
| `/rxplg allow 12345` | Allow automation for this quest ID |
| `/rxplg protect 12345` | Protect this quest ID explicitly |
| `/rxplg reset 12345` | Remove the override for this ID |
| `/rxplg help` | Show the available commands |

## Detection and limitations

The bundled baseline contains Classic quest IDs. A valid ID absent from this
list is treated as a Forever quest. Missing Classic entries can therefore be
misclassified; use `allow` to correct them. **Changed text on existing Classic
IDs is not detected automatically**; use `protect` for those quests.
New repeatable quests remain protected on every visit.

The integration was checked against RestedXP's public source at commit
`2b9895a9dbb28d8f4c07c27cba5a4d27daa2c557`. It guards the `QuestAutomation` method
and its anonymous event frame. Versions with a different architecture may need
an update. LoreGuard reports inactive protection if it cannot find the expected
handler. Use `/rxplg status` to check again.

LoreGuard stops RestedXP's actions. Quests automatically accepted by the game
itself, or automation from other addons, are outside its scope. Replacement
quest windows still receive the chat notice. Basic protection and logo placement have been confirmed in game by the user.

## In-game checks

1. Enable RestedXP quest automation and check `/rxplg status`.
2. Select a known Classic quest: normal automatic acceptance/turn-in should work.
3. Open a new Forever quest: the notice appears and the text stays open until
   you accept manually.
4. Check progress and reward dialogs, with and without reward choices.
5. Visit an NPC offering both Classic and new quests: eligible Classic quests
   process automatically, while new quests stay manual.
6. Open a new quest immediately after turning in a Classic quest: it stays open.
7. Share a new quest with a party member: confirmation stays manual.
8. Test `/rxplg off`, `/rxplg on` and `/reload`.
9. Display a RestedXP step with a new quest before talking to its NPC. Check the
   logo and tooltip, drag/scale the window, complete/skip tasks, and switch to a
   Classic step. Also check multiple simultaneous steps.

## Development

From the workspace root:

```powershell
python -m pip install -r tests/requirements.txt
python -m unittest discover -s tests -p test_restedxp_loreguard.py -v
python tools/package_restedxp_loreguard.py
```

Additional integration tests run the actual pinned RestedXP functions under Lua
5.1 with simulated game APIs. Download the reference and set its path:

```powershell
Invoke-WebRequest 'https://raw.githubusercontent.com/RestedXP/RXPGuides/2b9895a9dbb28d8f4c07c27cba5a4d27daa2c557/RXPGuides.lua' -OutFile "$env:TEMP/RXPGuides-loreguard-reference.lua"
$env:RESTEDXP_REFERENCE = "$env:TEMP/RXPGuides-loreguard-reference.lua"
python -m unittest discover -s tests -p test_restedxp_loreguard.py -v
```

Tests verify the reference's SHA-256 before execution. Without this reference,
the upstream integration tests are explicitly reported as skipped.
No RestedXP code is included in the addon package.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE) and
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
