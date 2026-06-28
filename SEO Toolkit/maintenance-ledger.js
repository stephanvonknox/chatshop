const { execFileSync } = require('child_process');

function getRuntimeVersion(env = process.env) {
  let codeVersion = env.SEO_CODE_VERSION || env.GIT_COMMIT || null;
  if (!codeVersion) {
    try {
      codeVersion = execFileSync('git', ['rev-parse', '--short', 'HEAD'], {
        cwd: __dirname,
        encoding: 'utf8',
        stdio: ['ignore', 'pipe', 'ignore'],
      }).trim();
    } catch (_error) {
      codeVersion = 'unknown';
    }
  }
  return {
    codeVersion,
    deploymentVersion: env.SEO_DEPLOYMENT_VERSION || env.RELEASE_VERSION || codeVersion,
  };
}

async function startMaintenanceRun(queryClient, payload = {}) {
  const version = getRuntimeVersion(payload.env);
  const { rows } = await queryClient.query(
    `INSERT INTO seo_maintenance_runs (trigger_source, status, code_version, deployment_version)
     VALUES ($1, 'running', $2, $3)
     RETURNING id`,
    [payload.triggerSource || 'scheduled', version.codeVersion, version.deploymentVersion]
  );
  return { id: rows[0].id, ...version };
}

async function finishMaintenanceRun(queryClient, runId, status, summary = {}) {
  await queryClient.query(
    `UPDATE seo_maintenance_runs
     SET status = $2, finished_at = NOW(), summary = $3::jsonb
     WHERE id = $1`,
    [runId, status, JSON.stringify(summary)]
  );
}

async function startMaintenanceStep(queryClient, run, stepKey, attempt = 1) {
  const { rows } = await queryClient.query(
    `INSERT INTO seo_maintenance_steps (
       run_id, step_key, status, attempt, code_version, deployment_version
     ) VALUES ($1, $2, 'running', $3, $4, $5)
     RETURNING id`,
    [run.id, stepKey, attempt, run.codeVersion, run.deploymentVersion]
  );
  return rows[0].id;
}

async function finishMaintenanceStep(queryClient, stepId, payload = {}) {
  await queryClient.query(
    `UPDATE seo_maintenance_steps
     SET status = $2,
         finished_at = NOW(),
         output_counts = $3::jsonb,
         error_message = $4
     WHERE id = $1`,
    [
      stepId,
      payload.status || 'success',
      JSON.stringify(payload.outputCounts || {}),
      payload.errorMessage || null,
    ]
  );
}

module.exports = {
  finishMaintenanceRun,
  finishMaintenanceStep,
  getRuntimeVersion,
  startMaintenanceRun,
  startMaintenanceStep,
};
