const test = require('node:test');
const assert = require('node:assert/strict');
const { buildArticleRolloutPlan, buildIstPublishTimestamp } = require('../article-backlog-ops');

test('article rollout plan respects pilot, phase1, phase2, and phase3 pacing', () => {
  const batches = buildArticleRolloutPlan(10000, '2026-03-12');

  assert.equal(batches[0].phase, 'pilot');
  assert.equal(batches[0].pageCount, 100);
  assert.equal(batches[0].plannedPublishDate, '2026-03-12');
  assert.equal(batches[0].plannedPublishAt, '2026-03-12T04:30:00.000Z');

  assert.equal(batches[1].phase, 'phase1');
  assert.equal(batches[1].pageCount, 300);
  assert.equal(batches[1].plannedPublishDate, '2026-03-26');

  const phase1Total = batches.filter((batch) => batch.phase === 'phase1').reduce((sum, batch) => sum + batch.pageCount, 0);
  const phase2Total = batches.filter((batch) => batch.phase === 'phase2').reduce((sum, batch) => sum + batch.pageCount, 0);
  const phase3Total = batches.filter((batch) => batch.phase === 'phase3').reduce((sum, batch) => sum + batch.pageCount, 0);

  assert.equal(phase1Total, 1200);
  assert.equal(phase2Total, 3600);
  assert.equal(phase3Total, 5100);
  assert.equal(batches.at(-1).plannedPublishDate, '2026-06-06');
});

test('IST publish timestamp maps to 10:00 AM India time', () => {
  assert.equal(buildIstPublishTimestamp('2026-03-12'), '2026-03-12T04:30:00.000Z');
});
