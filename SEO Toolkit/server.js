require('./env');

const express = require('express');
const cors = require('cors');
const path = require('path');
const { Pool } = require('pg');
const { performance } = require('perf_hooks');
const { validateSiteSeo } = require('./validate-seo');
const { applySchema, auditStoredPosts, rebuildAndValidate, runPreflight } = require('./preflight');
const { syncPageInventory, upsertSeoMetrics } = require('./seo-ops');
const {
  getArticleBacklogStats,
  listArticleBacklog,
  listArticleRolloutBatches,
  listTopicPublishHistory,
  publishTopicArticleBatch,
  reviewArticleBacklogItem,
} = require('./article-backlog-ops');
const {
  createHumanReview,
  fetchPseoDashboard,
  listPseoManifest,
  recordPseoFeedback,
  syncPseoManifest,
} = require('./pseo-ops');
const { buildImageScorecard } = require('./seo-image-scorecard');
const { normalizeStoredImageMetadata, syncGovernedArticleImages } = require('./article-image-governance');
const {
  createSeoAlert,
  recordRequestEvent,
  recordVitalMeasurement,
} = require('./seo-observability');
const { decorateRequestMetadata } = require('./geo-signals');
const { buildSeoReportCard } = require('./seo-report-card');
const {
  buildAllowedOrigins,
  createCorsOriginValidator,
  createLimiter,
  issueCsrfToken,
  requireCsrf,
  sanitizeRichHtml,
  sanitizeText,
} = require('./security');
const {
  SEO_TITLE_HARD_MAX,
  SEO_DESCRIPTION_RECOMMENDED_MIN,
  SEO_DESCRIPTION_HARD_MAX,
  normalizeWhitespace,
  isGenericTitle,
  buildMetaDescription,
  assessDescriptionQuality,
} = require('./shared/seo-title-policy');
const {
  CONTENT_PHILOSOPHY_STATEMENT,
  CONTENT_TYPE_MATRIX,
  EDITORIAL_POLICY,
  TAXONOMY_VERSION,
  TWO_QUESTION_TEST,
  taxonomy,
} = require('./pseo-config');
const { BRAND_NAME, CONTENT_LANGUAGE } = require('./tenant-config');

const app = express();
const port = Number(process.env.PORT || 4000);
const seoAdminPagePath = path.join(__dirname, 'admin-ui', 'seo', 'index.html');
app.set('trust proxy', 1);

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
});

app.disable('x-powered-by');

const allowedOrigins = buildAllowedOrigins();
app.use(cors({
  origin: createCorsOriginValidator(),
  credentials: true,
}));
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: false }));

const mutationLimiter = createLimiter({
  windowMs: 15 * 60 * 1000,
  limit: 30,
  message: 'Too many write operations from this IP',
});
const leadLimiter = createLimiter({
  windowMs: 60 * 60 * 1000,
  limit: 12,
  message: 'Too many lead submissions from this IP',
});
const readLimiter = createLimiter({
  windowMs: 60 * 1000,
  limit: 240,
  message: 'Too many API reads from this IP',
  skip: (req) => !req.path.startsWith('/api/'),
});

app.use((req, res, next) => {
  res.setHeader('Content-Language', CONTENT_LANGUAGE);
  res.locals.requestStart = performance.now();
  next();
});

app.use(readLimiter);

app.get(['/admin/seo', '/admin/seo/'], (_req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  return res.sendFile(seoAdminPagePath);
});

app.get('/admin/seo/index.html', (_req, res) => {
  return res.redirect(301, '/admin/seo');
});

app.use((req, res, next) => {
  res.on('finish', () => {
    const requestTimeMs = performance.now() - (res.locals.requestStart || performance.now());
    const statusCode = res.statusCode;
    const requestPath = req.originalUrl || req.path || '/';
    const isTracked = statusCode >= 300
      || requestPath.startsWith('/api/seo')
      || requestPath === '/health/seo'
      || requestPath === '/api/leads';

    if (!isTracked) {
      return;
    }

    const eventType = statusCode >= 500
      ? 'server_error'
      : statusCode === 404
        ? 'not_found'
        : statusCode >= 300 && statusCode < 400
          ? 'redirect'
          : requestPath.includes('sitemap') || requestPath.includes('robots')
            ? 'crawler_asset'
            : 'request';

    recordRequestEvent(pool, {
      eventSource: 'api',
      eventType,
      requestMethod: req.method,
      requestPath,
      statusCode,
      requestTimeMs,
      referrer: req.get('referer') || '',
      userAgent: req.get('user-agent') || '',
      ipAddress: req.ip,
      metadata: decorateRequestMetadata({
        query: req.query || {},
      }, {
        referrer: req.get('referer') || '',
        userAgent: req.get('user-agent') || '',
      }),
    }).catch((error) => {
      console.error('Failed to record SEO request event:', error.message);
    });
  });
  next();
});

