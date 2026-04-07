require('./env');

const { createPool, applySchema } = require('./preflight');
const { scheduleArticleBacklogRollout, listArticleRolloutBatches } = require('./article-backlog-ops');

function parseStartDate(argv) {
  const arg = argv.find((value) => value.startsWith('--start='));
  if (!arg) {
    return new Date().toISOString().slice(0, 10);
  }

  const value = arg.split('=').slice(1).join('=');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    throw new Error('Start date must be in YYYY-MM-DD format.');
  }
  return value;
}

async function main() {
  const startDate = parseStartDate(process.argv.slice(2));
  const pool = createPool();

  try {
    await applySchema(pool);
    const client = await pool.connect();
    let batches;

    try {
      await client.query('BEGIN');
      batches = await scheduleArticleBacklogRollout(client, { startDate });
      await client.query('COMMIT');
    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }

    const planned = await listArticleRolloutBatches(pool);
    console.log(`Article rollout scheduled from ${startDate}. Batches planned: ${planned.length}.`);
    for (const batch of planned.slice(0, 12)) {
      console.log(`${batch.batchKey}\t${batch.phase}\t${batch.pageCount}\t${batch.plannedPublishDate}\t${batch.plannedPublishAt}`);
    }

    if (planned.length > 12) {
      console.log(`... ${planned.length - 12} additional batches scheduled.`);
    }

    return batches;
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Article rollout scheduling failed: ${error.message}`);
  process.exit(1);
});
