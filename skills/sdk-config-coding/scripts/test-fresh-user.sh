#!/usr/bin/env bash
#
# Simulates a brand-new user on a brand-new machine loading the
# sdk-config-assistant plugin (which carries sdk-config-coding): no
# project artifacts, no dedicated Chrome profile, no setup marker, nothing.
#
# Runs `claude --plugin-dir` under a throwaway $HOME and a throwaway project
# directory, so every path the plugin (or Claude Code itself) resolves off the
# machine — ~/.chrome-acoustic-profile, ~/.zshrc, ~/.claude/sdk-config-coding/,
# the user-scoped MCP registration in ~/.claude.json —
# points at scratch space instead of your real ones. Nothing real is read or
# written; cleanup on exit removes only the scratch space this script created.
#
# Usage: skills/sdk-config-coding/scripts/test-fresh-user.sh [--handoff] [--legacy] [--upgrade] [--keep] [--site]
#
#   --handoff  Seed the throwaway project with a synthetic site handed off from
#              sdk-config-assistant (scripts/fixtures/handoff/shop.example.com),
#              to exercise the "First open of a handed-off site" flow.
#   --legacy   With --handoff: seed it as sites/shop.example.com (the old layout)
#              instead of sdk-config-coding/, to exercise Step 0b's offer to move it.
#   --upgrade  Seed the throwaway $HOME as an existing user set up before the
#              chrome-devtools-mcp plugin: a version 2 marker, the launcher copy and
#              a registered sdk-chrome-devtools server. Exercises Step 0's offer to
#              move (MCP_MOVE_OFFER). Combine with --handoff for a site to work on.
#   --site     Serve the local test site (scripts/fixtures/test-site) on http://localhost:8765
#              and seed sdk-config-coding/localhost/ with its draft, to test how the draft
#              is injected: with-config/ pages for a replace mock, no-config/ pages for the
#              draft loader. Try: "let's work on localhost, test pageView on
#              http://localhost:8765/no-config/a.html". Needs port 8765 free.
#   --keep     Don't delete the sandbox when claude exits. Prints the command to
#              resume it (claude --continue under the same fake $HOME, for flows
#              that need a new session, such as "Move now" after installing the
#              plugin) and the command to clean it up when you're done.
#
# chrome-devtools-mcp's config file is redirected too (XDG_CONFIG_HOME points into
# the throwaway $HOME), so your real ~/.config/cd4a/config.json is never written.
#
# This covers the dedicated-profile first run. To test default-profile mode, or
# switching between modes, re-run /sdk-config-assistant:sdk-config-coding setup
# in a normal session instead — default mode attaches to your real everyday
# Chrome, which a sandboxed $HOME can't fake.

set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# The whole plugin is loaded, so the other sdk-config-assistant skills are
# present too — the same coexistence a real user gets.
PLUGIN_ROOT="$(cd "$SKILL_DIR/../.." && pwd)"

HANDOFF=0
LEGACY=0
UPGRADE=0
KEEP=0
SITE=0
SITE_PORT=8765
for arg in "$@"; do
  case "$arg" in
    --handoff) HANDOFF=1 ;;
    --legacy) LEGACY=1 ;;
    --upgrade) UPGRADE=1 ;;
    --keep) KEEP=1 ;;
    --site) SITE=1 ;;
    *) echo "Unknown option: $arg" >&2; echo "Usage: $0 [--handoff] [--legacy] [--upgrade] [--keep] [--site]" >&2; exit 1 ;;
  esac
done

# Claude Code keeps its login in the macOS login keychain, which it finds through
# $HOME. Under the throwaway $HOME there is no keychain, so /login fails with
# "Keychain Not Found" (and that dialog's "Reset To Defaults" is not something to
# click). Sign the sandbox in with a token in the environment instead.
if [ "$(uname)" = "Darwin" ] && [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ] && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  cat >&2 <<'MSG'
The sandbox can't log in through the keychain (it has its own $HOME), so it needs a token in the environment.

1. In your normal shell, create a long-lived token (opens the browser; needs a Claude subscription):
     claude setup-token