const mapRowToPost = (row) => ({
  id: row.id,
  title: row.title,
  seoTitle: row.seo_title || '',
  excerpt: row.excerpt,
  category: row.category,
  date: row.published_date,
  author: row.author,
  image: row.image || '',
  imageMetadata: normalizeStoredImageMetadata(row.image_metadata),
  content: row.content,
  slug: row.slug,
  createdAt: row.created_at,
  updatedAt: row.updated_at,
});

const mapInventoryRow = (row) => ({
  canonicalPath: row.canonical_path,
  pageFamily: row.page_family,
  title: row.title,
  h1: row.h1,
  parentPath: row.parent_path,
  publishStatus: row.publish_status,
  uniquenessScore: Number(row.uniqueness_score || 0),
  moduleCount: row.module_count,
  searchIntent: row.search_intent,
  eligibilityIssues: row.eligibility_issues || [],
  updatedAt: row.updated_at,
});

const mapPseoManifestRow = (row) => ({
  canonicalPath: row.canonical_path,
  pageFamily: row.page_family,
  contentType: row.content_type,
  nicheSlug: row.niche_slug,
  taxonomyVersion: row.taxonomy_version,
  schemaVersion: row.schema_version,
  contentPhilosophyVersion: row.content_philosophy_version,
  titleTemplate: row.title_template,
  qualityScore: Number(row.quality_score || 0),
  qualityStatus: row.quality_status,
  qualityBreakdown: row.quality_breakdown || {},
  validationErrors: row.validation_errors || [],
  reviewRequired: Boolean(row.review_required),
  reviewStatus: row.review_status,
  reviewRoute: row.review_route,
  reviewerName: row.reviewer_name,
  reviewerRole: row.reviewer_role,
  reviewedAt: row.reviewed_at,
  rolloutBatch: row.rollout_batch,
  publishStatus: row.publish_status,
  sourceKind: row.source_kind,
  citationsCount: row.citations_count,
  internalLinkCount: row.internal_link_count,
  wordCount: row.word_count,
  generatedAt: row.generated_at,
  publishedAt: row.published_at,
  lastUpdated: row.last_updated,
  metadata: row.metadata || {},
});

const generateSlug = (title) =>
  String(title)
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

const containsDataUri = (value = '') => /^data:/i.test(String(value || '').trim()) || /src\s*=\s*["']data:/i.test(String(value || ''));

const generateLeadSource = (payload = {}) => {
  if (payload.pageFamily) {
    return `website:${payload.pageFamily}`;
  }
  return 'website';
};

const buildUniqueSlug = async (title, excludeId = null, queryClient = pool) => {
  const baseSlug = generateSlug(title) || `post-${Date.now()}`;
  let candidate = baseSlug;
  let suffix = 1;

  while (true) {
    const params = excludeId ? [candidate, excludeId] : [candidate];
    const query = excludeId
      ? 'SELECT 1 FROM blog_posts WHERE slug = $1 AND id <> $2 LIMIT 1'
      : 'SELECT 1 FROM blog_posts WHERE slug = $1 LIMIT 1';
    const { rows } = await queryClient.query(query, params);

    if (rows.length === 0) {
      return candidate;
    }

    candidate = `${baseSlug}-${suffix}`;
    suffix += 1;
  }
};

const normalizeOptionalSeoTitle = (value) => {
  if (value === undefined || value === null) {
    return null;
  }

  const normalized = String(value).replace(/\s+/g, ' ').trim();
  return normalized || null;
};

const validatePostPayload = (payload) => {
  const required = ['title', 'excerpt', 'category', 'date', 'content'];
  for (const key of required) {
    if (!payload[key] || String(payload[key]).trim() === '') {
      return `Field '${key}' is required`;
    }
  }

  const normalizedTitle = normalizeWhitespace(payload.title);
  if (isGenericTitle(normalizedTitle)) {
    return 'Post title is too generic for a searchable article page';
  }

  const excerptMetaDescription = buildMetaDescription(payload.excerpt, {
    stripHtml: true,
    maxLength: SEO_DESCRIPTION_HARD_MAX,
  });
  const descriptionAssessment = assessDescriptionQuality(excerptMetaDescription, {
    minLength: SEO_DESCRIPTION_RECOMMENDED_MIN,
    maxLength: SEO_DESCRIPTION_HARD_MAX,
  });
  if (!descriptionAssessment.ok) {
    return descriptionAssessment.issues[0];
  }

  const normalizedSeoTitle = normalizeOptionalSeoTitle(payload.seoTitle || payload.seo_title);
  if (normalizedSeoTitle) {
    if (normalizedSeoTitle.length > SEO_TITLE_HARD_MAX) {
      return `SEO title must be ${SEO_TITLE_HARD_MAX} characters or fewer`;
    }

    if (isGenericTitle(normalizedSeoTitle)) {
      return 'SEO title is too generic; use a descriptive result title';
    }
  }

  if (payload.image && containsDataUri(payload.image)) {
    return 'Featured image must be a public HTTPS URL or static asset path, not a data URI';
  }

  if (containsDataUri(payload.content)) {
    return 'Content cannot contain inline data URI images; use hosted image URLs instead';
  }

  return null;
};

const validateLeadPayload = (payload) => {
  const required = ['name', 'email', 'message'];
  for (const key of required) {
    if (!payload[key] || String(payload[key]).trim() === '') {
      return `Field '${key}' is required`;
    }
  }

  const email = String(payload.email || '').trim();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return 'A valid email address is required';
  }

  if (String(payload.message).trim().length < 10) {
    return 'Message must be at least 10 characters';
  }

  return null;
};

