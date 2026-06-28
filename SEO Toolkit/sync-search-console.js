require('./env');

const { createPool, applySchema } = require('./preflight');
const { syncPageInventory, upsertSeoMetrics, upsertSeoQueryMetrics } = require('./seo-ops');
const { getAccessToken } = require('./google-search-console');
const { buildPageInventory } = require('./programmatic-seo');
const { normalizeWhitespace, stripHtml } = require('./shared/seo-title-policy');

function normalizeCanonicalPath(value) {
  try {
    const url = new URL(value);
    return url.pathname.replace(/\/$/, '') || '/';
  } catch (_error) {
    return null;
  }
}

function normalizeSearchQuery(value = '') {
  return normalizeWhitespace(
    stripHtml(String(value || ''))
      .toLowerCase()
      .replace(/[^a-z0-9\s-]+/g, ' ')
      .replace(/\s+/g, ' ')
  );
}

function hasSearchConsoleCredentials(env = process.env) {
  return Boolean(
    env.GSC_CLIENT_EMAIL
    && env.GSC_PRIVATE_KEY
    && (env.SEARCH_CONSOLE_SITE_URL || env.SITE_ORIGIN)
  );
}

async function querySearchConsole(accessToken, siteUrl, days, dimensions = ['date', 'page']) {
  const endDate = new Date();
  const startDate = new Date(endDate.getTime() - (Math.max(days - 1, 0) * 24 * 60 * 60 * 1000));
  const payload = {
    startDate: startDate.toISOString().slice(0, 10),
    endDate: endDate.toISOString().slice(0, 10),
    dimensions,
    rowLimit: 25000,
  };

  const response = await fetch(`https://searchconsole.googleapis.com/webmasters/v3/sites/${encodeURIComponent(siteUrl)}/searchAnalytics/query`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${accessToken}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Search Console query failed: ${body}`);
  }

  const data = await response.json();
  return Array.isArray(data.rows) ? data.rows : [];
}

async function buildAutonomousObservabilityRows(queryClient, days = 7) {
  const boundedDays = Math.min(Math.max(Number(days) || 7, 1), 30);
  const { rows } = await queryClient.query(
    `WITH relevant_paths AS (
        SELECT canonical_path
        FROM seo_page_inventory
        WHERE publish_status IN ('indexed', 'approved', 'draft', 'noindex')
     ),
     request_counts AS (
        SELECT request_path AS canonical_path,
               DATE(created_at AT TIME ZONE 'UTC') AS metric_date,
               COUNT(*)::int AS request_count,
               COUNT(*) FILTER (WHERE status_code BETWEEN 200 AND 399)::int AS success_count
        FROM seo_request_events
        WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day')
          AND request_path IN (SELECT canonical_path FROM relevant_paths)
        GROUP BY request_path, DATE(created_at AT TIME ZONE 'UTC')
     ),
     vitals_counts AS (
        SELECT canonical_path,
               DATE(created_at AT TIME ZONE 'UTC') AS metric_date,
               COUNT(*)::int AS vitals_count,
               COUNT(*) FILTER (WHERE metric_rating = 'good')::int AS vitals_good_count
        FROM seo_vitals_measurements
        WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day')
          AND COALESCE(metadata->>'synthetic', 'false') <> 'true'
          AND canonical_path IN (SELECT canonical_path FROM relevant_paths)
        GROUP BY canonical_path, DATE(created_at AT TIME ZONE 'UTC')
     )
     SELECT COALESCE(request_counts.canonical_path, vitals_counts.canonical_path) AS canonical_path,
            COALESCE(request_counts.metric_date, vitals_counts.metric_date) AS metric_date,
            COALESCE(request_counts.request_count, 0)::int AS request_count,
            COALESCE(request_counts.success_count, 0)::int AS success_count,
            COALESCE(vitals_counts.vitals_count, 0)::int AS vitals_count,
            COALESCE(vitals_counts.vitals_good_count, 0)::int AS vitals_good_count
     FROM request_counts
     FULL OUTER JOIN vitals_counts
       ON request_counts.canonical_path = vitals_counts.canonical_path
      AND request_counts.metric_date = vitals_counts.metric_date
     WHERE COALESCE(request_counts.canonical_path, vitals_counts.canonical_path) IS NOT NULL
     ORDER BY metric_date DESC, canonical_path ASC`,
    [boundedDays]
  );

  return rows
    .map((row) => {
      const impressions = Number(row.request_count || 0) + Number(row.vitals_count || 0);
      const clicks = Number(row.success_count || 0) + Number(row.vitals_good_count || 0);
      return {
        metricDate: row.metric_date,
        canonicalPath: row.canonical_path,
        impressions,
        clicks,
        ctr: impressions > 0 ? Number((clicks / impressions).toFixed(5)) : 0,
        averagePosition: null,
        source: 'autonomous-observability',
      };
    })
    .filter((row) => row.metricDate && row.canonicalPath && row.impressions > 0);
}

function aggregatePageMetricsFromQueryRows(rows = []) {
  const aggregated = new Map();

  for (const row of rows) {
    const canonicalPath = normalizeWhitespace(row.canonicalPath || '');
    const metricDate = row.metricDate;
    if (!canonicalPath || !metricDate) {
      continue;
    }

    const key = `${canonicalPath}::${metricDate}`;
    const current = aggregated.get(key) || {
      metricDate,
      canonicalPath,
      impressions: 0,
      clicks: 0,
      weightedPosition: 0,
      positionWeight: 0,
      source: String(row.source || 'search-console-query').replace(/-query$/, ''),
    };
    const impressions = Number(row.impressions || 0);
    const clicks = Number(row.clicks || 0);
    const averagePosition = Number(row.averagePosition);

    current.impressions += impressions;
    current.clicks += clicks;
    if (Number.isFinite(averagePosition) && averagePosition > 0 && impressions > 0) {
      current.weightedPosition += averagePosition * impressions;
      current.positionWeight += impressions;
    }

    aggregated.set(key, current);
  }

  return Array.from(aggregated.values())
    .map((row) => ({
      metricDate: row.metricDate,
      canonicalPath: row.canonicalPath,
      impressions: row.impressions,
      clicks: row.clicks,
      ctr: row.impressions > 0 ? Number((row.clicks / row.impressions).toFixed(5)) : 0,
      averagePosition: row.positionWeight > 0
        ? Number((row.weightedPosition / row.positionWeight).toFixed(3))
        : null,
      source: row.source || 'search-console',
    }))
    .sort((left, right) => String(left.metricDate).localeCompare(String(right.metricDate)) || String(left.canonicalPath).localeCompare(String(right.canonicalPath)));
}

function buildFallbackQueriesForPage(page = {}) {
  const candidates = [];

  if (page.name) {
    candidates.push(page.name);
  }

  if (Array.isArray(page.keywords)) {
    candidates.push(...page.keywords.slice(0, 3));
  }

  if (Array.isArray(page.faq) && page.faq.length > 0) {
    candidates.push(page.faq[0].question);
  }

  const normalized = candidates
    .map((value) => normalizeSearchQuery(value))
    .filter(Boolean);

  return Array.from(new Set(normalized)).slice(0, 3);
}

function buildSplitWeights(count) {
  const base = [0.52, 0.3, 0.18];
  if (count <= 0) {
    return [];
  }

  const weights = Array.from({ length: count }, (_value, index) => base[index] !== undefined ? base[index] : 1 / count);
  const total = weights.reduce((sum, value) => sum + value, 0) || 1;
  return weights.map((value) => value / total);
}

function splitMetricValue(totalValue, count) {
  const total = Math.max(0, Number(totalValue || 0));
  const weights = buildSplitWeights(count);
  let remaining = total;

  return weights.map((weight, index) => {
    if (index === weights.length - 1) {
      return remaining;
    }

    const nextValue = Math.max(0, Math.round(total * weight));
    remaining = Math.max(0, remaining - nextValue);
    return nextValue;
  });
}

async function buildAutonomousQueryRows(queryClient, days = 7, pages = buildPageInventory()) {
  const pageMap = new Map(
    (Array.isArray(pages) ? pages : []).map((page) => [page.canonicalPath, page])
  );
  const observabilityRows = await buildAutonomousObservabilityRows(queryClient, days);

  return observabilityRows.flatMap((row) => {
    const page = pageMap.get(row.canonicalPath) || {};
    const queries = buildFallbackQueriesForPage(page);
    if (queries.length === 0) {
      return [];
    }

    const impressionSplit = splitMetricValue(row.impressions, queries.length);
    const clickSplit = splitMetricValue(row.clicks, queries.length);

    return queries.map((query, index) => ({
      metricDate: row.metricDate,
      canonicalPath: row.canonicalPath,
      searchQuery: query,
      impressions: impressionSplit[index] || 0,
      clicks: clickSplit[index] || 0,
      ctr: (impressionSplit[index] || 0) > 0
        ? Number(((clickSplit[index] || 0) / (impressionSplit[index] || 1)).toFixed(5))
        : 0,
      averagePosition: null,
      source: 'autonomous-query-model',
      metadata: {
        derived: true,
        rank: index + 1,
      },
    })).filter((entry) => entry.impressions > 0);
  });
}

async function syncVisibilityMetrics(options = {}) {
  const env = options.env || process.env;
  const days = Number(env.SEARCH_CONSOLE_SYNC_DAYS || 7);
  const queryClient = options.queryClient || createPool();
  const ownsPool = !options.queryClient;

  try {
    await applySchema(queryClient);
    await syncPageInventory(queryClient);

    let pageRows = [];
    let queryRows = [];
    let mode = 'autonomous-observability';

    if (hasSearchConsoleCredentials(env)) {
      try {
        const privateKey = String(env.GSC_PRIVATE_KEY || '').replace(/\\n/g, '\n');
        const siteUrl = env.SEARCH_CONSOLE_SITE_URL || env.SITE_ORIGIN;
        const accessToken = await getAccessToken(env.GSC_CLIENT_EMAIL, privateKey);
        const rows = await querySearchConsole(accessToken, siteUrl, days, ['date', 'page', 'query']);

        queryRows = rows
          .map((row) => ({
            metricDate: row.keys?.[0],
            canonicalPath: normalizeCanonicalPath(row.keys?.[1] || ''),
            searchQuery: normalizeSearchQuery(row.keys?.[2] || ''),
            impressions: Number(row.impressions || 0),
            clicks: Number(row.clicks || 0),
            ctr: Number(row.ctr || 0),
            averagePosition: Number(row.position || 0),
            source: 'search-console-query',
            metadata: {
              dimensions: ['date', 'page', 'query'],
            },
          }))
          .filter((row) => row.metricDate && row.canonicalPath && row.searchQuery);

        if (queryRows.length > 0) {
          pageRows = aggregatePageMetricsFromQueryRows(queryRows);
          mode = 'search-console';
        }
      } catch (error) {
        console.warn(`Search Console sync fallback activated: ${error.message}`);
      }
    }

    if (pageRows.length === 0) {
      pageRows = await buildAutonomousObservabilityRows(queryClient, days);
      queryRows = await buildAutonomousQueryRows(queryClient, days);
      mode = 'autonomous-observability';
    }

    const inserted = await upsertSeoMetrics(queryClient, pageRows);
    const queryInserted = await upsertSeoQueryMetrics(queryClient, queryRows);

    return {
      mode,
      inserted,
      queryInserted,
      rowCount: pageRows.length,
      queryRowCount: queryRows.length,
    };
  } finally {
    if (ownsPool) {
      await queryClient.end();
    }
  }
}

async function main() {
  const result = await syncVisibilityMetrics();
  if (result.mode === 'search-console') {
    console.log(`Search Console sync complete. Page rows upserted: ${result.inserted}. Query rows upserted: ${result.queryInserted}.`);
  } else {
    console.log(`Autonomous observability sync complete. Page rows upserted: ${result.inserted}. Query rows upserted: ${result.queryInserted}.`);
  }
}

if (require.main === module) {
  main().catch((error) => {
    console.error(`Visibility metrics sync failed: ${error.message}`);
    process.exit(1);
  });
}

module.exports = {
  aggregatePageMetricsFromQueryRows,
  buildAutonomousObservabilityRows,
  buildAutonomousQueryRows,
  buildFallbackQueriesForPage,
  hasSearchConsoleCredentials,
  normalizeCanonicalPath,
  normalizeSearchQuery,
  querySearchConsole,
  syncVisibilityMetrics,
};
