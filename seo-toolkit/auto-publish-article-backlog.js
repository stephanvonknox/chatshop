require('./env');

const { createPool, applySchema, rebuildAndValidate } = require('./preflight');
const { syncGovernedArticleImages } = require('./article-image-governance');
const {
  autoPublishDueArticleRolloutBatches,
  backfillPublishedBacklogSeoTitles,
} = require('./article-backlog-ops');

function parseArg(argv, name, fallback = null) {
  const arg = argv.find((value) => value.startsWith(`--${name}=`));
  return arg ? arg.split('=').slice(1).join('=') : fallback;
}

function parsePositiveInteger(value, fallback) {
  const parsed = Number(value);
  if (!Number.isInteger(parsed) || parsed <= 0) {
    return fallback;
  }
  return parsed;
}

async function main() {
  const argv = process.argv.slice(2);
  const maxBatches = parsePositiveInteger(
    parseArg(argv, 'max-batches', process.env.AUTO_ARTICLE_BACKLOG_MAX_BATCHES_PER_RUN || '1'),
    1
  );
  const nowIso = parseArg(argv, 'now', new Date().toISOString());

  const pool = createPool();
  try {
    await applySchema(pool);

    const client = await pool.connect();
    let results = [];
    let repairedPosts = [];
    try {
      await client.query('BEGIN');
      results = await autoPublishDueArticleRolloutBatches(client, { maxBatches, nowIso });
      repairedPosts = await backfillPublishedBacklogSeoTitles(client);
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }

    const totalPublished = results.reduce((sum, result) => sum + Number(result.publishedCount || 0), 0);
    const blockedCount = results.filter((result) => result.status === 'blocked').length;
    const repairedCount = repairedPosts.length;
    const publishedPostIds = results.flatMap((result) => Array.isArray(result.published)
      ? result.published.map((item) => item.publishedPostId)
      : []);

    if (totalPublished > 0 || repairedCount > 0) {
      if (publishedPostIds.length > 0) {
        await syncGovernedArticleImages(pool, { postIds: publishedPostIds });
      }
      await rebuildAndValidate(pool);
    }

    if (results.length === 0 && repairedCount === 0) {
      console.log(`Auto backlog publish skipped: no due rollout batches or SEO-title repairs were needed at ${nowIso}.`);
      return;
    }

    console.log(`Auto backlog publish complete. Batches checked: ${results.length}. Published articles: ${totalPublished}. Blocked batches: ${blockedCount}. SEO titles repaired: ${repairedCount}.`);
    for (const result of results) {
      console.log([
        result.batchKey,
        result.phase,
        result.status,
        result.publishedCount || 0,
        result.requiredCount || 0,
        result.plannedPublishAt || '',
      ].join('\t'));
    }
    for (const repaired of repairedPosts) {
      console.log(`repair\t${repaired.postId}\t${repaired.seoTitle}`);
    }
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Auto backlog publish failed: ${error.message}`);
  process.exit(1);
});
