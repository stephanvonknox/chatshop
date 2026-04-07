const test = require('node:test');
const assert = require('node:assert/strict');

const {
  humanizeOnCalendar,
  normalizeSystemdTimestamp,
  parsePropertyBlock,
  parseTimerFile,
} = require('../systemd-schedule');

test('parsePropertyBlock reads systemctl key-value output', () => {
  const parsed = parsePropertyBlock('Unit=test-seo-maintenance.service\nNextElapseUSecRealtime=Mon 2026-03-16 02:35:00 UTC\n');
  assert.deepEqual(parsed, {
    Unit: 'test-seo-maintenance.service',
    NextElapseUSecRealtime: 'Mon 2026-03-16 02:35:00 UTC',
  });
});

test('parseTimerFile extracts OnCalendar rules', () => {
  assert.deepEqual(parseTimerFile('[Timer]\nOnCalendar=*-*-* 02:35:00 UTC\nPersistent=true\n'), {
    onCalendar: '*-*-* 02:35:00 UTC',
  });
});

test('humanizeOnCalendar covers the toolkit timer patterns', () => {
  assert.equal(humanizeOnCalendar('*-*-* 02:35:00 UTC'), 'Daily at 02:35 UTC');
  assert.equal(humanizeOnCalendar('*-*-* *:00/10:00'), 'Every 10 minutes');
  assert.equal(humanizeOnCalendar('Mon *-*-* 04:10:00 UTC'), 'Every Monday at 04:10 UTC');
});

test('normalizeSystemdTimestamp converts valid systemd times', () => {
  assert.equal(normalizeSystemdTimestamp('Mon 2026-03-16 02:35:00 UTC'), '2026-03-16T02:35:00.000Z');
  assert.equal(normalizeSystemdTimestamp('n/a'), null);
});
