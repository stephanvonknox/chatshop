const dotenv = require('dotenv');
const { createPool } = require('./preflight');
const { buildImageScorecard } = require('./seo-image-scorecard');

dotenv.config();

async function main() {
  const days = Math.min(Number(process.argv[2] || process.env.IMAGE_SCORECARD_DAYS || 90), 365);
  const pool = createPool();
  try {
    const scorecard = await buildImageScorecard(pool, days);
    console.log(JSON.stringify(scorecard, null, 2));
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Image scorecard failed: ${error.message}`);
  process.exit(1);
});