const validatePseoFeedbackPayload = (payload) => {
  const canonicalPath = String(payload.canonicalPath || '').trim();
  const response = String(payload.response || '').trim();
  if (!canonicalPath.startsWith('/')) {
    return 'A canonical path is required';
  }
  if (!['helpful', 'not_helpful'].includes(response)) {
    return 'Feedback response must be helpful or not_helpful';
  }
  if (payload.suggestion && String(payload.suggestion).trim().length > 1500) {
    return 'Feedback suggestion is too long';
  }
  return null;
};

const validateHumanReviewPayload = (payload) => {
  const canonicalPath = String(payload.canonicalPath || '').trim();
  const reviewerName = String(payload.reviewerName || '').trim();
  const decision = String(payload.decision || '').trim();
  if (!canonicalPath.startsWith('/')) {
    return 'A canonical path is required';
  }
  if (!reviewerName) {
    return 'Reviewer name is required';
  }
  if (!['approved', 'changes_requested', 'rejected'].includes(decision)) {
    return 'Decision must be approved, changes_requested, or rejected';
  }
  return null;
};

const validateArticleBacklogReviewPayload = (payload) => {
  const reviewerName = String(payload.reviewerName || '').trim();
  const reviewStatus = String(payload.reviewStatus || '').trim();
  if (!reviewerName) {
    return 'Reviewer name is required';
  }
  if (!['approved', 'changes_requested', 'rejected'].includes(reviewStatus)) {
    return 'Review status must be approved, changes_requested, or rejected';
  }
  return null;
};

const validateTopicPublishPayload = (payload) => {
  const topic = String(payload.topic || '').trim();
  if (!topic) {
    return 'Topic is required';
  }
  if (topic.length < 4) {
    return 'Topic must be at least 4 characters';
  }
  if (topic.length > 140) {
    return 'Topic must be 140 characters or fewer';
  }
  return null;
};

const normalizePostPayload = (payload) => ({
  title: normalizeWhitespace(sanitizeText(payload.title || '')),
  seoTitle: normalizeOptionalSeoTitle(sanitizeText(payload.seoTitle || payload.seo_title || '')),
  excerpt: normalizeWhitespace(sanitizeText(payload.excerpt || '')),
  category: normalizeWhitespace(sanitizeText(payload.category || '')).toLowerCase(),
  date: payload.date,
  author: normalizeWhitespace(sanitizeText(payload.author || BRAND_NAME)),
  image: normalizeWhitespace(payload.image || ''),
  imageMetadata: normalizeStoredImageMetadata(payload.imageMetadata || payload.image_metadata),
  content: sanitizeRichHtml(payload.content || ''),
});

const normalizeLeadPayload = (payload) => ({
  name: normalizeWhitespace(sanitizeText(payload.name)),
  email: normalizeWhitespace(sanitizeText(payload.email)),
  phone: normalizeWhitespace(sanitizeText(payload.phone || '')),
  message: normalizeWhitespace(sanitizeText(payload.message)),
  pageFamily: normalizeWhitespace(sanitizeText(payload.pageFamily || '')),
  landingPath: normalizeWhitespace(sanitizeText(payload.landingPath || '')),
  referrer: normalizeWhitespace(sanitizeText(payload.referrer || '')),
  source: generateLeadSource(payload),
});

