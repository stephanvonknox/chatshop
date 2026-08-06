// Smoke test for seo-toolkit/cli.js
// Run as: node --test tests/cli.test.js
// Phase 5: locks the CLI's contract (help, version, unknown command).
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { spawnSync } = require('child_process');

const CLI = path.join(__dirname, '..', 'cli.js');
const NODE = process.execPath;

function runCli(args) {
  return spawnSync(NODE, [CLI, ...args], { encoding: 'utf8' });
}

test('cli.js version prints package version', () => {
  const r = runCli(['version']);
  assert.equal(r.status, 0);
  assert.match(r.stdout, /seo-toolkit-runtime v\d+\.\d+\.\d+/);
});

test('cli.js help lists every command', () => {
  const r = runCli(['help']);
  assert.equal(r.status, 0);
  for (const cmd of ['validate', 'smoke', 'audit:live', 'audit:aeo', 'sync:sitemaps']) {
    assert.match(r.stdout, new RegExp(cmd));
  }
});

test('cli.js unknown command exits non-zero', () => {
  const r = runCli(['this-command-does-not-exist']);
  assert.notEqual(r.status, 0, 'Unknown command must exit non-zero');
  assert.match(r.stderr + r.stdout, /Unknown command|help/);
});

test('cli.js --help behaves like help', () => {
  const r = runCli(['--help']);
  assert.equal(r.status, 0);
  assert.match(r.stdout, /Usage:/);
});
