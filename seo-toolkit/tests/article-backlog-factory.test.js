const test = require('node:test');
const assert = require('node:assert/strict');
const { buildArticleBacklogCandidates } = require('../article-backlog-factory');

test('article backlog factory yields 10,000 unique draft candidates with controlled rollout phases', () => {
  const candidates = buildArticleBacklogCandidates(10000);

  assert.equal(candidates.length, 10000);
  assert.equal(new Set(candidates.map((candidate) => candidate.backlogKey)).size, candidates.length);
  assert.equal(new Set(candidates.map((candidate) => candidate.slug)).size, candidates.length);

  for (const candidate of candidates.slice(0, 250)) {
    assert.equal(candidate.contentType, 'blog_article');
    assert.equal(candidate.reviewRequired, true);
    assert.equal(candidate.reviewStatus, 'pending');
    assert.equal(candidate.publishStatus, 'draft');
    assert.match(candidate.title, /: /);
    assert.ok(candidate.wordCount >= 250, `${candidate.backlogKey} word count too low`);
    assert.ok(candidate.qualityScore >= 80, `${candidate.backlogKey} quality score too low`);
    assert.ok(Array.isArray(candidate.metadata.pillarPages));
    assert.ok(Array.isArray(candidate.metadata.citations));
  }

  assert.equal(candidates[0].rolloutPhase, 'pilot');
  assert.equal(candidates[199].rolloutPhase, 'pilot');
  assert.equal(candidates[200].rolloutPhase, 'phase1');
  assert.equal(candidates[1499].rolloutPhase, 'phase1');
  assert.equal(candidates[1500].rolloutPhase, 'phase2');
});
