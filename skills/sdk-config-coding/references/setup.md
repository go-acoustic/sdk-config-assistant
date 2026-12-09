# SDK Config Coding — setup walkthrough

This is the guided, one-time setup for the `sdk-config-coding` skill's browser tooling.
It is safe to re-run: every step first checks whether it is already done and offers to
skip it, and the whole flow can be skipped. Most steps are **per-machine** (done once
ever); ESLint is **per-project**.

This walkthrough runs in any local Claude Code session: the Code tab in Claude Desktop, the
terminal, or VS Code / JetBrains. The skill's "Where this skill runs" checks (Cowork, cloud
session, worktree) must have passed before this file is followed.

## When this file is read

- The skill's Step 0 setup check reads it on `SETUP_NEEDED` (after the user accepts the
  walkthrough). A declined walkthrough doesn't come here: Step 0 writes the all-`skipped`
  marker itself.
- "Setup mode" in the skill reads it when the user runs
  `/sdk-config-assistant:sdk-config-coding setup`, or asks to set up, repair or
  re-check the skill's browser tooling, or to switch Chrome mode.
- Step 0 reads it on `MCP_MOVE_OFFER` when the user agrees to move from this skill's own
  `sdk-chrome-devtools` server to the `chrome-devtools-mcp` plugin. Do only Step 2 for
  that, then go back to the site work.

## Step 0 — Locate the marker file

The per-machine marker records each step's status so finished/skipped steps aren't
re-asked, and the chosen Chrome mode. It lives at a fixed path, alongside the MCP
launcher:

```bash
STATE_FILE="$HOME/.claude/sdk-config-coding/setup-state.json"
mkdir -p "$(dirname "$STATE_FILE")"
[ -f "$STATE_FILE" ] && echo MARKER_FOUND || echo NO_MARKER
```

- `NO_MARKER` → first run on this machine.

Read the marker if it exists (`cat "$STATE_FILE"`). Use its contents to pre-mark steps as
already done and skip straight past them unless the user wants to redo one. A marker with
no `chromeMode` (written by an earlier version, `"version": 1`) means `dedicated` — that is
what those installs were set up as. A marker with `"mcp": "done"` and no `mcpServer`
(`"version"` 1 or 2) means this skill's own `sdk-chrome-devtools` server: that was the only
kind before. You'll write the marker in Step 1, in Step 2 and again in the final step,
always by merging into it, so that no step loses what an earlier one recorded.