const rebuildStaticSite = async (queryClient = pool) => {
  await rebuildAndValidate(queryClient);
};

app.use('/api/', (req, res, next) => {
  if (req.method === 'GET' || req.method === 'HEAD') {
    res.setHeader('Cache-Control', 'private, max-age=60, stale-while-revalidate=300');
  } else {
    res.setHeader('Cache-Control', 'no-store');
  }
  next();
});

app.get('/health', async (_req, res) => {
  try {
    await pool.query('SELECT 1');
    res.json({ ok: true });
  } catch (error) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

app.get('/api/session/csrf', (req, res) => {
  const csrfToken = issueCsrfToken(req, res);
  res.json({ csrfToken, allowedOrigins });
});

app.get('/health/seo', async (_req, res) => {
  try {
    const auditIssues = await auditStoredPosts(pool, 25);
    const pageValidation = await validateSiteSeo();
    const { rows } = await pool.query(
      `SELECT publish_status, COUNT(*)::int AS count
       FROM seo_page_inventory
       GROUP BY publish_status`
    );
    res.json({
      ok: auditIssues.length === 0 && pageValidation.ok === true,
      auditIssues,
      checkedCanonicalTitles: pageValidation.checkedCanonicalTitles,
      checkedCanonicalHeadings: pageValidation.checkedCanonicalHeadings,
      pageInventory: rows,
    });
  } catch (error) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

app.get('/api/posts', async (_req, res) => {
  try {
    const { rows } = await pool.query('SELECT * FROM blog_posts ORDER BY published_date DESC, id DESC');
    res.json(rows.map(mapRowToPost));
  } catch (error) {
    res.status(500).json({ message: 'Failed to fetch posts', error: error.message });
  }
});

app.get('/api/posts/slug/:slug', async (req, res) => {
  const slug = String(req.params.slug || '').trim().toLowerCase();
  if (!slug) {
    return res.status(400).json({ message: 'Invalid post slug' });
  }

  try {
    const { rows } = await pool.query('SELECT * FROM blog_posts WHERE slug = $1', [slug]);
    if (rows.length === 0) {
      return res.status(404).json({ message: 'Post not found' });
    }
    return res.json(mapRowToPost(rows[0]));
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch post', error: error.message });
  }
});

app.get('/api/posts/:id', async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id <= 0) {
    return res.status(400).json({ message: 'Invalid post id' });
  }

  try {
    const { rows } = await pool.query('SELECT * FROM blog_posts WHERE id = $1', [id]);
    if (rows.length === 0) {
      return res.status(404).json({ message: 'Post not found' });
    }
    return res.json(mapRowToPost(rows[0]));
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch post', error: error.message });
  }
});

app.post('/api/seo/vitals', async (req, res) => {
  const canonicalPath = normalizeWhitespace(sanitizeText(req.body.canonicalPath || ''));
  const metricName = normalizeWhitespace(sanitizeText(req.body.metricName || ''));
  const metricValue = Number(req.body.metricValue);
  const metricRating = normalizeWhitespace(sanitizeText(req.body.metricRating || 'needs-improvement'));
  if (!canonicalPath || !metricName || !Number.isFinite(metricValue)) {
    return res.status(400).json({ message: 'Invalid vitals payload' });
  }

  try {
    await recordVitalMeasurement(pool, {
      canonicalPath,
      metricName,
      metricValue,
      metricRating,
      userAgent: req.get('user-agent') || '',
      metadata: req.body.metadata || {},
    });
    return res.status(202).json({
      ok: true,
      synthetic: req.body.metadata?.synthetic === true,
    });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to record vitals metric', error: error.message });
  }
});

app.post('/api/posts', mutationLimiter, requireCsrf, async (req, res) => {
  const normalizedPayload = normalizePostPayload(req.body);
  const validationError = validatePostPayload(normalizedPayload);
  if (validationError) {
    return res.status(400).json({ message: validationError });
  }

  try {
    const slug = await buildUniqueSlug(normalizedPayload.title);
    const { rows } = await pool.query(
      `INSERT INTO blog_posts (title, seo_title, excerpt, category, published_date, author, image, image_metadata, content, slug)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9, $10)
       RETURNING *`,
      [
        normalizedPayload.title,
        normalizeOptionalSeoTitle(normalizedPayload.seoTitle),
        normalizedPayload.excerpt,
        normalizedPayload.category,
        normalizedPayload.date,
        normalizedPayload.author,
        normalizedPayload.image || '',
        JSON.stringify(normalizedPayload.imageMetadata || {}),
        normalizedPayload.content,
        slug,
      ]
    );

    await syncGovernedArticleImages(pool, {
      postIds: [rows[0].id],
    });
    const refreshed = await pool.query('SELECT * FROM blog_posts WHERE id = $1', [rows[0].id]);
    await rebuildStaticSite();

    return res.status(201).json(mapRowToPost(refreshed.rows[0] || rows[0]));
  } catch (error) {
    return res.status(500).json({ message: 'Failed to create post', error: error.message });
  }
});

app.put('/api/posts/:id', mutationLimiter, requireCsrf, async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id <= 0) {
    return res.status(400).json({ message: 'Invalid post id' });
  }

  const normalizedPayload = normalizePostPayload(req.body);
  const validationError = validatePostPayload(normalizedPayload);
  if (validationError) {
    return res.status(400).json({ message: validationError });
  }

  try {
    const slug = await buildUniqueSlug(normalizedPayload.title, id);
    const { rows } = await pool.query(
      `UPDATE blog_posts
       SET title = $1,
           seo_title = $2,
           excerpt = $3,
           category = $4,
           published_date = $5,
           author = $6,
           image = $7,
           image_metadata = $8::jsonb,
           content = $9,
           slug = $10
       WHERE id = $11
      RETURNING *`,
      [
        normalizedPayload.title,
        normalizeOptionalSeoTitle(normalizedPayload.seoTitle),
        normalizedPayload.excerpt,
        normalizedPayload.category,
        normalizedPayload.date,
        normalizedPayload.author,
        normalizedPayload.image || '',
        JSON.stringify(normalizedPayload.imageMetadata || {}),
        normalizedPayload.content,
        slug,
        id,
      ]
    );

    if (rows.length === 0) {
      return res.status(404).json({ message: 'Post not found' });
    }

    await syncGovernedArticleImages(pool, {
      postIds: [rows[0].id],
    });
    const refreshed = await pool.query('SELECT * FROM blog_posts WHERE id = $1', [rows[0].id]);
    await rebuildStaticSite();

    return res.json(mapRowToPost(refreshed.rows[0] || rows[0]));
  } catch (error) {
    return res.status(500).json({ message: 'Failed to update post', error: error.message });
  }
});

