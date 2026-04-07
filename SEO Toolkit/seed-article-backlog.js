require('./env');

const { createPool, applySchema } = require('./preflight');
const { seedArticleBacklog, getArticleBacklogStats } = require('./article-backlog-ops');

function parseTargetCount(argv) {
  const targetArg = argv.find((value) => value.startsWith('--target='));
  if (!targetArg) {
    return 10000;
  }
  const targetCount = Number(targetArg.split('=')[1]);
  if (!Number.isInteger(targetCount) || targetCount <= 0) {
    throw new Error('Target count must be a positive integer.');
  }
  return targetCount;
}

async function main() {
  const targetCount = parseTargetCount(process.argv.slice(2));
  const pool = createPool();

  try {
    await applySchema(pool);
    const client = await pool.connect();
    let seeded;
    try {
      await client.query('BEGIN');
      seeded = await seedArticleBacklog(client, targetCount);
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }
    const stats = await getArticleBacklogStats(pool);

    console.log(`Article backlog seeded. Target: ${targetCount}. Generated: ${seeded.generatedCount}.`);
    console.log(`Backlog total: ${stats.totalCount}.`);
    console.log(`By review status: ${JSON.stringify(stats.byReviewStatus)}`);
    console.log(`By publish status: ${JSON.stringify(stats.byPublishStatus)}`);
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Article backlog seed failed: ${error.message}`);
  process.exit(1);
});
