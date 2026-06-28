require('./env');

const { createPool, applySchema } = require('./preflight');
const { recordVitalMeasurement } = require('./seo-observability');

async function verifyVitalsIngestion(options = {}) {
  const queryClient = options.queryClient || createPool();
  const ownsPool = !options.queryClient;
  const probeId = `maintenance-${Date.now()}`;
  try {
    await applySchema(queryClient);
    await recordVitalMeasurement(queryClient, {
      canonicalPath: '/__seo-healthcheck',
      metricName: 'TTFB',
      metricValue: 1,
      metricRating: 'good',
      userAgent: 'seo-toolkit-synthetic-probe/1.0',
      metadata: { synthetic: true, probeId },
    });
    const { rows } = await queryClient.query(
      `SELECT COUNT(*)::int AS count
       FROM seo_vitals_measurements
       WHERE metadata->>'probeId' = $1
         AND metadata->>'synthetic' = 'true'`,
      [probeId]
    );
    if (Number(rows[0]?.count || 0) !== 1) {
      throw new Error('Synthetic vitals probe was not persisted.');
    }
    return { syntheticSamples: 1 };
  } finally {
    if (ownsPool) await queryClient.end();
  }
}

if (require.main === module) {
  verifyVitalsIngestion()
    .then(() => console.log('Synthetic vitals ingestion probe passed.'))
    .catch((error) => {
      console.error(`Synthetic vitals ingestion probe failed: ${error.message}`);
      process.exit(1);
    });
}

module.exports = { verifyVitalsIngestion };
