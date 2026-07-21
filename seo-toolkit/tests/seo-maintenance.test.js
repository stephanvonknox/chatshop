const test = require('node:test');
const assert = require('node:assert/strict');

const { runSeoMaintenance } = require('../run-seo-maintenance');
const { verifyVitalsIngestion } = require('../verify-vitals-ingestion');

test('maintenance continues after a failed step and records a failed run', async () => {
  const updates = [];
  let nextId = 1;
  const queryClient = {
    async query(sql, params = []) {
      const text = String(sql);
      if (/RETURNING id/.test(text)) return { rows: [{ id: nextId++ }] };
      if (/UPDATE seo_maintenance_(runs|steps)/.test(text)) updates.push({ text, params });
      return { rows: [] };
    },
  };
  const invoked = [];
  const result = await runSeoMaintenance({
    queryClient,
    steps: [
      { key: 'first', command: 'node', args: ['first.js'] },
      { key: 'second', command: 'node', args: ['second.js'] },
    ],
    commandRunner: async (_command, args) => {
      invoked.push(args[0]);
      if (args[0] === 'first.js') throw new Error('first failed');
    },
  });

  assert.deepEqual(invoked, ['first.js', 'second.js']);
  assert.equal(result.status, 'failed');
  assert.deepEqual(result.results.map((step) => step.status), ['failed', 'success']);
  assert.ok(updates.some((entry) => entry.params.includes('failed')));
});

test('synthetic vitals probe verifies persistence and marks the sample synthetic', async () => {
  const calls = [];
  const queryClient = {
    async query(sql, params = []) {
      calls.push({ sql: String(sql), params });
      if (/SELECT COUNT/.test(String(sql))) return { rows: [{ count: 1 }] };
      return { rows: [] };
    },
  };
  const result = await verifyVitalsIngestion({ queryClient });
  assert.equal(result.syntheticSamples, 1);
  const insert = calls.find((call) => /INSERT INTO seo_vitals_measurements/.test(call.sql));
  assert.ok(insert);
  assert.match(insert.params.at(-1), /"synthetic":true/);
});
