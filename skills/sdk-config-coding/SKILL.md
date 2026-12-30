---
name: sdk-config-coding
description: >-
  Claude Code only, not Cowork. Use only when the project already has sdk-config-coding/{hostname}/
  for the site named (e.g. "work on localhost" with sdk-config-coding/localhost/): hand-edit, debug
  and test the JavaScript enhance functions and triggers in its sdk-config.js, live in Chrome via
  network mocks and the Chrome DevTools MCP; continue an SDK Config handed off from
  SDK-config-assistant (a handoff/ folder or escalated signals); or prepare it for production
  (fakeSignals, readiness). Also sets up or repairs its browser tooling (Chrome profile, DevTools
  MCP, Tampermonkey) when asked or its setup check needs it. Not for a site with no such folder yet,
  even when asked to work on it, nor for generating, auditing, mapping or updating a signal
  configuration or initLogSignal(), onboarding a customer, mapping JSON, implementation or test
  plans, or installing Tampermonkey to test an SDK-config-assistant output. Those belong to
  SDK-config-assistant, even if initLogSignal or signal names are mentioned.
argument-hint: "[setup]"
---

# SDK Config Coding

This skill implements behavioural signals in a customer's **SDK Config** (`sdk-config.js`): the customer-specific code that loads the Acoustic Connect **SDK** and calls it. The SDK Config is provided by the user and owned by them outside of `initLogSignal`; the SDK itself is Acoustic's and is never changed here. Your scope is limited to signal implementation inside `initLogSignal`.

## SDK vs SDK Config — never confuse them (hard rule)

> ⛔ **HARD RULE — terminology.** Two different things are involved, and every message, widget, file, report and comment must name them correctly. Calling the SDK Config "the SDK" is a defect.
>
> - **SDK** — Acoustic's JavaScript library (`acoconnect.js` / `acoconnect.min.js`, `window.TLT`). It is the same for every customer and knows how to send data to Acoustic. It is owned by Acoustic, and versioned and deployed to the Acoustic CDN by Acoustic P&E. These skills never create, edit, version or deploy it.
> - **SDK Config** — the customer-specific JavaScript glue code that runs in the browser, maps actions on the customer's website to the SDK's programmatic interface (`initLogSignal`, triggers, `enhance`) and calls the SDK to send them to Acoustic. It is created by Acoustic (typically Professional Services, sometimes implementation or a CSM) or by the customer, and it is owned by the customer, who can delegate its maintenance to Acoustic under a service contract. The customer hosts it: ideally on their own CDN, otherwise in their Connect media library, in their own subscription. They can update it themselves in either case. This is what these skills generate, hand over, fix and prepare for production.
>
> Use "SDK Config" for the second, every time — never "the SDK", "SDK bundle", "SDK loader", "SDK files" or "handed-off SDK" for it. Use "SDK" only for Acoustic's library. Existing file names and JSON keys keep their names because other files depend on them (`acoConnectSdkConfig-<domain>.js`, `handoff/original-sdk.js`, `originalSdkFileName`, `acoustic.sdkBundle`): they all hold or describe the SDK Config, and must be described that way.

> **Where the SDK Config is hosted — Connect terms (hard rule).** For Connect, the customer hosts the SDK Config: ideally on their own CDN, otherwise in their **Connect media library**, in their own subscription. In both cases the customer can update it themselves; no ticket to Acoustic is needed. Say "the customer hosts the SDK Config on their own CDN or in their Connect media library". Never say "we host the SDK Config in Content", and never call the media library "Content" (or "Acoustic Content" / "Content Hub"): people read that as the Acoustic Content product, hosted by Acoustic and changed only by raising a ticket. **Media Gallery** is the Connect menu item where the customer uploads files to their media library: name it when telling someone where to click ("in Connect, open Media Gallery"), and call the place itself the Connect media library. (Tealeaf SDK Configs were hosted in Acoustic Content; that is Tealeaf only and never applies to Connect.) URLs, API paths and keys keep their names (`/content/api/...`, `connect/Content/content-library`, `cmsRequired`, `cmsUploaded`, `acoustic_cms`, `cms_upload`): describe them in these terms.

## Where this skill runs

**Claude Code only.** This skill needs a local shell, a local project folder and the Chrome
DevTools MCP on the user's machine. It runs in any local Claude Code session: the **Code**
tab in Claude Desktop, the terminal, or the VS Code / JetBrains extension. All three need
Claude Code on the user's Claude account; Cowork access alone is not enough. Run the two
checks below once per session, before setup mode or Step 0.

**1. Cowork check.** If `mcp__cowork__*` or `mcp__Claude_in_Chrome__*` tools are present, or
there is no local shell, this is Claude Cowork. Stop: don't run the session check, setup or
any site work. Output this message:

> sdk-config-coding runs in Claude Code, not Cowork, because it needs a local shell, your
> project folder and a Chrome DevTools connection on your machine. You can use it in the
> **Code** tab of Claude Desktop, in VS Code, or in the terminal. All three need Claude Code
> on your Claude account — Cowork access alone isn't enough. If you don't see a Code tab in
> Claude Desktop, or can't start a local session there, your account doesn't include Claude
> Code yet: ask your Claude admin for access. Until then this skill can't run.
>
> To generate an SDK Config from a customer site here in Cowork, use `SDK-config-assistant`.

**2. Session check.** Claude Desktop's Code tab can also start cloud sessions and sessions in
a temporary git worktree. Neither works here: a cloud session can't reach the user's Chrome,
and in a worktree the path the draft is served from (built from `pwd`) points at a temporary
checkout that may not hold the handed-off files, which are not committed.

```bash
if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then echo SESSION_CLOUD
else
  case "$PWD" in
    */.claude/worktrees/*) echo SESSION_WORKTREE ;;
    *) G=$(git rev-parse --path-format=absolute --git-dir --git-common-dir 2>/dev/null)
       if [ -n "$G" ] && [ "$(printf '%s\n' "$G" | sed -n 1p)" != "$(printf '%s\n' "$G" | sed -n 2p)" ]; then echo SESSION_LINKED_WORKTREE
       else echo SESSION_LOCAL; fi ;;
  esac
fi
```

- `SESSION_LOCAL` → carry on.
- `SESSION_CLOUD` → stop. Tell the user: "This session runs in a cloud environment, but
  sdk-config-coding needs your own machine — your Chrome and your local project
  folder. Start a new Claude Code session using the **local** environment, on your project
  folder, and ask again."
- `SESSION_WORKTREE` → stop. Tell the user: "This session is in a temporary git worktree
  (`.claude/worktrees/…`). The draft would be served from that temporary
  copy, and handed-off files that aren't committed won't be in it. Start a new session on the
  project folder itself with the worktree option off, and ask again."
- `SESSION_LINKED_WORKTREE` → ask once: "This folder is a git worktree. If it's one you set
  up and will keep, I'll carry on. If Claude created it for this session, start a new session
  on the main project folder with the worktree option off." Carry on only if they say it's
  theirs.

## Setup mode

Arguments: `$ARGUMENTS`

If the arguments are `setup`, or the user asks to set up, repair or re-check this skill's
browser tooling (Chrome profile, the Chrome DevTools MCP connection, launch alias,
Tampermonkey), to move from the `sdk-chrome-devtools` server to the `chrome-devtools-mcp`
plugin, or to switch between the dedicated and default Chrome profile, read
`${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/references/setup.md` and follow it. No
loader or `sdk-config-coding/` folder is needed for this. Don't start site work afterwards unless the
user asks.

A request to install Tampermonkey to test an `SDK-config-assistant` output is not setup
mode — that belongs to `SDK-config-assistant`'s own test guide.

## Project structure (in the user's own project, not this plugin)

```
<project root>/              (the folder that also holds sdk-config-assistant/ when sites come from a handoff)
└── sdk-config-coding/
    └── <site-hostname>/
        ├── sdk-config.js   (the deployable artefact, provided by the user)
        ├── notes.md               (site-specific notes, selectors, data layer events)
        ├── handoff/               (only for sites handed off from sdk-config-assistant — read-only)
        │   ├── <customer-slug>-implementation-review.md
        │   ├── <customer-slug>-customer-signal-config.json
        │   └── original-sdk.js    (copy of the loader exactly as handed off, in test mode — the comparison baseline)
        ├── coding-result.json     (only for handed-off sites — written by "Preparing for production", read by sdk-config-assistant)
        └── *.js                   (Playwright utility scripts, if any)
```

