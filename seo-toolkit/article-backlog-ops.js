const {
  buildArticleBacklogCandidates,
  buildTopicArticleBacklogCandidates,
  DEFAULT_BACKLOG_TARGET,
  DEFAULT_TOPIC_ARTICLE_COUNT,
} = require('./article-backlog-factory');
const { slugify } = require('./automated-article-factory');
const {
  BRAND_SUFFIX,
  assessTitleQuality,
  buildPostMetaTitle,
  SEO_TITLE_HARD_MAX,
  truncateTitle,
} = require('./shared/seo-title-policy');
const { BRAND_NAME } = require('./tenant-config');

const ARTICLE_PHASE_LIMITS = {
  pilot: 200,
  phase1: 300,
  phase2: 700,
};
const BLOG_POST_SLUG_MAX = 120;
const BRANDED_TITLE_BASE_MAX = Math.max(20, SEO_TITLE_HARD_MAX - BRAND_SUFFIX.length);
const DUE_ROLLOUT_BATCH_STATUSES = new Set(['planned', 'scheduled', 'blocked']);
const IST_OFFSET_MINUTES = 330;
const DEFAULT_PUBLISH_HOUR_IST = 10;
const DEFAULT_PUBLISH_MINUTE_IST = 0;
const PAIN_POINT_STOP_WORDS = new Set([
  'a', 'an', 'and', 'are', 'as', 'at', 'be', 'before', 'by', 'for', 'from',
  'in', 'into', 'is', 'it', 'of', 'on', 'or', 'that', 'the', 'their', 'them',
  'to', 'when', 'with', 'without',
]);