app.delete('/api/posts/:id', mutationLimiter, requireCsrf, async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id <= 0) {
    return res.status(400).json({ message: 'Invalid post id' });
  }

  try {
    const { rowCount } = await pool.query('DELETE FROM blog_posts WHERE id = $1', [id]);
    if (rowCount === 0) {
      return res.status(404).json({ message: 'Post not found' });
    }

    await rebuildStaticSite();

    return res.status(204).send();
  } catch (error) {
    return res.status(500).json({ message: 'Failed to delete post', error: error.message });
  }
});

app.post('/api/posts/import', mutationLimiter, requireCsrf, async (req, res) => {
  const { posts } = req.body;
  if (!Array.isArray(posts)) {
    return res.status(400).json({ message: 'posts array is required' });
  }

  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    await client.query('TRUNCATE TABLE blog_posts RESTART IDENTITY');
    const importedPostIds = [];

    for (const raw of posts) {
      const normalizedPayload = normalizePostPayload(raw);
      const validationError = validatePostPayload(normalizedPayload);
      if (validationError) {
        throw new Error(`Invalid post in import: ${validationError}`);
      }

      const slug = raw.slug && String(raw.slug).trim() ? String(raw.slug).trim() : await buildUniqueSlug(normalizedPayload.title, null, client);
      const inserted = await client.query(
        `INSERT INTO blog_posts (title, seo_title, excerpt, category, published_date, author, image, image_metadata, content, slug)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9, $10)
         RETURNING id`,
        [
          normalizedPayload.title,
          normalizeOptionalSeoTitle(normalizedPayload.seoTitle),
          normalizedPayload.excerpt,
          normalizedPayload.category,
          normalizedPayload.date,
          normalizedPayload.author,
          normalizedPayload.image || '',
          JSON.stringify(normalizedPayload.imageMetadata || {}),
          normalizedPayload.content,
          slug,
        ]
      );
      if (inserted.rows && inserted.rows[0] && inserted.rows[0].id) {
        importedPostIds.push(inserted.rows[0].id);
      }
    }

    await client.query('COMMIT');
    if (importedPostIds.length > 0) {
      await syncGovernedArticleImages(pool, {
        postIds: importedPostIds,
      });
    }
    await rebuildStaticSite();
    return res.json({ message: 'Import successful', count: posts.length });
  } catch (error) {
    await client.query('ROLLBACK');
    return res.status(400).json({ message: error.message || 'Import failed' });
  } finally {
    client.release();
  }
});

