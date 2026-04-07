const dotenv = require('dotenv');
const { createPool, applySchema, rebuildAndValidate } = require('./preflight');
const { buildAutomatedArticleCandidates, slugify } = require('./automated-article-factory');
const { syncGovernedArticleImages } = require('./article-image-governance');
const { BRAND_NAME } = require('./tenant-config');

dotenv.config();

const WEEKLY_TARGET = Number(process.env.AUTO_ARTICLE_WEEKLY_TARGET || 4);

function getWeekStartIso(date = new Date()) {
  const utcDate = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const day = utcDate.getUTCDay();
  const diff = day === 0 ? -6 : 1 - day;
  utcDate.setUTCDate(utcDate.getUTCDate() + diff);
  return utcDate.toISOString().slice(0, 10);
}

async function buildUniqueSlug(baseValue, queryClient) {
  const baseSlug = slugify(baseValue) || `post-${Date.now()}`;
  let candidate = baseSlug;
  let suffix = 1;

  while (true) {
    const { rows } = await queryClient.query('SELECT 1 FROM blog_posts WHERE slug = $1 LIMIT 1', [candidate]);
    if (rows.length === 0) {
      return candidate;
    }
    candidate = `${baseSlug}-${suffix}`;
    suffix += 1;
  }
}

async function getRunState(queryClient, weekStart) {
  const { rows } = await queryClient.query(
    'SELECT week_start, target_count, generated_count FROM auto_article_generation_runs WHERE week_start = $1',
    [weekStart]
  );
  return rows[0] || null;
}

async function getExistingContentState(queryClient) {
  const postsResult = await queryClient.query('SELECT slug, lower(title) AS title FROM blog_posts');
  const historyResult = await queryClient.query('SELECT topic_key FROM auto_article_topic_history');

  return {
    existingSlugs: new Set(postsResult.rows.map((row) => row.slug)),
    existingTitles: new Set(postsResult.rows.map((row) => row.title)),
    usedTopicKeys: new Set(historyResult.rows.map((row) => row.topic_key)),
  };
}

function pickNextBatch(candidates, state, count) {
  return candidates
    .filter((candidate) => !state.usedTopicKeys.has(candidate.topicKey))
    .filter((candidate) => !state.existingSlugs.has(candidate.slug))
    .filter((candidate) => !state.existingTitles.has(candidate.title.toLowerCase()))
    .slice(0, count);
}

async function recordRun(queryClient, weekStart, targetCount, generatedCount, topicKeys) {
  await queryClient.query(
    `INSERT INTO auto_article_generation_runs (week_start, target_count, generated_count, generated_topic_keys)
     VALUES ($1, $2, $3, $4::jsonb)
     ON CONFLICT (week_start) DO UPDATE
     SET target_count = EXCLUDED.target_count,
         generated_count = auto_article_generation_runs.generated_count + EXCLUDED.generated_count,
         generated_topic_keys = auto_article_generation_runs.generated_topic_keys || EXCLUDED.generated_topic_keys,
         updated_at = NOW()`,
    [weekStart, targetCount, generatedCount, JSON.stringify(topicKeys)]
  );
}

async function insertGeneratedPosts(queryClient, candidates, weekStart) {
  const created = [];

  for (const candidate of candidates) {
    const slug = await buildUniqueSlug(candidate.slug, queryClient);
    const { rows } = await queryClient.query(
      `INSERT INTO blog_posts (title, seo_title, excerpt, category, published_date, author, image, content, slug)
       VALUES ($1, NULL, $2, $3, $4, $5, '', $6, $7)
       RETURNING id, title, slug`,
      [
        candidate.title,
        candidate.excerpt,
        candidate.category,
        new Date().toISOString().slice(0, 10),
        BRAND_NAME,
        candidate.content,
        slug,
      ]
    );

    const row = rows[0];
    await queryClient.query(
      `INSERT INTO auto_article_topic_history (topic_key, service_key, title, slug, published_post_id, generation_week)
       VALUES ($1, $2, $3, $4, $5, $6)`,
      [candidate.topicKey, candidate.serviceKey, row.title, row.slug, row.id, weekStart]
    );

    created.push({
      id: row.id,
      slug: row.slug,
      title: row.title,
      topicKey: candidate.topicKey,
    });
  }

  return created;
}

async function main() {
  if (!Number.isInteger(WEEKLY_TARGET) || WEEKLY_TARGET <= 0) {
    throw new Error('AUTO_ARTICLE_WEEKLY_TARGET must be a positive integer');
  }

  const pool = createPool();
  try {
    await applySchema(pool);
    const weekStart = getWeekStartIso();
    const runState = await getRunState(pool, weekStart);
    const alreadyGenerated = Number(runState?.generated_count || 0);
    const remaining = Math.max(WEEKLY_TARGET - alreadyGenerated, 0);

    if (remaining === 0) {
      console.log(`Auto article generation skipped: week ${weekStart} already has ${alreadyGenerated} scheduled articles.`);
      return;
    }

    const contentState = await getExistingContentState(pool);
    const candidates = buildAutomatedArticleCandidates();
    const batch = pickNextBatch(candidates, contentState, remaining);

    if (batch.length === 0) {
      console.log('Auto article generation skipped: no unused deterministic article topics remain in the current inventory.');
      return;
    }

    const client = await pool.connect();
    let created = [];
    try {
      await client.query('BEGIN');
      created = await insertGeneratedPosts(client, batch, weekStart);
      await recordRun(client, weekStart, WEEKLY_TARGET, created.length, created.map((item) => item.topicKey));
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }

    await syncGovernedArticleImages(pool, {
      postIds: created.map((item) => item.id),
    });
    await rebuildAndValidate(pool);

    console.log(`Auto article generation complete. Week: ${weekStart}. Created: ${created.length}.`);
    for (const item of created) {
      console.log(`${item.id}\t${item.slug}\t${item.topicKey}`);
    }
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Auto article generation failed: ${error.message}`);
  process.exit(1);
});