Then confirm the plan with the user in one line ("I'll walk through Chrome profile →
MCP → launch alias → optional ESLint, skipping anything already done") and proceed. If the
user only wants specific steps, jump to those. Tampermonkey (Step 4) isn't part of the
walkthrough: the skill tests through network mocks and needs no extension for that. Run Step 4
only when the user asks for it, or when the skill sends you there.

## Step 1 — Choose the Chrome profile (per-machine)

The plugin can drive Chrome in one of two modes. Detect what's already there first, so
an earlier setup is recognised rather than recreated:

```bash
P="$HOME/.chrome-acoustic-profile"
if [ -f "$P/Local State" ]; then echo PROFILE_IN_USE
elif [ -d "$P" ]; then echo PROFILE_EMPTY
else echo PROFILE_MISSING; fi
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --version 2>/dev/null || echo NO_CHROME
```

`PROFILE_IN_USE` means a dedicated profile from an earlier setup (by this wizard, an older
version of it, or the README's manual steps) — Chrome has run on it and it may already
hold Tampermonkey and scripts. `PROFILE_EMPTY` means the directory was created but Chrome
never launched on it.

Present the choice. If the marker already has a `chromeMode`, say which is current and
ask whether to keep it; if `PROFILE_IN_USE` and there's no marker, open with "Found an
existing dedicated Chrome profile at `~/.chrome-acoustic-profile`" and recommend keeping it.

| | **Dedicated profile** (recommended) | **Default profile** |
|---|---|---|
| Browser | A separate Chrome window on `~/.chrome-acoustic-profile` | Your everyday Chrome |
| Isolation | Tampermonkey, client-site logins and DevTools settings stay out of your personal profile | The MCP can see your everyday tabs and logins; Tampermonkey is installed in your personal profile |
| Starting Chrome | The plugin launches it for you | You open Chrome as normal; the plugin never relaunches it |
| Requirement | Any Chrome | Chrome 144 or later |

- **Dedicated** → go to Step 1a.
- **Default** → check the version printed above. If the major version is below 144, explain
  that Chrome 136+ blocks remote debugging of the default profile via command-line flags and
  only 144+ supports attaching to it, then offer dedicated instead (or updating Chrome
  first). Otherwise go to Step 1b.
- `NO_CHROME` → Chrome isn't installed at the standard path; stop and ask the user to
  install Google Chrome before continuing.

**Write `chromeMode` to the marker immediately** (not just in the final step): this skill's
own MCP launcher (`~/.claude/sdk-config-coding/chrome-devtools-mcp.sh`) reads it at startup
to decide how to connect, and Step 2 reads it to write the plugin's connection settings.
The script merges into any existing marker rather than overwriting other steps:

```bash
node "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/devtools_mcp.mjs" set-marker version=3 chromeMode=dedicated   # or chromeMode=default
```

**Switching mode** on a re-run: never delete `~/.chrome-acoustic-profile` when moving to
default — tell the user it's kept, so switching back is instant. After the marker changes,
the MCP must pick up the new mode: with the plugin (`mcpServer: "plugin"`), Step 2 rewrites
its config file; with either server, it then has to reconnect (see Step 2).

**Switching from default back to dedicated:** remind the user to turn remote debugging
**off** at `chrome://inspect/#remote-debugging` in their everyday Chrome. While it's on, that
Chrome listens on `127.0.0.1:9222` — the same port the dedicated profile needs — so the
dedicated Chrome can't take the port and the MCP would attach to the everyday browser
instead. Step 2's ownership check catches this if they forget.

### Step 1a — Dedicated profile

- `PROFILE_IN_USE` → tell the user the existing profile will be reused as-is (nothing is
  overwritten) and mark `chromeProfile: "done"`.
- `PROFILE_EMPTY` → tell them the directory exists but hasn't been used yet; it will be used
  as-is. Mark `chromeProfile: "done"`.
- `PROFILE_MISSING` → create it:
  ```bash
  mkdir -p "$HOME/.chrome-acoustic-profile"
  ```
  Mark `chromeProfile: "done"`, or `"skipped"` if the user declines.

### Step 1b — Default profile

Remote debugging has to be switched on once inside the user's everyday Chrome:

1. Ask the user to open Chrome as they normally do (if it isn't already running).
2. Have them open `chrome://inspect/#remote-debugging` and enable remote debugging there.
   This is a manual step in the browser — it can't be automated. The setting persists.
3. Confirm with the user that it's on.

Mark `chromeProfile: "done"` (the "profile" here is the default one), or `"skipped"` if
the user declines.

## Step 2 — Connect the Chrome DevTools MCP (per-machine)

The skill drives Chrome through the Chrome DevTools MCP (`chrome-devtools-mcp`). It isn't
bundled with `sdk-config-assistant` (a plugin-level server would start for every user of
that plugin). There are two ways to get it, and the marker's `mcpServer` records which one
this machine uses:

| | **The `chrome-devtools-mcp` plugin** (recommended, `mcpServer: "plugin"`) | **This skill's own server** (`mcpServer: "sdk-chrome-devtools"`) |
|---|---|---|
| What it is | The Chrome DevTools team's Claude Code plugin (marketplace repo `ChromeDevTools/chrome-devtools-mcp`). Its server is `plugin:chrome-devtools-mcp:chrome-devtools`, tools `mcp__plugin_chrome-devtools-mcp_chrome-devtools__*` | A user-scoped server registered by this setup, tools `mcp__sdk-chrome-devtools__*` |
| How it connects | Through chrome-devtools-mcp's own config file, `~/.config/cd4a/config.json`, which setup writes | Through the flags in `~/.claude/sdk-config-coding/chrome-devtools-mcp.sh` |
| Also gives | The plugin's own DevTools skills (performance, memory leaks, accessibility, troubleshooting) | — |
| Needs | The `claude` command (or the binary running this session) to install the plugin | Nothing more |

Recommend the plugin. Use this skill's own server when the plugin can't be used (no
`claude` command, or the plugin starts its server with flags of its own), when the user
declines the plugin, or when they keep their current `sdk-chrome-devtools` setup. Never set
up both: a user with both would run two DevTools servers in every Claude Code session.

### Check

Read the Chrome mode from the marker (written in Step 1), then run the check. It looks for
Node, the `claude` command, the plugin, chrome-devtools-mcp's config file and an existing
`sdk-chrome-devtools` registration. The `claude` command isn't always on `PATH`: a user who
only runs Claude Code from Claude Desktop's Code tab may never have installed the CLI, and
Desktop sessions take only `PATH` from the shell profile, so the check falls back to the
binary running this session (`CLAUDE_CODE_EXECPATH`):

```bash
node "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/devtools_mcp.mjs" status || echo NODE_MISSING
```

It prints one line per finding:

- `NODE_MISSING` or `NPX_MISSING` → Node.js isn't on this session's `PATH`, and the MCP
  server starts with `npx`, so it can't run either way. Stop and tell the user. If Node.js is
  installed (for example through nvm or Homebrew), the shell profile that puts it on `PATH`
  isn't the one this session read: Claude Desktop reads `PATH` from the login shell profile,
  so the line that adds Node belongs in `~/.zprofile` (or `~/.zshrc`). Fix that, or install
  Node.js LTS, then start a new session (see "Starting a new session" below) and re-run
  setup. If they'd rather not, mark `mcp: "skipped"` and move to Step 3.
- `NO_CLI` → the plugin can't be installed from here. Use "The sdk-chrome-devtools route"
  (for a user who already has that server, that just re-checks it).
- `PLUGIN_FLAGS=<flags>` → the installed plugin starts its server with flags of its own,
  which override the config file. Tell the user and use "The sdk-chrome-devtools route".
- `PLUGIN_DATA_CONFIG=<path>` (can appear with any of the others) → a `cd4a.config.json`
  exists in the plugin's data folder (or in `$PLUGIN_DATA`). chrome-devtools-mcp reads that
  file before `CONFIG_PATH` if its server is given `PLUGIN_DATA`, which Claude Code isn't
  known to do. Tell the user the file is there and that it may take priority. Don't change
  or delete it: carry on, and let "Verify" decide, since its `mock_network` check shows
  whether the server read the settings this setup writes.
- With `NO_CLI` or `PLUGIN_FLAGS=`, if this run came from Step 0's offer to move, tell the user why
  the move can't happen here, and run `devtools_mcp.mjs set-marker pluginOffer=declined` so
  Step 0 stops offering it. Setup mode can still try again later.
- `MARKER_SERVER=plugin` → this machine uses the plugin. With `PLUGIN_ENABLED` and
  `CONFIG_OK`, carry on to "Verify". Otherwise (for example after switching Chrome mode, or
  the plugin was disabled), follow "The plugin route" and do only the steps still needed.
- `MARKER_SERVER=sdk-chrome-devtools` → this machine uses this skill's own server. If this
  run came from Step 0's offer to move, or the user asked to move to the plugin, follow "The
  plugin route": it leaves the current server alone until the plugin is verified. Otherwise
  tell the user in a sentence that the plugin is now recommended, and ask whether to move or
  keep the current server. Keep → follow "The sdk-chrome-devtools route", which re-checks it.
- `MARKER_SERVER=none` → first setup, or the MCP step was skipped before. Offer "The plugin
  route" on its own, with skipping the MCP as the only other choice: don't list this skill's
  own server alongside it, since it's a fallback, not an equal option. If the user declines
  the plugin for a reason other than not wanting browser tooling at all, offer "The
  sdk-chrome-devtools route" then.

### The plugin route

Before changing anything, tell the user what this does, and ask:

- It installs the Chrome DevTools team's `chrome-devtools-mcp` plugin for their user
  (`PLUGIN_MISSING`), or enables it (`PLUGIN_DISABLED`). It is then available in all their
  Claude Code sessions.
- It writes chrome-devtools-mcp's config file (`CONFIG_PATH`). That file applies to every
  chrome-devtools-mcp started without flags on this Mac, not only to this skill: the
  plugin's server will connect to the dedicated Chrome on port 9222 (or attach to their
  everyday Chrome in default mode) instead of opening a Chrome of its own. If
  `PLUGIN_ENABLED`, they already use the plugin, so say that this changes how it behaves for
  them. If `CONFIG_DIFFERENT=<json>`, show what is there now and the result of the dry run
  below.
- With `LEGACY_REGISTERED`, their `sdk-chrome-devtools` server is left in place until the
  plugin is verified, and removed only if they agree (see "Removing sdk-chrome-devtools").

**1. Install or enable the plugin** (skip when `PLUGIN_ENABLED`). Use the printed `CLI`
path and `PLUGIN_ID`:

```bash
"CLI" plugin marketplace add ChromeDevTools/chrome-devtools-mcp   # only when MARKETPLACE_MISSING
"CLI" plugin install PLUGIN_ID                                     # PLUGIN_MISSING
"CLI" plugin enable PLUGIN_ID                                      # PLUGIN_DISABLED
```

If a command fails, show the user its output and use "The sdk-chrome-devtools route"
instead (or keep the current `sdk-chrome-devtools` server, if they have it). Nothing else has
changed yet.

**2. Write the connection settings.** Show the user the dry run, then write:

```bash
node "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/devtools_mcp.mjs" write-config --dry-run
node "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/devtools_mcp.mjs" write-config
```

It sets `browserUrl` (`http://127.0.0.1:9222`, dedicated) or `autoConnect` (default),
removes any other connection setting, sets `categoryNetworkMocks` (the `mock_network` tools
the skill uses) and keeps any other settings. The first time it changes an existing file it
saves a copy next to it (`CONFIG_BACKUP=<path>`). `CONFIG_INVALID` → the file isn't valid
JSON; show the user the path and ask them to fix or remove it. Never delete it yourself.

**3. Load it.** A newly installed or enabled plugin isn't loaded into the current session:
start a new session (see "Starting a new session" below). If the plugin was already enabled,
its running server still has the old settings: ask the user to reconnect it (`/mcp` →
`plugin:chrome-devtools-mcp:chrome-devtools` → reconnect) or start a new session. Then
carry on to "Verify".

Don't write `mcpServer: "plugin"` to the marker yet. Until "Verify" passes, the marker still
says which server to use, so a user moving from `sdk-chrome-devtools` keeps a working setup
if anything goes wrong.

### The sdk-chrome-devtools route

This registers this skill's own server for this user only, as the user-scoped server
`sdk-chrome-devtools`. Copy the launcher to its fixed location (always, so a re-run picks up
plugin updates), then check whether the server is registered:

```bash
D="$HOME/.claude/sdk-config-coding"; mkdir -p "$D"
cp "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/bin/chrome-devtools-mcp.sh" "$D/" && chmod +x "$D/chrome-devtools-mcp.sh" && echo LAUNCHER_OK
CLI=$(command -v claude 2>/dev/null); [ -z "$CLI" ] && [ -x "${CLAUDE_CODE_EXECPATH:-}" ] && CLI="$CLAUDE_CODE_EXECPATH"
if [ -n "$CLI" ]; then
  echo "CLI=$CLI"
  "$CLI" mcp get sdk-chrome-devtools >/dev/null 2>&1 && echo MCP_REGISTERED || echo MCP_MISSING
else
  echo NO_CLI
  node -e 'try{const d=JSON.parse(require("fs").readFileSync(process.argv[1],"utf8"));console.log(d.mcpServers&&d.mcpServers["sdk-chrome-devtools"]?"MCP_REGISTERED":"MCP_MISSING")}catch(e){console.log("MCP_MISSING")}' "$HOME/.claude.json" 2>/dev/null || echo MCP_UNKNOWN
fi
```

- `LAUNCHER_OK` missing → the copy failed (check that the source path exists); stop and
  tell the user.
- `MCP_UNKNOWN` → Node.js isn't on `PATH`; see `NPX_MISSING` under "Check".
- `MCP_REGISTERED` → carry on to "Verify".
- `MCP_MISSING` with `CLI=<path>` → explain that this adds a user-level MCP server to their
  Claude Code config (`~/.claude.json`), available in all their Claude Code sessions —
  terminal, VS Code and Claude Desktop's Code tab — and ask before running it, with `CLI`
  replaced by the printed path:
  ```bash
  "CLI" mcp add --scope user sdk-chrome-devtools -- "$HOME/.claude/sdk-config-coding/chrome-devtools-mcp.sh"
  ```
- `MCP_MISSING` with `NO_CLI` → the `claude` command isn't on this session's `PATH`, which
  is normal when Claude Code is only used from Claude Desktop. Register the server by adding
  it to `~/.claude.json` directly instead. Explain this the same way and ask first. The
  script backs up the file the first time it runs
  (`~/.claude.json.bak-sdk-config-coding`) and changes nothing if the entry already exists:
  ```bash
  F="$HOME/.claude.json"; [ -f "$F" ] && cp -n "$F" "$F.bak-sdk-config-coding"
  node -e '
  const fs = require("fs"), f = process.argv[1], cmd = process.argv[2];
  const d = fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : {};
  d.mcpServers = d.mcpServers || {};
  if (d.mcpServers["sdk-chrome-devtools"]) { console.log("MCP_REGISTERED"); process.exit(0); }
  d.mcpServers["sdk-chrome-devtools"] = { type: "stdio", command: cmd, args: [], env: {} };
  fs.writeFileSync(f, JSON.stringify(d, null, 2) + "\n");
  console.log("MCP_ADDED");' "$F" "$HOME/.claude/sdk-config-coding/chrome-devtools-mcp.sh"
  ```
  - `MCP_ADDED` → registered; start a new session (below).
  - `MCP_REGISTERED` → the entry was already there (for example, added by another session
    since the check). Nothing was written. If this session has no `sdk-chrome-devtools`
    tools, start a new session (below); otherwise carry on to "Verify".
  - It fails to parse the file → stop and tell the user. Never rewrite `~/.claude.json`
    from scratch.

A newly added server isn't loaded into the current session. Ask the user to start a new
session (below), then carry on to "Verify". If the server is missing from the new session
(no `sdk-chrome-devtools` tools), re-run this step once — the file may have been written
over by the session that was still open — then tell the user if it is still missing. If
they decline to register it, mark `mcp: "skipped"` and move to Step 3.

### Starting a new session

MCP servers load when a session starts, and how to restart depends on where Claude Code is
running. Check:

```bash
echo "${CLAUDE_CODE_ENTRYPOINT:-unknown}"
```

- `cli` (terminal) → exit and run `claude --continue` in the same folder; the conversation
  resumes here.
- `claude-vscode` (VS Code) → start a new Claude Code conversation in the same folder.
- Anything else, including Claude Desktop's Code tab → start a new **local** session in the
  Code tab on the same folder (worktree option off). If it turns out to be a terminal, exit
  and run `claude --continue` instead.

Outside the terminal, the new session has no memory of this one, so tell the user to say
"continue sdk-config-coding setup" in it. Setup is safe to re-run: it reads the marker and
skips what's done.

### Verify

Verify the server being set up: the plugin's (`mcp__plugin_chrome-devtools-mcp_chrome-devtools__*`
tools) on the plugin route, `sdk-chrome-devtools` (`mcp__sdk-chrome-devtools__*`) on the
other. Call only that server's tools here, even if the session has both.

If `chromeMode` was just written or changed in Step 1, or the plugin's config file was just
written, the running server is still on the old setting — **stop and ask the user to
reconnect it** (`/mcp` → select `plugin:chrome-devtools-mcp:chrome-devtools` or
`sdk-chrome-devtools` → reconnect), or start a new session (see "Starting a new session"
above), and wait for them to confirm before testing. Warn them that `/mcp` will probably
already show it as connected: that's the old connection, and it may even work (e.g. an
everyday Chrome with remote debugging on is reachable on 9222), but it isn't the mode they
chose. Reconnect anyway.