app.post('/api/leads', leadLimiter, requireCsrf, async (req, res) => {
  const validationError = validateLeadPayload(req.body);
  if (validationError) {
    return res.status(400).json({ message: validationError });
  }

  const payload = normalizeLeadPayload(req.body);

  try {
    const { rows } = await pool.query(
      `INSERT INTO contact_leads (name, email, phone, message, page_family, landing_path, referrer, source)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
       RETURNING id, created_at`,
      [
        payload.name,
        payload.email,
        payload.phone || null,
        payload.message,
        payload.pageFamily || null,
        payload.landingPath || null,
        payload.referrer || null,
        payload.source,
      ]
    );

    return res.status(201).json({ ok: true, id: rows[0].id, createdAt: rows[0].created_at });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to save lead', error: error.message });
  }
});

app.get('/api/seo/pages', async (_req, res) => {
  try {
    const { rows } = await pool.query('SELECT * FROM seo_page_inventory ORDER BY page_family, canonical_path');
    return res.json(rows.map(mapInventoryRow));
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch SEO page inventory', error: error.message });
  }
});

app.get('/api/pseo/foundations', (_req, res) => {
  res.json({
    ok: true,
    taxonomyVersion: TAXONOMY_VERSION,
    nicheCount: taxonomy.length,
    contentPhilosophy: CONTENT_PHILOSOPHY_STATEMENT,
    twoQuestionTest: TWO_QUESTION_TEST,
    contentTypeMatrix: CONTENT_TYPE_MATRIX,
    editorialPolicy: EDITORIAL_POLICY,
  });
});

app.get('/api/pseo/taxonomy', (_req, res) => {
  res.json({
    ok: true,
    taxonomyVersion: TAXONOMY_VERSION,
    entries: taxonomy,
  });
});

app.get('/api/pseo/manifest', async (_req, res) => {
  try {
    const rows = await listPseoManifest(pool);
    return res.json(rows.map(mapPseoManifestRow));
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch pSEO manifest', error: error.message });
  }
});

app.get('/api/article-backlog/stats', async (_req, res) => {
  try {
    const stats = await getArticleBacklogStats(pool);
    return res.json({ ok: true, ...stats });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch article backlog stats', error: error.message });
  }
});

app.get('/api/article-backlog', async (req, res) => {
  try {
    const rows = await listArticleBacklog(pool, {
      limit: req.query.limit,
      serviceKey: req.query.serviceKey,
      reviewStatus: req.query.reviewStatus,
      publishStatus: req.query.publishStatus,
    });
    return res.json({ ok: true, rows });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch article backlog', error: error.message });
  }
});

app.get('/api/article-backlog/rollout', async (_req, res) => {
  try {
    const rows = await listArticleRolloutBatches(pool);
    return res.json({ ok: true, rows });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch article rollout batches', error: error.message });
  }
});

app.get('/api/article-backlog/topic-publish-history', async (req, res) => {
  try {
    const rows = await listTopicPublishHistory(pool, {
      limit: req.query.limit,
    });
    return res.json({ ok: true, rows });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch topic publish history', error: error.message });
  }
});

app.post('/api/article-backlog/:id/review', mutationLimiter, requireCsrf, async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id <= 0) {
    return res.status(400).json({ message: 'Invalid backlog id' });
  }

  const payload = {
    reviewerName: normalizeWhitespace(sanitizeText(req.body.reviewerName || '')),
    reviewerRole: normalizeWhitespace(sanitizeText(req.body.reviewerRole || '')),
    reviewStatus: normalizeWhitespace(sanitizeText(req.body.reviewStatus || '')),
    reviewNotes: normalizeWhitespace(sanitizeText(req.body.reviewNotes || '')),
  };
  const validationError = validateArticleBacklogReviewPayload(payload);
  if (validationError) {
    return res.status(400).json({ message: validationError });
  }

  try {
    const updated = await reviewArticleBacklogItem(pool, {
      id,
      reviewerName: payload.reviewerName,
      reviewerRole: payload.reviewerRole || null,
      reviewStatus: payload.reviewStatus,
      reviewNotes: payload.reviewNotes || null,
    });

    if (!updated) {
      return res.status(404).json({ message: 'Backlog item not found' });
    }

    return res.json({ ok: true, row: updated });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to review backlog item', error: error.message });
  }
});

