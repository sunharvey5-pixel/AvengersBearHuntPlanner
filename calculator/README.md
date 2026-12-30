# AvengersVersatileTool — Operator and Developer Guide

The planner assigns heroes and Infantry/Cavalry/Archers to marches, produces a dispatch order for each wave, and provides a browser-side What-if simulator backed by server recalculation. By default (V8) it maximizes expected damage exactly on a 100-troop grid; the V7.3 robust allocator stays selectable with `objective` in `alliance.json`. Both live in `allocator.py`.

## Start, update, stop, and back up

The launchers below live in the repository root. The macOS isolated runtime requires Docker CLI, Colima, Caddy, and cloudflared.

- **`start-calculator.command`** starts the dedicated `bear-trial` VM and restricted container, then opens `http://127.0.0.1:8787/`. Closing the launcher terminal does not stop the background service.
- **`open-admin.command`** opens the local administrator page. The token is retained in `calculator/data/store/admin_token.txt`. Do not share the administrator URL.
- After changing Python, JSON, or static files, run the calculator or public-trial launcher again. It detects source changes and rebuilds the isolated image. An existing public tunnel can retain its URL during an application update.
- **`stop-public-trial.command`** closes public access and its gateway. **`stop-calculator.command`** also stops the calculator container and dedicated VM. Both retain member data.
- **`backup-data.command`** pauses writes, saves the database and keys to a private `backups/` directory, and restarts the service if it was running. Do not edit the live database from the host while the container is writing to it.

Live data is in `calculator/data/store/`. Deployment control files are in `calculator/data/` and are not shared with the calculator container. Stop the service before restoring a backup or replacing the database.

For local development only, run `python3 server.py` here. It binds to loopback by default and uses no third-party Python packages. This mode has no VM/container isolation and should not be connected directly to a public tunnel.

## Public trials

Run **`start-public-trial.command`**. It checks the isolated calculator, starts a Caddy gateway at `127.0.0.1:8788`, and publishes that gateway with a Cloudflare Quick Tunnel. The URL is written to `PUBLIC_TRIAL_URL.txt` in the repository root; **`public-trial-status.command`** shows it again. Running the launcher twice reuses a healthy tunnel.

Members submit feedback through **Feedback & suggestions** at the bottom of the page. Review it in the local administrator interface. Only share the member URL.