If the server didn't connect (its tools are missing, or `/mcp` shows it failed), read its
log before suggesting a cause. Don't guess: a reconnect can't fix most start-up failures.

```bash
for d in "$HOME/Library/Caches" "${XDG_CACHE_HOME:-$HOME/.cache}"; do
  command ls -t "$d"/claude-cli-nodejs/*/mcp-logs-plugin-chrome-devtools-mcp-chrome-devtools/*.jsonl 2>/dev/null
done | head -1 | xargs -I{} grep -o '"error":"[^"]*' {} | tail -3
```

(For `sdk-chrome-devtools`, the folder is `mcp-logs-sdk-chrome-devtools`.)

- `No matching version found for chrome-devtools-mcp@<version>` → the plugin was released
  before that version reached npm, so its server can't start for anyone until it does
  (seen with plugin 1.16.0 on 2026-12-09; npm caught up a few hours later). Tell the user,
  and offer trying again later (a reconnect then works, with no new session) or "The
  sdk-chrome-devtools route", which runs the latest published version.
- Anything else → tell the user what the log says, and run the plugin's `troubleshooting`
  skill if it's loaded.

Confirm the server has the chosen settings before calling `list_pages`:

- **Plugin:** the session must have the tool
  `mcp__plugin_chrome-devtools-mcp_chrome-devtools__mock_network`. The plugin's server only
  has it when it read the config file, so it also shows the connection setting was read.
  Re-run the `status` check from "Check" too: it must print `CONFIG_OK` and
  `PLUGIN_FLAGS_NONE`. If the tool is missing after a reconnect, the server isn't reading
  the file: don't call `list_pages` (without the file, the plugin's server opens a Chrome of
  its own). Tell the user, and offer "The sdk-chrome-devtools route" instead, or keeping their
  current `sdk-chrome-devtools` server if they have one; the marker hasn't changed, so the
  skill still uses it.
