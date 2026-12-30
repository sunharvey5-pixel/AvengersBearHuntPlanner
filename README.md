# AvengersVersatileTool

Planning tools for Kingshot alliances: **BearHuntPlanner** for bear-hunt marches and **ArenaAssistant** for arena lineups, each on its own page, linked from a directory page. ArenaAssistant finds better heroes and positions against an arena opponent, and a defense that is harder to beat (a simplified simulation, calibrated with three real battles). For the bear hunt, enter troop counts, heroes, and march settings to generate recommended allocations, copy a plan, and explore changes in the What-if simulator.

The member interface supports **English, Chinese (Simplified and Traditional), Spanish, Indonesian, German, Russian, Japanese, Korean, Portuguese, and Arabic**. Documentation, administrator tools, and developer comments use English. Chinese localization data remains available for Chinese-speaking members.

## Try BearHuntPlanner

1. Choose your language at the top of the page.
2. Enter your in-game name, total troop counts, march capacity **without heroes**, and number of marches.
3. Select only heroes you own and provide their first expedition skill levels when prompted.
4. Choose whether you start your own rally, then select **Generate plan**.
5. Copy the plan or use **What-if** to explore different troop counts and stats. Advanced stats are optional.

Use **Feedback & suggestions** at the bottom of the member page to report problems. For source-code questions or reproducible bugs, open a GitHub issue with your language, device/browser, reproduction steps, and expected versus actual behavior.

## Local development

Use Python 3.14. The server uses only the Python standard library.

```bash
git clone https://github.com/sunharvey5-pixel/AvengersBearHuntPlanner.git
cd AvengersBearHuntPlanner/calculator
python3 server.py --open
```

The local member page is `http://127.0.0.1:8787/`. This development command does **not** provide the isolated deployment described below.

## Isolated deployment on macOS

Install Docker CLI, Colima, Caddy, and cloudflared, then use these launchers from the repository root:

| Launcher | Action |
| --- | --- |
| `start-calculator.command` | Start the dedicated VM and restricted calculator container. |
| `start-public-trial.command` | Publish member routes through the restricted gateway and a temporary tunnel. |
| `public-trial-status.command` | Show the current trial URL. |
| `stop-public-trial.command` | Close public access while keeping the local calculator running. |
| `open-admin.command` | Open the administrator page through the local interface. |
| `backup-data.command` | Briefly pause writes, back up data and keys, then restore the service. |
| `stop-calculator.command` | Stop the tunnel, calculator container, and dedicated VM. |

Double-click a launcher in Finder, or run it from a terminal with `./start-calculator.command`. The public URL is written to `PUBLIC_TRIAL_URL.txt`. Keep the Mac powered on and connected while sharing a trial link.

See the [operator and developer guide](calculator/README.md) for configuration, model assumptions, storage, and deployment boundaries.

## Tests

Node.js is required for browser/server consistency checks. Caddy is required for gateway integration tests.

```bash
cd calculator
python3 -m unittest discover -s tests
```

The suite contains 136 tests covering allocation, the arena simulation, stat conversion, localization, numeric input, save codes, persistence, and security boundaries.

## Repository layout

- `calculator/`: web application, administrator interface, deployment tools, and tests.
- `calculator/alliance.json`: alliance rules, rally weights, and reference stats.
- `calculator/heroes.json`: hero metadata and verified skill classifications.
- `calculator/stats.json`: gear, gem, master, and pet conversion tables.
- `calculator/allocator.py`: shared allocation solvers and damage scenarios.
- `calculator/tests/fixtures/`: sample input, a frozen allocation baseline for regression tests, and three recorded arena battles.

Member records, feedback, databases, credentials, logs, temporary URLs, backups, and machine-specific deployment state are excluded from Git. Source code is publicly readable; administrator access to a running instance remains private.

Results are model estimates, not official game damage predictions. Own-rally heroes' expedition skills are not yet fully modeled; see the guide before comparing formations.
