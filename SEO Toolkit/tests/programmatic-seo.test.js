const test = require('node:test');
const assert = require('node:assert/strict');
const { buildPageInventory } = require('../programmatic-seo');

test('programmatic inventory matches v1 page cap and eligibility rules', () => {
  const pages = buildPageInventory();
  const indexable = pages.filter((page) => page.publishStatus === 'indexed');

  assert.equal(indexable.length, 22);
  for (const page of indexable) {
    assert.ok(page.canonicalPath.startsWith('/services/') || page.canonicalPath.startsWith('/locations/'));
    assert.ok(page.moduleCount >= 6, `${page.canonicalPath} should have at least 6 content modules`);
    assert.ok(page.uniquenessScore >= 0.4, `${page.canonicalPath} uniqueness score too low`);
    assert.ok(page.qualityScore >= 70, `${page.canonicalPath} quality score too low`);
    assert.equal(page.schemaVersion, 'service_page_v2');
    assert.equal(page.taxonomyVersion, 'taxonomy_v1');
    assert.equal(page.proTips.length, 5, `${page.canonicalPath} should have exactly five pro tips`);
    assert.ok(page.citations.length >= 2, `${page.canonicalPath} should expose at least two citations`);
    assert.ok(page.relatedPaths.length >= 3, `${page.canonicalPath} should have at least three related internal links`);
    assert.equal(page.reviewRequired, false, `${page.canonicalPath} should clear autonomous review policy`);
    assert.equal(page.reviewStatus, 'not_required', `${page.canonicalPath} should not need manual backfill`);
    assert.equal(page.reviewRoute, 'autonomous_policy', `${page.canonicalPath} should use the autonomous review route`);
    assert.equal(page.eligibilityIssues.length, 0, `${page.canonicalPath} should have no eligibility issues`);
  }
});