- **sdk-chrome-devtools:** the server starts through
  `~/.claude/sdk-config-coding/chrome-devtools-mcp.sh`, which picks the connection from
  `chromeMode`. Check its flags:

  ```bash
  pgrep -fl "^npm exec chrome-devtools-mcp@latest" | grep -o -e "--autoConnect" -e "--browser-url=[^ ]*" -e "--categoryNetworkMocks" | sort -u
  ```

  Expect `--autoConnect` for default or `--browser-url=http://127.0.0.1:9222` for dedicated,
  plus `--categoryNetworkMocks` (it turns on the `mock_network` tools the skill uses).
  Other Claude sessions or plugins may run their own `chrome-devtools-mcp`, so both can
  appear. If the expected flag is missing, the reconnect hasn't happened yet.

### Dedicated

1. Check whether port 9222 is free, and if not, **which Chrome owns it** — a listener
   alone doesn't mean it's the dedicated profile:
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
   - `DEDICATED_UP` → the dedicated Chrome is already running; skip to sub-step 3.
   - `PORT_FREE` → launch it (sub-step 2).
   - `DEFAULT_CHROME_TOGGLE` → the user's everyday Chrome holds the port because remote
     debugging is on at `chrome://inspect/#remote-debugging` (typically left over from
     trying default mode). **Don't connect** — the MCP would drive the wrong browser. Ask
     them to turn that toggle off (or switch to default mode instead), re-run the check,
     then continue.
   - `OTHER_DEBUG_CHROME` / `OTHER_PROCESS` → something else owns the port; show the user the
     printed command and ask them to quit it, then re-run the check.
