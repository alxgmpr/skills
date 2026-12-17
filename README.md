# skills

Agent skills in the open [SKILL.md](https://agentskills.io) format.

| Skill | What it does |
|---|---|
| [pcb-design](skills/pcb-design/SKILL.md) | End-to-end KiCad board design: datasheet-driven schematic, placement and routing (netlist-to-board generator, Freerouting import), RF feed and via fence, silkscreen pass, review, and bare-PCB + stencil fab outputs with a DigiKey BOM. |
| [device-repair](skills/device-repair/SKILL.md) | Board-level repair and diagnostics of electronics, with a section per device family (UniFi so far): annotated board photos, interactive bench worksheets, DigiKey part lookups, console and boot-log diagnostics. |
| [unifi-protect-ssh](skills/unifi-protect-ssh/SKILL.md) | Turn SSH on and back off for UniFi Protect cameras and other Protect devices through the console's Protect API, reach them across a firewalled camera VLAN, and read their logs. |

## Install

```bash
npx skills add alxgmpr/skills
```

Add `-s device-repair` to pick one skill, `-a <agent>` to pick the agent, `-g` to install for your user instead of the current project.

## device-repair requirements

- [uv](https://docs.astral.sh/uv/) to run the bundled Python scripts (`annotate.py` pulls in Pillow on its own; `dk.py` is stdlib only).
- For DigiKey lookups: a DigiKey production API app, with `DIGIKEY_CLIENT_ID` and `DIGIKEY_CLIENT_SECRET` in the environment or in `~/.config/secrets.env`.
- The device notes and bench assumptions come from one person's repairs. Treat the family folders under `references/` (`unifi/`, ...) as a starting point and add your own units and families.

## unifi-protect-ssh requirements

- [uv](https://docs.astral.sh/uv/) to run `scripts/protect_ssh.py` (stdlib only).
- A UniFi OS console running Protect, and a local admin account on it (`UNIFI_HOST`, `UNIFI_USER`, `UNIFI_PASS` in the environment or `~/.config/secrets.env`).
- The Protect Recovery Code for the `ubnt` login, and `sshpass` if you want non-interactive logins.

## pcb-design requirements

- KiCad nightly (10.x) with `kicad-cli` on PATH. The scripts read and write the KiCad 10 board format.
- [uv](https://docs.astral.sh/uv/) for the bundled Python scripts (all stdlib).
- Java and a [Freerouting](https://github.com/freerouting/freerouting) jar for autorouting (the skill assumes `~/tools/freerouting/freerouting-2.3.0.jar`).
- DigiKey API credentials as for device-repair.
- The house style comes from one person's boards. Edit `references/house-style.md` to make it yours.
- The evals stage a private board from a local checkout (`EFR32MG21_CARRIER`), so they only run where that repo exists.

## Repo layout

- `skills/<name>/` is what gets installed.
- `evals/<name>/` holds test cases (prompt, expected outcome, graders, input files). They are not installed with the skill.
