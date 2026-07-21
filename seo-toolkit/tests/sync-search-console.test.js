const test = require('node:test');
const assert = require('node:assert/strict');

const {
  aggregatePageMetricsFromQueryRows,
  buildAutonomousObservabilityRows,
  buildAutonomousQueryRows,
  buildFallbackQueriesForPage,
  hasSearchConsoleCredentials,
  normalizeCanonicalPath,
  normalizeSearchQuery,
} = require('../sync-search-console');
const { verifySearchConsoleAccess } = require('../search-console-preflight');

test('normalizeCanonicalPath returns canonical pathnames', () => {
  assert.equal(normalizeCanonicalPath('https://www.thanuassociates.in/services/income-tax-advisory/'), '/services/income-tax-advisory');
  assert.equal(normalizeCanonicalPath('not-a-url'), null);
});

test('hasSearchConsoleCredentials checks required environment fields', () => {
  assert.equal(hasSearchConsoleCredentials({}), false);
  assert.equal(hasSearchConsoleCredentials({
    GSC_CLIENT_EMAIL: 'bot@example.com',
    GSC_PRIVATE_KEY: 'secret',
    SITE_ORIGIN: 'https://www.thanuassociates.in',
  }), true);
});

test('Search Console preflight accepts an authenticated empty response without exposing credentials', async () => {
  const env = {
    GSC_CLIENT_EMAIL: 'bot@example.com',
    GSC_PRIVATE_KEY: 'private-key-value',
    SEARCH_CONSOLE_SITE_URL: 'sc-domain:ecomom.in',
  };
  const result = await verifySearchConsoleAccess({
    env,
    getAccessTokenFn: async (email, privateKey) => {
      assert.equal(email, env.GSC_CLIENT_EMAIL);
      assert.equal(privateKey, env.GSC_PRIVATE_KEY);
      return 'access-token';
    },
    querySearchConsoleFn: async (token, property) => {
      assert.equal(token, 'access-token');
      assert.equal(property, env.SEARCH_CONSOLE_SITE_URL);
      return [];
    },
  });
  assert.deepEqual(result, {
    ok: true,
    property: 'sc-domain:ecomom.in',
    responseStatus: 'success_no_data',
    rowCount: 0,
  });
  assert.doesNotMatch(JSON.stringify(result), /private-key-value|access-token/);
});

test('Search Console preflight returns actionable credential and access errors', async () => {
  await assert.rejects(
    verifySearchConsoleAccess({ env: {} }),
    (error) => error.code === 'credentials_missing' && /GSC_CLIENT_EMAIL/.test(error.message)
  );
  await assert.rejects(
    verifySearchConsoleAccess({
      env: {
        GSC_CLIENT_EMAIL: 'bot@example.com',
        GSC_PRIVATE_KEY: 'private-key-value',
        SEARCH_CONSOLE_SITE_URL: 'sc-domain:ecomom.in',
      },
      getAccessTokenFn: async () => {
        throw new Error('secret provider response');
      },
    }),
    (error) => error.code === 'access_failed'
      && !/secret provider response|private-key-value/.test(error.message)
  );
});

test('normalizeSearchQuery strips punctuation and casing noise', () => {
  assert.equal(normalizeSearchQuery('  GST Checklist!!! '), 'gst checklist');
  assert.equal(normalizeSearchQuery('<b>Answer Center</b> Design?'), 'answer center design');
});

test('buildAutonomousObservabilityRows converts request and vitals signals into metric rows', async () => {
  const queryClient = {
    async query(_sql, params) {
      assert.equal(params[0], 7);
      return {
        rows: [
          {
            canonical_path: '/services/income-tax-advisory',
            metric_date: '2026-03-15',
            request_count: 6,
            success_count: 4,
            vitals_count: 2,
            vitals_good_count: 1,
          },
          {
            canonical_path: '/services/gst-compliance',
            metric_date: '2026-03-15',
            request_count: 0,
            success_count: 0,
            vitals_count: 3,
            vitals_good_count: 2,
          },
          {
            canonical_path: '/services/empty',
            metric_date: '2026-03-15',
            request_count: 0,
            success_count: 0,
            vitals_count: 0,
            vitals_good_count: 0,
          },
        ],
      };
    },
  };

  const rows = await buildAutonomousObservabilityRows(queryClient, 7);

  assert.equal(rows.length, 2);
  assert.deepEqual(rows[0], {
    metricDate: '2026-03-15',
    canonicalPath: '/services/income-tax-advisory',
    impressions: 8,
    clicks: 5,
    ctr: 0.625,
    averagePosition: null,
    source: 'autonomous-observability',
  });
  assert.deepEqual(rows[1], {
    metricDate: '2026-03-15',
    canonicalPath: '/services/gst-compliance',
    impressions: 3,
    clicks: 2,
    ctr: 0.66667,
    averagePosition: null,
    source: 'autonomous-observability',
  });
});

test('aggregatePageMetricsFromQueryRows rolls query rows back up to page rows', () => {
  const rows = aggregatePageMetricsFromQueryRows([
    {
      metricDate: '2026-03-15',
      canonicalPath: '/services/gst-compliance',
      searchQuery: 'gst compliance checklist',
      impressions: 20,
      clicks: 2,
      ctr: 0.1,
      averagePosition: 8,
      source: 'search-console-query',
    },
    {
      metricDate: '2026-03-15',
      canonicalPath: '/services/gst-compliance',
      searchQuery: 'gst return process',
      impressions: 10,
      clicks: 1,
      ctr: 0.1,
      averagePosition: 12,
      source: 'search-console-query',
    },
  ]);

  assert.deepEqual(rows, [
    {
      metricDate: '2026-03-15',
      canonicalPath: '/services/gst-compliance',
      impressions: 30,
      clicks: 3,
      ctr: 0.1,
      averagePosition: 9.333,
      source: 'search-console',
    },
  ]);
});

test('buildFallbackQueriesForPage uses page name keywords and faq prompts', () => {
  const queries = buildFallbackQueriesForPage({
    name: 'Answer Center Design',
    keywords: ['answer engine optimization', 'faq design'],
    faq: [{ question: 'How does answer center design help?' }],
  });

  assert.deepEqual(queries, [
    'answer center design',
    'answer engine optimization',
    'faq design',
  ]);
});

test('buildAutonomousQueryRows derives pseudo-query rows from page signals', async () => {
  const queryClient = {
    async query() {
      return {
        rows: [
          {
            canonical_path: '/services/knowledge-systems/answer-center-design',
            metric_date: '2026-03-15',
            request_count: 10,
            success_count: 5,
            vitals_count: 4,
            vitals_good_count: 2,
          },
        ],
      };
    },
  };

  const rows = await buildAutonomousQueryRows(queryClient, 7, [
    {
      canonicalPath: '/services/knowledge-systems/answer-center-design',
      name: 'Answer Center Design',
      keywords: ['answer engine optimization', 'faq design'],
      faq: [{ question: 'How does answer center design help?' }],
    },
  ]);

  assert.equal(rows.length, 3);
  assert.equal(rows[0].canonicalPath, '/services/knowledge-systems/answer-center-design');
  assert.equal(rows[0].searchQuery, 'answer center design');
  assert.equal(rows[0].source, 'autonomous-query-model');
  assert.equal(rows.reduce((sum, row) => sum + row.impressions, 0), 14);
  assert.equal(rows.reduce((sum, row) => sum + row.clicks, 0), 7);
});
