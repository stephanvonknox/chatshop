const test = require('node:test');
const assert = require('node:assert/strict');
const {
  buildIstPublishTimestamp,
  isRolloutBatchDue,
  resolveRolloutBatchPlannedPublishAt,
} = require('../article-backlog-ops');

test('rollout batch planned publish timestamp falls back to the default IST schedule', () => {
  const batch = {
    status: 'scheduled',
    plannedPublishDate: '2026-03-12',
  };

  assert.equal(resolveRolloutBatchPlannedPublishAt(batch), buildIstPublishTimestamp('2026-03-12'));
});

test('rollout batch due detection respects status and planned publish timestamp', () => {
  const dueBatch = {
    status: 'scheduled',
    plannedPublishAt: '2026-03-12T04:30:00.000Z',
  };
  const futureBatch = {
    status: 'scheduled',
    plannedPublishAt: '2026-03-26T04:30:00.000Z',
  };
  const publishedBatch = {
    status: 'published',
    plannedPublishAt: '2026-03-12T04:30:00.000Z',
  };

  assert.equal(isRolloutBatchDue(dueBatch, '2026-03-12T05:00:00.000Z'), true);
  assert.equal(isRolloutBatchDue(futureBatch, '2026-03-12T05:00:00.000Z'), false);
  assert.equal(isRolloutBatchDue(publishedBatch, '2026-03-12T05:00:00.000Z'), false);
});