Recreating a temporary tunnel changes its URL. The tunnel uses `caffeinate -i` to prevent idle sleep, but closing the lid, manually sleeping, disconnecting, or shutting down still interrupts access. Quick Tunnels are intended for testing and have no uptime guarantee; see the [Cloudflare documentation](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

## Security boundaries

- **Public route allowlist:** Caddy exposes only the member page, explicitly listed assets, and plan/What-if/feedback endpoints. Administrator pages, APIs, and scripts return 404. Administrator credentials are stripped before proxying, and the backend independently rejects administrator access through the public gateway.
- **Filesystem/process isolation:** the dedicated VM shares only `data/store`. The container has a read-only root filesystem, all Linux capabilities removed, `no-new-privileges`, and no Docker socket or personal directory mounts. Its UID is 0 to accommodate shared-directory mapping; this does not grant Mac administrator privileges.
- **Network isolation:** the container uses an internal Docker network, publishes no ports, and cannot initiate external connections. A local SSH forward provides access to the calculator. Both Mac entry points bind only to `127.0.0.1`.
- **Resource limits:** 2 CPU cores, 512 MiB memory, 128 processes/threads, 48 backend connections, a 10-second read timeout, and four queued/running calculation slots. A timed-out task retains its slot until it actually finishes.
- **Request limits:** public dynamic requests share a budget of 180 per minute, in addition to per-source calculation, What-if, and feedback limits. Forwarded client identity is trusted only when authenticated with the private gateway key.
- **Input boundaries:** JSON bodies are limited to 64 KiB. Duplicate keys, deep structures, non-finite numbers, invalid Unicode, ambiguous framing, cross-site submissions, and unexpected Host headers are rejected. Backend responses close their connection to avoid reinterpreting unread bodies.
- **Storage limits:** data directories use mode 700; data and key files use mode 600. Database plus WAL is limited to 256 MiB, submissions to 20,000 records, and writes stop below 1 GiB free disk space. Results still appear with an unsaved warning when storage fails.

The owner has chosen password-free member access. Anyone with a trial URL can use member routes. Limits and isolation reduce risk but cannot guarantee protection from every denial-of-service attack or unknown vulnerability. Use a separate server for sustained broad deployment. Keep the OS, runtime, Caddy, cloudflared, and base image updated. A cloned checkout does not configure the Mac firewall or disk encryption; review those host settings separately.

Refresh the pinned Python base image from the repository root:

```bash
python3 calculator/isolated_runtime.py update
```

## Member workflow

1. **Your info:** enter an in-game name, troop counts, march capacity without heroes, and number of marches. Game ID and a 4–12 character alphanumeric save code are optional. The code is hidden by default and can be revealed.
   **Joining march cap** (since 2026-12-10, so one page serves both bear traps): prefilled with the alliance default `join_cap` (BT2: 79,000). Clear it for no cap (BT1): each joining march is then limited only by its march capacity, and led joining marches take all three heroes for capacity. Any other cap can be typed (`100000`, `100,000`, or `100k`; 10,000–1,000,000). A link to `/BearHuntPlanner` can preset the field: `?cap=none` (no cap) or `?cap=100000`. The cap is saved with each plan (`input.join_cap`: a number, or `null` for no cap; older records have no key and used the alliance default of the day); "Load my last data" does not restore it, because it is an event rule rather than a member attribute. A banner at the top of the form and the plan header show the cap in use.
2. **My heroes:** all heroes initially appear selected. Deselect heroes the member does not own. Joining marches may only be led by Amane, Chenko, Yeonwoo, Amadeus, Marlin, or Hilde (the last two since 2026-12-10). An Auto own rally keeps Marlin, whose exclusive gear has a rally skill; the other lead heroes go to joining marches first. Choose a different own-rally archer to send Marlin as a joining lead instead. At the same first-skill level, the original four lead stronger rallies than Marlin and Hilde, whose first skills give smaller bonuses. Enter the first expedition skill level for each of these heroes you own. When no approved lead remains, all three hero slots stay empty and the march uses its troop-only capacity. Bulk filling changes only missing levels. Every hero counts as level 80 (`default_hero_capacity`, +13,470), so the page has no per-hero capacity inputs; the server still accepts `cap` from older submissions. Removing a selected own-rally hero restores its slot to Auto.
3. **Own rally and stats:** optional, initially collapsed. Disabling the own rally hides its hero/stat fields without losing their values, submits only Hunting Instinct, and skips inactive-stat validation. Helmets and boots are entered separately; boots follow the helmet until edited independently.
4. **March plan:** inspect destinations, troops, heroes, wave order, game percentages, and warnings. Copy the plan to share it. Editing inputs marks the displayed plan as outdated until regeneration. Since 2026-12-10 the strongest and second rallies are described generically ("the rally of the highest-Power / 2nd-highest-Power player in BT") instead of naming leaders, so the same page serves both bear traps; `alliance.json` keeps `leaders` blank.
5. **What-if:** drag sliders for immediate browser estimates. Releasing a slider requests exact server recalculation without saving or changing the recommended plan. Current warnings accompany the exact result; stale warnings disappear during recalculation or reset.

Percentages accept `8.1`, `8,1`, and sums such as `34+34`. Ambiguous grouping follows the input language; switching languages preserves meaning. Integer counts accept valid three-digit comma, period, or space groups. Arabic-Indic digits (`١٢٦٬٤١٠`, `۸۶۰۰۰`) and the Arabic decimal, thousands and percent signs are read as `0-9`, `.`, `,` and `%`; Portuguese, like Spanish, Indonesian, German and Russian, prefers a decimal comma. `1,5` is never interpreted as 15 troops.

The damage curve replans at every point. At full capacity, stronger troops can replace weaker ones instead of incorrectly showing zero benefit. Every plotted point satisfies the configured joining-march and infantry minimums. Outside that range the chart and table show no damage estimate. The regular march planner can still suggest a fallback for members with fewer troops. The recommended plan has damage index 100.

## ArenaAssistant

The site root (`index.html`, `home.js`) is a directory page linking to two separate pages: BearHuntPlanner at `/BearHuntPlanner` (`bear.html`, `app.js`) and ArenaAssistant at `/ArenaAssistant`. The public address proxies this one directory. All three pages support the 11 interface languages; product names are not translated. The root keeps options such as `?cap=none` on its links.

ArenaAssistant runs entirely in the browser: nothing is uploaded, and it adds no calculation endpoint. It has two modes:

- **Attack:** the best heroes and positions against one opponent, with a plain answer (go for it, uncertain, not yet) that has to hold when the opponent is 5% stronger or weaker than estimated.
- **Defense:** the lineup that holds best, on average, against up to eight attacking lineups: those that beat the member, filled up with real ones seen in the arena (`COMMON`). Attackers count as developed as the member's five best heroes.

- `static/arena-data.js`: 22 heroes (generations 1-3), their Conquest skills, real lineups from the arena, how Power turns into stats (`POWER`), and every assumption (`ASSUMPTIONS`, `VARIANTS`). Change calibration values only here.
- `static/arena-engine.js`: the battle simulation, search and estimates for blank inputs; also runs in Node for tests.
- `static/arena-store.js`: the saved inputs as one line of text.
- `static/arena.html`, `arena.js`, `arena.css`: the page. Element ids start with `ar-`.

**Input.** Heroes are placed by tapping portraits, in the same five positions for both sides (front left, front right, back left, back middle, back right). Members copy only Attack from each hero screen; `fill()` works out the rest: Defense and Health from the ratio of the base stats, skill levels from how developed the hero is. Heroes without Attack can be marked as fully or half developed. Everything is saved in the browser (`localStorage`, key `arena`), including the last eight opponents, and can be copied to another device as text. In simulated accounts, entering only Attack cost 0.4 points of win rate compared with entering everything, or 5 points when every stat was 20% off the usual ratio; marking development by tapping cost 13 points, and hero names alone about 30. Opponent stats are optional: blank ones are estimated from the member's heroes and the two lineup Powers. The opponent's Master Bonus and average exclusive gear level can be chosen next to the Powers; blank ones count as the member's own. Without both Powers the page gives positions but no verdict.

**Positions and targets.** In the engine, positions are each side's own view while facing the enemy. The game uses this order on the page for the attack lineup and in the Defensive Lineup window that opens for every player. The page where players set up their own defense shows the mirror image, as an attacker sees it: one defense was compared on that page, in the window and in a replay (2026-12-30). ArenaAssistant shows and saves a member's defense the way that page does, and `seen()` in `arena.js` turns it into the engine's order and back. This matters: the best defense for the owner's heroes holds 28% of the simulated battles as recommended and 9% when set up mirrored.

In a battle the two sides face each other, so one side's left meets the other side's right. Everyone opens on the front hero opposite, and the back middle takes the one on the right of the attacker's screen. So three enemies open on the attacker's front right and on the defender's front left, which is the front right on both pages where members set up lineups. The back row then falls from that side or from the middle; the far end usually lasts longest (for seven of the ten defenders in the replays).

**Model.** Each position is a squad: a hero and 10 escorts (the number from hero level 70), each with a third of the hero's Attack, Defense and Health, as kingshot.net lists for all 12 heroes checked. Escorts attack, take single-target hits that would otherwise reach the hero, are hit by area skills, and fight on after their hero falls. Hits spread over the whole escort group, so its escorts fall late and close together. Basic attacks come about once a second, first skills after 5.5 seconds (Jaeger's after 9) and then every 10, second and third skills every 5. Escorts attack every 1.15 seconds, archers every 0.83, but only part of their damage counts: 25% for infantry and cavalry, 60% for archers. A cast takes the place of basic attacks, and infantry and cavalry walk for 2 seconds to reach the next squad. 0.1-second steps; damage = Attack × skill % × bonuses × K / (K + Defense), with K equal to the opposing lineup's average Defense. Master Bonus levels (one for heroes, one for escorts) add 2% Attack and Health each; Power leaves them out.