app.post('/api/article-backlog/topic-publish', mutationLimiter, requireCsrf, async (req, res) => {
  const payload = {
    topic: normalizeWhitespace(sanitizeText(req.body.topic || '')),
  };
  const validationError = validateTopicPublishPayload(payload);
  if (validationError) {
    return res.status(400).json({ message: validationError });
  }

  const client = await pool.connect();
  try {
    await client.query('BEGIN');

    const result = await publishTopicArticleBatch(client, {
      topic: payload.topic,
      reviewerName: 'Admin topic publisher',
      reviewerRole: 'Admin automation',
      reviewNotes: `Auto-approved and published from admin topic workflow for topic: ${payload.topic}`,
    });

    await client.query('COMMIT');
    await syncGovernedArticleImages(pool, {
      postIds: result.published.map((item) => item.publishedPostId),
    });

    let rebuildWarning = null;
    try {
      await rebuildStaticSite();
    } catch (rebuildError) {
      rebuildWarning = rebuildError.message;
    }

    return res.status(201).json({
      ok: true,
      topic: result.topic,
      serviceKey: result.serviceKey,
      serviceLabel: result.serviceLabel,
      batchKey: result.batchKey,
      generatedCount: result.generatedCount,
      publishedCount: result.publishedCount,
      published: result.published,
      ...(rebuildWarning ? { rebuildWarning } : {}),
    });
  } catch (error) {
    await client.query('ROLLBACK');
    return res.status(500).json({ message: 'Failed to generate and publish topic backlog', error: error.message });
  } finally {
    client.release();
  }
});

app.get('/api/pseo/dashboard', async (_req, res) => {
  try {
    const dashboard = await fetchPseoDashboard(pool);
    return res.json({ ok: true, ...dashboard });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch pSEO dashboard', error: error.message });
  }
});

app.get('/api/seo/metrics', async (req, res) => {
  const days = Math.min(Number(req.query.days || 30), 365);
  try {
    const { rows } = await pool.query(
      `SELECT canonical_path,
              metric_date,
              impressions,
              clicks,
              ctr,
              average_position,
              source
       FROM seo_page_metrics
       WHERE metric_date >= CURRENT_DATE - ($1::int)
       ORDER BY metric_date DESC, canonical_path ASC`,
      [days]
    );
    return res.json(rows);
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch SEO metrics', error: error.message });
  }
});

app.get('/api/seo/image-scorecard', async (req, res) => {
  const days = Math.min(Number(req.query.days || 90), 365);
  try {
    const scorecard = await buildImageScorecard(pool, days);
    return res.json(scorecard);
  } catch (error) {
    return res.status(500).json({ message: 'Failed to build image scorecard', error: error.message });
  }
});

app.get('/api/seo/crawl-stats', async (req, res) => {
  const days = Math.min(Number(req.query.days || 7), 90);
  try {
    const [requestRows, alertRows, performanceRows, vitalsRows] = await Promise.all([
      pool.query(
        `SELECT event_type,
                COUNT(*)::int AS count
         FROM seo_request_events
         WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day')
         GROUP BY event_type
         ORDER BY event_type ASC`,
        [days]
      ),
      pool.query(
        `SELECT severity,
                alert_type,
                COUNT(*)::int AS count
         FROM seo_alerts
         WHERE resolved_at IS NULL
         GROUP BY severity, alert_type
         ORDER BY severity DESC, alert_type ASC`
      ),
      pool.query(
        `SELECT audited_url,
                strategy,
                performance_score,
                seo_score,
                created_at
         FROM seo_performance_audits
         ORDER BY created_at DESC
         LIMIT 10`
      ),
      pool.query(
        `SELECT canonical_path,
                metric_name,
                metric_rating,
                COUNT(*)::int AS count
         FROM seo_vitals_measurements
         WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day')
         GROUP BY canonical_path, metric_name, metric_rating
         ORDER BY canonical_path ASC, metric_name ASC`,
        [days]
      ),
    ]);
    return res.json({
      ok: true,
      days,
      requests: requestRows.rows,
      alerts: alertRows.rows,
      performance: performanceRows.rows,
      vitals: vitalsRows.rows,
    });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch crawl stats', error: error.message });
  }
});