2. If the port is free, launch Chrome **by invoking the binary directly** (never
   `open -a "Google Chrome"`, which hands off to an existing Chrome and silently drops
   the flags). This is a separate process on a separate profile, so the user's normal
   Chrome does not need to be closed:
   ```bash
   /Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
     --user-data-dir="$HOME/.chrome-acoustic-profile" \
     --remote-debugging-port=9222 \
     > /tmp/chrome-acoustic.log 2>&1 &
   disown
   ```
   Re-run the check above and confirm `DEDICATED_UP`.
3. Call the `list_pages` MCP tool (or `navigate_page` to `about:blank`). If it returns the
   browser's pages, the MCP ↔ profile link works. An empty list without an error is normal
   on a new profile: Chrome opens it on `chrome://intro`, and chrome-devtools-mcp hides
   `chrome://` pages (except `chrome://newtab/` and `chrome://inspect`). Open `about:blank`
   with `new_page` and call `list_pages` again; it should list that tab.
   - If it fails, the most common cause is Chrome not running on 9222 or another Chrome
     owning the port — check `/tmp/chrome-acoustic.log` and re-run the ownership check,
     relaunch if needed, and retry once.

### Default

Do **not** launch Chrome with any flags in this mode — it would start a second, blank
instance instead of attaching to the user's own.

