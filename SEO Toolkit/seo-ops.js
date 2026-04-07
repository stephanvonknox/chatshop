const { buildPageInventory } = require('./programmatic-seo');
const { renderProgrammaticPage } = require('./static-site');

function extractTagText(html, tagName) {
  const pattern = new RegExp(`<${tagName}\\b[^>]*>([\\s\\S]*?)<\\/${tagName}>`, 'i');
  const match = String(html).match(pattern);
  return match ? String(match[1]).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim() : '';
}

async function syncPageInventory(queryClient) {
  const pages = buildPageInventory();

  for (const page of pages) {
    const html = renderProgrammaticPage(page);
    const h1 = extractTagText(html, 'h1') || page.name;
    const title = extractTagText(html, 'title') || page.name;
    await queryClient.query(
      `INSERT INTO seo_page_inventory (
          canonical_path,
          page_family,
          title,
          h1,
          parent_path,
          publish_status,
          uniqueness_score,
          module_count,
          search_intent,
          eligibility_issues,
          metrics_source
       )
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb, 'generator')
       ON CONFLICT (canonical_path) DO UPDATE SET
          page_family = EXCLUDED.page_family,
          title = EXCLUDED.title,
          h1 = EXCLUDED.h1,
          parent_path = EXCLUDED.parent_path,
          publish_status = EXCLUDED.publish_status,
          uniqueness_score = EXCLUDED.uniqueness_score,
          module_count = EXCLUDED.module_count,
          search_intent = EXCLUDED.search_intent,
          eligibility_issues = EXCLUDED.eligibility_issues,
          metrics_source = EXCLUDED.metrics_source,
          updated_at = NOW()`,
      [
        page.canonicalPath,
        page.pageFamily,
        title,
        h1,
        page.parentPath || null,
        page.publishStatus,
        page.uniquenessScore || 0,
        page.moduleCount || 0,
        page.searchIntent || null,
        JSON.stringify(page.eligibilityIssues || []),
      ]
    );
  }

  const canonicalPaths = pages.map((page) => page.canonicalPath);
  if (canonicalPaths.length > 0) {
    await queryClient.query(
      `DELETE FROM seo_page_inventory
       WHERE metrics_source = 'generator'
         AND canonical_path <> ALL($1::text[])`,
      [canonicalPaths]
    );
  } else {
    await queryClient.query(
      `DELETE FROM seo_page_inventory
       WHERE metrics_source = 'generator'`
    );
  }

  return pages;
}

async function upsertSeoMetrics(queryClient, rows) {
  let inserted = 0;
  for (const row of rows) {
    await queryClient.query(
      `INSERT INTO seo_page_metrics (
          canonical_path,
          metric_date,
          impressions,
          clicks,
          ctr,
          average_position,
          source
       )
       VALUES ($1, $2, $3, $4, $5, $6, $7)
       ON CONFLICT (canonical_path, metric_date, source) DO UPDATE SET
          impressions = EXCLUDED.impressions,
          clicks = EXCLUDED.clicks,
          ctr = EXCLUDED.ctr,
          average_position = EXCLUDED.average_position,
          updated_at = NOW()`,
      [
        row.canonicalPath,
        row.metricDate,
        row.impressions || 0,
        row.clicks || 0,
        row.ctr || 0,
        row.averagePosition || null,
        row.source || 'search-console',
      ]
    );
    inserted += 1;
  }

  return inserted;
}

async function upsertSeoQueryMetrics(queryClient, rows) {
  let inserted = 0;
  for (const row of rows) {
    const metadata = row.metadata && typeof row.metadata === 'object' ? row.metadata : {};
    await queryClient.query(
      `INSERT INTO seo_query_metrics (
          canonical_path,
          search_query,
          metric_date,
          impressions,
          clicks,
          ctr,
          average_position,
          source,
          metadata
       )
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb)
       ON CONFLICT (canonical_path, search_query, metric_date, source) DO UPDATE SET
          impressions = EXCLUDED.impressions,
          clicks = EXCLUDED.clicks,
          ctr = EXCLUDED.ctr,
          average_position = EXCLUDED.average_position,
          metadata = EXCLUDED.metadata,
          updated_at = NOW()`,
      [
        row.canonicalPath,
        row.searchQuery,
        row.metricDate,
        row.impressions || 0,
        row.clicks || 0,
        row.ctr || 0,
        row.averagePosition || null,
        row.source || 'search-console-query',
        JSON.stringify(metadata),
      ]
    );
    inserted += 1;
  }

  return inserted;
}

module.exports = {
  syncPageInventory,
  upsertSeoMetrics,
  upsertSeoQueryMetrics,
};