app.get('/api/seo/report-card', async (_req, res) => {
  try {
    const reportCard = await buildSeoReportCard(pool);
    return res.json(reportCard);
  } catch (error) {
    return res.status(500).json({ message: 'Failed to build SEO report card', error: error.message });
  }
});

app.post('/api/seo/metrics/import', mutationLimiter, requireCsrf, async (req, res) => {
  const { rows } = req.body;
  if (!Array.isArray(rows)) {
    return res.status(400).json({ message: 'rows array is required' });
  }

  try {
    const inserted = await upsertSeoMetrics(pool, rows.map((row) => ({
      canonicalPath: String(row.canonicalPath || row.canonical_path || '').trim(),
      metricDate: row.metricDate || row.metric_date,
      impressions: Number(row.impressions || 0),
      clicks: Number(row.clicks || 0),
      ctr: Number(row.ctr || 0),
      averagePosition: row.averagePosition !== undefined ? Number(row.averagePosition) : row.average_position !== undefined ? Number(row.average_position) : null,
      source: row.source || 'search-console',
    })).filter((row) => row.canonicalPath && row.metricDate));
    return res.json({ ok: true, inserted });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to import SEO metrics', error: error.message });
  }
});

app.post('/api/seo/rebuild', mutationLimiter, requireCsrf, async (_req, res) => {
  try {
    await rebuildStaticSite();
    await syncPseoManifest(pool);
    return res.json({ ok: true });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to rebuild static site', error: error.message });
  }
});

app.post('/api/pseo/feedback', mutationLimiter, requireCsrf, async (req, res) => {
  const validationError = validatePseoFeedbackPayload(req.body);
  if (validationError) {
    return res.status(400).json({ message: validationError });
  }

  try {
    await recordPseoFeedback(pool, {
      canonicalPath: normalizeWhitespace(sanitizeText(req.body.canonicalPath || '')),
      pageFamily: normalizeWhitespace(sanitizeText(req.body.pageFamily || '')),
      response: normalizeWhitespace(sanitizeText(req.body.response || '')),
      suggestion: normalizeWhitespace(sanitizeText(req.body.suggestion || '')),
      userAgent: req.get('user-agent') || '',
      ipAddress: req.ip,
      metadata: {
        referrer: req.get('referer') || '',
      },
    });
    return res.status(201).json({ ok: true });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to record feedback', error: error.message });
  }
});

app.post('/api/pseo/reviews', mutationLimiter, requireCsrf, async (req, res) => {
  const validationError = validateHumanReviewPayload(req.body);
  if (validationError) {
    return res.status(400).json({ message: validationError });
  }

  try {
    await createHumanReview(pool, {
      canonicalPath: normalizeWhitespace(sanitizeText(req.body.canonicalPath || '')),
      reviewerName: normalizeWhitespace(sanitizeText(req.body.reviewerName || '')),
      reviewerRole: normalizeWhitespace(sanitizeText(req.body.reviewerRole || '')),
      expertiseArea: normalizeWhitespace(sanitizeText(req.body.expertiseArea || '')),
      decision: normalizeWhitespace(sanitizeText(req.body.decision || '')),
      notes: normalizeWhitespace(sanitizeText(req.body.notes || '')),
      failureTags: Array.isArray(req.body.failureTags)
        ? req.body.failureTags.map((tag) => normalizeWhitespace(sanitizeText(tag))).filter(Boolean)
        : [],
    });
    return res.status(201).json({ ok: true });
  } catch (error) {
    return res.status(500).json({ message: 'Failed to record human review', error: error.message });
  }
});

app.use('/api/', (_req, res) => {
  res.status(404).json({ message: 'API route not found' });
});

app.use((error, req, res, _next) => {
  console.error('Unhandled API error:', error);
  createSeoAlert(pool, {
    severity: 'critical',
    alertType: 'api_error',
    canonicalPath: req.originalUrl || null,
    message: error.message || 'Unhandled API error',
    metadata: {
      method: req.method,
    },
  }).catch((alertError) => {
    console.error('Failed to record API error alert:', alertError.message);
  });
  res.status(500).json({ message: 'Unexpected server error' });
});

runPreflight({ queryClient: pool })
  .then(async () => {
    await syncPageInventory(pool);
    await syncPseoManifest(pool);
    app.listen(port, () => {
      console.log(`Blog API listening on port ${port}`);
    });
  })
  .catch((error) => {
    console.error('Failed to initialize database schema:', error);
    process.exit(1);
  });
