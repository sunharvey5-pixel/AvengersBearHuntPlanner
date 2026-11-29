# AvengersBearHuntPlanner — Operator and Developer Guide

The planner assigns heroes and Infantry/Cavalry/Archers to marches, produces a dispatch order for each wave, and provides a browser-side What-if simulator backed by server recalculation. It uses the V7.3 robust allocation primitives in `allocator.py`.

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
2. **My heroes:** all heroes initially appear selected. Deselect heroes the member does not own. Selected eligible leaders need their first expedition skill level. Bulk filling changes only missing levels. Removing a selected own-rally hero restores its slot to Auto.
3. **Own rally and stats:** optional, initially collapsed. Disabling the own rally hides its hero/stat fields without losing their values, submits only Hunting Instinct, and skips inactive-stat validation. Helmets and boots are entered separately; boots follow the helmet until edited independently.
4. **March plan:** inspect destinations, troops, heroes, wave order, game percentages, and warnings. Copy the plan to share it. Editing inputs marks the displayed plan as outdated until regeneration.
5. **What-if:** drag sliders for immediate browser estimates. Releasing a slider requests exact server recalculation without saving or changing the recommended plan. Current warnings accompany the exact result; stale warnings disappear during recalculation or reset.

Percentages accept `8.1`, `8,1`, and sums such as `34+34`. Ambiguous grouping follows the input language; switching languages preserves meaning. Integer counts accept valid three-digit comma, period, or space groups. `1,5` is never interpreted as 15 troops.

The damage curve replans at every point. At full capacity, stronger troops can replace weaker ones instead of incorrectly showing zero benefit. A discontinuity can occur when the recommended minimum becomes feasible and starts applying; the graph explains that rule change. The recommended plan has damage index 100.

## Localization

The member UI supports `en`, `zh`, `es`, `id`, `de`, and `ru`. It detects the browser language and otherwise falls back to English. Language changes preserve in-memory inputs and plans. The interface follows the system light/dark preference.

Base English/Chinese UI strings live in `static/app.js`; the other four languages live in `static/locales.js`. `static/i18n.js` translates server messages using `_i18n` keys and arguments, with compatibility for older bilingual messages. Canonical hero names use English outside Chinese. Chinese translations and compatibility assertions intentionally remain in source.

The administrator interface, exports, CLI output, launchers, and configuration descriptions use English.

## Model assumptions and limits

Stat conversion follows the configured rally-starter model: hero gear, exclusive gear, lord gear, gems, master attack, and pet gaze affect the member's own rally (X0). Joining another rally uses its starter's stats. Hunting Instinct scales the member's points across all marches.

For each troop type:

```text
F = (1 + attack%) * (1 + lethality%) * (1 + rally lethality skill%) * pet multiplier
S = member F / reference F
```

The allocator multiplies own-rally troop damage by S before replanning. Unspecified fields use the reference in `alliance.json`.

**Own-rally heroes' expedition skills are not yet fully included.** Verified exclusive-equipment rally skills are included. Reliable hero-by-hero comparisons require verified skill values and further modeling.

Each march reserves at least `min(5,000, total Infantry / march count)` Infantry. Joining marches target the alliance's recommended 90,000 when feasible. If the combined minimums cannot be met, the recommendation is relaxed with a warning. After rounding to hundreds, polishing transfers troops only for a model-objective improvement of roughly 0.005% or more.

Damage coefficients, rally weights, ranges, and some skill values are assumptions or estimates, not an official published game formula. Use results for planning and compare with battle reports.

## Data and administration

Generated plans save profiles and results to `data/store/bear.db`; What-if calculations do not save. Member inputs remain in browser memory rather than persistent local storage. Administrator authentication uses session storage for its token. The backend does not log visitor IPs.

Identity uses game ID when provided, otherwise the in-game name. The latest submission becomes the current profile. An optional save code protects an identity: a missing or incorrect code still produces a plan but prevents saving. Eight incorrect attempts lock the identity for ten minutes. Codes are stored only as salted PBKDF2 verifier hashes; administrators can reset them locally.

Tables: `submissions`, `marches`, `member_pins`, and `feedback`. Views: `latest_submissions` and `latest_marches`. The administrator UI provides identity warnings, profiles, allocations, hero statistics, feedback status, CSV export, and deletion. CSV formula markers are escaped as text.

## Configuration and tests

- `alliance.json`: limits, minimums, rally tiers/weights/leaders, lead-skill ordering, reference stats, and What-if settings.
- `heroes.json`: hero metadata. `offensive: null` means the first skill is unverified, so the hero can fill capacity but cannot lead. Portraits belong at `static/heroes/<id>.png`.
- `stats.json`: equipment, gem, Hunting Instinct, and pet conversion tables.
- `allocator.py`: shared solvers and damage scenarios; the engine supplies live inventory and rally constraints.
- `tests/fixtures/sample_profile.json`: reusable test input.
- `tests/fixtures/reference_plan.json`: frozen expected allocation used to detect numerical regressions.

For isolated deployment, rerun a launcher after edits to rebuild copied files. The direct development server rereads configuration on calculation requests.

Run `python3 -m unittest discover -s tests` here. The 76-test suite covers model equivalence, constraints, stat conversion, rounding, browser/server replanning, localization, input parsing, CSV injection, save codes, malformed requests, real gateway routing, resource limits, storage quotas, and file modes. Node.js and Caddy enable their integration checks.