1. Make sure the user's Chrome is open.
2. Call `list_pages`. If it returns their open tabs, the MCP is attached.
   - When the MCP attaches, Chrome shows a prompt asking to allow the debugging connection.
     Tell the user to expect it and accept it. `list_pages` waits until they do.
   - If it fails: confirm Chrome is running, that remote debugging is still enabled at
     `chrome://inspect/#remote-debugging`, and that the MCP was reconnected after
     `chromeMode` changed. Retry once.

### Record the result

Once `list_pages` succeeds, record which server the skill now uses. Write it straight away,
not only in the final step: from here on the skill uses this server.

```bash
node "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/devtools_mcp.mjs" set-marker version=3 mcp=done mcpServer=plugin   # or mcpServer=sdk-chrome-devtools
```

If `list_pages` doesn't succeed, leave the marker as it is and mark `mcp: "skipped"` in the
final step only if no server was working before (`MARKER_SERVER=none`). A user moving from
`sdk-chrome-devtools` keeps it: tell them nothing changed for the skill, and that the plugin
is installed but unused by it.

### Removing sdk-chrome-devtools

Only after the plugin route passed "Verify" and the marker says `mcpServer: "plugin"`, and
only when the `status` check printed `LEGACY_REGISTERED`. Explain that the skill no longer
uses its own `sdk-chrome-devtools` server, and that removing it stops a second DevTools
server starting in every Claude Code session. Ask before removing it:

