#!/usr/bin/env node
// sdk-config-coding: checks and configures the Chrome DevTools MCP connection.
//
// The skill drives Chrome through the server of the Chrome DevTools team's
// chrome-devtools-mcp plugin (marketplace repo ChromeDevTools/chrome-devtools-mcp).
// That plugin passes chrome-devtools-mcp no flags (1.0.x runs
// `npx chrome-devtools-mcp@latest`, 1.15.0 `npx --prefix ${CLAUDE_PLUGIN_DATA}
// chrome-devtools-mcp@1.15.0`, where --prefix is npx's own), so the
// connection (browserUrl or autoConnect) and the network-mock tools are set in
// chrome-devtools-mcp's own config file instead: $XDG_CONFIG_HOME/cd4a/config.json
// (when XDG_CONFIG_HOME is an absolute path), else ~/.config/cd4a/config.json.
// Command-line flags win over that file, which is why `status` reports any flags
// the plugin passes.
//
// The older way, still supported, is this skill's own user-scoped server
// `sdk-chrome-devtools` (bin/chrome-devtools-mcp.sh), which passes the flags itself.
//
// Usage:
//   node devtools_mcp.mjs status [--mode dedicated|default]
//   node devtools_mcp.mjs write-config [--mode dedicated|default] [--dry-run]
//   node devtools_mcp.mjs set-marker key=value [key=value ...]
//
// --mode defaults to the marker's chromeMode (dedicated when unset). Output is
// one TOKEN or TOKEN=value per line, for the setup walkthrough to branch on.
// Only Node's standard library is used; Node is needed for npx anyway.

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const HOME = os.homedir();
const MARKER = path.join(HOME, '.claude', 'sdk-config-coding', 'setup-state.json');
const CLAUDE_JSON = path.join(HOME, '.claude.json');
const LEGACY_SERVER = 'sdk-chrome-devtools';
const PLUGIN_NAME = 'chrome-devtools-mcp';
const PLUGIN_REPO = 'ChromeDevTools/chrome-devtools-mcp';
const DEFAULT_MARKETPLACE = 'chrome-devtools-plugins';
const BROWSER_URL = 'http://127.0.0.1:9222';
// Keys that choose how chrome-devtools-mcp reaches Chrome. Only one may be set.
const CONNECTION_KEYS = ['browserUrl', 'autoConnect', 'wsEndpoint', 'wsHeaders'];

function readJson(file) {
  if (!fs.existsSync(file)) return { exists: false };
  try {
    const text = fs.readFileSync(file, 'utf8').replace(/^﻿/, '');
    const value = JSON.parse(text);
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
      return { exists: true, error: 'not a JSON object' };
    }
    return { exists: true, value };
  } catch (err) {
    return { exists: true, error: err.message };
  }
}

function writeJson(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, JSON.stringify(value, null, 2) + '\n');
}

function configPath() {
  const xdg = process.env.XDG_CONFIG_HOME;
  if (xdg && path.isAbsolute(xdg)) return path.join(xdg, 'cd4a', 'config.json');
  return path.join(HOME, '.config', 'cd4a', 'config.json');
}

// chrome-devtools-mcp reads `$PLUGIN_DATA/cd4a.config.json` before the global file
// (ConfigLocator in 1.15.0). Claude Code gives a plugin's server CLAUDE_PLUGIN_DATA, not
// PLUGIN_DATA, so that file shouldn't apply here, but if one exists in the plugin's data
// folder (or in $PLUGIN_DATA), report it rather than call the global file the whole story.
function pluginDataConfigs() {
  const found = [];
  const add = (dir) => {
    const file = path.join(dir, 'cd4a.config.json');
    if (fs.existsSync(file) && !found.includes(file)) found.push(file);
  };
  if (process.env.PLUGIN_DATA) add(process.env.PLUGIN_DATA);
  const dataRoot = path.join(process.env.CLAUDE_CONFIG_DIR || path.join(HOME, '.claude'), 'plugins', 'data');
  try {
    for (const name of fs.readdirSync(dataRoot)) {
      if (name.startsWith(`${PLUGIN_NAME}-`)) add(path.join(dataRoot, name));
    }
  } catch {
    // No plugin data folder yet.
  }
  return found;
}

function onPath(name) {
  for (const dir of (process.env.PATH || '').split(path.delimiter)) {
    if (!dir) continue;
    const candidate = path.join(dir, name);
    try {
      fs.accessSync(candidate, fs.constants.X_OK);
      return candidate;
    } catch {
      // not here
    }
  }
  return null;
}