Each site's `sdk-config.js` is a self-contained, deployable IIFE. No build step, and no project setup is required before working on a site — see "Linting" below for the one optional, opt-in exception.

A site arrives in one of two ways: the user copies in their own loader, or the `sdk-config-assistant` skill (Cowork) hands it off by writing the folder above, `handoff/` included. Either way the workflow below is the same; a handed-off site just gets its `notes.md` and status summary seeded from `handoff/` on first open — see "Sites handed off from sdk-config-assistant".

## Working on a site

**Step 0 — setup check.** Before the first site work in a project, confirm the browser
tooling is set up. This check is the only first-run detection: there is no `SessionStart`
hook, because this skill ships in the shared `sdk-config-assistant` plugin and a hook would
greet every user of that plugin. The per-machine marker and the MCP launcher live in
`~/.claude/sdk-config-coding/`:

```bash
D="$HOME/.claude/sdk-config-coding"; F="$D/setup-state.json"; SRC="${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/bin/chrome-devtools-mcp.sh"
if [ -f "$F" ]; then echo SETUP_DONE
  if grep -q '"mcpServer"[[:space:]]*:[[:space:]]*"plugin"' "$F"; then echo MCP_SERVER=plugin
  elif grep -q '"mcpServer"[[:space:]]*:[[:space:]]*"sdk-chrome-devtools"' "$F"; then echo MCP_SERVER=sdk-chrome-devtools
  elif grep -q '"mcp"[[:space:]]*:[[:space:]]*"done"' "$F"; then echo MCP_SERVER=sdk-chrome-devtools
    grep -q '"pluginOffer"[[:space:]]*:[[:space:]]*"declined"' "$F" || echo MCP_MOVE_OFFER
  else echo MCP_SERVER=none; fi
else echo SETUP_NEEDED; fi
[ -f "$D/chrome-devtools-mcp.sh" ] && [ -f "$SRC" ] && ! cmp -s "$SRC" "$D/chrome-devtools-mcp.sh" && cp "$SRC" "$D/chrome-devtools-mcp.sh" && chmod +x "$D/chrome-devtools-mcp.sh" && echo LAUNCHER_REFRESHED || true
```

The lines this check prints (`SETUP_DONE`, `MCP_MOVE_OFFER` and the rest) are for you. Don't
quote or name them to the user, and don't introduce a question by saying which line led to
it: ask the question itself.

- `SETUP_DONE` → proceed. `MCP_SERVER=` names the DevTools server this skill uses on this
  machine for the rest of the session — see "Which DevTools server" under "Browser tooling".
- `MCP_MOVE_OFFER` (with `MCP_SERVER=sdk-chrome-devtools`, only for markers that predate
  `mcpServer`) → this machine was set up with
  this skill's own `sdk-chrome-devtools` server, before the skill moved to the Chrome
  DevTools team's `chrome-devtools-mcp` plugin. Their setup still works and nothing has
  changed it. Once, before the site work, tell the user that, and ask. Ask it on its own,
  as a question with the three answers below as choices (the AskUserQuestion tool where
  available), before the status summary and before any question about the site. Never
  fold it into a list of other questions: an answer to those would leave it unanswered.
  If the user's reply doesn't answer it, treat that as **Not now** and don't ask again
  this session. The question:
  "sdk-config-coding now recommends the `chrome-devtools-mcp` plugin in place of its own
  `sdk-chrome-devtools` server: one DevTools server instead of two if you have the plugin,
  plus its DevTools skills. Your current setup keeps working. Moving takes a few minutes and
  a new session. Move now?" Offer three answers:
  - **Move now** → read `${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/references/setup.md`
    and follow its Step 2 only, then return here. The skill keeps using
    `sdk-chrome-devtools` until that step records the plugin in the marker.
  - **Not now** → carry on with `sdk-chrome-devtools`; the offer comes back next session.
  - **Keep sdk-chrome-devtools** → record it, carry on, and tell them
    `/sdk-config-assistant:sdk-config-coding setup` can still move them later:
    ```bash
    node "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/devtools_mcp.mjs" set-marker pluginOffer=declined
    ```
