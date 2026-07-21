const { buildPageInventory } = require('./programmatic-seo');
const { DEFAULT_ROLLOUT_BATCH } = require('./pseo-config');
const { hashIp } = require('./seo-observability');

async function ensureDefaultRolloutBatch(queryClient) {
  await queryClient.query(
    `INSERT INTO pseo_rollout_batches (
        batch_key,
        phase,
        page_count,
        status,
        notes,
        metadata
     )
     VALUES ($1, $2, $3, $4, $5, $6::jsonb)
     ON CONFLICT (batch_key) DO UPDATE SET
        page_count = EXCLUDED.page_count,
        updated_at = NOW()`,
    [
      DEFAULT_ROLLOUT_BATCH,
      'legacy',
      buildPageInventory().length,
      'completed',
      'Legacy programmatic pages backfilled into the pSEO 2.0 governance model.',
      JSON.stringify({
        source: 'static-generator',
      }),
    ]
  );
}

function mapManifestPayload(page) {
  return {
    canonicalPath: page.canonicalPath,
    pageFamily: page.pageFamily,
    contentType: page.contentType || page.pageFamily,
    nicheSlug: page.nicheSlug,
    taxonomyVersion: page.taxonomyVersion,
    schemaVersion: page.schemaVersion,
    contentPhilosophyVersion: page.contentPhilosophyVersion,
    titleTemplate: page.metaTitleBase || page.name,
    qualityScore: Number(page.qualityScore || 0),
    qualityStatus: page.qualityStatus || 'blocked',
    qualityBreakdown: {
      dimensions: page.qualityBreakdown || {},
      metrics: page.qualityMetrics || {},
      issues: page.qualityIssues || [],
    },
    validationErrors: page.validationIssues || [],
    reviewRequired: Boolean(page.reviewRequired),
    reviewStatus: page.reviewStatus || 'not_required',
    reviewRoute: page.reviewRoute || null,
    rolloutBatch: page.rolloutBatch || DEFAULT_ROLLOUT_BATCH,
    publishStatus: page.publishStatus || 'draft',
    sourceKind: 'static-generator',
    citationsCount: Array.isArray(page.citations) ? page.citations.length : 0,
    internalLinkCount: Array.isArray(page.relatedPaths) ? page.relatedPaths.length : 0,
    wordCount: Number(page.qualityMetrics && page.qualityMetrics.totalWords ? page.qualityMetrics.totalWords : 0),
    publishedAt: page.publishStatus === 'indexed' ? new Date().toISOString() : null,
    lastUpdated: page.updatedAt ? new Date(page.updatedAt).toISOString() : new Date().toISOString(),
    metadata: {
      name: page.name,
      parentPath: page.parentPath || null,
      keywords: page.keywords || [],
      citations: page.citations || [],
      relatedPaths: page.relatedPaths || [],
      readTimeMinutes: page.readTimeMinutes || 1,
      eligibilityIssues: page.eligibilityIssues || [],
    },
  };
}

async function syncPseoManifest(queryClient) {
  const pages = buildPageInventory();
  await ensureDefaultRolloutBatch(queryClient);

  for (const page of pages) {
    const payload = mapManifestPayload(page);
    await queryClient.query(
      `INSERT INTO pseo_generation_manifest (
          canonical_path,
          page_family,
          content_type,
          niche_slug,
          taxonomy_version,
          schema_version,
          content_philosophy_version,
          title_template,
          quality_score,
          quality_status,
          quality_breakdown,
          validation_errors,
          review_required,
          review_status,
          review_route,
          rollout_batch,
          publish_status,
          source_kind,
          citations_count,
          internal_link_count,
          word_count,
          generated_at,
          published_at,
          last_updated,
          metadata
       )
       VALUES (
          $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12::jsonb,
          $13, $14, $15, $16, $17, $18, $19, $20, $21, NOW(), $22, $23, $24::jsonb
       )
       ON CONFLICT (canonical_path) DO UPDATE SET
          page_family = EXCLUDED.page_family,
          content_type = EXCLUDED.content_type,
          niche_slug = EXCLUDED.niche_slug,
          taxonomy_version = EXCLUDED.taxonomy_version,
          schema_version = EXCLUDED.schema_version,
          content_philosophy_version = EXCLUDED.content_philosophy_version,
          title_template = EXCLUDED.title_template,
          quality_score = EXCLUDED.quality_score,
          quality_status = EXCLUDED.quality_status,
          quality_breakdown = EXCLUDED.quality_breakdown,
          validation_errors = EXCLUDED.validation_errors,
          review_required = EXCLUDED.review_required,
          review_status = EXCLUDED.review_status,
          review_route = EXCLUDED.review_route,
          rollout_batch = EXCLUDED.rollout_batch,
          publish_status = EXCLUDED.publish_status,
          source_kind = EXCLUDED.source_kind,
          citations_count = EXCLUDED.citations_count,
          internal_link_count = EXCLUDED.internal_link_count,
          word_count = EXCLUDED.word_count,
          published_at = EXCLUDED.published_at,
          last_updated = EXCLUDED.last_updated,
          metadata = EXCLUDED.metadata,
          updated_at = NOW()`,
      [
        payload.canonicalPath,
        payload.pageFamily,
        payload.contentType,
        payload.nicheSlug,
        payload.taxonomyVersion,
        payload.schemaVersion,
        payload.contentPhilosophyVersion,
        payload.titleTemplate,
        payload.qualityScore,
        payload.qualityStatus,
        JSON.stringify(payload.qualityBreakdown),
        JSON.stringify(payload.validationErrors),
        payload.reviewRequired,
        payload.reviewStatus,
        payload.reviewRoute,
        payload.rolloutBatch,
        payload.publishStatus,
        payload.sourceKind,
        payload.citationsCount,
        payload.internalLinkCount,
        payload.wordCount,
        payload.publishedAt,
        payload.lastUpdated,
        JSON.stringify(payload.metadata),
      ]
    );
  }

  const canonicalPaths = pages.map((page) => page.canonicalPath);
  if (canonicalPaths.length > 0) {
    await queryClient.query(
      `DELETE FROM pseo_generation_manifest
       WHERE source_kind = 'static-generator'
         AND canonical_path <> ALL($1::text[])`,
      [canonicalPaths]
    );
  } else {
    await queryClient.query(
      `DELETE FROM pseo_generation_manifest
       WHERE source_kind = 'static-generator'`
    );
  }

  return pages.length;
}