// The `claude` command isn't always on PATH: Claude Desktop users may never have
// installed it. The binary running this session (CLAUDE_CODE_EXECPATH) works too.
function findCli() {
  const fromPath = onPath('claude');
  if (fromPath) return fromPath;
  const exec = process.env.CLAUDE_CODE_EXECPATH;
  if (exec) {
    try {
      fs.accessSync(exec, fs.constants.X_OK);
      return exec;
    } catch {
      // not executable
    }
  }
  return null;
}

function cliJson(cli, args) {
  try {
    const out = execFileSync(cli, args, {
      encoding: 'utf8',
      timeout: 60000,
      stdio: ['ignore', 'pipe', 'ignore'],
    });
    return JSON.parse(out);
  } catch {
    return null;
  }
}

function markerMode(marker) {
  return marker?.chromeMode === 'default' ? 'default' : 'dedicated';
}

// Which DevTools server the skill uses, as the marker records it. A marker from
// before version 3 has no mcpServer: with mcp done, that was sdk-chrome-devtools.
function markerServer(marker) {
  if (!marker) return 'none';
  if (marker.mcpServer === 'plugin' || marker.mcpServer === LEGACY_SERVER) return marker.mcpServer;
  return marker.mcp === 'done' ? LEGACY_SERVER : 'none';
}

function parseArgs(argv) {
  const opts = { mode: null, dryRun: false, rest: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--mode') opts.mode = argv[++i];
    else if (a.startsWith('--mode=')) opts.mode = a.slice('--mode='.length);
    else if (a === '--dry-run') opts.dryRun = true;
    else opts.rest.push(a);
  }
  if (opts.mode && opts.mode !== 'dedicated' && opts.mode !== 'default') {
    console.error(`Unknown mode: ${opts.mode} (expected dedicated or default)`);
    process.exit(2);
  }
  return opts;
}

function wantedConfig(current, mode) {
  const next = { ...current };
  for (const key of CONNECTION_KEYS) delete next[key];
  if (mode === 'dedicated') next.browserUrl = BROWSER_URL;
  else next.autoConnect = true;
  next.categoryNetworkMocks = true;
  return next;
}

// Key order doesn't matter: compare the same keys and values.
function sameJson(a, b) {
  const keys = Object.keys(a).sort();
  if (JSON.stringify(keys) !== JSON.stringify(Object.keys(b).sort())) return false;
  return keys.every((k) => JSON.stringify(a[k]) === JSON.stringify(b[k]));
}

function configMatches(config, mode) {
  if (config.categoryNetworkMocks !== true) return false;
  const set = CONNECTION_KEYS.filter((k) => config[k] !== undefined);
  if (mode === 'dedicated') return set.length === 1 && config.browserUrl === BROWSER_URL;
  return set.length === 1 && config.autoConnect === true;
}

