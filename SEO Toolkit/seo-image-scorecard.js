const { getPostServicePath } = require('./static-site');
const { TOOLKIT_PROFILE } = require('./tenant-config');
const { normalizeStoredImageMetadata } = require('./article-image-governance');

const DEFAULT_SERVICE_PATH = TOOLKIT_PROFILE === 'thanu'
  ? '/services/income-tax-advisory'
  : '/services/strategy-advisory';

function normalizeClusterKey(servicePath) {
  return String(servicePath || DEFAULT_SERVICE_PATH).replace(/^\/services\//, '');
}

function summarizeArticleAction(article, clusterCtr) {
  if (article.impressions >= 500 && article.clicks === 0) {
    return 'urgent_refresh';
  }

  if (article.impressions >= 250 && article.ctr < 0.008) {
    return 'refresh_image_and_title';
  }

  if (article.impressions >= 150 && clusterCtr > 0 && article.ctr < (clusterCtr * 0.7)) {
    return 'refresh_image';
  }

  if (article.impressions >= 75 && article.ctr >= Math.max(clusterCtr, 0.02)) {
    return 'keep';
  }

  if (article.impressions < 75) {
    return 'insufficient_data';
  }

  return 'monitor';
}

function summarizeClusterAction(cluster) {
  if (cluster.impressions >= 1000 && cluster.ctr < 0.012) {
    return 'refresh_cluster_image_direction';
  }

  if (cluster.impressions >= 500 && cluster.ctr < 0.016) {
    return 'review_cluster_image_direction';
  }

  if (cluster.impressions >= 300 && cluster.ctr >= 0.02) {
    return 'keep';
  }

  return 'monitor';
}

async function buildImageScorecard(queryClient, days = 90) {
  const boundedDays = Math.min(Math.max(Number(days) || 90, 7), 365);
  const metricsPromise = queryClient.query(
    `SELECT canonical_path,
            SUM(impressions)::int AS impressions,
            SUM(clicks)::int AS clicks
     FROM seo_page_metrics
     WHERE metric_date >= CURRENT_DATE - ($1::int)
       AND canonical_path LIKE '/blog/%'
     GROUP BY canonical_path`,
    [boundedDays]
  );
  const postsPromise = queryClient.query(
    `SELECT id, title, slug, image, image_metadata, published_date, updated_at
     FROM blog_posts
     ORDER BY published_date DESC, id DESC`
  );

  const [metricsResult, postsResult] = await Promise.all([metricsPromise, postsPromise]);
  const metricsByPath = new Map(
    metricsResult.rows.map((row) => [
      row.canonical_path,
      {
        impressions: Number(row.impressions || 0),
        clicks: Number(row.clicks || 0),
      },
    ])
  );

  const articleRows = postsResult.rows.map((row) => {
    const canonicalPath = `/blog/${row.slug}`;
    const metrics = metricsByPath.get(canonicalPath) || { impressions: 0, clicks: 0 };
    const servicePath = getPostServicePath({ slug: row.slug });
    const clusterKey = normalizeClusterKey(servicePath);
    const ctr = metrics.impressions > 0 ? metrics.clicks / metrics.impressions : 0;

    const imageMetadata = normalizeStoredImageMetadata(row.image_metadata);
    const explicitKind = String(imageMetadata.kind || '').trim().toLowerCase();
    return {
      canonicalPath,
      slug: row.slug,
      title: row.title,
      servicePath,
      clusterKey,
      imageMode: explicitKind === 'sourced'
        ? 'sourced'
        : (row.image ? 'editorial' : 'generated'),
      publishedDate: row.published_date,
      updatedAt: row.updated_at,
      impressions: metrics.impressions,
      clicks: metrics.clicks,
      ctr,
    };
  });

  const clusters = new Map();
  for (const article of articleRows) {
    if (!clusters.has(article.clusterKey)) {
      clusters.set(article.clusterKey, {
        clusterKey: article.clusterKey,
        servicePath: article.servicePath,
        articleCount: 0,
        impressions: 0,
        clicks: 0,
        generatedImageCount: 0,
        editorialImageCount: 0,
      });
    }

    const cluster = clusters.get(article.clusterKey);
    cluster.articleCount += 1;
    cluster.impressions += article.impressions;
    cluster.clicks += article.clicks;
    if (article.imageMode === 'generated') {
      cluster.generatedImageCount += 1;
    } else {
      cluster.editorialImageCount += 1;
    }
  }

  const clusterRows = [...clusters.values()].map((cluster) => {
    const ctr = cluster.impressions > 0 ? cluster.clicks / cluster.impressions : 0;
    return {
      ...cluster,
      ctr,
      action: summarizeClusterAction({ ...cluster, ctr }),
    };
  }).sort((left, right) => right.impressions - left.impressions || left.clusterKey.localeCompare(right.clusterKey));

  const clusterCtrMap = new Map(clusterRows.map((cluster) => [cluster.clusterKey, cluster.ctr]));
  const articleScorecard = articleRows
    .map((article) => ({
      ...article,
      action: summarizeArticleAction(article, clusterCtrMap.get(article.clusterKey) || 0),
    }))
    .sort((left, right) => right.impressions - left.impressions || left.slug.localeCompare(right.slug));

  return {
    inference: 'Image actions are inferred from page CTR and article cluster behavior, not from direct image-search telemetry.',
    days: boundedDays,
    generatedAt: new Date().toISOString(),
    clusters: clusterRows,
    articles: articleScorecard,
  };
}

module.exports = {
  buildImageScorecard,
};
