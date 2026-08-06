#!/usr/bin/env node
/**
 * SEO Toolkit single-binary CLI.
 *
 * Phase 5 deliverable: instead of remembering 30+ ``node xxx.js``
 * commands (or scrolling through 30 ``npm run`` aliases), use:
 *
 *   node cli.js <command> [<args>]
 *
 * Where ``<command>`` maps to one of the well-known scripts. Unknown
 * commands are passed through to ``systemd-schedule.js`` style scripts
 * via a best-effort match. Adding new scripts here is a one-liner.
 *
 * Status legend comes from ``SCRIPTS_MANIFEST.md``: this binary is
 * intentionally read-only with respect to that manifest so a typo here
 * never becomes a typo in the doc.
 *
 * Run ``node cli.js help`` to list all commands.
 */
'use strict';

const path = require('path');
const { spawn } = require('child_process');

// Each entry: command name -> [script filename, brief description].
const COMMANDS = {
  'help':    ['print-help.js', 'Print this help'],
  'version': ['print-version.js', 'Print the SEO Toolkit version'],
  'validate': ['validate-seo.js', 'Static SEO validator (recommended; safe for cron)'],
  'smoke':   ['smoke-seo.js', 'Quick smoke check on a few URLs (safe for cron)'],
  'audit:live': ['live-seo-audit.js', 'Full-page live SEO audit (safe for cron)'],
  'audit:aeo': ['aeo-audit.js', 'AEO audit (safe for cron)'],
  'audit:geo': ['geo-audit.js', 'Geo / locale audit (safe for cron)'],
  'audit:pagespeed': ['audit-pagespeed.js', 'Calls PageSpeed Insights API (DEV-ONLY -- rate-limited)'],
  'sync:sitemaps': ['ping-sitemaps.js', 'Pings search engines (safe for cron)'],
  'sync:article-images': ['sync-article-images.js', 'Reconciles article images (DEV-ONLY -- writes)'],
  'sync:search-console': ['sync-search-console.js', 'Pulls GSC data (DEV-ONLY -- needs OAuth)'],
  'scorecard:images': ['print-image-scorecard.js', 'Print-only report (safe for cron)'],
  'maintain': ['run-seo-maintenance.js', 'Top-level maintenance driver (DEV-ONLY -- writes)'],
  'preflight': ['preflight.js', 'Pre-deploy guard, may write logs (DEV-ONLY)'],
  'render:systemd': ['render-systemd-units.js', 'Writes systemd .service / .timer (DEV-ONLY)'],
  'generate:auto-articles': ['auto-generate-articles.js', 'Generate draft articles (DEV-ONLY)'],
  'publish:article-backlog': ['publish-article-backlog-batch.js', 'Publish from backlog (DEV-ONLY)'],
  'autopublish:article-backlog': ['auto-publish-article-backlog.js', 'Auto-publish backlog (DEV-ONLY)'],
  'schedule:article-backlog': ['schedule-article-backlog-rollout.js', 'Time-windowed rollout (DEV-ONLY)'],
  'sync:host-blog': ['sync-host-blog.js', 'Pulls blog content (DEV-ONLY -- writes)'],
  'import:nginx-seo-log': ['import-nginx-seo-log.js', 'Ingest nginx logs (safe for cron)'],
  'verify:vitals': ['verify-vitals-ingestion.js', 'Smoke check vitals ingestion'],
  'verify:portable': ['verify-portability.js', 'Smoke check toolkit portability'],
};

function printHelp() {
  const lines = [
    'SEO Toolkit CLI -- single binary over seo-toolkit/*.js',
    '',
    'Usage:  node cli.js <command> [<args>]',
    '',
    'Commands:',
  ];
  const pad = Math.max(...Object.keys(COMMANDS).map((k) => k.length));
  for (const [name, [script, desc]] of Object.entries(COMMANDS)) {
    lines.push('  ' + name.padEnd(pad + 2) + desc + ' (' + script + ')');
  }
  lines.push('');
  lines.push('See seo-toolkit/SCRIPTS_MANIFEST.md for the full prod-safety table.');
  console.log(lines.join('\n'));
}

function main(argv) {
  const cmd = argv[2];
  if (!cmd || cmd === 'help' || cmd === '-h' || cmd === '--help') {
    printHelp();
    return 0;
  }

  if (cmd === 'version' || cmd === '--version' || cmd === '-v') {
    const pkg = require(path.join(__dirname, 'package.json'));
    console.log(pkg.name + ' v' + pkg.version);
    return 0;
  }

  const entry = COMMANDS[cmd];
  if (!entry) {
    console.error('Unknown command: ' + cmd);
    console.error('Run `node cli.js help` for the list.');
    return 64; // EX_USAGE
  }

  const script = entry[0];
  const scriptPath = path.join(__dirname, script);
  // Pass the rest of argv through as if it had been run directly:
  //   node cli.js validate --foo   ===   node validate-seo.js --foo
  const args = [scriptPath, ...argv.slice(3)];
  const result = spawn.sync(process.execPath, args, { stdio: 'inherit' });
  return result.status == null ? 1 : result.status;
}

process.exit(main(process.argv));