```bash
"CLI" mcp remove --scope user sdk-chrome-devtools
```

It takes effect in the next session. Leave `~/.claude/sdk-config-coding/chrome-devtools-mcp.sh`
in place: it's small, and switching back to this skill's own server needs it. If they'd
rather keep the server, that's fine: the skill uses the one the marker names.

## Step 3 — Make Chrome launches use this profile (per-machine)

**Default mode:** not applicable — the user opens their own Chrome as usual. Mark
`launchAlias: "skipped"` without asking and move on.

**Dedicated mode:** ensure that whenever Chrome is opened for this work — by the user or
by the plugin — it's the dedicated profile on port 9222, not their everyday browser.

- The plugin itself always launches via the command in Step 2, so plugin-driven
  testing is already covered — confirm this to the user.
- For the user's own convenience, offer to add a shell alias so they can start it in
  one word. Check first:
  ```bash
  grep -q "chrome-acoustic-profile" "$HOME/.zshrc" 2>/dev/null && echo HAVE_ALIAS || echo NO_ALIAS
  ```
  If `NO_ALIAS` and the user wants it, append (ask before editing their `~/.zshrc`):
  ```bash
  cat >> "$HOME/.zshrc" <<'ALIAS'

  # sdk-config-coding: launch the dedicated Chrome profile with remote debugging
  alias chrome-acoustic='/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --user-data-dir="$HOME/.chrome-acoustic-profile" --remote-debugging-port=9222 > /tmp/chrome-acoustic.log 2>&1 & disown'
  ALIAS
  ```
  Tell them to `source ~/.zshrc` or open a new terminal, then `chrome-acoustic` starts it.

Mark `launchAlias: "done"` if added or already present (`HAVE_ALIAS`), `"skipped"` if
they declined.

## Step 4 — Tampermonkey (per-machine, only when needed)

The skill tests a draft through network mocks, which need no extension. Tampermonkey is needed
only for:

- **The draft loader** (`tools/draft-loader.user.js`): a userscript installed once per Chrome
  profile, which lets a mock load the draft into a site that has no SDK Config of its own URL.
  The skill comes here to install Tampermonkey the first time a site needs the loader, and then
  installs the loader itself (see "The draft loader" in the skill).
- **A per-site Tampermonkey script**, when the user asks for one (see "Tampermonkey script (on
  request)" in the skill). It loads the local `sdk-config.js` through a `file://` `@require`,
  so it also needs **"Allow access to file URLs"**.

Skip this step in the walkthrough, leaving the marker's `tampermonkey` as it is (or `"skipped"`
if unset), unless the user asks for it. It can't be detected via CDP, but its install folder
can be checked on disk (extension ID `dhdgffkkebhmkfjojejmpbldmpobfkfo`) in the profile chosen
in Step 1:

