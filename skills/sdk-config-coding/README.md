# SDK Config Coding

A Claude Code skill that helps you build and test Acoustic Connect behavioral signals in a customer's SDK Config, using Chrome DevTools to inspect and verify signals against a live site. It ships in the `sdk-config-assistant` plugin and includes its own one-time setup walkthrough.

## Prerequisites

- Claude Code on your Claude account. Cowork access alone isn't enough: if Claude Desktop shows no **Code** tab, or you can't start a local session there, ask your Claude admin for Claude Code access. The skill runs in any local Claude Code session — see [Where to run it](#where-to-run-it). It doesn't run in Claude Cowork; there, use [sdk-config-assistant](../sdk-config-assistant) instead.
- A configured SDK Config (`sdk-config.js`) for your site, with the correct `appKey`, endpoint URL, and `initLogSignal` function present. The skill assumes you will be building the signal code within this framework.
- Google Chrome (macOS).

## Install

Install the **sdk-config-assistant** plugin. See the [README](../../README.md) for the steps.

The Chrome DevTools MCP isn't bundled with the plugin, so it doesn't start for other users of the plugin. Setup asks before installing the Chrome DevTools team's [`chrome-devtools-mcp`](https://github.com/ChromeDevTools/chrome-devtools-mcp) Claude Code plugin, and points its server at the Chrome profile you choose by writing chrome-devtools-mcp's config file, `~/.config/cd4a/config.json`. That file applies to every chrome-devtools-mcp started without flags on your Mac, so if you already use the plugin, its server will use that Chrome too. If you'd rather not install the plugin, or can't (setup needs the `claude` command for it), setup registers the skill's own server instead, a user-level Claude Code MCP server named `sdk-chrome-devtools`.

## Set up a project

Signal work happens in your own project directory (the folder that holds, or will hold, `sdk-config-coding/`), not inside the plugin. Pick or create a directory for that work, then open it in Claude Code.

### Where to run it

| | How to open your project folder |
|---|---|
| **Claude Desktop** | In the **Code** tab, start a new session using the **local** environment and choose the folder. Leave the worktree option off if it appears. |
| **VS Code** (or JetBrains) | Open the folder, then open Claude Code. |
| **Terminal** | `cd ~/dev/my-signal-work` then `claude`. |

All three need Claude Code on your Claude account and run on your own machine. The skill stops in Claude Cowork, in a cloud session (it needs your local Chrome) and in a temporary git worktree (your draft is served from your project's absolute path, so it must be the real folder). You don't need the `claude` command installed to use it from Claude Desktop: setup uses the copy of Claude Code that Desktop runs, and if that isn't available either, it registers the skill's own `sdk-chrome-devtools` server directly in `~/.claude.json`.

No setup is required before working on a site — Claude reads your `sdk-config-coding/<hostname>/sdk-config.js` directly and starts implementing signals.

**Guided first-run setup.** The first time you work on a site on a machine, Claude offers a one-time walkthrough of the browser tooling below:
- choosing a dedicated Chrome profile or your default one
- connecting the Chrome DevTools MCP (the `chrome-devtools-mcp` plugin) and checking it works
- making Chrome launches use that profile
- ESLint (optional)

Tampermonkey isn't part of it: Claude tests through network mocks, which need no extension. It's installed only when a site needs it (see "How your draft gets into the site" below), or if you ask.

It detects anything already done and lets you **skip** it, and remembers your choices in `~/.claude/sdk-config-coding/`, so it only asks once. You can run it any time with `/sdk-config-assistant:sdk-config-coding setup`, or follow the manual steps below instead.

**Optional: linting.** If you'd like ESLint checking of your `sdk-config.js` files, just ask Claude to set it up — it will copy over a `package.json`, `eslint.config.mjs` and `eslint-airbnb-base.mjs` and walk you through running `npm install`. This is entirely optional and off by default; the skill doesn't require or assume any particular code style.

### Choose a Chrome profile (one-time, per machine)

The skill can use either a **dedicated Chrome profile** (recommended) or **your default Chrome profile**. Setup asks which you want and records it; re-run `/sdk-config-assistant:sdk-config-coding setup` any time to switch.

| | Dedicated profile | Default profile |
|---|---|---|
| Browser | A separate Chrome window | Your everyday Chrome |
| Isolation | Tampermonkey, client-site logins and DevTools settings kept apart from your personal browsing | The Chrome DevTools MCP can see your everyday tabs and logins; Tampermonkey is installed in your personal profile |
| Starting Chrome | Claude launches it for you (or use the alias) | Open Chrome as normal |
| Requirement | Any Chrome | Chrome 144 or later |

### Option A: dedicated Chrome profile

A dedicated Chrome profile keeps your Tampermonkey scripts and remote-debugging configuration isolated from your everyday browsing session. If you already created `~/.chrome-acoustic-profile` with an earlier version, setup detects and reuses it.

Create the profile directory:

```zsh
mkdir -p ~/.chrome-acoustic-profile
```

Then launch Chrome using that profile with remote debugging enabled on port 9222:

```zsh
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --user-data-dir="$HOME/.chrome-acoustic-profile" \
  --remote-debugging-port=9222
```

> **Note:** Only one Chrome instance can own port 9222. Your regular Chrome can stay open — it's a separate process on a separate profile — but quit any other Chrome you started with `--remote-debugging-port=9222`, and make sure remote debugging is **off** at `chrome://inspect/#remote-debugging` in your regular Chrome (turning it on for Option B makes your regular Chrome listen on 9222 too). Setup and the skill check which Chrome owns the port and warn you if it's the wrong one.

You can save this as a shell alias or a small script so you don't have to type it each time, or you can ask Claude Code to open Chrome for you and it will use this command.

#### Customise the Chrome profile (optional but recommended)

Because this profile will be open alongside your regular Chrome, it helps to make it visually distinct:

- **Change the theme** — open Chrome settings (`chrome://settings`) → Appearance → Themes, and pick something different from your default profile.
- **Add other extensions** as needed (e.g. the Analytics Debugger, and an extension to disable CSP headers).
- **Save passwords** — the profile maintains its own password store, so you can save credentials for client sites without mixing them into your personal keychain.
- **Tweak DevTools** — the profile will remember your chosen DevTools appearance, tabs, and settings.

This profile is persistent. Once set up, you only need to launch Chrome with the `--remote-debugging-port=9222` flag at the start of each working session.

### Option B: default Chrome profile

Uses your everyday Chrome, with no second window. Requires Chrome 144 or later (check with `chrome://version`). Chrome no longer allows `--remote-debugging-port` on the default profile, so the MCP attaches to your running Chrome instead (`chrome-devtools-mcp --autoConnect`):

1. In your normal Chrome, open `chrome://inspect/#remote-debugging` and enable remote debugging. This persists.
2. Keep Chrome open while working. When Claude connects, Chrome asks whether to allow the debugging connection — accept it.

After choosing or switching mode, reconnect the MCP (`/mcp` → `plugin:chrome-devtools-mcp:chrome-devtools`, or `sdk-chrome-devtools` if you use the skill's own server → reconnect) or start a new session — even if `/mcp` already shows it as connected, it's still using the previous mode until reconnected.

Switching back to Option A later is safe — an existing `~/.chrome-acoustic-profile` is never deleted. When you do, turn remote debugging back **off** at `chrome://inspect/#remote-debugging`, otherwise your regular Chrome keeps port 9222 and the dedicated profile can't use it.

### Tampermonkey (only when needed)

You don't need Tampermonkey to start. Claude offers to install it the first time a site needs the draft loader (a site with no SDK Config of its own URL), or when you ask for a per-site script. To install it yourself, with Chrome running on the profile you chose:

1. Open the [Tampermonkey page on the Chrome Web Store](https://chrome.google.com/webstore/detail/tampermonkey/dhdgffkkebhmkfjojejmpbldmpobfkfo) and click **Add to Chrome**.
2. Go to `chrome://extensions` → Tampermonkey → **Details** and turn on **"Allow User Scripts"**. Without it Chrome runs no userscript, the draft loader included. (Chrome before version 138 has no such toggle: turn on **Developer mode**, top right of `chrome://extensions`, instead.)
3. Only for per-site scripts: on the same page, also turn on **"Allow access to file URLs"**, so Tampermonkey can load your local `sdk-config.js` directly from disk. The draft loader doesn't need it.

The draft loader runs on every site but does nothing unless Claude turns it on in a tab, and per-site userscripts only match the customer hostnames you work on, so with Option B the rest of your browsing is unaffected.

### Add your site

Copy your configured SDK Config into `sdk-config-coding/<hostname>/` as `sdk-config.js`:

```zsh
mkdir -p sdk-config-coding/<hostname>
cp /path/to/your/sdk-config-file.js sdk-config-coding/<hostname>/sdk-config.js
```

A project from an earlier version keeps its sites in `sites/<hostname>/`. Claude spots that the first time you work on a site and offers to move them; nothing is deleted or overwritten.

**Set up before the skill used the `chrome-devtools-mcp` plugin:** your machine uses the skill's own `sdk-chrome-devtools` server, and it keeps working. The next time you work on a site, Claude offers to move you to the `chrome-devtools-mcp` plugin. Nothing changes unless you agree, the skill keeps using `sdk-chrome-devtools` until the plugin is checked and working, and Claude asks before removing `sdk-chrome-devtools`. You can choose to keep it, and move later with `/sdk-config-assistant:sdk-config-coding setup`.

**Upgrading from plugin 1.4.x or earlier:** the working file was called `acoconnect-loader.js`. Rename it to `sdk-config.js` in each site folder (keep any suffix: `acoconnect-loader-20261109.js` becomes `sdk-config-20261109.js`). Then change the file name in the `@require` line of each site's Tampermonkey script in the Tampermonkey dashboard. The skill doesn't look for the old name.

Use a new or recent SDK Config that uses the `initLogSignal` function to implement signals. You can also ask Claude Code to set up the directories for you rather than doing it from the terminal.

Then tell Claude which site to work on. It will read the SDK Config, show you an implementation status summary for each signal and walk through signal implementation. When a signal first needs testing in the browser, it loads your local `sdk-config.js` into the site without asking you how, and tells you in one line which way it used.

### How your draft gets into the site

- **Network mock (default, when the site loads an SDK Config from its own URL)** — Claude tells Chrome to serve your local `sdk-config.js` in place of the site's file, in the tab Claude drives. No extension or userscript is needed, and the draft loads exactly where the deployed file does.
- **Draft loader (default, when the site has no SDK Config of its own URL)** — a small Tampermonkey userscript, installed once per Chrome profile the first time a site needs it, plus a network mock. In a tab where Claude turns it on, it asks the site for `/__acoustic-draft/sdk-config.js`, and the mock answers with your local file, so the site's server never sees the request. Everywhere else it does nothing.
- **Per-site Tampermonkey script (on request)** — Claude fills in a userscript for you to paste into Tampermonkey. It's the only way that works in tabs you open yourself and after the Claude session ends, so ask for it if you want to test journeys on your own.

Mocks belong to the tab Claude drives: you can click through in that tab, but tabs opened from it aren't covered. They last until the MCP reconnects or the session ends, and Claude sets them up again in the next session. Claude can also block requests in that tab, for example the site's own SDK Config, or the collector so that test sessions don't reach the customer's Connect subscription.

If you used a per-site Tampermonkey script for a site before, switch it off in the Tampermonkey dashboard when Claude starts using a mock for it, or tell Claude to keep using the script. With both, the draft loads twice.

Network mocks need the MCP's network-mock tools, which are off by default in chrome-devtools-mcp. Setup turns them on: in the config file for the `chrome-devtools-mcp` plugin, or with the `--categoryNetworkMocks` flag for `sdk-chrome-devtools`. If the mock tools are missing, reconnect the MCP (`/mcp` → the server → reconnect) or start a new session; if they're still missing, run `/sdk-config-assistant:sdk-config-coding setup`.

### Continuing from sdk-config-assistant

The `SDK-config-assistant` skill (Claude Cowork, same plugin) generates an SDK Config by inspecting the site. It tests each signal up to three times and escalates any that still fail. At the end of its session it shows a **Use coding assistant** button next to Close session. If you choose it and confirm, it copies the SDK Config into `sdk-config-coding/<hostname>/` inside the folder you added to Cowork. It renames the SDK Config to `sdk-config.js` and puts its report, its signal config and `original-sdk.js` (the loader exactly as handed off) under `handoff/`. Signals it could not build at all (for example a sign-in on another host) are listed in the signal config's `blockers[]` and handed over too.

To continue, open the folder that holds `sdk-config-coding/` in Claude Code — a local session in Claude Desktop's **Code** tab, VS Code, or `claude` in a terminal (see [Where to run it](#where-to-run-it)) — and say "let's work on <hostname>". sdk-config-assistant asks which of these you'll use and shows the matching steps when it hands off. The first time, Claude reads the handoff files and writes `notes.md` with the status of each signal, what was already tried for the escalated ones, and the open questions. It then lists the escalated signals first.

- **One-way for code.** Once you've changed the SDK Config here, it can't go back into `sdk-config-assistant`. You can re-run that skill on the same site later, but that produces a new SDK Config. If you hand off again, it asks before replacing the folder and keeps the old one as a backup.
- **Test mode.** Handed-off SDK Configs arrive in test mode (`fakeSignals: true`), even if sdk-config-assistant had already switched its own copy to production. When you're done, ask Claude to prepare the SDK Config for production. It sets the logging flags, re-verifies the SDK Config, and gives a readiness label.
- **What goes back.** At the end of preparing for production, Claude asks whether to save a summary of what was fixed. If you agree, it writes `sdk-config-coding/<hostname>/coding-result.json` (signal names, change types, trigger attributes and one-sentence reasons, never code) and saves it locally. Send that file to your Acoustic contact, or attach it to a support case, so Acoustic can learn from it. sdk-config-assistant also shows the result the next time you load that site's profile.

---

## Best Practices

- Help Claude by providing exact URLs to test against (product page, cart, checkout, etc). You will save time and tokens by providing as much context as possible. Use **Esc** to break Claude out of a loop if you can see it is stuck.

- Sonnet is usually sufficient. Switch to Opus as required.

- Follow Claude's lead and develop each signal in turn. Review the code it produces for each signal before moving on. If it isn't clear from the output, tell Claude explicitly to test and validate the new code.

- Test manually! Claude can read the console and verify that a signal fires with the expected payload, but you should also walk through the user journey yourself to confirm behaviour end-to-end. Acoustic Signal Validator (see the SDK-config-assistant README) shows each signal's schema result as you walk the journey, alongside the console checks Claude runs.
