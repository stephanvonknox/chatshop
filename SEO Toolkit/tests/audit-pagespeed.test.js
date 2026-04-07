const test = require('node:test');
const assert = require('node:assert/strict');

const { deriveHeuristicAudit } = require('../audit-pagespeed');
const { buildPageInventory } = require('../programmatic-seo');
const { BRAND_NAME, SITE_ORIGIN } = require('../tenant-config');

test('deriveHeuristicAudit scores a healthy page with autonomous fallback data', () => {
  const samplePage = buildPageInventory().find((page) => page.pageFamily === 'service_hub');
  const audit = deriveHeuristicAudit({
    url: `${SITE_ORIGIN}${samplePage.canonicalPath}`,
    statusCode: 200,
    contentType: 'text/html; charset=utf-8',
    responseTimeMs: 650,
    html: `<!DOCTYPE html>
      <html lang="en">
        <head>
          <title>${samplePage.name} | ${BRAND_NAME}</title>
          <meta name="description" content="${samplePage.intro} ${samplePage.scope}">
          <meta name="robots" content="index, follow">
          <meta name="viewport" content="width=device-width, initial-scale=1">
          <link rel="canonical" href="${SITE_ORIGIN}${samplePage.canonicalPath}">
        </head>
        <body>
          <h1>${samplePage.name}</h1>
        </body>
      </html>`,
  });

  assert.equal(audit.payload.auditSource, 'autonomous_fallback');
  assert.equal(audit.strategy, 'autonomous');
  assert.ok(audit.performanceScore >= 90);
  assert.equal(audit.seoScore, 100);
  assert.equal(audit.accessibilityScore, 100);
  assert.equal(audit.bestPracticesScore, 100);
});
