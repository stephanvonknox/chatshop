const test = require('node:test');
const assert = require('node:assert/strict');

const {
  buildCandidateDiversityKey,
  buildArticleImageQueries,
  normalizeStoredImageMetadata,
  pickBestOpenverseCandidate,
  scoreOpenverseCandidate,
} = require('../article-image-governance');

test('article image query builder creates relevant business-photo search terms', () => {
  const context = buildArticleImageQueries({
    title: 'GST Control Checklist for Fast-Growing Teams',
    excerpt: 'A practical GST checklist covering reconciliations, invoice support, and notice-readiness steps.',
    category: 'gst',
  });

  assert.match(context.altSeed, /tax|business|documents/i);
  assert.ok(context.queries.length >= 3);
  assert.ok(context.queries.some((query) => /tax documents office/i.test(query)));
  assert.ok(context.profileKeywords.includes('invoice'));
});

test('openverse scoring prefers relevant hd office imagery over irrelevant historical photos', () => {
  const context = buildArticleImageQueries({
    title: 'Tax Filing Checklist for Small Businesses',
    excerpt: 'Steps teams should follow before filing tax documents and preparing invoice records.',
    category: 'tax',
  });

  const relevantCandidate = {
    id: 'relevant-1',
    title: 'Tax document and calculator on office desk',
    tags: [{ name: 'tax filing' }, { name: 'office desk' }, { name: 'accounting' }],
    width: 4000,
    height: 2667,
    url: 'https://cdn.stocksnap.io/img-thumbs/960w/relevant-1.jpg',
    foreign_landing_url: 'https://stocksnap.io/photo/tax-documents-RELEVANT1',
    provider: 'stocksnap',
    license: 'cc0',
    mature: false,
    category: 'photograph',
    fields_matched: ['title', 'tags.name'],
  };
  const irrelevantCandidate = {
    id: 'irrelevant-1',
    title: 'President signing tax bill',
    tags: [{ name: 'history' }, { name: 'president' }],
    width: 4200,
    height: 2800,
    provider: 'rawpixel',
    license: 'cc0',
    mature: false,
    fields_matched: ['title'],
  };

  const relevantScore = scoreOpenverseCandidate(relevantCandidate, context, 'tax documents office');
  const irrelevantScore = scoreOpenverseCandidate(irrelevantCandidate, context, 'tax documents office');
  const winner = pickBestOpenverseCandidate([irrelevantCandidate, relevantCandidate], context, 'tax documents office');

  assert.equal(relevantScore.eligible, true);
  assert.equal(irrelevantScore.eligible, false);
  assert.equal(winner.candidate.id, 'relevant-1');
  assert.ok(relevantScore.total > irrelevantScore.total);
});

test('stored image metadata normalizer rejects non-object payloads', () => {
  assert.deepEqual(normalizeStoredImageMetadata(null), {});
  assert.deepEqual(normalizeStoredImageMetadata('bad'), {});
  const normalized = normalizeStoredImageMetadata({ kind: 'sourced', provider: 'rawpixel' });
  assert.equal(normalized.kind, 'sourced');
  assert.equal(normalized.provider, 'rawpixel');
    assert.equal(normalized.sourceTitle, '');
  assert.equal(normalized.alt, '');
});

test('candidate picking penalizes already-overused sources so fresh relevant images win', () => {
  const context = buildArticleImageQueries({
    title: 'Audit Checklist for Startup Finance Teams',
    excerpt: 'A practical checklist for review meetings, controls, finance workflows, and compliance documents.',
    category: 'audit',
  });

  const overusedCandidate = {
    id: 'used-1',
    title: 'Team Meeting',
    tags: [{ name: 'team meeting' }, { name: 'office' }, { name: 'business' }],
    width: 5472,
    height: 3648,
    url: 'https://cdn.stocksnap.io/img-thumbs/960w/used-1.jpg',
    foreign_landing_url: 'https://stocksnap.io/photo/team-meeting-USED1',
    provider: 'stocksnap',
    license: 'cc0',
    mature: false,
    category: 'photograph',
    fields_matched: ['title', 'tags.name'],
  };
  const freshCandidate = {
    id: 'fresh-1',
    title: 'Business checklist paperwork',
    tags: [{ name: 'business' }, { name: 'checklist' }, { name: 'paperwork' }, { name: 'office' }],
    width: 4232,
    height: 2817,
    url: 'https://cdn.stocksnap.io/img-thumbs/960w/fresh-1.jpg',
    foreign_landing_url: 'https://stocksnap.io/photo/business-checklist-FRESH1',
    provider: 'stocksnap',
    license: 'cc0',
    mature: false,
    category: 'photograph',
    fields_matched: ['title', 'tags.name'],
  };

  const winner = pickBestOpenverseCandidate(
    [overusedCandidate, freshCandidate],
    context,
    'business checklist paperwork',
    {
      sourceUseCounts: new Map([[buildCandidateDiversityKey(overusedCandidate), 8]]),
      familyUseCounts: new Map(),
    }
  );

  assert.equal(winner.candidate.id, 'fresh-1');
});
