require('./env');

const fs = require('fs');
const path = require('path');
const { Pool } = require('pg');
const { buildStaticSite } = require('./static-site');
const { validateSiteSeo } = require('./validate-seo');
const { syncPageInventory } = require('./seo-ops');
const { syncPseoManifest } = require('./pseo-ops');
const { createSeoAlert, recordBuildRun, resolveAlerts } = require('./seo-observability');
const { normalizeStoredImageMetadata } = require('./article-image-governance');

function createPool() {
  return new Pool({
    connectionString: process.env.DATABASE_URL,
  });
}

function mapRowToPost(row) {
  return {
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
  };
}

async function applySchema(queryClient) {
  const schemaPath = path.join(__dirname, 'schema.sql');
  const schemaSql = fs.readFileSync(schemaPath, 'utf8');
  await queryClient.query(schemaSql);
}

async function sanitizeLegacyMedia(queryClient) {
  await queryClient.query(
    `UPDATE blog_posts
     SET image = NULL
     WHERE image ~* '^data:image/'`
  );
}

async function auditStoredPosts(queryClient, limit = 50) {
  const { rows } = await queryClient.query(
    `SELECT *
     FROM audit_blog_post_seo_issues()
     LIMIT $1`,
    [limit]
  );

  return rows;
}

async function fetchPosts(queryClient) {
  const { rows } = await queryClient.query('SELECT * FROM blog_posts ORDER BY published_date DESC, id DESC');
  return rows.map(mapRowToPost);
}

async function rebuildAndValidate(queryClient) {
  const buildStart = Date.now();
  const posts = await fetchPosts(queryClient);
  const buildResult = await buildStaticSite(posts);
  await syncPageInventory(queryClient);
  await syncPseoManifest(queryClient);
  const seoValidation = await validateSiteSeo();

  await recordBuildRun(queryClient, {
    triggerSource: 'preflight',
    validationPassed: seoValidation.ok === true,
    canonicalCount: seoValidation.checkedCanonicalTitles,
    sitemapCount: 5,
    durationMs: Date.now() - buildStart,
    metadata: {
      postCount: posts.length,
      programmaticPageCount: buildResult.programmaticPages.length,
      institutionalPageCount: buildResult.institutionalPages ? buildResult.institutionalPages.length : 0,
    },
  });

  if (seoValidation.ok === true) {
    await resolveAlerts(queryClient, 'seo_validation_failed');
  }

  return {
    postCount: posts.length,
    programmaticPageCount: buildResult.programmaticPages.length,
    institutionalPageCount: buildResult.institutionalPages ? buildResult.institutionalPages.length : 0,
    seoValidation,
  };
}

function formatAuditIssues(issues) {
  return issues
    .map((issue) => `id=${issue.post_id} slug=${issue.slug || ''} field=${issue.field_name}: ${issue.issue}`)
    .join('\n');
}

async function runPreflight(options = {}) {
  const queryClient = options.queryClient || createPool();
  const ownsPool = !options.queryClient;

  try {
    await applySchema(queryClient);
    await sanitizeLegacyMedia(queryClient);

    const auditIssues = await auditStoredPosts(queryClient);
    if (auditIssues.length > 0) {
      throw new Error(`Stored blog SEO integrity violations detected:\n${formatAuditIssues(auditIssues)}`);
    }

    const rebuildResult = await rebuildAndValidate(queryClient);
    return {
      ok: true,
      postCount: rebuildResult.postCount,
      programmaticPageCount: rebuildResult.programmaticPageCount,
      institutionalPageCount: rebuildResult.institutionalPageCount,
      checkedCanonicalTitles: rebuildResult.seoValidation.checkedCanonicalTitles,
      checkedCanonicalHeadings: rebuildResult.seoValidation.checkedCanonicalHeadings,
      auditIssues: 0,
    };
  } catch (error) {
    try {
      await createSeoAlert(queryClient, {
        severity: 'critical',
        alertType: 'seo_validation_failed',
        message: error.message,
      });
    } catch (_alertError) {}
    throw error;
  } finally {
    if (ownsPool) {
      await queryClient.end();
    }
  }
}

if (require.main === module) {
  runPreflight()
    .then((result) => {
      console.log(
        `Preflight passed. Posts: ${result.postCount}. Programmatic pages: ${result.programmaticPageCount}. Canonical titles checked: ${result.checkedCanonicalTitles}. Canonical headings checked: ${result.checkedCanonicalHeadings}.`
      );
    })
    .catch((error) => {
      console.error(`Preflight failed: ${error.message}`);
      process.exit(1);
    });
}

module.exports = {
  applySchema,
  auditStoredPosts,
  fetchPosts,
  rebuildAndValidate,
  runPreflight,
  createPool,
};