```bash
# Dedicated
find "$HOME/.chrome-acoustic-profile" -maxdepth 3 -type d -path '*/Extensions/dhdgffkkebhmkfjojejmpbldmpobfkfo' 2>/dev/null
# Default
find "$HOME/Library/Application Support/Google/Chrome" -maxdepth 3 -type d -path '*/Extensions/dhdgffkkebhmkfjojejmpbldmpobfkfo' 2>/dev/null
```

A printed path means it's installed. The folder above `Extensions` is the Chrome profile folder
(`Default`, `Profile 1`, …); no output means not found. In default mode, a match
under a folder other than `Default` may be a different Chrome profile from the one the user
browses in — mention which folder matched and confirm with them.

- **Found** → tell the user Tampermonkey is already installed in this profile, and mark
  `tampermonkey: "done"`. The **"Allow User Scripts"** toggle (and, for a per-site script,
  **"Allow access to file URLs"**) can't be checked from disk, so ask whether it's on, and if
  not have them enable it (sub-step 3 below).
- **Not found** → with Chrome running on the chosen profile (Step 2), guide the install:
  1. `navigate_page` the MCP to the Web Store listing:
     `https://chrome.google.com/webstore/detail/tampermonkey/dhdgffkkebhmkfjojejmpbldmpobfkfo`
  2. Ask the user to click **Add to Chrome** and confirm the install (this is a manual
     click in the browser — it can't be automated).
  3. Have them open `chrome://extensions` → Tampermonkey → **Details** and turn on
     **"Allow User Scripts"**. Chrome runs no userscript without it, the draft loader
     included, and Tampermonkey shows only a warning banner. (Chrome before 138 has no such
     toggle: turn on **Developer mode**, top right of `chrome://extensions`, instead.)
     For a per-site script, also turn on **"Allow access to file URLs"** on the same page
     (required so Tampermonkey can load local `sdk-config.js` files via `file://` `@require`).
  4. Confirm with the user that it's installed and the toggles are on.

In default mode, reassure the user: the draft loader runs on every site but does nothing
unless Claude turns it on in a tab, and per-site userscripts only `@match` the customer
hostnames they work on.

Mark `tampermonkey: "done"` when confirmed, else `"skipped"`.

Note: this step only installs the extension. The skill installs the draft loader
(`${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/tools/draft-loader.user.js`) and fills in a
per-site userscript (from `tools/tampermonkey-template.js`) itself, when they're needed.

## Step 5 — ESLint (per-project, optional)

ESLint is a personal code-style preference, off by default, and **per-project** — so it
is not tracked in the per-machine marker. Only offer it if the user wants linting.

Check the current project:
```bash
[ -f eslint.config.mjs ] && echo HAVE_ESLINT || echo NO_ESLINT
```

- `HAVE_ESLINT` → already set up here; nothing to do.
- `NO_ESLINT` and the user wants it → follow "Linting (optional)" in the skill.

Do not record ESLint in the marker — it's re-checked per project by file presence.

## Final step — Write the marker

Write the per-machine marker so finished/skipped steps aren't re-asked and the
`sdk-config-coding` setup check stops offering the walkthrough. Include only the
per-machine steps (not ESLint). Set each step to `"done"` or `"skipped"`, and
`chromeMode` to the mode chosen in Step 1:

```bash
node "${CLAUDE_PLUGIN_ROOT}/skills/sdk-config-coding/scripts/devtools_mcp.mjs" set-marker \
  version=3 chromeMode=dedicated chromeProfile=done mcp=done launchAlias=skipped \
  tampermonkey=skipped completedAt="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

Substitute the real values based on what happened. It merges, so `mcpServer` (written in
Step 2) is kept; don't pass it here, and never set `mcp=skipped` over a server that
was already working. **Always write this file, even when the user skips everything** — an
all-`"skipped"` marker is what stops the setup offer from reappearing. If they skipped
Step 1 too, write `chromeMode=dedicated` (the default the MCP launcher assumes anyway).
Then confirm to the user which Chrome mode is set, which DevTools server the skill uses,
what was set up and what was skipped, and that they can re-run
`/sdk-config-assistant:sdk-config-coding setup` any time to change it — including
switching Chrome mode.

If setup was entered from Step 0 for site work, return to "Working on a site" in the skill.
If it was entered through setup mode, stop here.