2. Put it in this shell without it landing in your shell history (paste, then Return):
     read -rs CLAUDE_CODE_OAUTH_TOKEN && export CLAUDE_CODE_OAUTH_TOKEN
3. Re-run this script from the same shell.
MSG
  exit 1
fi

PORT_PID="$(lsof -nP -iTCP:9222 -sTCP:LISTEN -t 2>/dev/null | head -n 1 || true)"
if [ -n "$PORT_PID" ]; then
  PORT_CMD="$(ps -ww -p "$PORT_PID" -o command= 2>/dev/null || true)"
  echo "Port 9222 is already in use (the fresh-user session needs it for its own Chrome)." >&2
  case "$PORT_CMD" in
    *.chrome-acoustic-profile*)
      echo "It's your real dedicated Chrome profile — quit that Chrome window, then re-run this script." >&2 ;;
    *"Google Chrome"*--remote-debugging-port*)
      echo "It's a Chrome started with --remote-debugging-port — quit it, then re-run this script:" >&2
      echo "  $PORT_CMD" >&2 ;;
    *"Google Chrome"*)
      echo "It's your everyday Chrome with remote debugging on (the plugin's default-profile mode)." >&2
      echo "Turn it off at chrome://inspect/#remote-debugging, then re-run this script." >&2 ;;
    *)
      echo "Owner: ${PORT_CMD:-unknown} — quit it, then re-run this script." >&2 ;;
  esac
  exit 1
fi

if [ "$SITE" -eq 1 ] && lsof -nP -iTCP:$SITE_PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
  echo "Port $SITE_PORT is already in use, and --site serves the test site there. Stop whatever is on it and re-run:" >&2
  ps -ww -p "$(lsof -nP -iTCP:$SITE_PORT -sTCP:LISTEN -t | head -n 1)" -o command= >&2 || true
  exit 1
fi

FAKE_HOME="$(mktemp -d /tmp/sdk-test-home.XXXXXX)"
FAKE_PROJECT="$(mktemp -d /tmp/sdk-test-project.XXXXXX)"

SITE_PID=""
SITE_DIR="$SKILL_DIR/scripts/fixtures/test-site"

cleanup() {
  echo
  [ -n "$SITE_PID" ] && kill "$SITE_PID" 2>/dev/null || true
  if [ "$KEEP" -eq 1 ]; then
    # The sandbox's Chrome (if any) is left running too: a resumed session
    # attaches to it on port 9222.
    echo "Sandbox kept (--keep). Ignore Claude's own \"claude --resume <id>\" line above: it only works with the sandbox's \$HOME."
    echo "To start a new session in the sandbox (picks up plugins and MCP servers installed in the last one), from this shell:"
    echo "  cd '$FAKE_PROJECT' && HOME='$FAKE_HOME' XDG_CONFIG_HOME='$FAKE_HOME/.config' claude --plugin-dir '$PLUGIN_ROOT' --continue"
    echo "From any other shell (a new tab, or after restarting Claude Desktop), set the token in the same command, then paste it and press Return:"
    echo "  read -rs CLAUDE_CODE_OAUTH_TOKEN && export CLAUDE_CODE_OAUTH_TOKEN && cd '$FAKE_PROJECT' && HOME='$FAKE_HOME' XDG_CONFIG_HOME='$FAKE_HOME/.config' claude --plugin-dir '$PLUGIN_ROOT' --continue"
    if [ "$SITE" -eq 1 ]; then
      echo "The test site has stopped. Start it again first, in another tab:"
      echo "  python3 -I '$SITE_DIR/serve.py' $SITE_PORT"
    fi
    echo "To clean it up when you're done:"
    echo "  pkill -f '$FAKE_HOME/.chrome-acoustic-profile'; rm -rf '$FAKE_HOME' '$FAKE_PROJECT'"
    return
  fi
  echo "Cleaning up fresh-user test sandbox..."
  pkill -f "$FAKE_HOME/.chrome-acoustic-profile" 2>/dev/null || true
  rm -rf "$FAKE_HOME" "$FAKE_PROJECT"
}
trap cleanup EXIT

