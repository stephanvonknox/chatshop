const test = require('node:test');
const assert = require('node:assert/strict');
const { buildAutomatedArticleCandidates } = require('../automated-article-factory');

test('automated article factory yields a deterministic non-duplicate candidate set', () => {
  const candidates = buildAutomatedArticleCandidates();

  assert.equal(candidates.length, 24);
  assert.equal(new Set(candidates.map((candidate) => candidate.topicKey)).size, candidates.length);
  assert.equal(new Set(candidates.map((candidate) => candidate.slug)).size, candidates.length);

  for (const candidate of candidates) {
    assert.ok(candidate.serviceKey);
    assert.ok(candidate.servicePath.startsWith('/services/'));
    assert.ok(candidate.title.length >= 20);
    assert.ok(candidate.excerpt.length >= 110, `${candidate.topicKey} excerpt too short`);
    assert.match(candidate.content, /<h2>.*<\/h2>/i);
    assert.match(candidate.content, /<a href="\/services\//i);
  }
});
