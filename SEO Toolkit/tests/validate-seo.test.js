const test = require('node:test');
const assert = require('node:assert/strict');
const { buildStaticSite } = require('../static-site');
const { validateSiteSeo } = require('../validate-seo');

test('rendered site passes SEO validation including sitemap compression', async () => {
  await buildStaticSite([]);
  const result = await validateSiteSeo();
  assert.equal(result.ok, true);
  assert.ok(result.checkedCanonicalTitles >= 30);
  assert.ok(result.checkedCanonicalHeadings >= 30);
});
