# RestedXP LoreGuard

Preserve new **WoW Forever** quest lore while keeping RestedXP automation for Classic quests.

**[Download the latest release](https://github.com/simonrath/restedxploreguard/releases/latest)**

## Features

- Manual acceptance, quest progress and reward turn-in for new Forever quests.
- Automatic processing of eligible Classic quests, including mixed NPC quest lists.
- A WoW Forever logo on RestedXP steps containing an unfinished new quest.
- A larger logo attached below the quest window.
- English tooltips, notices and commands.
- Per-character quest overrides and no Questie dependency.

## Installation

Download `RestedXPLoreGuard-1.0.1-Forever.zip` from Releases and extract it into
`Interface/AddOns` in your Forever client. Enable RestedXP Guides and RestedXP
LoreGuard, then restart the game. Run `/rxplg status` to verify the integration.

Use `/rxplg on` or `/rxplg off` to toggle protection. See the
[full documentation](RestedXPLoreGuard/README.md) for commands, detection limitations,
and in-game checks.

## Development

```powershell
python -m pip install -r tests/requirements.txt
python -m unittest discover -s tests -p test_restedxp_loreguard.py -v
python tools/package_restedxp_loreguard.py
```

The test suite includes optional integration tests against pinned upstream
RestedXP source. See the full documentation for `RESTEDXP_REFERENCE` setup.

## License and attribution

GPL-3.0-or-later. See [LICENSE](LICENSE) and
[third-party notices](RestedXPLoreGuard/THIRD-PARTY-NOTICES.md).
This is an independent community addon, not an official RestedXP product.
