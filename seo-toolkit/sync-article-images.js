require('./env');

const { createPool, applySchema, rebuildAndValidate } = require('./preflight');
const { syncGovernedArticleImages } = require('./article-image-governance');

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
  const limit = parsePositiveInteger(parseArg(argv, 'limit', process.env.SEO_TOOLKIT_IMAGE_SYNC_LIMIT || '500'), 500);
  const force = /^(1|true|yes)$/i.test(parseArg(argv, 'force', 'false'));
  const rebuild = !/^(0|false|no)$/i.test(parseArg(argv, 'rebuild', 'true'));

  const pool = createPool();
  try {
    await applySchema(pool);
    const summary = await syncGovernedArticleImages(pool, { limit, force });

    if (rebuild && summary.updated > 0) {
      await rebuildAndValidate(pool);
    }

    console.log(
      `Article image sync complete. Attempted: ${summary.attempted}. Updated: ${summary.updated}. Skipped: ${summary.skipped}. Failed: ${summary.failed}.`
    );
    console.log(`Storage root: ${summary.storageRoot}`);
    console.log(`Public base: ${summary.publicBase}`);
    console.log(`Outside toolkit folder: ${summary.insideToolkitFolder ? 'no' : 'yes'}`);

    for (const failure of summary.failures) {
      console.log(`failure\t${failure.postId}\t${failure.slug}\t${failure.message}`);
    }
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Article image sync failed: ${error.message}`);
  process.exit(1);
});