function status(opts) {
  const markerRead = readJson(MARKER);
  const marker = markerRead.value ?? null;
  const mode = opts.mode ?? markerMode(marker);
  console.log(`MODE=${mode}`);
  console.log(`MARKER_SERVER=${markerServer(marker)}`);

  console.log(onPath('npx') ? 'NPX_OK' : 'NPX_MISSING');

  const cli = findCli();
  console.log(cli ? `CLI=${cli}` : 'NO_CLI');

  if (cli) {
    const markets = cliJson(cli, ['plugin', 'marketplace', 'list', '--json']);
    const market = Array.isArray(markets)
      ? markets.find((m) => (m.repo || '').toLowerCase() === PLUGIN_REPO.toLowerCase())
      : null;
    console.log(market ? `MARKETPLACE=${market.name}` : 'MARKETPLACE_MISSING');

    const plugins = cliJson(cli, ['plugin', 'list', '--json']);
    const list = Array.isArray(plugins) ? plugins : plugins?.plugins;
    if (!Array.isArray(list)) {
      console.log('PLUGIN_UNKNOWN');
    } else {
      const plugin = list.find((p) => (p.id || '').startsWith(`${PLUGIN_NAME}@`));
      if (!plugin) {
        console.log('PLUGIN_MISSING');
        console.log(`PLUGIN_ID=${PLUGIN_NAME}@${market?.name ?? DEFAULT_MARKETPLACE}`);
      } else {
        console.log(plugin.enabled ? 'PLUGIN_ENABLED' : 'PLUGIN_DISABLED');
        console.log(`PLUGIN_ID=${plugin.id}`);
        if (plugin.scope) console.log(`PLUGIN_SCOPE=${plugin.scope}`);
        const servers = plugin.mcpServers || {};
        const server = servers['chrome-devtools'] ?? Object.values(servers)[0];
        if (!server) {
          console.log('PLUGIN_NO_SERVER');
        } else {
          // Only arguments after the package spec reach chrome-devtools-mcp. The ones
          // before it belong to npx: plugin 1.15.0 runs
          // `npx --prefix ${CLAUDE_PLUGIN_DATA} chrome-devtools-mcp@1.15.0`.
          const args = (server.args || []).map(String);
          const pkg = args.findIndex((a) => /(^|\/)chrome-devtools-mcp(@\S*)?$/.test(a));
          const flags = args.slice(pkg + 1).filter((a) => a.startsWith('-'));
          console.log(flags.length ? `PLUGIN_FLAGS=${flags.join(' ')}` : 'PLUGIN_FLAGS_NONE');
        }
      }
    }
  } else {
    console.log('PLUGIN_UNKNOWN');
  }

  const file = configPath();
  console.log(`CONFIG_PATH=${file}`);
  const config = readJson(file);
  if (!config.exists) console.log('CONFIG_MISSING');
  else if (config.error) console.log(`CONFIG_INVALID=${config.error}`);
  else if (configMatches(config.value, mode)) console.log('CONFIG_OK');
  else console.log(`CONFIG_DIFFERENT=${JSON.stringify(config.value)}`);
  for (const other of pluginDataConfigs()) console.log(`PLUGIN_DATA_CONFIG=${other}`);

  const claudeJson = readJson(CLAUDE_JSON);
  const registered = Boolean(claudeJson.value?.mcpServers?.[LEGACY_SERVER]);
  console.log(registered ? 'LEGACY_REGISTERED' : 'LEGACY_MISSING');
}

function writeConfig(opts) {
  const marker = readJson(MARKER).value ?? null;
  const mode = opts.mode ?? markerMode(marker);
  const file = configPath();
  const current = readJson(file);
  if (current.error) {
    console.log(`CONFIG_INVALID=${current.error}`);
    console.log(`CONFIG_PATH=${file}`);
    process.exit(1);
  }
  const before = current.value ?? {};
  const next = wantedConfig(before, mode);
  console.log(`CONFIG_PATH=${file}`);
  if (current.exists && sameJson(before, next)) {
    console.log('CONFIG_UNCHANGED');
    return;
  }
  if (opts.dryRun) {
    console.log(`CONFIG_WOULD_WRITE=${JSON.stringify(next)}`);
    return;
  }
  if (current.exists) {
    const backup = `${file}.bak-sdk-config-coding`;
    if (!fs.existsSync(backup)) {
      fs.copyFileSync(file, backup);
      console.log(`CONFIG_BACKUP=${backup}`);
    }
  }
  writeJson(file, next);
  console.log(`CONFIG_WRITTEN=${JSON.stringify(next)}`);
}

function setMarker(opts) {
  if (!opts.rest.length) {
    console.error('set-marker needs at least one key=value');
    process.exit(2);
  }
  const current = readJson(MARKER);
  if (current.error) {
    console.log(`MARKER_INVALID=${current.error}`);
    process.exit(1);
  }
  const marker = current.value ?? {};
  for (const pair of opts.rest) {
    const eq = pair.indexOf('=');
    if (eq < 1) {
      console.error(`Not key=value: ${pair}`);
      process.exit(2);
    }
    const key = pair.slice(0, eq);
    const raw = pair.slice(eq + 1);
    if (raw === '') delete marker[key];
    else marker[key] = /^\d+$/.test(raw) ? Number(raw) : raw;
  }
  writeJson(MARKER, marker);
  console.log(`MARKER=${JSON.stringify(marker)}`);
}

const [command, ...rest] = process.argv.slice(2);
const opts = parseArgs(rest);
if (command === 'status') status(opts);
else if (command === 'write-config') writeConfig(opts);
else if (command === 'set-marker') setMarker(opts);
else {
  console.error('Usage: devtools_mcp.mjs status|write-config|set-marker [--mode dedicated|default] [--dry-run] [key=value ...]');
  process.exit(2);
}