- `SETUP_NEEDED` → offer the one-time walkthrough. If the user accepts, read
  `${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/references/setup.md` and follow it
  before continuing. If they decline, write an all-skipped marker so you don't ask again
  (don't read the setup file for this), and tell them `/sdk-config-assistant:sdk-config-coding setup`
  runs it later:
  ```bash
  D="$HOME/.claude/sdk-config-coding"; mkdir -p "$D"
  printf '{\n  "version": 3,\n  "chromeMode": "dedicated",\n  "chromeProfile": "skipped",\n  "mcp": "skipped",\n  "launchAlias": "skipped",\n  "tampermonkey": "skipped",\n  "completedAt": "%s"\n}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$D/setup-state.json"
  ```
- `LAUNCHER_REFRESHED` (can appear with either of the above) → the plugin updated the MCP
  launcher and the copy in `~/.claude/sdk-config-coding/` was refreshed. It takes effect
  the next time the MCP starts; mention this only if the MCP is misbehaving.

**Step 0b — folder layout.** Once per session, before the first site work, check whether
this project is in the layout an earlier version used (`sdk-config-coding/<hostname>/`, or
`SDK-config-coding/sdk-config-coding/<hostname>/` written by an older `sdk-config-assistant` handoff).
This only reports; it moves nothing:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/migrate_layout.py" "$PWD" --dry-run --include-root-sites
```

- `nothing_to_do` → proceed.
- `wrong_root` → Claude Code is open inside the old `SDK-config-coding` folder. Tell the user
  in one or two sentences that sites now live in `sdk-config-coding/` directly under the
  folder added to their Cowork session, so they should open Claude Code in the `openIn` folder
  and ask for the site again. Stop.
- `migrated` (a dry run: nothing has moved yet) → list each `moved` entry as `from → to` and
  ask: "Move these to the new folder layout? Nothing is deleted or overwritten." On yes, run
  the same command without `--dry-run` and report any `left` entries (each old folder that
  still holds something gets a `MIGRATED.txt` saying why). A Tampermonkey script installed
  for a moved site still `@require`s the old file path, so if the user still uses it,
  regenerate it from the template (see "Tampermonkey script (on request)"). On no, work in the old location
  for this session — read `sdk-config-coding/<hostname>/` wherever this skill says
  `sdk-config-coding/<hostname>/` — and mention that new handoffs from `sdk-config-assistant`
  arrive in `sdk-config-coding/`.
- `error` → say what failed in one sentence and proceed in whichever layout is on disk.

When the user says "let's work on" or "let's continue" a site, or asks to start/continue implementation:

1. Read `sdk-config-coding/<hostname>/sdk-config.js` and `notes.md`. If `sdk-config-coding/<hostname>/handoff/` exists and there is no `notes.md` yet, this is the first open of a handed-off site — run "First open of a handed-off site" below before continuing.
2. **Show an implementation status summary** — list every signal in `cfg.signals` with a status:
   - ✅ implemented (has a non-empty `enhance` function and at least one trigger)
   - ⏭️ skipped (no trigger expected — e.g. `accountRegistered` with no known confirmation page)
   - ⬜ not yet started (empty `enhance` or no triggers)

   Omit the `audience` utility signal (see "Signal names in handed-off SDK Configs"). For a handed-off site, list the handed-over signals first (those `notes.md` records as escalated or blocked at handoff, including signals from `blockers[]` that were never built), marked 🔺 handed over, with their reason codes or blocker summary — these are usually why the site was handed off. A handed-over signal whose `enhance` and triggers are now filled in is ✅ like any other.
3. **Don't ask how the draft will be injected.** That's settled without a question when a signal first needs testing in the browser (see "Session start"): a network mock by default, reusing the method `notes.md` records from earlier sessions. Don't ask about Tampermonkey or offer to write a userscript. If the user brings it up, or says they'll test in their own tabs or between sessions, see "Choosing how to inject the SDK Config".
4. All edits target `sdk-config-coding/<hostname>/sdk-config.js`, within `initLogSignal` only.
5. If the project already has ESLint set up (an `eslint.config.mjs` exists at the project root — see "Linting" below), lint after every edit: `npx eslint sdk-config-coding/<hostname>/sdk-config.js --fix`. If it doesn't, skip linting — don't mention it unless the user asks.

## Sites handed off from sdk-config-assistant

`sdk-config-assistant` (a Cowork skill in the `sdk-config-assistant` plugin) inspects a site and generates an SDK Config, testing each signal up to three times (two correction attempts); signals still failing after that are **escalated**. An escalated signal is not removed from the SDK Config: it keeps the triggers and `enhance` from its last correction attempt, which did not pass validation. Treat that code as not working, not as a starting point that is known to be close. At the end of its session the user can choose **Use coding assistant**; the skill then copies the SDK Config to `sdk-config-coding/<hostname>/sdk-config.js` (renamed from `acoConnectSdkConfig-<domain-slug>.js`) with its report, its signal config JSON and `original-sdk.js` (the SDK Config exactly as handed off; the file name is historical) under `handoff/`.

**Mode at handoff.** `sdk-config-assistant` may already have switched its own copy to production. Before handing off, it sets these four flags in the handed-off loader only: `fakeSignals: true`, `errorLog: true`, `eventLog: false`, `signalsLog: true`. So a handed-off loader always arrives in test mode. If you find `fakeSignals: false` in a freshly handed-off loader, tell the user before loading it in the browser, because it would send real data to Connect.

The handoff is **one-way for code**: once this skill has changed the loader, the code can't go back into `sdk-config-assistant`. The only thing that flows back is a short summary file, `coding-result.json`, written by "Preparing for production" below. So:

- Treat `handoff/` as read-only reference. Never edit, regenerate, or delete its files (including `original-sdk.js`), and never offer to send code back to `sdk-config-assistant`.
- Never read from or write to the `sdk-config-assistant/` folder, even though it sits next to `sdk-config-coding/` in this project. `sdk-config-assistant` reads `coding-result.json` from this site's folder itself.
- **Folder name vs hostname.** If a handoff was copied "alongside" an existing one, the folder is named `<hostname>-<YYYYMMDD>` (or `-<YYYYMMDD-HHMMSS>`). The site's hostname is still `customer.productionDomain` from the handoff JSON. Use the real hostname for Tampermonkey `@match` rules and for `hostname` in `coding-result.json`, and the folder name only for file paths.
- If the user re-runs `sdk-config-assistant` and hands the same site off again, that skill asks before replacing this folder and keeps the old one as `sdk-config-coding/<hostname>.bak-<timestamp>/`. A replaced folder has no `notes.md`, so the first-open steps below run again on the new handoff. If the user wants earlier hand-written code back, read it from the backup folder — don't guess it.

### First open of a handed-off site

Run once, when `handoff/` exists and `notes.md` does not.

1. Read `handoff/*-implementation-review.md` and `handoff/*-customer-signal-config.json`. The JSON is the more useful of the two. Fields to use, all optional — skip any that are absent:
   - `handoffMeta` — `profileSlug`, `handedOffAt`, `originalSdkFileName`, `modeAtHandoff`, `signalsHandedOver`, `blockersAtHandoff` (written by newer versions of sdk-config-assistant; older handoffs don't have it, and only the newest have the last two)
   - `blockers[]` — per entry `signal`, `severity`, `summary`, `resolution`. These are signals the config skill could not build at all (for example, sign-in on a separate host, or an order page it could not inspect). They have no `acoustic.signalStatus` entry and no working code in the SDK Config.
   - `customer` — `name`, `productionDomain`, `stagingDomain`, `platform`, `dataLayerName`
   - `acoustic.signalStatus.<signal>` — `validationResult` (`passed` / `issue_found` / `not_tested` / `blocked` / `escalated` / `pending`), `attempts`, `reasonCodes`, and `correctionHistory[]` (each entry's `note`, `correctionResult`, `retestResult`)
   - `inspection` — `dataLayerAvailable`, `dataLayerEvents`, `ecommerceSchema`, `ecommerceEventMap`, `findings[]`
   - `pageCategoryRules[]`, `mappings[]` (per-field `source`, `confidence`, `status`), `questions[]`, `assumptions[]`, `evidence[]`
2. **Handed-over signals** are `handoffMeta.signalsHandedOver` when present. Otherwise, work them out: every signal in `acoustic.signalStatus` that is `escalated` or `blocked`, plus every `blockers[]` signal that is not `passed` there. A blocked signal usually needs something from the customer (access to another host, a test order, credentials) before code can help, so record its `resolution` as the first open question for it.
3. **If `acoustic.signalStatus` is missing, or every signal in it is `pending`**, the JSON was probably written at generation time, before validation ran. Take per-signal outcomes from the review's escalation or status sections instead. If neither source says which signals were escalated, tell the user and ask — don't infer escalation from an empty `enhance` alone (a signal can be empty because the site has no matching functionality).
4. Write `sdk-config-coding/<hostname>/notes.md`:
   ```markdown
   # <hostname>

   Handed off from sdk-config-assistant on <handoff date, if stated>. Customer: <customer.name>.
   Original SDK Config file name: <from handoffMeta or the review, if stated> — use this name when the SDK Config is deployed.
   Profile slug: <handoffMeta.profileSlug, if stated> — used in coding-result.json.

   ## Signal status at handoff
   | Signal | Result | Attempts | Reason codes |

   ## Blocked before the SDK Config was built
   <per blockers[] entry whose signal is not passed: signal, summary and resolution, verbatim>

   ## Escalated / blocked signal history
   <per signal: each correctionHistory note and outcome — what was already tried>

   ## Site facts from inspection
   <dataLayer events, ecommerce schema and event map, page category rules, notable findings>

   ## Open questions and assumptions
   <questions[] and assumptions[], verbatim>
   ```
   Record only what the handoff files state. Mark anything missing as "not stated" rather than filling it in.
5. Continue with "Working on a site" from step 2. When starting a handed-over signal, check its escalation history and the field `mappings` first. Don't repeat an approach that `correctionHistory` shows already failed unless there's a new reason to expect it to work.

### Signal names in handed-off SDK Configs

`sdk-config-assistant` names signals by its profile keys; the SDK Config itself uses the `cfg.signals` keys. They match except:

| Profile / report key | `cfg.signals` key |
|---|---|
| `identification` | `loggedIn` |

Map any handoff reference to `identification` onto `loggedIn`.

The generator also injects an **`audience` utility signal** into `cfg.signals` when `identification` is enabled. It captures the typed email on the sign-in/registration form, stores it with `help.store("audience", { Email })` for other signals to attach, and always returns `false` — it is not a Connect signal. Leave it out of the status summary and don't treat it as unfinished, but don't remove it either: other signals depend on it. If the user changes how `loggedIn` sources the email, check whether `audience` still needs to run. Its email field selectors are also added to the privacy rules in `configureSDK()` so the value isn't masked. That is user-owned code, so ask before changing it.

## Starting a new site

1. Check whether `sdk-config-coding/<hostname>/` already exists.
   - **If it does** — read `sdk-config.js` and `notes.md` and proceed directly to signal implementation. If it has a `handoff/` folder but no `notes.md`, run "First open of a handed-off site" first.
   - **If it does not** — create the directory and a stub `notes.md`, then ask the user to copy their configured `sdk-config.js` into it before continuing. The user is responsible for providing the loader with the correct `appKey`, endpoint URL, and any other SDK Config settings — do not ask for or look up these values.
2. Once the loader is present, read it to confirm `initLogSignal` exists and to note which SDK URL its `initSDK()` loads.
3. Begin implementing signals per the workflow below.

## Browser tooling

### Chrome mode

One-time setup (Chrome profile, MCP connection, and Tampermonkey when a site needs it) is in
`references/setup.md` — see "Setup mode" above. This section is what every session needs.

**Which DevTools server.** The skill drives Chrome through Chrome DevTools MCP, from one of
two servers. Step 0's `MCP_SERVER=` says which one this machine uses (it reads `mcpServer`
in the per-machine marker, `~/.claude/sdk-config-coding/setup-state.json`):

- `plugin` → the server of the Chrome DevTools team's `chrome-devtools-mcp` plugin
  (`plugin:chrome-devtools-mcp:chrome-devtools`): tools named
  `mcp__plugin_chrome-devtools-mcp_chrome-devtools__*`. It connects through
  chrome-devtools-mcp's config file (`~/.config/cd4a/config.json`), which setup writes.
- `sdk-chrome-devtools` → this skill's own user-scoped server, from earlier setups: tools
  named `mcp__sdk-chrome-devtools__*`. It starts through
  `~/.claude/sdk-config-coding/chrome-devtools-mcp.sh` (a copy of
  `${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/bin/chrome-devtools-mcp.sh`), which reads
  `chromeMode` and connects accordingly.
- `none` → the MCP step was skipped. When browser work is needed, offer
  `/sdk-config-assistant:sdk-config-coding setup`.

**Use only that server's tools, even when the session has both** — the other one may drive a
different Chrome (the plugin's server opens a Chrome of its own until setup configures it).
Tool names in this file (`list_pages`, `mock_network`, …) are the same on both servers. If
the named server's tools are missing from the session, say so and offer setup; don't fall
back to the other server.

The skill drives Chrome in one of two modes, chosen during setup and recorded as
`chromeMode` in the marker. Both servers follow it. A marker with no `chromeMode` (earlier
versions) means `dedicated`. Read it with:

```bash
F="$HOME/.claude/sdk-config-coding/setup-state.json"; grep -q '"chromeMode"[[:space:]]*:[[:space:]]*"default"' "$F" 2>/dev/null && echo default || echo dedicated
```

**Dedicated profile (`dedicated`).** A separate Chrome on `~/.chrome-acoustic-profile`; the
MCP connects to `http://127.0.0.1:9222`. Launch it with:

```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --user-data-dir="$HOME/.chrome-acoustic-profile" \
  --remote-debugging-port=9222 \
  > /tmp/chrome-acoustic.log 2>&1 &
disown
```

Always invoke the binary directly, never `open -a "Google Chrome"`: `open -a` hands off to the
existing Chrome singleton and silently drops the flags, so the debug port never opens. The
direct launch is an independent process on its own profile, so **the user's everyday Chrome
never needs to be closed.**

**Port ownership check.** A listener on 9222 isn't necessarily the dedicated profile: with
remote debugging turned on at `chrome://inspect/#remote-debugging` (e.g. left over from trying
default mode), the user's everyday Chrome listens on `127.0.0.1:9222` too. Always check who
owns it:

```bash
PID=$(lsof -nP -iTCP:9222 -sTCP:LISTEN -t 2>/dev/null | head -n 1)
if [ -z "$PID" ]; then echo PORT_FREE
else
  CMD=$(ps -ww -p "$PID" -o command=)
  case "$CMD" in
    *"--user-data-dir=$HOME/.chrome-acoustic-profile"*) echo DEDICATED_UP ;;
    *"Google Chrome"*--remote-debugging-port*) echo OTHER_DEBUG_CHROME; echo "$CMD" ;;
    *"Google Chrome"*) echo DEFAULT_CHROME_TOGGLE ;;
    *) echo OTHER_PROCESS; echo "$CMD" ;;
  esac
fi
```

`DEDICATED_UP` → the right browser is on the port. `PORT_FREE` → launch (command above).
`DEFAULT_CHROME_TOGGLE` → don't proceed; ask the user to turn that toggle off, then re-check.
`OTHER_DEBUG_CHROME` / `OTHER_PROCESS` → show the printed command and ask them to quit it.

**Default profile (`default`).** The user's everyday Chrome (144+), attached via
`--autoConnect`. **Never launch Chrome with flags in this mode** — Chrome 136+ ignores
`--remote-debugging-port` on the default profile, so it would start a second, blank instance
rather than attach to the user's own. When the MCP attaches, Chrome shows a prompt asking to
allow the debugging connection — the user accepts it.

### Session start

Set up injection the first time a signal needs testing in the browser in a session, not at the start of the session, and without asking the user which method to use:

1. **Make sure the MCP can reach Chrome** — read `chromeMode` (command above).
   - `dedicated`: run the port ownership check (above). `PORT_FREE` → launch Chrome on the dedicated profile (command above) — safe even if the user's regular Chrome is already running, since it's a separate process on a separate profile. `DEDICATED_UP` → carry on. Anything else → resolve it as the check describes before using the MCP, or it will drive the wrong browser.
   - `default`: call `list_pages`. If it fails, ask the user to open Chrome (and accept Chrome's prompt to allow the debugging connection), and check remote debugging is still enabled at `chrome://inspect/#remote-debugging`. Do not launch Chrome yourself.

2. **Inject the SDK Config** into the MCP's tab:
   - If `notes.md` has a "## Testing" section, use the method and URL it records.
   - Otherwise check whether the site loads an SDK Config from its own URL (step 1 of "Serving the draft in place of the deployed SDK Config"). If it does, use a **replace mock** ("Network mocks" below). If it has none, or only inline or inside a tag-manager container, use the **draft loader** ("The draft loader" below).
   - Tell the user in one line what is in use, for example: "Testing in this tab through a network mock that serves your local sdk-config.js in place of <URL>. Say if you'd rather use a Tampermonkey script." Record it in `notes.md` (see "Recording the method"). For a site worked on before (it has a `notes.md` but no "## Testing" section), a Tampermonkey script from that time may still be installed, so add: "If you have a Tampermonkey script for this site, switch it off in the Tampermonkey dashboard, or tell me and I'll keep using it instead."
   - Mocks belong to the MCP's tab and are held by the MCP server, so set them again in every new session or after an MCP reconnect, without asking.
   - Use a per-site Tampermonkey script only when the user asks, or when neither mock can work (see "Choosing how to inject the SDK Config").

3. **Navigate to the site** and verify via `list_console_messages` that the SDK initialises (Type 2 LOAD message present, no errors). With either mock, also confirm the mock was hit (step 5 of "Serving the draft in place of the deployed SDK Config"). Confirm to the user that injection is working before proceeding.

**Blocking an existing deployment:** Some sites already have their own SDK Config and the Acoustic Connect SDK deployed. A replace mock swaps the site's SDK Config for the draft, so this only matters when the draft loads alongside it: with the draft loader (when the site's SDK Config is inline or inside a tag-manager container) or a Tampermonkey script. The injected SDK Config's `initSDK()` has a `window.TLT` guard that skips the CDN fetch if the SDK is already present — so injection will still work. To test against a fully clean instance, block the site's own SDK Config URL on the MCP's tab (see "Blocking requests" below) and reload. In tabs the MCP doesn't control, the user can do the same in Chrome DevTools (Network panel → right-click request → Block request URL).

### Choosing how to inject the SDK Config

| | Replace mock (default) | Draft loader (default) | Per-site Tampermonkey script |
|---|---|---|---|
| Use when | The site loads an SDK Config from its own URL | The site has no SDK Config, or only inline or inside a tag-manager container | The user asks for it; the user will test in their own tabs or between sessions; a service worker or a strict Content Security Policy defeats the mocks; the mock tools are missing |
| How | A mock serves the local `sdk-config.js` in place of the deployed file | A one-time userscript adds `/__acoustic-draft/sdk-config.js` to pages in tabs where Claude turned it on, and a mock serves the local `sdk-config.js` there | A userscript per site that `@require`s the local `sdk-config.js` |
| Which tabs | Only the MCP's tab, including pages reached by clicking in it. Tabs opened from it are not covered | Same as the replace mock | Every tab matching `@match`, including tabs the user opens |
| How long | Until `remove_network_mock`, an MCP reconnect or the end of the session | Same as the replace mock. The loader's flag ends when the tab closes | Until the userscript is turned off |
| When the draft loads | Where the site's own SDK Config loads | Requested before the page's own scripts, but run when it arrives, like an async tag: on a fast page, after the page has loaded. The SDK initialises at `DOMContentLoaded`, or straight away if that has passed | After the page is parsed |
| Site's own SDK Config | Replaced | Still loads, alongside the draft (see "Blocking an existing deployment") | Still loads, alongside the draft |
| User setup | None | Tampermonkey and the loader, once per Chrome profile, the first time a site needs it | Tampermonkey with "Allow access to file URLs" on, and a userscript per site |

Use one method per site at a time: with two, the draft would load twice in the same tab and signals could fire twice. When switching to a mock on a site that had a Tampermonkey script, ask the user to switch that script off in the Tampermonkey dashboard.

**A host where only some pages load the SDK Config.** The loader's flag covers every page of the host in that tab, so on a page that loads the deployed SDK Config, a replace mock and the loader would both serve the draft. Never have both on one host in a tab:

- **The pages being tested all load it, or none do** → use the matching method, and switch when the test moves to the other kind of page. Loader to replace mock: `evaluate_script` with `() => sessionStorage.removeItem("acousticDraft")`, `remove_network_mock` for the `/__acoustic-draft/` route, then set the replace mock. Replace mock to loader: `remove_network_mock` for the deployed URL, then set up the loader.
- **One test crosses both kinds** (for example, a journey from pages without an SDK Config into pages with one) → use the loader for every page, and stop the deployed file with `mock_network` `abort: true` on its route, so only the loader's copy runs. The blocked file shows as `Failed to load resource: net::ERR_FAILED` in the console; that's expected. Record it as `Injection: draft loader, deployed SDK Config blocked`, with the deployed URL.

**Recording the method.** Keep a "## Testing" section in `notes.md`, so later sessions set injection up again without looking:

```markdown
## Testing
Injection: replace mock | draft loader | draft loader, deployed SDK Config blocked | Tampermonkey script
Deployed SDK Config URL: <URL, for a replace mock or a blocked file>
Draft loader hosts: <each host the flag was set on, for the draft loader>
```

### Network mocks

The DevTools server has two tools for this: `mock_network` and `remove_network_mock`. They exist only when network mocks are turned on: setup's config file does that for the plugin's server, and the launcher's `--categoryNetworkMocks` flag for `sdk-chrome-devtools`. If they are missing:

- `plugin` → the server didn't read the config file. Ask the user to reconnect it (`/mcp` → `plugin:chrome-devtools-mcp:chrome-devtools` → reconnect) or start a new session; if they're still missing, offer `/sdk-config-assistant:sdk-config-coding setup`, which re-checks the file.
- `sdk-chrome-devtools` → the MCP is running from an older launcher: Step 0 has already refreshed the copy in `~/.claude/sdk-config-coding/`, so ask the user to reconnect the MCP (`/mcp` → `sdk-chrome-devtools` → reconnect) or start a new session.

Until then, the mocks can't be used: offer a per-site Tampermonkey script (see "Tampermonkey script (on request)").

Mocks belong to one tab (`pageId`, from `list_pages`), stay in place across navigations and reloads, and must be set before the page loads. They are held by the MCP server, so a reconnect or a new session clears them. While a tab has any mock, its HTTP cache is off and every request is intercepted. Service workers can bypass mocks.

**Serving the draft in place of the deployed SDK Config:**

1. **Find the deployed SDK Config URL.** If `notes.md` records it, use that. Otherwise load a site page and call `list_network_requests` with `resourceTypes: ["script"]`. The SDK Config is the script that calls `initLogSignal` or configures `TLT`. Older Tealeaf deployments often bundle the SDK and the SDK Config in one file (for example `tealeaf.<site>.min.js`). To check a candidate, save its body with `get_network_request` (`reqid`, and `responseFilePath` set to a temporary file, since minified files are large) and search the file for `initLogSignal` or `TLT`. If it's still unclear, ask the user. If the site has no SDK Config, or it has no URL of its own (inline, or inside a tag-manager container), there is nothing to replace: use "The draft loader" below.
2. **Record it** in `notes.md` (see "Recording the method"), so later sessions can skip step 1.
3. **Set the mock** with `mock_network`: `pageId` from `list_pages`, `route` the URL without its query string (a route with no query matches any query), `resourceType: "script"`, and `body` the absolute path of `sdk-config-coding/<folder>/sdk-config.js`, built from `pwd`, never guessed. Use `*` in the route only for a part that really changes, such as a version number in the path.
4. **Reload** with `navigate_page`.
5. **Check the mock was hit.** Call `mock_network` with only `pageId`: it lists the tab's mocks with hit counts and replacement errors. A hit count of 0 means the route didn't match: compare it with the URL in `list_network_requests`. If the site has a service worker, it may be serving the file itself; tell the user, and offer a Tampermonkey script if it can't be worked around. Then check the console as in "Session start" step 3.

`body` is re-read on every request, so after editing `sdk-config.js`, just reload; the mock doesn't need setting again. If the deployed file also held the SDK, the draft still works, because its `initSDK()` loads the SDK from the Acoustic CDN when `window.TLT` isn't there.

**Blocking requests:** `mock_network` with `route`, `pageId` and `abort: true` blocks matching requests on that tab. Use it to:

- Block the site's own SDK Config while testing through the draft loader or a Tampermonkey script (see "Blocking an existing deployment" above). Block the site's own SDK URL too only if it differs from the SDK URL the draft's `initSDK()` loads, or the draft can't load the SDK either.
- Keep test traffic out of the customer's Connect subscription, when the draft posts to their production collector and the user doesn't want test sessions there. Ask the user before doing this. Take the collector URL from `configureSDK()` (read it, don't change it), use a route such as `https://<collector host>/*`, and leave out `resourceType` so every request type is blocked. Signal payloads and web events are still logged to the console, which is what signal testing reads. Every post fails, though: on the first run, check `list_console_messages` for SDK errors about failed posts and tell the user what you see.

**Clean up** with `remove_network_mock` and `pageId` when testing ends or before moving to another site, and tell the user which mocks were removed. Mocks are also cleared when the MCP disconnects, so there is nothing to undo after a session ends.

### The draft loader

For a site with no SDK Config of its own URL. `${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/tools/draft-loader.user.js` is a Tampermonkey userscript, installed once per Chrome profile and used for every such site. It does nothing until a tab's `sessionStorage` has `acousticDraft` set to `1`. Then, on every page of that host in that tab, it adds a `<script>` for `/__acoustic-draft/sdk-config.js` on the site's own domain, so a strict `script-src 'self'` policy still allows it. A mock answers that request with the local draft, so the site's server never sees it.

1. **Set the mock** with `mock_network`: `pageId` from `list_pages`, `route` `<scheme>://<host>/__acoustic-draft/sdk-config.js` (for example `https://www.acmeretail.com/__acoustic-draft/sdk-config.js`), `resourceType: "script"`, and `body` the absolute path of `sdk-config-coding/<folder>/sdk-config.js`, built from `pwd`, never guessed. For a journey across several hosts of the same site, set one mock per host.
2. **Turn the loader on** for the tab: navigate to a page on the host, run `evaluate_script` with `() => sessionStorage.setItem("acousticDraft", "1")`, then reload with `navigate_page`. The flag is per tab and per host. When the journey moves to another host (for example from `www.` to `checkout.`), set it there too and reload.
3. **Check it worked**, as in step 5 of "Serving the draft in place of the deployed SDK Config": the mock's hit count is above 0 and the console shows the SDK initialising.
   - **0 hits, and `list_network_requests` shows no request for `/__acoustic-draft/sdk-config.js`** → the loader isn't running in this profile: it isn't installed (below), or Tampermonkey's **"Allow User Scripts"** toggle is off (setup Step 4).
   - **0 hits, but the request is there** → the route doesn't match the requested URL (compare them), or a service worker answered it.
   - **A Content Security Policy error in the console** about the script → the site's policy blocks it. Tell the user, and offer a Tampermonkey script.
4. **Record it** in `notes.md` (see "Recording the method"), with each host the flag was set on.

**Installing the loader (once per Chrome profile).** Ask first, and say it's a one-time step. In `default` Chrome mode, also say that the loader runs on every site in their everyday Chrome but does nothing unless Claude turns it on in a tab.
- If Tampermonkey itself isn't installed (setup Step 4 in `references/setup.md` checks this on disk), follow that step to install it, including the **"Allow User Scripts"** toggle, without which no userscript runs. "Allow access to file URLs" isn't needed for the loader.
- Check whether the loader is already installed, by searching Tampermonkey's storage on disk for its name (dedicated profile shown; in `default` mode use the Chrome profile folder setup Step 4 found):

  ```bash
  grep -l -a "Acoustic SDK Config draft loader" "$HOME/.chrome-acoustic-profile/Default/Local Extension Settings/dhdgffkkebhmkfjojejmpbldmpobfkfo/"* 2>/dev/null && echo LOADER_FOUND || echo LOADER_NOT_FOUND
  ```

  `LOADER_FOUND` with 0 hits means it's installed but not running: ask the user to check it's enabled in the Tampermonkey dashboard and that **"Allow User Scripts"** is on. `LOADER_NOT_FOUND` usually means it isn't installed, but Chrome compresses parts of that storage, so if the user says it is installed, believe them and check the same two things.
- To install it, ask the user to open the Tampermonkey dashboard, click **+**, replace the contents with the contents of `draft-loader.user.js` (show it to them), and save with **File → Save**.
- Reload the tab and check again (step 3).

If the user doesn't want the loader, `navigate_page` with `initScript` set to the body of `draft-loader.user.js` (everything after the `==/UserScript==` block) loads the draft for that one navigation only. A click through to another page loses it, so tell the user. It suits a single page or a single-page app.

**Clean up** with `remove_network_mock`, and `evaluate_script` with `() => sessionStorage.removeItem("acousticDraft")` on each host in the tab. Closing the tab clears the flag too.

### Tampermonkey script (on request)

Use a per-site userscript only when the user asks for one, or when neither mock can work (see "Choosing how to inject the SDK Config"). It is also the only method that works in tabs the MCP doesn't control and between sessions.

Fill in `${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/tools/tampermonkey-template.js` for the site (hostname, match pattern, and the `@require` path — replace `ABSOLUTE_PROJECT_PATH` with the real absolute path of the current project, obtained by running `pwd`, never guessed) and show it to the user. Ask them to paste it into Tampermonkey (Dashboard → + icon). It needs Tampermonkey installed with "Allow access to file URLs" turned on (setup Step 4 in `references/setup.md`). Once installed it stays: in later sessions, record "Injection: Tampermonkey script" in `notes.md` and don't set it up again unless the user says otherwise.

### Chrome MCP (for inspection and signal verification)

The Chrome MCP (the server named in "Which DevTools server" above) controls the Chrome instance for the configured `chromeMode` — the dedicated profile or the user's default one — directly via CDP. Use it for all inspection and verification work. Injection is covered in "Session start" above (network mocks by default, Tampermonkey on request).

Key capabilities:
- **Navigate** — `navigate_page` to load a URL in the open browser tab
- **Read console output** — `list_console_messages` captures all log/warn/error output including the signal payloads the SDK Config logs and the SDK's web events. This is the primary output channel during signal implementation.
- **Inspect the DOM** — `evaluate_script` to query selectors, read element properties, and examine data sources. CDP runs through the DevTools Protocol and is exempt from page CSP restrictions, so arbitrary JavaScript can be executed on any site.
- **Take snapshots** — `take_snapshot` for the accessibility tree, `take_screenshot` for a visual view
- **Mock or block requests** — `mock_network` and `remove_network_mock`, per tab (see "Network mocks")

**Identifying triggers with `eventLog`:** Set `eventLog: true` in the `initLogSignal` configuration to print all SDK web events to the console as they fire. Use `list_console_messages` to read these and identify the correct trigger attributes for each signal. This is the primary way to discover trigger properties — do it before writing triggers.

**Native `<select>` dropdowns cannot be tested via CDP automation:** Chromium's own popup UI for native `<select>` elements is rendered outside the normal DOM event pipeline. When the `click` MCP tool is used to open a native select and pick an option, the resulting `change` event has `isTrusted: false` — confirmed by attaching a raw `document.addEventListener("change", ..., true)` listener and inspecting `event.isTrusted`, and by `TLT.getCurrentWebEvent()` staying `{}` afterwards. TLT's SDK filters out non-trusted events before they reach its message pipeline, so no `Type 4` webEvent or downstream signal will ever appear for a CDP-driven select interaction, even though the DOM's `.value` updates correctly and everything else about the trigger/enhance logic is right. (Ordinary CDP clicks on buttons/links ARE trusted — this is specific to native select popups.) When a signal depends on a `change` trigger for a `<select>`, verify the trigger/enhance logic by inspecting the DOM (confirm `option:checked` resolves the expected value) and lint cleanly, then ask the user to manually click through the dropdown themselves to confirm the signal actually fires — do not report it as verified based on automated interaction alone.

## Linting (optional)

Linting is **not** required for signal building and is not set up by default — it's a personal code-style preference some users like, available on request. Don't bring it up proactively; only act on it if the user asks about code style or asks to set up linting.

If the user does want it, walk them through:

```bash
cp "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/templates/package.json" .
cp "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/templates/eslint.config.mjs" .
cp "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/templates/eslint-airbnb-base.mjs" .
npm install
```

`eslint-airbnb-base.mjs` is a frozen copy of the airbnb-base rules (without its `import/*` rules), used because `eslint-config-airbnb-base` and `eslint-plugin-import` don't support ESLint 10. Formatting rules (`indent`, `quotes` and so on) come from ESLint Stylistic (`@stylistic/eslint-plugin`), which took them over from ESLint core. Verify with `npx eslint --version`.

Once set up, ESLint uses airbnb-base style with project-specific overrides (4-space indent, double quotes, no max-len). `TLT`, `dataLayer`, and other SDK globals are pre-declared. Use `let`/`const` in `enhance` functions — not `var`. From then on, lint after every edit per "Working on a site" step 5 above:

```bash
npx eslint sdk-config-coding/<hostname>/sdk-config.js --fix
npx eslint sdk-config-coding/<hostname>/sdk-config.js  # re-run to review any remaining issues
```

## Architecture

The user's project produces a single JavaScript file (`sdk-config.js`) per customer site, deployed as a tag on the site. This file is the **SDK Config**: it loads and configures the Acoustic Connect SDK and implements behavioural signals.

The loader is provided by the user and owned by them outside of `initLogSignal`. Your scope is limited to signal implementation inside `initLogSignal`. The only structural requirement is that `initLogSignal` is present — read the file before starting to confirm this and to understand any site-specific structure.

- **`initSDK()`** and **`configureSDK()`** — user-owned. Do NOT modify these without explicit instruction.
- **`initLogSignal()`** — your implementation area. Contains the `cfg` object (signals, triggers, message types) and all signal `enhance` functions.

### Signal implementation pattern

Each signal in `cfg.signals` has:
- **`signal`** — the JSON payload template with required/optional fields documented inline
- **`triggers`** — array of attribute matchers; each trigger specifies which SDK message properties must match for the signal to fire
- **`enhance(signal, help)`** — function that populates the signal object and returns it (or `false` to suppress); this is where all customer-site-specific scraping logic lives

The `help` object passed to `enhance` provides:
- `cssGet(selector, attr, flag, root)` — query a CSS selector and return a property; use flag `"n"` to parse as number, `"ne"` for European number format
- `store(key, value)` / `retrieve(key, del)` — sessionStorage persistence via `aco-store` key
- `getQueryParam(str, param, n)` — extract URL query parameters
- `validateEmailFormat(email)` / `stripHtml(html)` — utilities
- `webEvent` / `dlEvent` — the raw SDK message and optional dataLayer event
- `label` — optional label from the trigger definition

### Special objects that can be attached to signals

- **`audience`** — not a signal type; can be attached to any signal. When first populated, e.g. on `loggedIn`, best practice is to save an audience object to sessionStorage for all other subsequent signals to retrieve via `help.retrieve("audience")`.
- **`addToCart`** — `removedFromCart` logic should be embedded here; there is no separate `removedFromCart` signal entry

### Data layer listener

When `cfg.messageTypes` includes `"dlListener"`, the code monkey-patches `window[cfg.GAdataLayerName].push` to forward matching GA events into the SDK message stream. Requires `modules.dataLayer.enabled = false` in the SDK Config.

### Constraints

- Do NOT modify the SDK core (`acoconnect.js`, gitignored)
- Do NOT modify the pako library or Ajax Listener library if present
- Always ask before modifying `configureSDK()` or the `cfg` object/`configureSDK` call
- Always ask before modifying any code in `initLogSignal()` outside of the `enhance` functions or `triggers` arrays.

## Implementation guidelines

### Data source preference

Prefer data sources in this order — more robust sources first:

1. **URL** — path segments and query parameters are stable and easy to extract with `help.getQueryParam`
2. **Data layer** — GTM `dataLayer` events (via `dlListener`) are structured and reliable; access via `help.webEvent.customEvent.data` in the enhance function
3. **JSON-LD** — `<script type="application/ld+json">` tags are machine-readable structured data added for SEO; parse with `JSON.parse(document.querySelector('script[type="application/ld+json"]').innerText)`
4. **DOM scraping** — CSS selectors against page elements; use as a last resort since class names and markup change more frequently than data sources above

### dlListener trigger attributes

To match a dataLayer event in a trigger, use:
```js
{ attributes: { "customEvent.name": "dlListener", "customEvent.data.event": "<ga_event_name>" } }
```
The full GA event object is available in `enhance` via `help.webEvent.customEvent.data`.

The dlListener replays dataLayer events that fired before the loader initialised (captured in `window.__tempDataLayer`), so it reliably catches events like `view_item` that are pushed on page load before script injection.

Each GA event name used must be added to `cfg.GAeventsAllowList`.

### Trigger delays

When a signal depends on content rendered by JavaScript after page load (e.g. a search results component), add a `delay` (ms) to the trigger. Always test the minimum reliable value rather than defaulting to a large number — delays over ~500ms risk the user navigating away before the signal fires. Test incrementally (e.g. 0, 100, 250, 500, 750, 1000ms) to find the threshold.

### Disambiguating generic trigger classes

When a trigger class is shared by multiple elements, add a second attribute constraint to narrow it. The `target.attributes.innerText` field works well for this:

```js
{
    attributes: {
        "event.type": "click",
        "target.attributes.class": "btn btn-primary",
        "target.attributes.innerText": "Click Here"
    },
    label: "bulkQuote"
}
```

### Using regex in trigger attributes

When a CSS class changes dynamically (e.g. a carousel thumbnail gains a selected class on click), use a regex rather than an exact string to match the trigger:

```js
{ attributes: { "event.type": "click", "target.attributes.class": /mz-thumb/ } }
```

### Sending multiple signals from one event

When a single event contains multiple items (e.g. a `view_item` dataLayer event with multiple product variants), call `help.log(signal)` directly for each item and `return false` from `enhance` to prevent the framework sending the template signal as well. Build each signal object from scratch inside the loop rather than mutating the shared `signal` template.

### Passing data between signals via sessionStorage

Use `help.store(key, value)` to persist data from one signal's `enhance` for use in another. The canonical example is `productView` storing product identity so `productConfiguration` can use it without re-scraping:

```js
// In productView enhance — store after logging all items:
help.store("product", {
    itemCount: items.length,
    productId: first.item_id || null,
    productName: first.item_name.trim() || null,
    productCategory: first.item_category || null,
    unitPrice: Number(first.price) || null
});

// In productConfiguration enhance — retrieve and guard:
const product = help.retrieve("product");
if (!product || !product.productId) return false;
if (product.itemCount > 1) return false; // can't know which product is being configured
```

### Product field consistency across signals

The following signals all contain product detail fields (`productId`, `productName`, `productCategory`, `unitPrice`, `currency`, etc.):

- `productView`
- `productConfiguration`
- `addToCart` / `removedFromCart`
- `order` (via `orderedItems`)

**The values for these fields MUST match exactly across all signals for the same product.** Mismatches prevent cross-signal analysis (e.g. correlating product interest with purchases). Always derive product fields from the same data source — typically the JSON-LD `Product` node stored in sessionStorage by `productView`. Never use a fallback data source (e.g. DOM scraping, URL) for product fields in a downstream signal if the upstream signal used JSON-LD, as the values may differ.

### Adding a signal the loader doesn't have

A loader only has entries for the signals it was generated with, so a newer signal type, such as `accountUpdated` or `formCompleted`, may be missing from `cfg.signals`. Adding one changes `initLogSignal()` outside `enhance` and `triggers`, so show the user the block and ask before adding it. Add it next to the related signals, and keep the payload template exactly as below:

```js
accountUpdated: {
    signal: {
        signalType: "accountUpdated",
        updateType: null, // Text, Required
        updateSource: null, // Text, Optional
        updateMethod: null, // Text, Optional
        identifierChanged: null, // Boolean, Optional
        confirmationRequired: null, // Boolean, Optional
        reason: null, // Text, Optional
        ssoProvider: null, // Text, Optional
        mfaEnabled: null, // Boolean, Optional
        effect: "positive", // Enum ("negative"|"positive"), Required
        audience: {}, // Object, Optional
        consent: {}, // Object, Optional
        signalCustomAttributes: [] // Array of objects, Optional
    },
    triggers: [],
    enhance: function (signal, help) {
    }
},
formCompleted: {
    signal: {
        signalType: "formCompleted",
        formId: null, // Text, Required
        formProvider: null, // Text, Required
        formName: null, // Text, Optional
        formUrl: null, // Text, Optional
        submissionId: null, // Text, Optional
        effect: "positive", // Enum ("negative"|"positive"), Required
        audience: {}, // Object, Optional
        consent: {}, // Object, Optional
        signalCustomAttributes: [] // Array of objects, Optional
    },
    triggers: [],
    enhance: function (signal, help) {
    }
},
```

If the loader has a `requiredFields` map, which `validateSignal` uses to hold back signals with empty required fields, add the signal's line to it in the same change: `accountUpdated: ["updateType"],` or `formCompleted: ["formId", "formProvider"],`. Without that line, the signal is sent even when a required field is empty. If the loader has no `requiredFields` map, don't add one.

### Signal-specific notes

- **`loggedIn`** — fires in exactly two situations, never on every page load while a session is active:
  1. **The user actively logs in.** Trigger on the login confirmation event or page.
  2. **The user is already logged in when a session starts**, e.g. restored from a cookie, without going through the login action. Detect the logged-in state on the first page load of the session and fire then. `loginMethod` is still required, so ask the user which value to use for this case.

  Both cases call `help.store("loggedInSent", true)` when the signal is sent. Only case 2 checks the flag: it returns `false` while `help.retrieve("loggedInSent")` is set, so a page load after an active login doesn't fire it again. Case 1 never checks the flag, because every real login should be sent, including logging out and back in within the same tab. Make sure the login confirmation page doesn't trigger both cases. `help.store` uses sessionStorage, which belongs to one tab, so a new tab counts as a new session for case 2. Tell the user if that matters for the site. The `audience` object is often first populated here — check for the email address in the login form field, but also look for it in a window object (e.g. `window.user`, `window.digitalData`) or a cookie, as sites vary. Use `help.store("audience", { ... })` to persist whatever is found so all subsequent signals can attach it via `help.retrieve("audience")`.
- **`accountRegistered`** — must fire only on the registration confirmation event or page, not whenever a registered user is detected. Include `audience` if user identity is available at that point.
- **`accountUpdated`** — fires when a user changes their account details: a password change or reset, address, payment methods, contact details, preferences, MFA settings, or deleting the account. It also covers a CSR making the change on the user's behalf. Fire only when the site confirms the change was saved, not when an account or settings page loads or a form is opened. Older loaders have no entry for it; see "Adding a signal the loader doesn't have" above.
  - `updateType` (required) is free text, not an enum. Use the documented examples where they fit (`profile`, `contactDetails`, `address`, `preferences`, `delete`, `password-changed`). For any other kind of change, such as payment methods, ask the user which value to use, and use the same value everywhere on the site.
  - `updateSource`, `updateMethod`, `reason` and `ssoProvider` are optional free text. Documented examples: `updateSource` is the area the change came from (`profile-information`, `csr`, `preference-center`, `security-center`); `updateMethod` is how it was made (`self`, `phone`, `chat`).
  - `identifierChanged` is `true` when the email or phone number that identifies the user changed. When it is, call `help.store("audience", { ... })` with the new value too, so later signals don't keep sending the old one.
  - `confirmationRequired` is `true` when the site asks the user to confirm the change, e.g. with a verification email or code. `mfaEnabled` is the MFA state after the update.
  - `effect` is always `"positive"`, including for deletions.
- **`formCompleted`** — fires when a user successfully submits a form that no other signal covers, such as contact us, newsletter sign-up, callback or quote request, or a survey. Forms that have their own signal don't also send `formCompleted`: sign-in (`loggedIn`), registration (`accountRegistered`), account settings (`accountUpdated`), search (`onSiteSearch`) and checkout (`order`). Fire only when the site confirms the submission succeeded: a thank-you page or success message, a successful submit response (through `ajaxListener`), or a dataLayer event the site pushes on success. Never fire on the submit click alone, because it also fires when validation fails. Older loaders have no entry for it; see "Adding a signal the loader doesn't have" above.
  - **Acoustic Forms.** `formCompleted` is meant for forms that are not Acoustic Forms. Acoustic Forms already log their own signals, separately from the SDK, and the `formCompleted` schema is still expected to change. If the form is an Acoustic Form, tell the user both of those things and ask whether they really want `formCompleted` for it before building it.
  - `formId` (required) identifies the form, not the submission: the form provider's ID for it, or the form element's `id` or `name`. It must stay the same on every page load and every page the form appears on, so don't use a framework-generated ID (e.g. React's `:r1:`). If the form has nothing stable, ask the user which value to use.
  - `formProvider` (required) is free text, not an enum: the platform that hosts or processes the form, so a HubSpot form embedded on the site is `hubspot`, not `sdk`. Documented examples: `acoustic`, `google`, `meta`, `sdk`. The definition is deliberately open, so always ask the user which value to use for each form, and use the same value for the same provider everywhere on the site.
  - `formName` (optional) is the human-readable name shown in the Activity Feed and behaviors, such as "Contact us". Use the form's visible heading when it has one; otherwise ask the user.
  - `formUrl` (optional) is the URL of the page the form was on, without its query string, which on form pages can carry an email address or tokens (e.g. `url.split("?")[0]`). When success shows on a separate thank-you page, that is not the current page: store the form page's URL with `help.store` when the form is submitted, or use `document.referrer` if the thank-you page always follows the form page directly.
  - `submissionId` (optional) is set only when the site or form provider returns one, e.g. in the submit response or on the confirmation page. Don't generate one: it exists to match the signal to the provider's own record of the submission.
  - If the form collects an email address, ask the user before attaching it as `audience`. The typed value has to be captured before the form clears or the page changes, and the field must not be masked by the privacy rules in `configureSDK()`, which is user-owned code.
  - `effect` is always `"positive"`.
- **`pageView.pageGroup`** — leave as `null` initially; do not attempt to populate it until the customer has indicated what they want there.
- **`productConfiguration`** — suppress the signal if `product.itemCount > 1`; with multiple products on the page there is no reliable way to know which product the user is configuring.
- **`addToCart`** — use the `add_to_cart` dataLayer event as the preferred data source. The `ecommerce.currency` field is at the top level of the event, not inside `items`.

## Workflow for implementing signals

Work on whichever signal the user asks for. If they don't specify, show the status summary (from "Working on a site" above) and ask which one they'd like to tackle next.

For each signal:
1. Ask the user for a URL of a page where the signal should fire, and any hints about data sources
2. Open the page via Chrome MCP to inspect available data points (DOM, data layer, JSON-LD)
3. Write the `enhance` function to populate required fields and as many optional fields as possible
4. Configure the appropriate triggers. Set `eventLog: true` in the `initLogSignal` config to print all SDK web events to the console — use `list_console_messages` to read them and identify the correct trigger attributes.
5. Test and output the signal to the browser console for user review
6. Once the signal fires correctly, set `eventLog` back to `false` unless the user wants to keep it on for the next signal.

## Preparing for production

Run this when the user asks to finish, go live, or prepare the SDK Config for deployment. It applies to every site, but handed-off SDK Configs always arrive in test mode (`fakeSignals: true`), so it is always needed for them.

1. **Status check.** Show the implementation status summary. List every signal that is ⬜ not started, 🔺 handed over and still unresolved, or that the user hasn't confirmed by walking through the journey themselves. Each one either gets finished or is explicitly accepted by the user as out of scope. Record accepted exclusions in `notes.md`.
2. **Logging flags.** These live in the `cfg` object, so show the change and ask before making it:

   | Flag | While building | Production |
   |---|---|---|
   | `fakeSignals` | `true` | `false` |
   | `eventLog` | `true` only while discovering triggers | `false` |
   | `errorLog` | `true` | `false` |
   | `signalsLog` | `true` | leave as found; ask the user |

   Only change flags that exist in this loader. If one is missing, say so — don't add it. `fakeSignals: false` means signals are sent to Connect as real data, so confirm the user wants that and is not testing against a production account by accident.
3. **Re-verify after the flag change.** Reload a page, confirm via `list_console_messages` that the SDK still initialises with no errors, and check one signal end to end.
4. **Deployment file name.** If `notes.md` records an original SDK Config file name from a handoff, remind the user that the deployed file should normally use that name, not `sdk-config.js`. If it records a deployed SDK Config URL, name it: deploying means the customer replacing the file at that URL.
5. **Readiness label.** Give exactly one of these, and record it with the date in `notes.md`. Use the same labels as `sdk-config-assistant` so the two skills' reports read consistently:
   - `Not ready` — a required signal or field is unresolved, or the SDK fails to initialise.
   - `Ready for staging` — code complete, but some signals have not been verified in the browser in this project.
   - `Ready for production review` — all in-scope signals verified in the browser, but some are accepted exclusions or need customer follow-up (consent, credentials, a real test order).
   - `Production ready` — all in-scope signals implemented and verified, no exclusions or open follow-ups, production flags set and re-verified.

   Never give a label the evidence doesn't support. For example, don't give `Production ready` when `order` was only checked by inspecting selectors, not by a real or test order.
6. **Record the result for sdk-config-assistant (handed-off sites only).** Skip this step when `sdk-config-coding/<hostname>/handoff/` doesn't exist. Otherwise ask: "Save a summary of what was fixed, so you can share it with Acoustic and sdk-config-assistant can learn from it? It records signal names, change types, trigger attributes and short reasons, never code, customer data or keys." Only on **yes**, write `sdk-config-coding/<hostname>/coding-result.json` as described in "The coding-result.json file" below, then run step 7. On **no**, write nothing and don't ask again in this session. Running this step again later overwrites the file with the latest result.
7. **Share the result with Acoustic (handed-off sites only, after a yes in step 6).** Tell the user in one line that the summary is saved as `sdk-config-coding/<hostname>/coding-result.json`, and that they can send it to their Acoustic contact or attach it to a support case. Never send it yourself.
8. **Sharing more with Acoustic (optional).** After step 7, tell the user in one line that Acoustic can learn more if they also share, as a folder or zip, `sdk-config-coding/<hostname>/` (the SDK Config files show exactly what changed; leave out `notes.md` if it holds anything they'd rather not share). Never send anything yourself.

### The coding-result.json file

This is the only thing that goes back to `sdk-config-assistant`, and that skill reads it on its next run for this site. Keep it to this shape so it can be read reliably:

```json
{
  "schemaVersion": 1,
  "writtenBy": "sdk-config-coding",
  "hostname": "shop.example.com",
  "folder": "shop.example.com",
  "profileSlug": "example-retail",
  "handedOffAt": "2026-09-24T14:05:00Z",
  "completedAt": "2026-10-01T10:00:00Z",
  "readiness": "Ready for production review",
  "productionFlagsSet": true,
  "baseline": "original-sdk.js",
  "signals": {
    "addToCart": {
      "statusAtHandoff": "escalated",
      "outcome": "fixed",
      "changeTypes": ["trigger", "enhance"],
      "summary": "Trigger moved from button click to the add_to_cart dataLayer event.",
      "reason": "The button is re-rendered after an XHR update, so the click listener was lost.",
      "triggers": {
        "before": [{ "event.type": "click", "target.attributes.innerText": "Add to basket" }],
        "after": [{ "customEvent.data.event": "add_to_cart" }]
      }
    }
  }
}
```

How to fill it:

1. **Baseline.** Compare `sdk-config.js` against `handoff/original-sdk.js`, signal by signal inside `initLogSignal` (each signal's triggers and `enhance`). If `original-sdk.js` is missing (older handoffs), set `baseline` to `"none"`, and take `statusAtHandoff` from `notes.md` and `changeTypes` from what you did in this project. Don't guess.
2. **Signal keys.** Use the sdk-config-assistant profile keys, so `loggedIn` is written as `identification`. Leave out the `audience` utility signal unless you changed it.
3. **Which signals.** Include every signal whose code changed, plus every handed-over signal (escalated or blocked at handoff, including `blockers[]` signals that were never built), even if it's unchanged. Use `statusAtHandoff: "blocked"` for a `blockers[]` signal with no `signalStatus` entry.
4. **Allowed values:**
   - `statusAtHandoff`: the `validationResult` from the handoff JSON (`passed`, `issue_found`, `not_tested`, `blocked`, `escalated`, `pending`), or `"not stated"`.
   - `outcome`: `fixed` (now verified in the browser), `improved` (changed but not fully verified), `unchanged`, `excluded` (accepted by the user as out of scope), `not_started`.
   - `changeTypes`: any of `trigger`, `enhance`, `customCode` (anything beyond built-in `help.*` functions), `removed`. Use an empty list when nothing changed.
   - `readiness`: the label from step 5, exactly as written there.
   - `productionFlagsSet`: `true` only if step 2 set production flags and step 3 re-verified them.
   - `triggers` (optional, include whenever triggers changed): `before` is the signal's `triggers[].attributes` in `handoff/original-sdk.js`, `after` is the same in `sdk-config.js`. Copy the attribute keys and values as written; write a regex value as its source text (for example `"/^add/i"`). Leave it out when the triggers are unchanged.
5. **Content rules.**
   - `summary` and `reason` are one sentence each, 200 characters at most.
   - `reason` says why the original approach failed and why the new one works. That's the part sdk-config-assistant learns from. If the reason isn't known, write `"not stated"`.
   - Never include code, selectors longer than one short CSS selector, customer data, emails, credentials, app keys or collector URLs. Trigger attribute values longer than 100 characters are cut to 100.
6. **Write safely.** Write valid JSON indented by 2 spaces, then read it back and parse it to confirm. Write it only to `sdk-config-coding/<hostname>/coding-result.json`, never inside `handoff/` and never in the `SDK-config-assistant/` folder.

