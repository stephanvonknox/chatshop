require('./env');

const { spawn } = require('child_process');
const { createPool, applySchema } = require('./preflight');
const { createSeoAlert, resolveAlerts } = require('./seo-observability');
const {
  finishMaintenanceRun,
  finishMaintenanceStep,
  startMaintenanceRun,
  startMaintenanceStep,
} = require('./maintenance-ledger');

const steps = [
  { key: 'preflight-before', command: 'node', args: ['preflight.js'] },
  { key: 'nginx-log-import', command: 'node', args: ['import-nginx-seo-log.js'] },
  {
    key: 'visibility-sync',
    command: 'node',
    args: ['sync-search-console.js'],
    outputQuery: `SELECT COUNT(*)::int AS metric_rows
                  FROM seo_page_metrics WHERE metric_date >= CURRENT_DATE - 1`,
  },
  { key: 'article-image-sync', command: 'node', args: ['sync-article-images.js'] },
  {
    key: 'vitals-ingestion',
    command: 'node',
    args: ['verify-vitals-ingestion.js'],
    outputQuery: `SELECT COUNT(*)::int AS synthetic_samples
                  FROM seo_vitals_measurements
                  WHERE metadata->>'synthetic' = 'true'
                    AND created_at >= NOW() - INTERVAL '1 hour'`,
    requiredOutput: 'synthetic_samples',
  },
  {
    key: 'growth-loop',
    command: 'node',
    args: ['seo-growth-loop.js'],
    outputQuery: `SELECT COUNT(*)::int AS growth_runs
                  FROM seo_growth_runs WHERE created_at >= NOW() - INTERVAL '1 hour'`,
    requiredOutput: 'growth_runs',
  },
  { key: 'preflight-after', command: 'node', args: ['preflight.js'] },
  {
    key: 'aeo-audit',
    command: 'node',
    args: ['aeo-audit.js'],
    outputQuery: `SELECT COUNT(*)::int AS aeo_audits
                  FROM seo_aeo_audits WHERE created_at >= NOW() - INTERVAL '1 hour'`,
    requiredOutput: 'aeo_audits',
  },
  {
    key: 'geo-audit',
    command: 'node',
    args: ['geo-audit.js'],
    outputQuery: `SELECT COUNT(*)::int AS geo_audits
                  FROM seo_geo_audits WHERE created_at >= NOW() - INTERVAL '1 hour'`,
    requiredOutput: 'geo_audits',
  },
  { key: 'sitemap-ping', command: 'node', args: ['ping-sitemaps.js'] },
  {
    key: 'performance-audit',
    command: 'node',
    args: ['audit-pagespeed.js'],
    outputQuery: `SELECT COUNT(*)::int AS performance_audits
                  FROM seo_performance_audits WHERE created_at >= NOW() - INTERVAL '1 hour'`,
    requiredOutput: 'performance_audits',
  },
];

function runCommand(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: 'inherit', cwd: __dirname });
    child.on('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} ${args.join(' ')} exited with code ${code}`));
    });
    child.on('error', reject);
  });
}

async function readOutputCounts(queryClient, step) {
  if (!step.outputQuery) return {};
  const { rows } = await queryClient.query(step.outputQuery);
  return rows[0] || {};
}

async function setStepAlert(queryClient, step, status, outputCounts, errorMessage) {
  const alertType = `maintenance_step_${step.key.replace(/-/g, '_')}`;
  if (status === 'success') {
    await resolveAlerts(queryClient, alertType);
    return;
  }
  await resolveAlerts(queryClient, alertType);
  await createSeoAlert(queryClient, {
    severity: status === 'failed' ? 'critical' : 'warning',
    alertType,
    message: errorMessage || `${step.key} completed without required output.`,
    metadata: { stepKey: step.key, status, outputCounts },
  });
}

async function runSeoMaintenance(options = {}) {
  const queryClient = options.queryClient || createPool();
  const ownsPool = !options.queryClient;
  await applySchema(queryClient);
  const run = await startMaintenanceRun(queryClient, {
    triggerSource: options.triggerSource || process.env.SEO_MAINTENANCE_TRIGGER || 'scheduled',
  });
  const results = [];

  try {
    for (const step of (options.steps || steps)) {
      const stepId = await startMaintenanceStep(queryClient, run, step.key);
      let status = 'success';
      let errorMessage = null;
      let outputCounts = {};
      try {
        await (options.commandRunner || runCommand)(step.command, step.args);
        outputCounts = await readOutputCounts(queryClient, step);
        if (step.requiredOutput && Number(outputCounts[step.requiredOutput] || 0) <= 0) {
          status = 'degraded';
          errorMessage = `${step.key} wrote zero ${step.requiredOutput}.`;
        }
      } catch (error) {
        status = 'failed';
        errorMessage = error.message;
      }
      await finishMaintenanceStep(queryClient, stepId, { status, outputCounts, errorMessage });
      await setStepAlert(queryClient, step, status, outputCounts, errorMessage);
      results.push({ stepKey: step.key, status, outputCounts, errorMessage });
    }

    const failed = results.filter((result) => result.status === 'failed').length;
    const degraded = results.filter((result) => result.status === 'degraded').length;
    const status = failed > 0 ? 'failed' : degraded > 0 ? 'degraded' : 'success';
    await finishMaintenanceRun(queryClient, run.id, status, {
      totalSteps: results.length,
      failedSteps: failed,
      degradedSteps: degraded,
    });
    return { runId: run.id, status, results };
  } finally {
    if (ownsPool) await queryClient.end();
  }
}

if (require.main === module) {
  runSeoMaintenance()
    .then((result) => {
      console.log(`SEO maintenance ${result.status}. Run: ${result.runId}.`);
      if (result.status === 'failed') process.exitCode = 1;
    })
    .catch((error) => {
      console.error(`SEO maintenance failed before completion: ${error.message}`);
      process.exit(1);
    });
}

module.exports = { readOutputCounts, runSeoMaintenance, steps };
