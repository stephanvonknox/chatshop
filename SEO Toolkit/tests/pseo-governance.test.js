const test = require('node:test');
const assert = require('node:assert/strict');

const { BRAND_NAME, PRIMARY_LOCATION_SLUG } = require('../tenant-config');
const { taxonomy, CONTENT_TYPE_MATRIX, TWO_QUESTION_TEST } = require('../pseo-config');
const { buildPageInventory } = require('../programmatic-seo');

test('taxonomy entries satisfy the required niche research contract', () => {
  assert.ok(taxonomy.length >= 6);

  for (const entry of taxonomy) {
    assert.ok(entry.slug);
    assert.ok(entry.display_name);
    assert.ok(entry.parent_category);
    assert.equal(entry.pain_points.length, 5);
    assert.ok(entry.subtopics.length >= 8);
    assert.ok(entry.vocabulary.length >= 10);
    assert.ok(entry.example_tools.length >= 3);
    assert.ok(entry.citations.length >= 2);
    assert.equal(typeof entry.regulatory_considerations.ymyl, 'boolean');
  }
});

test('content type matrix encodes the two-question-test operating model', () => {
  assert.equal(TWO_QUESTION_TEST.length, 2);
  const ids = new Set(CONTENT_TYPE_MATRIX.map((entry) => entry.content_type));
  assert.equal(ids.size, CONTENT_TYPE_MATRIX.length);
  for (const entry of CONTENT_TYPE_MATRIX) {
    assert.equal(entry.passes_2q_test, true);
    assert.ok(entry.required_schema_markup.length >= 1);
    assert.ok(entry.min_internal_links >= 2);
  }
});

test('local intent pages are mapped onto real niche taxonomy buckets', () => {
  const page = buildPageInventory().find((candidate) => candidate.pageFamily === 'local_service');
  assert.ok(page);
  assert.equal(page.taxonomyEntry.slug, page.nicheSlug);
  assert.match(page.document.seo.title, new RegExp(BRAND_NAME.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  assert.equal(page.reviewRequired, false);
  assert.equal(page.reviewStatus, 'not_required');
  assert.equal(page.reviewRoute, 'autonomous_policy');
});
