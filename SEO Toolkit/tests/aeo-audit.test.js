const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { BRAND_NAME, CONTACT, ORGANIZATION_SCHEMA_TYPE, PRIMARY_CITY } = require('../tenant-config');
const { buildPageInventory } = require('../programmatic-seo');

const {
  buildPageAeoResult,
  evaluateLlmsFiles,
  summarizeAeoResults,
} = require('../aeo-audit');

test('buildPageAeoResult marks a healthy answer surface as answer-ready', () => {
  const samplePage = buildPageInventory().find((page) => page.publishStatus === 'indexed');
  const result = buildPageAeoResult({
    canonicalPath: samplePage.canonicalPath,
    html: `<!DOCTYPE html>
      <html lang="en">
        <head>
          <meta name="last-modified" content="2026-03-15">
          <script type="application/ld+json">
            {
              "@context": "https://schema.org",
              "@type": "${ORGANIZATION_SCHEMA_TYPE}",
              "name": "${BRAND_NAME}"
            }
          </script>
          <script type="application/ld+json">
            {
              "@context": "https://schema.org",
              "@type": "Service",
              "name": "Income Tax Advisory"
            }
          </script>
          <script type="application/ld+json">
            {
              "@context": "https://schema.org",
              "@type": "FAQPage",
              "mainEntity": [
                {
                  "@type": "Question",
                  "name": "What is included?",
                  "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Return filing, planning, and notice support."
                  }
                },
                {
                  "@type": "Question",
                  "name": "Can it be handled remotely?",
                  "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Yes."
                  }
                }
              ]
            }
          </script>
        </head>
        <body>
          <section>
            <h2>What documents are required?</h2>
            <p>Bring PAN, books, and return history.</p>
          </section>
          <ol class="citation-list">
            <li><a href="https://example.test/rule">Income-tax rule</a></li>
          </ol>
          <section>
            <p>Phone: ${CONTACT.phone}</p>
            <p>Email: ${CONTACT.email}</p>
            <p>Office: ${PRIMARY_CITY}</p>
          </section>
        </body>
      </html>`,
  });

  assert.equal(result.structuredDataReady, true);
  assert.equal(result.faqSchemaReady, true);
  assert.equal(result.citationReady, true);
  assert.equal(result.entityReady, true);
  assert.equal(result.freshnessReady, true);
  assert.equal(result.answerReady, true);
  assert.ok(result.score >= 5);
});

test('evaluateLlmsFiles and summarizeAeoResults reflect published knowledge files', () => {
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'seo-toolkit-aeo-'));

  try {
    fs.writeFileSync(path.join(tempRoot, 'llms.txt'), `# ${BRAND_NAME}\n/editorial-policy\n/services\n`, 'utf8');
    fs.writeFileSync(path.join(tempRoot, 'llms-full.txt'), '# Full map\n/services/example-service\n', 'utf8');

    const llmsState = evaluateLlmsFiles(tempRoot);
    const summary = summarizeAeoResults([
      {
        structuredDataReady: true,
        faqSchemaReady: true,
        citationReady: true,
        entityReady: true,
        freshnessReady: true,
        answerReady: true,
      },
      {
        structuredDataReady: true,
        faqSchemaReady: true,
        citationReady: true,
        entityReady: true,
        freshnessReady: true,
        answerReady: true,
      },
    ], llmsState);

    assert.equal(llmsState.llmsTxtPresent, true);
    assert.equal(llmsState.llmsFullTxtPresent, true);
    assert.equal(llmsState.llmsTxtMentionsEditorialPolicy, true);
    assert.equal(summary.auditedPages, 2);
    assert.equal(summary.answerReadyPages, 2);
    assert.equal(summary.answerReadyCoverage, 1);
  } finally {
    fs.rmSync(tempRoot, { recursive: true, force: true });
  }
});