async function listPseoManifest(queryClient) {
  const { rows } = await queryClient.query(
    `SELECT *
     FROM pseo_generation_manifest
     ORDER BY page_family, canonical_path`
  );
  return rows;
}

async function recordPseoFeedback(queryClient, payload = {}) {
  await queryClient.query(
    `INSERT INTO pseo_feedback_events (
        canonical_path,
        page_family,
        response,
        suggestion,
        user_agent,
        ip_hash,
        metadata
     )
     VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)`,
    [
      payload.canonicalPath,
      payload.pageFamily || null,
      payload.response,
      payload.suggestion || null,
      payload.userAgent || null,
      hashIp(payload.ipAddress),
      JSON.stringify(payload.metadata && typeof payload.metadata === 'object' ? payload.metadata : {}),
    ]
  );
}

async function createHumanReview(queryClient, payload = {}) {
  const failureTags = Array.isArray(payload.failureTags) ? payload.failureTags : [];
  await queryClient.query(
    `INSERT INTO pseo_human_reviews (
        canonical_path,
        reviewer_name,
        reviewer_role,
        expertise_area,
        decision,
        notes,
        failure_tags
     )
     VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)`,
    [
      payload.canonicalPath,
      payload.reviewerName,
      payload.reviewerRole || null,
      payload.expertiseArea || null,
      payload.decision,
      payload.notes || null,
      JSON.stringify(failureTags),
    ]
  );

  await queryClient.query(
    `UPDATE pseo_generation_manifest
     SET review_status = $2,
         reviewer_name = $3,
         reviewer_role = $4,
         reviewed_at = NOW(),
         updated_at = NOW()
     WHERE canonical_path = $1`,
    [
      payload.canonicalPath,
      payload.decision === 'approved' ? 'approved' : 'changes_requested',
      payload.reviewerName,
      payload.reviewerRole || null,
    ]
  );
}

async function fetchPseoDashboard(queryClient) {
  const [manifestCounts, batchRows, feedbackRows, reviewRows] = await Promise.all([
    queryClient.query(
      `SELECT quality_status, review_status, publish_status, COUNT(*)::int AS count
       FROM pseo_generation_manifest
       GROUP BY quality_status, review_status, publish_status
       ORDER BY quality_status, review_status, publish_status`
    ),
    queryClient.query(
      `SELECT *
       FROM pseo_rollout_batches
       ORDER BY published_at DESC NULLS LAST, created_at DESC`
    ),
    queryClient.query(
      `SELECT canonical_path,
              response,
              COUNT(*)::int AS count
       FROM pseo_feedback_events
       GROUP BY canonical_path, response
       ORDER BY canonical_path, response`
    ),
    queryClient.query(
      `SELECT canonical_path,
              decision,
              COUNT(*)::int AS count
       FROM pseo_human_reviews
       GROUP BY canonical_path, decision
       ORDER BY canonical_path, decision`
    ),
  ]);

  return {
    manifest: manifestCounts.rows,
    batches: batchRows.rows,
    feedback: feedbackRows.rows,
    reviews: reviewRows.rows,
  };
}

module.exports = {
  createHumanReview,
  fetchPseoDashboard,
  listPseoManifest,
  recordPseoFeedback,
  syncPseoManifest,
};
