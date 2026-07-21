require('./env');

const { createPool, applySchema, rebuildAndValidate } = require('./preflight');
const { syncGovernedArticleImages } = require('./article-image-governance');
const { publishArticleBacklogBatch, resolvePhaseLimit } = require('./article-backlog-ops');

function parseArg(argv, name, fallback = null) {
  const arg = argv.find((value) => value.startsWith(`--${name}=`));
  return arg ? arg.split('=').slice(1).join('=') : fallback;
}

async function main() {
  const argv = process.argv.slice(2);
  const phase = parseArg(argv, 'phase', 'pilot');
  const phaseLimit = resolvePhaseLimit(phase);
  if (!phaseLimit) {
    throw new Error('Phase must be one of: pilot, phase1, phase2.');
  }

  const count = Number(parseArg(argv, 'count', String(phaseLimit)));
  if (!Number.isInteger(count) || count <= 0) {
    throw new Error('Count must be a positive integer.');
  }

  const batchKey = parseArg(argv, 'batch', `${phase}-${new Date().toISOString().slice(0, 10)}`);
  const pool = createPool();

  try {
    await applySchema(pool);
    const client = await pool.connect();
    let published = [];

    try {
      await client.query('BEGIN');
      published = await publishArticleBacklogBatch(client, {
        phase,
        count,
        batchKey,
      });
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }

    if (published.length > 0) {
      await syncGovernedArticleImages(pool, {
        postIds: published.map((item) => item.publishedPostId),
      });
      await rebuildAndValidate(pool);
    }

    console.log(`Article backlog publish complete. Phase: ${phase}. Requested: ${count}. Published: ${published.length}.`);
    for (const item of published) {
      console.log(`${item.publishedPostId}\t${item.slug}\t${item.backlogId}`);
    }
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Article backlog publish failed: ${error.message}`);
  process.exit(1);
});