**Power into stats.** Hero Power is the sum of level and stars, skills and gear. Read off nine heroes in the game, level 80 with five stars gives 87,840 × size (base Health divided by 3,330 for Infantry, 2,220 for Cavalry and 1,665 for Archers), every finished skill 33,840 (22,560 for Epic heroes), and each 87,840 × size of gear Power adds 42.8% of the base stats. `developed()` applies this to a whole lineup. Stats grow more slowly than Power: at 10M, 10% more Power means about 6% better stats. For the owner's three lineups the result was about 1% off.

**Win rates** are averages over twelve sets of assumptions: `ASSUMPTIONS`, plus the changes in `VARIANTS` (where the back row breaks first, slower second and third skills, walking time, effect of Defense, whether single-target hits reach the hero or an escort, area size, the escorts' damage, a 10% troop-type advantage). The range beside each win rate shows the lowest and highest set. The page also shows the win rate against opponents 5% stronger and 5% weaker, because that alone moves an estimate of 70% to about 41% or 90%. It never shows more than "95%+" or less than "<5%".

**Compared with replays.** Ten battles of the owner were watched in the game on 2026-12-30 and 31 (`tests/fixtures/arena_replays.json`). The attacker won all of them, because the battle log lists only battles that changed points. With nothing but the lineup Powers, Master Bonus levels and rough gear levels, the model gives (`test_matches_recorded_battles`):

| Attacker and defender Power | Seconds in the game, simulated | Health left in the game, simulated | Win rate of the attacker |
|---|---|---|---|
| 10.0M and 9.7M | 20, 24 | not seen | 76% |
| 14.8M and 9.5M | 16.5, 18 | 73%, 68% | 100% |
| 10.8M and 9.2M | 22.5, 26 | 23%, 17% | 84% |
| 12.6M and 9.5M | 21.7, 18 | 75%, 64% | 100% |
| 10.8M and 8.3M | 20.7, 26 | 77%, 43% | 99% |
| 11.3M and 10.9M | 32, 25 | 29%, 50% | 95% |
| 16.6M and 9.5M | 17.7, 16 | 80%, 67% | 100% |
| 10.8M and 8.7M | 23, 21 | 63%, 54% | 100% |
| 10.4M and 9.5M | 27.7, 26 | 39%, 15% | 77% |
| 11.0M and 9.5M | 28.8, 26 | 37%, 19% | 84% |

The winner is right every time, and battles end 3.4 seconds too early or too late on average (0.5 too early overall). Health left is the difference between both sides, as a share of all Health; it is off by 15 percentage points on average. Since every battle was won by the attacker, this says nothing about whether 70% really means 70%.

This is no independent test: the same battles were used to choose the values that no source gives (`heroWeight`, `spill`, `escortDamage`, `firstCast`, and Helga's `ahead`). The last three were watched when the version before was already finished, so for that version they were one: it had the winner right in all three, but ended them 3 to 8 seconds too early. The change that followed, less damage from infantry and cavalry escorts, was checked by fitting it to nine battles and predicting the tenth, for each of the ten. Still different: in the game the last escorts hold out for 2 to 7 seconds after their last hero has fallen, here for half a second.

**Search.** Every hero set is screened, all 120 orders of the best 40 are tried, and the best orders are compared under every set of assumptions. Random battles then decide in three rounds, each with new random numbers. With only five heroes, all 120 orders reach the random battles. The member's own lineup always reaches the last round and stays option 1 unless another one has a higher win rate. Lineups with two infantry in front, which guides agree on, go first when they are less than 3 points behind. Against several attackers fewer sets go on, and each attacking lineup takes the left-right order that does best against the defense, because everyone can look at a defense before attacking it.

**Exclusive gear** is entered as its level, 0-10. Odd levels raise the Conquest skill used in the arena (`ceil(level / 2)`); even levels raise the Expedition skill, which the arena ignores (confirmed by the owner, 2026-12-30).

**Sources.** Skills and base stats: the fan sites kingshotguide.com and kingshot.net (read 2026-12-30). The skill texts of all 22 heroes were then compared with the game. Two were corrected: Eric's Veterancy raises Defense by 8 to 20% (not always 20%), and Jaeger's gear skill deals 220 to 300% (not always 300%). The base stats of the nine heroes whose Power was read in the game matched. Timing, targets and the order of positions: ten replays and the owner's own lineup pages and defense window (2026-12-30 and 31). `COMMON`: Defensive Lineup windows opened from the ranking and from the owner's battle log on the same days. No troop-type advantage, and losing an attack costs no points: the official arena FAQ (Kingshot_JP on X, 2025-08-02). A lost defense costs points: the same FAQ and a member's battle log (-4 and -5, 2026-12-30), although the official wiki says otherwise. Rewards by the rank at 00:00 UTC: the official wiki. Opening targets, before the replays: Conquest Lab (kingshotconquestlab.com). Master Bonus: the owner's screenshots of Roman's skills (2026-12-30). The first icon, Teacher of Champions (勇者无惧), gives escorts 8% at level 4, and the second, One Desire (万众瞩目), gives heroes 2% at level 1, both in arena battles only; the page lists them in this order. Ten levels, and lineup Power leaving them out: kingshotoptimizer.com.

**Still open.** Win rates are estimates. No published source was found for the damage formula, the time limit (the longest replay took 32 seconds), skill intervals or how escorts are targeted, and nothing explains why escorts do so little damage. Of the second and third skills, only Marlin's could be timed in the replays; the others are assumed to be the same. What happens when time runs out is unknown; here the attacker loses after 90 seconds. Per-skill gaps are listed as `guess` in the data file. More replays are the most useful check: both lineups and Powers, the levels behind the magnifier, when each hero falls, and the result. **Copy battle** exports both lineups and the estimate, ready for the actual result to be added.

## Localization

The member UI supports `zh` (Simplified Chinese), `zh-Hant` (Traditional Chinese), `en`, `es`, `id`, `de`, `ru`, `ja`, `ko`, `pt` (Brazilian Portuguese), and `ar`; the language menu labels the two Chinese options 简体中文 and 繁體中文. Browsers set to zh-TW, zh-HK, zh-MO, or zh-Hant open in Traditional Chinese; other Chinese settings open in Simplified Chinese. Arabic sets `dir="rtl"` and mirrors the layout, while the damage chart, sliders and signed numbers stay left to right; Arabic numbers use the digits 0-9. Hero names outside Chinese use the verified English game names. It detects the browser language and otherwise falls back to English. Language changes preserve in-memory inputs and plans. The interface follows the system light/dark preference.

Base English/Chinese UI strings live in `static/app.js` and `static/arena.js`; the other eight languages live in `static/locales.js`, one row per key in the order es, id, de, ru, ja, ko, pt, ar. `static/i18n.js` translates server messages using `_i18n` keys and arguments, with compatibility for older bilingual messages. Canonical hero names use English outside Chinese. Chinese translations and compatibility assertions intentionally remain in source. Traditional Chinese is converted in the browser from the Simplified text (`toHant` in `static/i18n.js`: a reviewed character table plus phrase fixes for context-dependent characters and Taiwan wording, such as 出征, 複製, 預設, 資料); `tests/test_i18n.py` fails when Chinese text uses a character not yet reviewed there. Traditional hero and skill names are converted the same way and have not been checked against the game's Traditional Chinese client.

The administrator interface, exports, CLI output, launchers, and configuration descriptions use English.

## Model assumptions and limits

Stat conversion follows the configured rally-starter model: hero gear, exclusive gear, lord gear, gems, master attack, and pet gaze affect the member's own rally (X0). Joining another rally uses its starter's stats. Hunting Instinct scales the member's points across all marches.

For each troop type:

```text
F = (1 + attack%) * (1 + lethality%) * (1 + rally lethality skill%) * pet multiplier
S = member F / reference F
```

The allocator multiplies own-rally troop damage by S before replanning. Unspecified fields use the reference in `alliance.json`.

**Own-rally heroes' expedition skills are not yet fully included.** Verified exclusive-equipment rally skills are included; only even gear levels raise them (`floor(level / 2)`), because odd levels raise the Conquest skill (confirmed by the owner, 2026-12-30). Reliable hero-by-hero comparisons require verified skill values and further modeling.

Each march reserves at least `min(5,000, total Infantry / march count)` Infantry. Joining marches are capped at the member's joining cap, which defaults to `join_cap` (79,000 since 2026-12-08; 95,000 from 2026-12-02, 100,000 before; a blank entry means no cap); the own rally is limited only by march capacity (126,410 with three Lv80 heroes). `join_min` is an optional joining minimum: 0 since 2026-11-29 (the alliance had recommended 90,000). When set, it applies when feasible and is relaxed with a warning otherwise.

**Objective.** V8 (`objective: "expected"`, the default) maximizes expected damage. Each damage model (α = 0.5 or 1; default or Archer-dominant type factors) is scaled to predict the same damage for the frozen V7.3 reference plan, and scenarios are averaged by probability. Model probabilities since 2026-12-11: sqrt default k 0.80, sqrt Archer-dominant 0.05, linear default k 0.15, linear Archer-dominant 0 (until 2026-12-10: 0.35, 0.30, 0.20, 0.15). They come from the 2026-12-10 battle reports: across 14 rallies in which one member sent different troop mixes, and after removing each rally's level with the other members' damage, sqrt default k left the smallest error (3.1%; linear default k 4.9%, sqrt Archer-dominant 6.3%, linear Archer-dominant 14.1%). Expected damage is separable by march and troop type, so `allocator.solve_expected` solves it exactly on the 100-troop grid as a convex-cost circulation (Δ-scaling with positive-cycle cancellation). Remainders below 100 go to the own rally, or to one other march when it is full. `objective: "robust"` restores the V7.3 objective, sum(probability × log(damage)), solved by Frank-Wolfe, rounded to hundreds, and polished (transfers only for an improvement of roughly 0.005% or more). The browser model (`static/model.js`) follows the same objective.

Damage coefficients, rally weights, ranges, and some skill values are assumptions or estimates, not an official published game formula. Use results for planning and compare with battle reports.

## Data and administration

Generated plans save profiles and results to `data/store/bear.db`; What-if calculations do not save. Member inputs remain in browser memory rather than persistent local storage. Administrator authentication uses session storage for its token. The backend does not log visitor IPs.

Identity uses game ID when provided, otherwise the in-game name. The latest submission becomes the current profile. An optional save code protects an identity: a missing or incorrect code still produces a plan but prevents saving. Eight incorrect attempts lock the identity for ten minutes. Codes are stored only as salted PBKDF2 verifier hashes; administrators can reset them locally.

Tables: `submissions`, `marches`, `member_pins`, and `feedback`. Views: `latest_submissions` and `latest_marches`. The administrator UI provides identity warnings, profiles, allocations, hero statistics, feedback status, CSV export, and deletion. CSV formula markers are escaped as text.

## Configuration and tests

- `alliance.json`: limits, minimums, rally tiers/weights/leaders, approved joining heroes (`joining_leads`), lead-skill ordering (`lead_order`, `lead_strength`), reference stats, and What-if settings.
- `heroes.json`: hero metadata. `offensive: null` means the first skill is unverified, so the hero can fill capacity but cannot lead. Portraits belong at `static/heroes/<id>.png`.
- `stats.json`: equipment, gem, Hunting Instinct, and pet conversion tables.
- `allocator.py`: shared solvers and damage scenarios; the engine supplies live inventory and rally constraints.
- `tests/fixtures/sample_profile.json`: reusable test input.
- `tests/fixtures/reference_plan.json`: frozen expected allocation used to detect numerical regressions.
- `tests/fixtures/arena_replays.json`: ten real arena battles, with the seconds until each hero fell.

For isolated deployment, rerun a launcher after edits to rebuild copied files. The direct development server rereads configuration on calculation requests.

Run `python3 -m unittest discover -s tests` here. The 137-test suite covers the arena simulation and search, the exact V8 solver (brute-force agreement, browser/server parity), V7.3 model equivalence, constraints, stat conversion, rounding, browser/server replanning, localization, input parsing, CSV injection, save codes, malformed requests, real gateway routing, resource limits, storage quotas, and file modes. Node.js and Caddy enable their integration checks.