if [ "$HANDOFF" -eq 1 ]; then
  SITES_DIR="sdk-config-coding"
  [ "$LEGACY" -eq 1 ] && SITES_DIR="sites"
  mkdir -p "$FAKE_PROJECT/$SITES_DIR"
  cp -R "$SKILL_DIR/scripts/fixtures/handoff/shop.example.com" "$FAKE_PROJECT/$SITES_DIR/"
fi

if [ "$SITE" -eq 1 ]; then
  mkdir -p "$FAKE_PROJECT/sdk-config-coding/localhost"
  cp "$SITE_DIR/sdk-config.js" "$FAKE_PROJECT/sdk-config-coding/localhost/sdk-config.js"
  python3 -I "$SITE_DIR/serve.py" "$SITE_PORT" > "$FAKE_HOME/test-site.log" 2>&1 &
  SITE_PID=$!
  for _ in $(seq 1 40); do
    curl -s -o /dev/null "http://localhost:$SITE_PORT/" && break
    perl -e 'select(undef, undef, undef, 0.25)'
  done
  curl -s -o /dev/null "http://localhost:$SITE_PORT/" || { echo "The test site didn't start; see $FAKE_HOME/test-site.log" >&2; exit 1; }
fi

if [ "$UPGRADE" -eq 1 ]; then
  # What setup left on a machine before the chrome-devtools-mcp plugin route.
  STATE_DIR="$FAKE_HOME/.claude/sdk-config-coding"
  mkdir -p "$STATE_DIR"
  cp "$SKILL_DIR/bin/chrome-devtools-mcp.sh" "$STATE_DIR/" && chmod +x "$STATE_DIR/chrome-devtools-mcp.sh"
  cat > "$STATE_DIR/setup-state.json" <<EOF
{
  "version": 2,
  "chromeMode": "dedicated",
  "chromeProfile": "done",
  "mcp": "done",
  "launchAlias": "skipped",
  "tampermonkey": "skipped",
  "completedAt": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
EOF
  mkdir -p "$FAKE_HOME/.chrome-acoustic-profile"
  cat > "$FAKE_HOME/.claude.json" <<EOF
{
  "mcpServers": {
    "sdk-chrome-devtools": {
      "type": "stdio",
      "command": "$STATE_DIR/chrome-devtools-mcp.sh",
      "args": [],
      "env": {}
    }
  }
}
EOF
fi

echo "Fresh-user test sandbox:"
echo "  fake \$HOME = $FAKE_HOME"
echo "  fake project dir = $FAKE_PROJECT"
echo "  plugin loaded from = $PLUGIN_ROOT"
if [ "$HANDOFF" -eq 1 ]; then
  echo "  seeded handoff site = $SITES_DIR/shop.example.com (try: \"let's work on shop.example.com\")"
fi
if [ "$UPGRADE" -eq 1 ]; then
  echo "  seeded existing setup = version 2 marker + registered sdk-chrome-devtools (expect MCP_MOVE_OFFER)"
fi
if [ "$SITE" -eq 1 ]; then
  echo "  test site = http://localhost:$SITE_PORT/ (with-config/, no-config/), draft in sdk-config-coding/localhost/"
  echo "  test site log = $FAKE_HOME/test-site.log (a mocked request never appears there)"
fi
if [ "$KEEP" -eq 1 ]; then
  echo "  --keep = the sandbox survives exit; the resume and cleanup commands print when claude exits"
fi
echo
echo "Expect a trust prompt once (and onboarding screens): this session has no config yet, same as a real new machine."
echo "It signs in with CLAUDE_CODE_OAUTH_TOKEN / ANTHROPIC_API_KEY from your shell, so don't run /login in it."
echo "Chrome here uses a new, empty profile under the fake \$HOME (never your real ~/.chrome-acoustic-profile)."
echo "Each time it starts, macOS says \"A keychain cannot be found to store 'Chrome'\": click Cancel, never Reset To Defaults."
echo

cd "$FAKE_PROJECT"
HOME="$FAKE_HOME" XDG_CONFIG_HOME="$FAKE_HOME/.config" claude --plugin-dir "$PLUGIN_ROOT"