function mapBacklogRow(row) {
  return {
    id: row.id,
    backlogKey: row.backlog_key,
    serviceKey: row.service_key,
    nicheSlug: row.niche_slug,
    contentType: row.content_type,
    articleFamily: row.article_family,
    primaryKeyword: row.primary_keyword,
    supportingPainPoint: row.supporting_pain_point,
    toolContext: row.tool_context,
    title: row.title,
    slug: row.slug,
    excerpt: row.excerpt,
    category: row.category,
    qualityScore: row.quality_score,
    reviewRequired: Boolean(row.review_required),
    reviewStatus: row.review_status,
    reviewerName: row.reviewer_name,
    reviewerRole: row.reviewer_role,
    reviewNotes: row.review_notes,
    reviewedAt: row.reviewed_at,
    publishStatus: row.publish_status,
    rolloutPhase: row.rollout_phase,
    rolloutBatch: row.rollout_batch,
    plannedPublishDate: normalizeDateValue(row.planned_publish_date),
    plannedPublishAt: normalizeTimestampValue(row.planned_publish_at),
    plannedBatchSequence: row.planned_batch_sequence,
    sourceVersion: row.source_version,
    wordCount: row.word_count,
    publishedPostId: row.published_post_id,
    metadata: row.metadata || {},
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

function normalizeDateValue(value) {
  if (!value) {
    return null;
  }

  if (value instanceof Date) {
    return value.toISOString().slice(0, 10);
  }

  return String(value).slice(0, 10);
}

function normalizeTimestampValue(value) {
  if (!value) {
    return null;
  }

  if (value instanceof Date) {
    return value.toISOString();
  }

  const date = new Date(value);
  if (!Number.isNaN(date.getTime())) {
    return date.toISOString();
  }

  return String(value);
}

function mapRolloutBatchRow(row) {
  return {
    batchKey: row.batch_key,
    phase: row.phase,
    batchSequence: row.batch_sequence,
    pageCount: row.page_count,
    plannedPublishDate: normalizeDateValue(row.planned_publish_date),
    plannedPublishAt: normalizeTimestampValue(row.planned_publish_at),
    status: row.status,
    notes: row.notes,
    metadata: row.metadata || {},
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

function addUtcDays(dateValue, days) {
  const date = new Date(`${dateValue}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function buildIstPublishTimestamp(
  dateValue,
  hour = DEFAULT_PUBLISH_HOUR_IST,
  minute = DEFAULT_PUBLISH_MINUTE_IST
) {
  const [year, month, day] = String(dateValue).split('-').map(Number);
  const utcMs = Date.UTC(year, month - 1, day, hour, minute, 0, 0) - (IST_OFFSET_MINUTES * 60 * 1000);
  return new Date(utcMs).toISOString();
}

function resolveRolloutBatchPlannedPublishAt(batch) {
  if (batch?.plannedPublishAt) {
    return normalizeTimestampValue(batch.plannedPublishAt);
  }

  if (batch?.planned_publish_at) {
    return normalizeTimestampValue(batch.planned_publish_at);
  }

  const dateValue = batch?.plannedPublishDate || batch?.planned_publish_date;
  if (!dateValue) {
    return null;
  }

  return buildIstPublishTimestamp(normalizeDateValue(dateValue));
}

function isRolloutBatchDue(batch, nowIso = new Date().toISOString()) {
  if (!batch || !DUE_ROLLOUT_BATCH_STATUSES.has(batch.status)) {
    return false;
  }

  const plannedPublishAt = resolveRolloutBatchPlannedPublishAt(batch);
  if (!plannedPublishAt) {
    return false;
  }

  return new Date(plannedPublishAt).getTime() <= new Date(nowIso).getTime();
}

function trimBlogPostSlug(value, maxLength = BLOG_POST_SLUG_MAX) {
  return String(value || '')
    .slice(0, maxLength)
    .replace(/^-+/, '')
    .replace(/-+$/, '');
}

function toTitleCase(value = '') {
  return String(value || '')
    .replace(/[-_]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function summarizePainPoint(value = '', maxWords = 3) {
  const words = String(value || '')
    .toLowerCase()
    .replace(/[^a-z0-9\s]+/g, ' ')
    .split(/\s+/)
    .filter(Boolean)
    .filter((word) => !PAIN_POINT_STOP_WORDS.has(word));

  return toTitleCase(words.slice(0, maxWords).join(' '));
}

function buildBacklogSeoTitleCandidates(row = {}) {
  const keyword = toTitleCase(row.primary_keyword || row.title || 'Tax Compliance Guide');
  const painLabel = summarizePainPoint(row.supporting_pain_point, 3);
  const toolLabel = toTitleCase(row.tool_context || '');
  const familyLabel = toTitleCase(row.article_family || row.content_type || 'Guide');

  return [
    painLabel && toolLabel ? `${keyword}: ${painLabel} ${toolLabel}` : null,
    painLabel && familyLabel ? `${keyword}: ${painLabel} ${familyLabel}` : null,
    toolLabel && familyLabel ? `${keyword}: ${toolLabel} ${familyLabel}` : null,
    painLabel ? `${keyword}: ${painLabel}` : null,
    toolLabel ? `${keyword}: ${toolLabel}` : null,
    `${keyword}: ${familyLabel}`,
    row.title || null,
  ].filter(Boolean);
}

function buildNumberedSeoTitleCandidate(baseTitle, suffix) {
  const suffixLabel = ` ${suffix}`;
  const availableLength = Math.max(10, BRANDED_TITLE_BASE_MAX - suffixLabel.length);
  const truncatedBase = truncateTitle(baseTitle, availableLength).replace(/\s*[-|:]\s*$/, '');
  return `${truncatedBase}${suffixLabel}`.trim();
}

async function buildUniqueBlogPostSeoTitle(row, queryClient, renderedTitleRegistry = null) {
  const titleRegistry = renderedTitleRegistry || new Set();

  if (titleRegistry.size === 0) {
    const { rows } = await queryClient.query('SELECT title, seo_title FROM blog_posts');
    for (const existingRow of rows) {
      titleRegistry.add(buildPostMetaTitle(existingRow).toLowerCase());
    }
  }

  for (const candidate of buildBacklogSeoTitleCandidates(row)) {
    const normalizedCandidate = truncateTitle(candidate, SEO_TITLE_HARD_MAX).replace(/\s*[-|:]\s*$/, '');
    if (!normalizedCandidate) {
      continue;
    }
    const renderedTitle = buildPostMetaTitle({
      title: row.title,
      seo_title: normalizedCandidate,
    });
    const titleAssessment = assessTitleQuality(renderedTitle, {
      minLength: 35,
      maxLength: SEO_TITLE_HARD_MAX,
      requireBrand: true,
    });
    const titleKey = renderedTitle.toLowerCase();
    if (titleAssessment.ok && !titleRegistry.has(titleKey)) {
      titleRegistry.add(titleKey);
      return normalizedCandidate;
    }
  }

  const keyword = toTitleCase(row.primary_keyword || 'Tax Guide');
  const painLabel = summarizePainPoint(row.supporting_pain_point, 2) || 'Review Notes';
  const familyLabel = toTitleCase(row.article_family || row.content_type || 'Guide');
  const fallbackBaseTitle = `${keyword}: ${painLabel} ${familyLabel}`;
  for (let suffix = 2; suffix <= 5000; suffix += 1) {
    const candidate = buildNumberedSeoTitleCandidate(fallbackBaseTitle, suffix);
    const renderedTitle = buildPostMetaTitle({
      title: row.title,
      seo_title: candidate,
    });
    const titleAssessment = assessTitleQuality(renderedTitle, {
      minLength: 35,
      maxLength: SEO_TITLE_HARD_MAX,
      requireBrand: true,
    });
    const titleKey = renderedTitle.toLowerCase();
    if (titleAssessment.ok && !titleRegistry.has(titleKey)) {
      titleRegistry.add(titleKey);
      return candidate;
    }
  }

  throw new Error('Failed to generate a unique SEO title for the published post.');
}

async function buildUniqueBlogPostSlug(baseValue, queryClient) {
  const fallbackSlug = `post-${Date.now()}`;
  let baseSlug = trimBlogPostSlug(slugify(baseValue) || fallbackSlug);
  if (baseSlug.length < 3) {
    baseSlug = trimBlogPostSlug(fallbackSlug);
  }

  let candidate = baseSlug;
  let suffix = 1;

  while (true) {
    const { rows } = await queryClient.query('SELECT 1 FROM blog_posts WHERE slug = $1 LIMIT 1', [candidate]);
    if (rows.length === 0) {
      return candidate;
    }

    const suffixValue = `-${suffix}`;
    candidate = `${trimBlogPostSlug(baseSlug, BLOG_POST_SLUG_MAX - suffixValue.length)}${suffixValue}`;
    suffix += 1;
  }
}

async function buildUniqueBacklogSlug(baseValue, queryClient) {
  const fallbackSlug = `backlog-${Date.now()}`;
  let baseSlug = trimBlogPostSlug(slugify(baseValue) || fallbackSlug);
  if (baseSlug.length < 3) {
    baseSlug = trimBlogPostSlug(fallbackSlug);
  }

  let candidate = baseSlug;
  let suffix = 1;

  while (true) {
    const { rows } = await queryClient.query('SELECT 1 FROM article_backlog_manifest WHERE slug = $1 LIMIT 1', [candidate]);
    if (rows.length === 0) {
      return candidate;
    }

    const suffixValue = `-${suffix}`;
    candidate = `${trimBlogPostSlug(baseSlug, BLOG_POST_SLUG_MAX - suffixValue.length)}${suffixValue}`;
    suffix += 1;
  }
}

async function buildUniqueBlogPostTitle(baseTitle, queryClient) {
  const title = String(baseTitle || '').trim();
  if (!title) {
    return `Post ${Date.now()}`;
  }

  const titleKey = title.toLowerCase();
  const { rows } = await queryClient.query('SELECT 1 FROM blog_posts WHERE LOWER(title) = $1 LIMIT 1', [titleKey]);
  if (rows.length === 0) {
    return title;
  }

  for (let suffix = 2; suffix <= 500; suffix += 1) {
    const candidate = `${title} ${suffix}`;
    const candidateKey = candidate.toLowerCase();
    const { rows: existing } = await queryClient.query('SELECT 1 FROM blog_posts WHERE LOWER(title) = $1 LIMIT 1', [candidateKey]);
    if (existing.length === 0) {
      return candidate;
    }
  }

  return `${title} ${Date.now()}`;
}

function buildArticleRolloutPlan(totalCount, startDate = new Date().toISOString().slice(0, 10)) {
  const batches = [];
  let remaining = totalCount;
  let batchSequence = 1;
  let nextDate = startDate;

  function pushPhaseBatches(phase, targetCount, batchSize, spacingDays) {
    let phaseRemaining = Math.min(targetCount, remaining);
    while (phaseRemaining > 0) {
      const pageCount = Math.min(batchSize, phaseRemaining);
      batches.push({
        batchKey: `articles-${phase}-${String(batchSequence).padStart(3, '0')}-${nextDate}`,
        phase,
        batchSequence,
        pageCount,
        plannedPublishDate: nextDate,
        plannedPublishAt: buildIstPublishTimestamp(nextDate),
      });
      batchSequence += 1;
      remaining -= pageCount;
      phaseRemaining -= pageCount;
      nextDate = addUtcDays(nextDate, spacingDays);
    }
  }

  if (remaining <= 0) {
    return batches;
  }

  pushPhaseBatches('pilot', Math.min(100, remaining), Math.min(100, remaining), 14);
  if (remaining <= 0) {
    return batches;
  }

  pushPhaseBatches('phase1', 1200, 300, 4);
  if (remaining <= 0) {
    return batches;
  }

  pushPhaseBatches('phase2', 3600, 600, 4);
  if (remaining <= 0) {
    return batches;
  }

  pushPhaseBatches('phase3', remaining, 600, 4);
  return batches;
}

async function seedArticleBacklog(queryClient, targetCount = DEFAULT_BACKLOG_TARGET) {
  const candidates = buildArticleBacklogCandidates(targetCount);
  let insertedCount = 0;
  let updatedCount = 0;

  for (const candidate of candidates) {
    const { rowCount } = await queryClient.query(
      `INSERT INTO article_backlog_manifest (
         backlog_key,
         service_key,
         niche_slug,
         content_type,
         article_family,
         primary_keyword,
         supporting_pain_point,
         tool_context,
         title,
         slug,
         excerpt,
         category,
         content_html,
         quality_score,
         review_required,
         review_status,
         publish_status,
         rollout_phase,
         source_version,
         word_count,
         metadata
       )
       VALUES (
         $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
         $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21::jsonb
       )
       ON CONFLICT (backlog_key) DO UPDATE
       SET title = EXCLUDED.title,
           slug = EXCLUDED.slug,
           excerpt = EXCLUDED.excerpt,
           category = EXCLUDED.category,
           content_html = EXCLUDED.content_html,
           quality_score = EXCLUDED.quality_score,
           review_required = EXCLUDED.review_required,
           rollout_phase = EXCLUDED.rollout_phase,
           source_version = EXCLUDED.source_version,
           word_count = EXCLUDED.word_count,
           metadata = EXCLUDED.metadata,
           updated_at = NOW()
       WHERE article_backlog_manifest.publish_status = 'draft'
         AND article_backlog_manifest.review_status = 'pending'`,
      [
        candidate.backlogKey,
        candidate.serviceKey,
        candidate.nicheSlug,
        candidate.contentType,
        candidate.articleFamily,
        candidate.primaryKeyword,
        candidate.supportingPainPoint,
        candidate.toolContext,
        candidate.title,
        candidate.slug,
        candidate.excerpt,
        candidate.category,
        candidate.contentHtml,
        candidate.qualityScore,
        candidate.reviewRequired,
        candidate.reviewStatus,
        candidate.publishStatus,
        candidate.rolloutPhase,
        candidate.sourceVersion,
        candidate.wordCount,
        JSON.stringify(candidate.metadata),
      ]
    );

    if (rowCount > 0) {
      insertedCount += 1;
    } else {
      updatedCount += 1;
    }
  }

  return {
    targetCount,
    generatedCount: candidates.length,
    insertedCount,
    updatedCount,
  };
}

async function insertArticleBacklogCandidates(queryClient, candidates) {
  const insertedRows = [];

  for (const candidate of candidates) {
    const uniqueSlug = await buildUniqueBacklogSlug(candidate.slug || candidate.title, queryClient);
    const { rows } = await queryClient.query(
      `INSERT INTO article_backlog_manifest (
         backlog_key,
         service_key,
         niche_slug,
         content_type,
         article_family,
         primary_keyword,
         supporting_pain_point,
         tool_context,
         title,
         slug,
         excerpt,
         category,
         content_html,
         quality_score,
         review_required,
         review_status,
         publish_status,
         rollout_phase,
         rollout_batch,
         planned_publish_date,
         planned_publish_at,
         planned_batch_sequence,
         source_version,
         word_count,
         metadata
       )
       VALUES (
         $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
         $11, $12, $13, $14, $15, $16, $17, $18, $19, $20,
         $21, $22, $23, $24, $25::jsonb
       )
       RETURNING *`,
      [
        candidate.backlogKey,
        candidate.serviceKey,
        candidate.nicheSlug,
        candidate.contentType,
        candidate.articleFamily,
        candidate.primaryKeyword,
        candidate.supportingPainPoint,
        candidate.toolContext,
        candidate.title,
        uniqueSlug,
        candidate.excerpt,
        candidate.category,
        candidate.contentHtml,
        candidate.qualityScore,
        candidate.reviewRequired,
        candidate.reviewStatus,
        candidate.publishStatus,
        candidate.rolloutPhase,
        candidate.rolloutBatch || null,
        candidate.plannedPublishDate || null,
        candidate.plannedPublishAt || null,
        candidate.plannedBatchSequence || null,
        candidate.sourceVersion,
        candidate.wordCount,
        JSON.stringify(candidate.metadata || {}),
      ]
    );

    if (rows[0]) {
      insertedRows.push(rows[0]);
    }
  }

  return insertedRows;
}

async function getArticleBacklogStats(queryClient) {
  const [
    totalResult,
    reviewResult,
    publishResult,
    serviceResult,
  ] = await Promise.all([
    queryClient.query('SELECT COUNT(*)::int AS count FROM article_backlog_manifest'),
    queryClient.query(
      `SELECT review_status, COUNT(*)::int AS count
       FROM article_backlog_manifest
       GROUP BY review_status
       ORDER BY review_status`
    ),
    queryClient.query(
      `SELECT publish_status, COUNT(*)::int AS count
       FROM article_backlog_manifest
       GROUP BY publish_status
       ORDER BY publish_status`
    ),
    queryClient.query(
      `SELECT service_key, COUNT(*)::int AS count
       FROM article_backlog_manifest
       GROUP BY service_key
       ORDER BY service_key`
    ),
  ]);

  return {
    totalCount: totalResult.rows[0] ? totalResult.rows[0].count : 0,
    byReviewStatus: reviewResult.rows,
    byPublishStatus: publishResult.rows,
    byService: serviceResult.rows,
    phaseLimits: ARTICLE_PHASE_LIMITS,
  };
}

async function listArticleRolloutBatches(queryClient) {
  const { rows } = await queryClient.query(
    `SELECT batch_key, phase, batch_sequence, page_count, planned_publish_date, planned_publish_at, status, notes, metadata, created_at, updated_at
     FROM article_rollout_batches
     ORDER BY planned_publish_at ASC NULLS LAST, planned_publish_date ASC, batch_sequence ASC`
  );
  return rows.map(mapRolloutBatchRow);
}

async function listTopicPublishHistory(queryClient, options = {}) {
  const limit = Math.max(1, Math.min(Number(options.limit || 10), 50));
  const { rows } = await queryClient.query(
    `SELECT
        arb.batch_key,
        arb.phase,
        arb.page_count,
        arb.planned_publish_date,
        arb.planned_publish_at,
        arb.status,
        arb.metadata,
        arb.created_at,
        arb.updated_at,
        COALESCE(
          JSON_AGG(
            JSON_BUILD_OBJECT(
              'backlogId', abm.id,
              'publishedPostId', bp.id,
              'title', bp.title,
              'slug', bp.slug,
              'category', bp.category,
              'publishedDate', bp.published_date
            )
            ORDER BY bp.published_date DESC, bp.id DESC
          ) FILTER (WHERE bp.id IS NOT NULL),
          '[]'::json
        ) AS published_posts
     FROM article_rollout_batches arb
     LEFT JOIN article_backlog_manifest abm ON abm.rollout_batch = arb.batch_key
     LEFT JOIN blog_posts bp ON bp.id = abm.published_post_id
     WHERE COALESCE(arb.metadata->>'source', '') = 'admin_topic_publish'
     GROUP BY arb.batch_key, arb.phase, arb.page_count, arb.planned_publish_date, arb.planned_publish_at, arb.status, arb.metadata, arb.created_at, arb.updated_at
     ORDER BY COALESCE(arb.planned_publish_at, arb.updated_at) DESC, arb.batch_key DESC
     LIMIT $1`,
    [limit]
  );

  return rows.map((row) => ({
    batchKey: row.batch_key,
    phase: row.phase,
    pageCount: row.page_count,
    plannedPublishDate: normalizeDateValue(row.planned_publish_date),
    plannedPublishAt: normalizeTimestampValue(row.planned_publish_at),
    status: row.status,
    metadata: row.metadata || {},
    publishedPosts: Array.isArray(row.published_posts) ? row.published_posts : [],
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  }));
}

async function listArticleBacklog(queryClient, options = {}) {
  const limit = Math.max(1, Math.min(Number(options.limit || 50), 10000));
  const filters = [];
  const params = [];

  if (options.serviceKey) {
    params.push(options.serviceKey);
    filters.push(`service_key = $${params.length}`);
  }

  if (options.reviewStatus) {
    params.push(options.reviewStatus);
    filters.push(`review_status = $${params.length}`);
  }

  if (options.publishStatus) {
    params.push(options.publishStatus);
    filters.push(`publish_status = $${params.length}`);
  }

  const whereClause = filters.length ? `WHERE ${filters.join(' AND ')}` : '';
  params.push(limit);
  const { rows } = await queryClient.query(
    `SELECT
        id,
        backlog_key,
        service_key,
        niche_slug,
        content_type,
        article_family,
        primary_keyword,
        supporting_pain_point,
        tool_context,
        title,
        slug,
        excerpt,
        category,
        quality_score,
        review_required,
        review_status,
        reviewer_name,
        reviewer_role,
        review_notes,
        reviewed_at,
        publish_status,
        rollout_phase,
        rollout_batch,
        planned_publish_date,
        planned_publish_at,
        planned_batch_sequence,
        source_version,
        word_count,
        published_post_id,
        created_at,
        updated_at
     FROM article_backlog_manifest
     ${whereClause}
     ORDER BY quality_score DESC, id ASC
     LIMIT $${params.length}`,
    params
  );

  return rows.map(mapBacklogRow);
}

async function reviewArticleBacklogItem(queryClient, payload) {
  const { rows } = await queryClient.query(
    `UPDATE article_backlog_manifest
     SET review_status = $2,
         reviewer_name = $3,
         reviewer_role = $4,
         review_notes = $5,
         reviewed_at = NOW()
     WHERE id = $1
     RETURNING *`,
    [
      payload.id,
      payload.reviewStatus,
      payload.reviewerName,
      payload.reviewerRole || null,
      payload.reviewNotes || null,
    ]
  );

  return rows[0] ? mapBacklogRow(rows[0]) : null;
}

async function scheduleArticleBacklogRollout(queryClient, payload = {}) {
  const startDate = payload.startDate || new Date().toISOString().slice(0, 10);
  await queryClient.query(
    `UPDATE article_backlog_manifest
     SET rollout_batch = NULL,
         planned_publish_date = NULL,
         planned_publish_at = NULL,
         planned_batch_sequence = NULL
     WHERE publish_status = 'draft'`
  );

  const eligibleRows = await queryClient.query(
    `SELECT id
     FROM article_backlog_manifest
     WHERE publish_status = 'draft'
     ORDER BY quality_score DESC, id ASC`
  );

  const draftIds = eligibleRows.rows.map((row) => row.id);
  if (draftIds.length === 0) {
    return [];
  }

  const batches = buildArticleRolloutPlan(draftIds.length, startDate);
  let cursor = 0;

  for (const batch of batches) {
    const ids = draftIds.slice(cursor, cursor + batch.pageCount);
    cursor += batch.pageCount;

    await queryClient.query(
      `INSERT INTO article_rollout_batches (
         batch_key, phase, batch_sequence, page_count, planned_publish_date, planned_publish_at, status, notes, metadata
       )
       VALUES ($1, $2, $3, $4, $5, $6, 'scheduled', $7, $8::jsonb)
       ON CONFLICT (batch_key) DO UPDATE
       SET phase = EXCLUDED.phase,
           batch_sequence = EXCLUDED.batch_sequence,
           page_count = EXCLUDED.page_count,
           planned_publish_date = EXCLUDED.planned_publish_date,
           planned_publish_at = EXCLUDED.planned_publish_at,
           status = EXCLUDED.status,
           notes = EXCLUDED.notes,
           metadata = EXCLUDED.metadata,
           updated_at = NOW()`,
      [
        batch.batchKey,
        batch.phase,
        batch.batchSequence,
        batch.pageCount,
        batch.plannedPublishDate,
        batch.plannedPublishAt,
        'Checklist-compliant rollout schedule. Publication still requires review approval and phase-gate clearance.',
        JSON.stringify({
          source: 'article_backlog_schedule_v1',
          reviewGate: 'required',
        }),
      ]
    );

    await queryClient.query(
      `UPDATE article_backlog_manifest
       SET rollout_phase = $2,
           rollout_batch = $3,
           planned_publish_date = $4,
           planned_publish_at = $5,
           planned_batch_sequence = $6
       WHERE id = ANY($1::bigint[])`,
      [ids, batch.phase, batch.batchKey, batch.plannedPublishDate, batch.plannedPublishAt, batch.batchSequence]
    );
  }

  return batches;
}

function resolvePhaseLimit(phase) {
  return ARTICLE_PHASE_LIMITS[phase] || null;
}

async function publishBacklogRows(queryClient, rows, payload) {
  const published = [];
  const publishDate = payload.publishDate || new Date().toISOString().slice(0, 10);
  const renderedTitleRegistry = new Set();

  for (const row of rows) {
    const publishSlug = await buildUniqueBlogPostSlug(row.slug || row.title, queryClient);
    const publishSeoTitle = await buildUniqueBlogPostSeoTitle(row, queryClient, renderedTitleRegistry);
    const publishTitle = await buildUniqueBlogPostTitle(row.title, queryClient);
    const inserted = await queryClient.query(
      `INSERT INTO blog_posts (title, seo_title, excerpt, category, published_date, author, image, content, slug)
       VALUES ($1, $2, $3, $4, $5, $6, '', $7, $8)
       RETURNING id, slug`,
      [
        publishTitle,
        publishSeoTitle,
        row.excerpt,
        row.category,
        publishDate,
        BRAND_NAME,
        row.content_html,
        publishSlug,
      ]
    );

    const publishedPostId = inserted.rows[0].id;
    await queryClient.query(
      `UPDATE article_backlog_manifest
       SET publish_status = 'published',
           rollout_phase = $2,
           rollout_batch = $3,
           published_post_id = $4,
           updated_at = NOW()
       WHERE id = $1`,
      [row.id, payload.phase, payload.batchKey || null, publishedPostId]
    );

    published.push({
      backlogId: row.id,
      publishedPostId,
      slug: inserted.rows[0].slug,
      title: row.title,
    });
  }

  return published;
}

async function updateRolloutBatchState(queryClient, payload) {
  const existingMetadata = payload.metadata || {};
  await queryClient.query(
    `UPDATE article_rollout_batches
     SET status = $2,
         notes = $3,
         metadata = COALESCE(metadata, '{}'::jsonb) || $4::jsonb,
         updated_at = NOW()
     WHERE batch_key = $1`,
    [
      payload.batchKey,
      payload.status,
      payload.notes || null,
      JSON.stringify(existingMetadata),
    ]
  );
}

async function publishArticleBacklogBatch(queryClient, payload) {
  const phaseLimit = resolvePhaseLimit(payload.phase);
  if (!phaseLimit) {
    throw new Error('Unsupported rollout phase. Use pilot, phase1, or phase2.');
  }

  if (!Number.isInteger(payload.count) || payload.count <= 0) {
    throw new Error('Publish count must be a positive integer.');
  }

  if (payload.count > phaseLimit) {
    throw new Error(`Phase ${payload.phase} cannot publish more than ${phaseLimit} articles in one batch.`);
  }

  const eligibleRows = await queryClient.query(
    `SELECT *
     FROM article_backlog_manifest
     WHERE publish_status = 'draft'
       AND review_status = 'approved'
     ORDER BY quality_score DESC, id ASC
     LIMIT $1`,
    [payload.count]
  );

  if (eligibleRows.rows.length === 0) {
    return [];
  }

  return publishBacklogRows(queryClient, eligibleRows.rows, payload);
}

async function autoPublishDueArticleRolloutBatches(queryClient, payload = {}) {
  const nowIso = payload.nowIso || new Date().toISOString();
  const parsedMaxBatches = Number(payload.maxBatches || 1);
  const maxBatches = Number.isInteger(parsedMaxBatches)
    ? Math.max(1, Math.min(parsedMaxBatches, 10))
    : 1;

  const { rows } = await queryClient.query(
    `SELECT batch_key, phase, batch_sequence, page_count, planned_publish_date, planned_publish_at, status, notes, metadata, created_at, updated_at
     FROM article_rollout_batches
     WHERE status = ANY($1::text[])
       AND COALESCE(planned_publish_at, (planned_publish_date::text || ' 04:30:00+00')::timestamptz) <= $2::timestamptz
     ORDER BY COALESCE(planned_publish_at, (planned_publish_date::text || ' 04:30:00+00')::timestamptz) ASC, batch_sequence ASC
     LIMIT $3
     FOR UPDATE SKIP LOCKED`,
    [Array.from(DUE_ROLLOUT_BATCH_STATUSES), nowIso, maxBatches]
  );

  const dueBatches = rows.map(mapRolloutBatchRow);
  const results = [];

  for (const batch of dueBatches) {
    const batchRowsResult = await queryClient.query(
      `SELECT *
       FROM article_backlog_manifest
       WHERE rollout_batch = $1
         AND publish_status = 'draft'
       ORDER BY quality_score DESC, id ASC
       FOR UPDATE SKIP LOCKED`,
      [batch.batchKey]
    );

    const approvedRows = batchRowsResult.rows.filter((row) => row.review_status === 'approved');

    if (approvedRows.length < batch.pageCount) {
      await updateRolloutBatchState(queryClient, {
        batchKey: batch.batchKey,
        status: 'blocked',
        notes: `Due batch is blocked: ${approvedRows.length}/${batch.pageCount} scheduled backlog items are approved and ready.`,
        metadata: {
          autoPublishStatus: 'blocked',
          approvedCount: approvedRows.length,
          requiredCount: batch.pageCount,
          lastBlockedAt: nowIso,
        },
      });

      results.push({
        batchKey: batch.batchKey,
        phase: batch.phase,
        status: 'blocked',
        plannedPublishAt: resolveRolloutBatchPlannedPublishAt(batch),
        approvedCount: approvedRows.length,
        requiredCount: batch.pageCount,
        publishedCount: 0,
      });
      continue;
    }

    const published = await publishBacklogRows(
      queryClient,
      approvedRows.slice(0, batch.pageCount),
      {
        phase: batch.phase,
        batchKey: batch.batchKey,
        publishDate: batch.plannedPublishDate || nowIso.slice(0, 10),
      }
    );

    await updateRolloutBatchState(queryClient, {
      batchKey: batch.batchKey,
      status: 'published',
      notes: `Automatically published ${published.length}/${batch.pageCount} scheduled backlog articles.`,
      metadata: {
        autoPublishStatus: 'published',
        autoPublishedAt: nowIso,
        publishedCount: published.length,
        publishedPostIds: published.map((item) => item.publishedPostId),
      },
    });

    results.push({
      batchKey: batch.batchKey,
      phase: batch.phase,
      status: 'published',
      plannedPublishAt: resolveRolloutBatchPlannedPublishAt(batch),
      publishedCount: published.length,
      requiredCount: batch.pageCount,
      published,
    });
  }

  return results;
}

async function backfillPublishedBacklogSeoTitles(queryClient) {
  const { rows } = await queryClient.query(
    `SELECT
        bp.id AS post_id,
        bp.title AS post_title,
        bp.seo_title,
        abm.title,
        abm.primary_keyword,
        abm.supporting_pain_point,
        abm.tool_context,
        abm.article_family,
        abm.content_type
     FROM article_backlog_manifest abm
     INNER JOIN blog_posts bp ON bp.id = abm.published_post_id
     WHERE abm.publish_status = 'published'
     ORDER BY abm.id ASC`
  );

  if (rows.length === 0) {
    return [];
  }

  const { rows: existingPosts } = await queryClient.query('SELECT id, title, seo_title FROM blog_posts');
  const renderedTitleCounts = new Map();
  for (const existingPost of existingPosts) {
    const renderedTitleKey = buildPostMetaTitle(existingPost).toLowerCase();
    renderedTitleCounts.set(renderedTitleKey, (renderedTitleCounts.get(renderedTitleKey) || 0) + 1);
  }

  const repairTargets = rows.filter((row) => {
    const renderedTitle = buildPostMetaTitle({
      title: row.post_title,
      seo_title: row.seo_title,
    });
    const assessment = assessTitleQuality(renderedTitle, {
      minLength: 35,
      maxLength: SEO_TITLE_HARD_MAX,
      requireBrand: true,
    });
    return !assessment.ok || (renderedTitleCounts.get(renderedTitle.toLowerCase()) || 0) > 1;
  });

  if (repairTargets.length === 0) {
    return [];
  }

  const repairTargetIds = new Set(repairTargets.map((row) => Number(row.post_id)));
  const renderedTitleRegistry = new Set();
  for (const existingPost of existingPosts) {
    if (!repairTargetIds.has(Number(existingPost.id))) {
      renderedTitleRegistry.add(buildPostMetaTitle(existingPost).toLowerCase());
    }
  }

  const repairs = [];
  for (const row of repairTargets) {
    const seoTitle = await buildUniqueBlogPostSeoTitle(row, queryClient, renderedTitleRegistry);
    await queryClient.query(
      'UPDATE blog_posts SET seo_title = $2, updated_at = NOW() WHERE id = $1',
      [row.post_id, seoTitle]
    );
    repairs.push({
      postId: row.post_id,
      title: row.post_title,
      seoTitle,
    });
  }

  return repairs;
}

async function publishTopicArticleBatch(queryClient, payload = {}) {
  const requestedTopic = String(payload.topic || '').trim();
  if (!requestedTopic) {
    throw new Error('Topic is required.');
  }

  const requestedCount = Number(payload.count || DEFAULT_TOPIC_ARTICLE_COUNT);
  const count = Number.isInteger(requestedCount)
    ? Math.max(1, Math.min(requestedCount, DEFAULT_TOPIC_ARTICLE_COUNT))
    : DEFAULT_TOPIC_ARTICLE_COUNT;
  const generationKey = String(payload.generationKey || `topic-${Date.now().toString(36)}`);
  const batchDate = payload.publishDate || new Date().toISOString().slice(0, 10);
  const plannedPublishAt = payload.plannedPublishAt || new Date().toISOString();
  const reviewerName = payload.reviewerName || 'Topic backlog autopublisher';
  const reviewerRole = payload.reviewerRole || 'System';
  const reviewNotes = payload.reviewNotes
    || `Auto-approved for immediate topic publish from admin request: ${requestedTopic}`;

  const topicBatch = buildTopicArticleBacklogCandidates(requestedTopic, {
    count,
    generationKey,
  });

  const batchKey = `topic-${slugify(topicBatch.normalizedTopic).slice(0, 48) || 'custom-topic'}-${generationKey}`;
  const candidates = topicBatch.candidates.map((candidate) => ({
    ...candidate,
    rolloutBatch: batchKey,
    plannedPublishDate: batchDate,
    plannedPublishAt,
    plannedBatchSequence: 1,
  }));

  if (candidates.length === 0) {
    throw new Error('No article candidates were generated for this topic.');
  }

  await queryClient.query(
    `INSERT INTO article_rollout_batches (
       batch_key, phase, batch_sequence, page_count, planned_publish_date, planned_publish_at, status, notes, metadata
     )
     VALUES ($1, 'pilot', 1, $2, $3, $4, 'planned', $5, $6::jsonb)`,
    [
      batchKey,
      candidates.length,
      batchDate,
      plannedPublishAt,
      'Immediate topic-driven publish batch created from admin workflow.',
      JSON.stringify({
        source: 'admin_topic_publish',
        requestedTopic: topicBatch.normalizedTopic,
        generationKey,
      }),
    ]
  );

  const insertedRows = await insertArticleBacklogCandidates(queryClient, candidates);
  const insertedIds = insertedRows.map((row) => row.id);

  if (insertedIds.length !== candidates.length) {
    throw new Error('Failed to create the full topic backlog batch.');
  }

  await queryClient.query(
    `UPDATE article_backlog_manifest
     SET review_status = 'approved',
         reviewer_name = $2,
         reviewer_role = $3,
         review_notes = $4,
         reviewed_at = NOW(),
         updated_at = NOW()
     WHERE id = ANY($1::bigint[])
     RETURNING *`,
    [
      insertedIds,
      reviewerName,
      reviewerRole,
      reviewNotes,
    ]
  );

  const approvedRows = await queryClient.query(
    `SELECT *
     FROM article_backlog_manifest
     WHERE id = ANY($1::bigint[])
     ORDER BY quality_score DESC, id ASC`,
    [insertedIds]
  );

  const published = await publishBacklogRows(queryClient, approvedRows.rows, {
    phase: 'pilot',
    batchKey,
    publishDate: batchDate,
  });

  await updateRolloutBatchState(queryClient, {
    batchKey,
    status: 'published',
    notes: `Published ${published.length} topic-driven backlog articles immediately after generation.`,
    metadata: {
      requestedTopic: topicBatch.normalizedTopic,
      generationKey,
      publishedCount: published.length,
      publishedPostIds: published.map((item) => item.publishedPostId),
      serviceKey: topicBatch.serviceKey,
      publishedAt: plannedPublishAt,
    },
  });

  return {
    topic: topicBatch.normalizedTopic,
    serviceKey: topicBatch.serviceKey,
    serviceLabel: topicBatch.serviceLabel,
    batchKey,
    requestedCount: count,
    generatedCount: candidates.length,
    publishedCount: published.length,
    published,
  };
}

module.exports = {
  ARTICLE_PHASE_LIMITS,
  DUE_ROLLOUT_BATCH_STATUSES,
  autoPublishDueArticleRolloutBatches,
  backfillPublishedBacklogSeoTitles,
  buildIstPublishTimestamp,
  buildArticleRolloutPlan,
  buildBacklogSeoTitleCandidates,
  buildUniqueBlogPostSlug,
  buildUniqueBacklogSlug,
  buildUniqueBlogPostSeoTitle,
  getArticleBacklogStats,
  insertArticleBacklogCandidates,
  isRolloutBatchDue,
  listArticleBacklog,
  listArticleRolloutBatches,
  listTopicPublishHistory,
  mapBacklogRow,
  mapRolloutBatchRow,
  publishTopicArticleBatch,
  publishArticleBacklogBatch,
  publishBacklogRows,
  resolvePhaseLimit,
  resolveRolloutBatchPlannedPublishAt,
  reviewArticleBacklogItem,
  scheduleArticleBacklogRollout,
  updateRolloutBatchState,
  seedArticleBacklog,
};
