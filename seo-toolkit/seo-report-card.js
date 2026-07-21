const { auditStoredPosts } = require('./preflight');
const { buildPageInventory } = require('./programmatic-seo');
const { getAutomationSchedules } = require('./systemd-schedule');
const { DISPLAY_TIME_ZONE, PRIMARY_HREFLANG } = require('./tenant-config');
const { validateSiteSeo } = require('./validate-seo');

const countFormatter = new Intl.NumberFormat(PRIMARY_HREFLANG);
const dateFormatter = new Intl.DateTimeFormat(PRIMARY_HREFLANG, {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  timeZone: DISPLAY_TIME_ZONE,
});
const dateTimeFormatter = new Intl.DateTimeFormat(PRIMARY_HREFLANG, {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
  timeZone: DISPLAY_TIME_ZONE,
  timeZoneName: 'short',
});

function toCount(value) {
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : 0;
}

function toIsoTimestamp(value) {
  if (!value) {
    return null;
  }

  const timestamp = new Date(value);
  return Number.isNaN(timestamp.getTime()) ? null : timestamp.toISOString();
}

function formatCount(value) {
  return countFormatter.format(toCount(value));
}

function formatPercent(value) {
  const numericValue = Number(value);
  return `${Math.round((Number.isFinite(numericValue) ? numericValue : 0) * 100)}%`;
}

function formatDate(value) {
  const isoValue = toIsoTimestamp(value);
  return isoValue ? dateFormatter.format(new Date(isoValue)) : 'Not recorded';
}

function formatDateTime(value) {
  const isoValue = toIsoTimestamp(value);
  return isoValue ? dateTimeFormatter.format(new Date(isoValue)) : 'Not recorded';
}

function formatSources(value) {
  if (!Array.isArray(value) || value.length === 0) {
    return 'none';
  }
  return value.join(', ');
}

function buildTimingDetail({
  schedule,
  nextLabel = 'Next scheduled',
  noScheduleLabel = 'No verified schedule is available.',
}) {
  if (schedule && schedule.nextRunAt) {
    return `${nextLabel} is verified through ${schedule.timerUnit}. Rule: ${schedule.onCalendarDisplay || 'Schedule available'}.`;
  }

  if (schedule && schedule.onCalendarDisplay) {
    return `${nextLabel} follows ${schedule.onCalendarDisplay} via ${schedule.timerUnit}.`;
  }

  return noScheduleLabel;
}

function buildTimingButtons({
  lastLabel = 'Last done',
  lastAt = null,
  nextLabel = 'Next scheduled',
  nextAt = null,
}) {
  const buttons = [];

  if (lastAt) {
    buttons.push({
      id: 'last-done',
      label: lastLabel,
      value: formatDateTime(lastAt),
      kind: 'secondary',
    });
  }

  if (nextAt) {
    buttons.push({
      id: 'next-scheduled',
      label: nextLabel,
      value: formatDateTime(nextAt),
      kind: 'primary',
    });
  }

  return buttons;
}

function isRecent(value, days, now = new Date()) {
  const isoValue = toIsoTimestamp(value);
  if (!isoValue) {
    return false;
  }

  const ageMs = now.getTime() - new Date(isoValue).getTime();
  return ageMs <= days * 24 * 60 * 60 * 1000;
}

function createItem({ id, label, checked, detail, value, timingButtons, state = null }) {
  return {
    id,
    label,
    checked: Boolean(checked),
    state: state || (checked ? 'healthy' : 'failed'),
    detail,
    value: value || null,
    timingButtons: Array.isArray(timingButtons) ? timingButtons : [],
  };
}

function finalizeSection(section) {
  const completed = section.items.filter((item) => item.checked).length;
  return {
    ...section,
    completed,
    total: section.items.length,
  };
}

function deriveHealthTone(completedChecks, totalChecks, attentionCount) {
  if (attentionCount === 0 && completedChecks === totalChecks) {
    return 'healthy';
  }

  if (completedChecks / Math.max(totalChecks, 1) >= 0.7) {
    return 'attention';
  }

  return 'risk';
}

function clampScore(value) {
  const numericValue = Number(value);
  if (!Number.isFinite(numericValue)) {
    return 0;
  }

  return Math.max(0, Math.min(100, Math.round(numericValue)));
}

function toRatioScore(numerator, denominator) {
  const safeDenominator = toCount(denominator);
  if (safeDenominator <= 0) {
    return 0;
  }

  return clampScore((toCount(numerator) / safeDenominator) * 100);
}

function averageScore(values) {
  const numericValues = values
    .map((value) => Number(value))
    .filter((value) => Number.isFinite(value));

  if (numericValues.length === 0) {
    return 0;
  }

  const total = numericValues.reduce((sum, value) => sum + value, 0);
  return clampScore(total / numericValues.length);
}

async function buildSeoReportCard(queryClient, options = {}) {
  const now = options.now ? new Date(options.now) : new Date();
  const expectedPages = Array.isArray(options.expectedPages)
    ? options.expectedPages.length
    : buildPageInventory().length;
  const auditStoredPostsFn = options.auditStoredPostsFn || auditStoredPosts;
  const scheduleProvider = options.scheduleProvider || getAutomationSchedules;
  const validateSiteSeoFn = options.validateSiteSeoFn || validateSiteSeo;
  const pageValidationPromise = Promise.resolve()
    .then(() => validateSiteSeoFn())
    .catch((error) => ({
      ok: false,
      error: error && error.message ? error.message : 'SEO validation failed.',
      checkedCanonicalTitles: 0,
      checkedCanonicalHeadings: 0,
    }));

  const [
    auditIssues,
    pageValidation,
    blogPostsResult,
    inventoryResult,
    manifestResult,
    rolloutResult,
    metricsResult,
    vitalsResult,
    performanceResult,
    alertsResult,
    buildResult,
    aeoResult,
    geoResult,
    requestEventsResult,
    growthRunResult,
    maintenanceStepsResult,
    schedules,
  ] = await Promise.all([
    auditStoredPostsFn(queryClient, 25),
    pageValidationPromise,
    queryClient.query(
      `SELECT COUNT(*)::int AS total,
              MAX(updated_at) AS last_updated
       FROM blog_posts`
    ),
    queryClient.query(
      `SELECT COUNT(*)::int AS total,
              COUNT(*) FILTER (WHERE publish_status = 'indexed')::int AS indexed_count,
              COUNT(*) FILTER (WHERE publish_status = 'approved')::int AS approved_count,
              COUNT(*) FILTER (WHERE jsonb_array_length(eligibility_issues) > 0)::int AS issue_count,
              MAX(updated_at) AS last_updated
       FROM seo_page_inventory`
    ),
    queryClient.query(
      `SELECT COUNT(*)::int AS total,
              COUNT(*) FILTER (WHERE quality_status = 'approved')::int AS approved_quality_count,
              COUNT(*) FILTER (WHERE review_status = 'not_required')::int AS autonomous_review_count,
              COUNT(*) FILTER (WHERE review_status IN ('approved', 'not_required'))::int AS review_cleared_count,
              COUNT(*) FILTER (WHERE review_status IN ('pending', 'changes_requested', 'backfill_required'))::int AS review_outstanding_count,
              COUNT(*) FILTER (WHERE publish_status = 'indexed')::int AS indexed_count,
              COALESCE(SUM(citations_count), 0)::int AS total_citations,
              COALESCE(SUM(internal_link_count), 0)::int AS total_internal_links,
              COALESCE(AVG(quality_score), 0)::numeric(10, 2) AS avg_quality_score,
              MAX(updated_at) AS last_updated
       FROM pseo_generation_manifest`
    ),
    queryClient.query(
      `SELECT COUNT(*)::int AS total,
              COUNT(*) FILTER (
                WHERE status IN ('published', 'monitoring', 'passed', 'completed')
              )::int AS active_count,
              MAX(COALESCE(published_at, updated_at, created_at)) AS last_activity
       FROM pseo_rollout_batches`
    ),
    queryClient.query(
      `SELECT COUNT(*)::int AS rows_count,
              COUNT(DISTINCT canonical_path)::int AS pages_count,
              MAX(metric_date) AS last_metric_date,
              COALESCE(SUM(impressions), 0)::bigint AS impressions_30d,
              COALESCE(SUM(clicks), 0)::bigint AS clicks_30d,
              ARRAY_REMOVE(ARRAY_AGG(DISTINCT source), NULL) AS sources
       FROM seo_page_metrics
       WHERE metric_date >= CURRENT_DATE - 30`
    ),
    queryClient.query(
      `SELECT COUNT(*)::int AS samples_7d,
              COUNT(DISTINCT canonical_path)::int AS pages_7d,
              MAX(created_at) AS last_seen
       FROM seo_vitals_measurements
       WHERE created_at >= NOW() - INTERVAL '7 days'
         AND COALESCE(metadata->>'synthetic', 'false') <> 'true'`
    ),
    queryClient.query(
      `SELECT COUNT(*)::int AS audits_30d,
              COUNT(*) FILTER (WHERE payload->>'auditSource' = 'autonomous_fallback')::int AS fallback_count,
              MAX(created_at) AS last_audit_at
       FROM seo_performance_audits
       WHERE created_at >= NOW() - INTERVAL '30 days'`
    ),
    queryClient.query(
      `SELECT COALESCE(SUM(CASE WHEN severity = 'critical' THEN 1 ELSE 0 END), 0)::int AS critical_count,
              COALESCE(SUM(CASE WHEN severity = 'warning' THEN 1 ELSE 0 END), 0)::int AS warning_count,
              COALESCE(SUM(CASE WHEN severity = 'info' THEN 1 ELSE 0 END), 0)::int AS info_count
       FROM seo_alerts
       WHERE resolved_at IS NULL`
    ),
    queryClient.query(
      `SELECT validation_passed,
              canonical_count,
              sitemap_count,
              duration_ms,
              created_at
       FROM seo_build_runs
       ORDER BY created_at DESC
       LIMIT 1`
    ),
    queryClient.query(
      `SELECT audit_scope,
              eligible_pages,
              audited_pages,
              structured_data_pages,
              faq_schema_pages,
              citation_pages,
              entity_pages,
              freshness_pages,
              answer_ready_pages,
              llms_txt_present,
              llms_full_txt_present,
              payload,
              created_at
       FROM seo_aeo_audits
       ORDER BY created_at DESC
       LIMIT 1`
    ),
    queryClient.query(
      `SELECT audit_scope,
              audited_pages,
              answer_ready_pages,
              structured_data_pages,
              faq_schema_pages,
              citation_pages,
              entity_pages,
              freshness_pages,
              llms_txt_present,
              llms_full_txt_present,
              request_events_7d,
              ai_referral_events_30d,
              ai_crawler_events_30d,
              tracked_ai_sources,
              score,
              max_score,
              payload,
              created_at
       FROM seo_geo_audits
       ORDER BY created_at DESC
       LIMIT 1`
    ),
    queryClient.query(
      `SELECT COUNT(*)::int AS requests_7d,
              MAX(created_at) AS last_request_at
       FROM seo_request_events
       WHERE created_at >= NOW() - INTERVAL '7 days'`
    ),
    queryClient.query(
      `SELECT run_mode,
              opportunities_count,
              applied_override_count,
              applied_page_count,
              high_confidence_count,
              payload,
              created_at
       FROM seo_growth_runs
       ORDER BY created_at DESC
       LIMIT 1`
    ),
    Promise.resolve(queryClient.query(
      `SELECT DISTINCT ON (step_key)
              current_step.step_key, current_step.status, current_step.output_counts,
              current_step.error_message, current_step.started_at, current_step.finished_at,
              current_step.code_version, current_step.deployment_version,
              (SELECT MAX(success_step.finished_at)
                 FROM seo_maintenance_steps success_step
                WHERE success_step.step_key = current_step.step_key
                  AND success_step.status = 'success') AS last_success_at,
              (SELECT MAX(failed_step.finished_at)
                 FROM seo_maintenance_steps failed_step
                WHERE failed_step.step_key = current_step.step_key
                  AND failed_step.status IN ('failed', 'degraded')) AS last_failed_at
       FROM seo_maintenance_steps current_step
       ORDER BY step_key, started_at DESC`
    )).then((result) => result || { rows: [] }).catch(() => ({ rows: [] })),
    scheduleProvider(['maintenance', 'visibilitySync', 'articleAutopublish', 'autoArticleGeneration']),
  ]);

  const blogPosts = blogPostsResult.rows[0] || {};
  const inventory = inventoryResult.rows[0] || {};
  const manifest = manifestResult.rows[0] || {};
  const rollout = rolloutResult.rows[0] || {};
  const metrics = metricsResult.rows[0] || {};
  const vitals = vitalsResult.rows[0] || {};
  const performance = performanceResult.rows[0] || {};
  const alerts = alertsResult.rows[0] || {};
  const latestBuild = buildResult.rows[0] || null;
  const latestAeoAudit = aeoResult.rows[0] || null;
  const latestGeoAudit = geoResult.rows[0] || null;
  const requests = requestEventsResult.rows[0] || {};
  const latestGrowthRun = growthRunResult.rows[0] || null;
  const maintenanceSteps = maintenanceStepsResult.rows || [];
  const maintenanceStepMap = new Map(maintenanceSteps.map((step) => [step.step_key, step]));
  const maintenanceSchedule = schedules.maintenance || null;
  const visibilitySyncSchedule = schedules.visibilitySync || null;
  const articleAutopublishSchedule = schedules.articleAutopublish || null;
  const autoArticleGenerationSchedule = schedules.autoArticleGeneration || null;
  const visibilityStep = maintenanceStepMap.get('visibility-sync') || null;
  const vitalsIngestionStep = maintenanceStepMap.get('vitals-ingestion') || null;

  const auditIssuesCount = Array.isArray(auditIssues) ? auditIssues.length : 0;
  const inventoryCount = toCount(inventory.total);
  const manifestCount = toCount(manifest.total);
  const reviewOutstandingCount = toCount(manifest.review_outstanding_count);
  const metricSources = Array.isArray(metrics.sources) ? metrics.sources.filter(Boolean) : [];
  const aeoPayload = latestAeoAudit && latestAeoAudit.payload && typeof latestAeoAudit.payload === 'object'
    ? latestAeoAudit.payload
    : {};
  const geoPayload = latestGeoAudit && latestGeoAudit.payload && typeof latestGeoAudit.payload === 'object'
    ? latestGeoAudit.payload
    : {};
  const growthPayload = latestGrowthRun && latestGrowthRun.payload && typeof latestGrowthRun.payload === 'object'
    ? latestGrowthRun.payload
    : {};
  const aeoAnswerReadyCoverage = Number(aeoPayload.answerReadyCoverage || 0);
  const aeoStructuredDataCoverage = Number(aeoPayload.structuredDataCoverage || 0);
  const geoScore = toRatioScore(latestGeoAudit && latestGeoAudit.score, latestGeoAudit && latestGeoAudit.max_score);
  const geoObservedAiSources = Array.isArray(geoPayload.observedAiSources) ? geoPayload.observedAiSources : [];
  const geoUserAgentCaptureRate = Number(geoPayload.userAgentCaptureRate || 0);
  const geoReferrerCaptureRate = Number(geoPayload.referrerCaptureRate || 0);

  const foundationSection = finalizeSection({
    id: 'foundation',
    title: 'Foundation',
    description: 'Autonomous build health, validation, and coverage sync.',
    items: [
      createItem({
        id: 'recent-build',
        label: 'Recent validated rebuild recorded',
        checked: Boolean(latestBuild && latestBuild.validation_passed && isRecent(latestBuild.created_at, 7, now)),
        detail: latestBuild
          ? `Latest successful build recorded with ${formatCount(latestBuild.canonical_count)} canonical checks and ${formatCount(latestBuild.sitemap_count)} sitemap outputs. ${buildTimingDetail({
            schedule: maintenanceSchedule,
            nextLabel: 'Next maintenance run',
            noScheduleLabel: 'No verified maintenance schedule is available.',
          })}`
          : 'No validated rebuild has been recorded yet.',
        timingButtons: buildTimingButtons({
          lastLabel: 'Last done',
          lastAt: latestBuild && latestBuild.created_at,
          nextLabel: 'Next scheduled',
          nextAt: maintenanceSchedule && maintenanceSchedule.nextRunAt,
        }),
      }),
      createItem({
        id: 'canonical-validation',
        label: 'Canonical titles and headings pass validation',
        checked: pageValidation && pageValidation.ok === true,
        detail: pageValidation && pageValidation.ok === true
          ? `Validation checked ${formatCount(pageValidation.checkedCanonicalTitles)} canonical titles and ${formatCount(pageValidation.checkedCanonicalHeadings)} headings.`
          : `Validation needs attention: ${(pageValidation && pageValidation.error) || 'The site did not pass canonical validation.'}`,
        value: `${formatCount(pageValidation.checkedCanonicalTitles)} titles`,
      }),
      createItem({
        id: 'blog-audit',
        label: 'Stored blog SEO audit is clean',
        checked: auditIssuesCount === 0,
        detail: auditIssuesCount === 0
          ? 'No stored blog SEO integrity issues were returned by the audit routine.'
          : `${formatCount(auditIssuesCount)} stored blog issue(s) still need cleanup.`,
        value: auditIssuesCount === 0 ? 'Clean' : `${formatCount(auditIssuesCount)} issues`,
      }),
      createItem({
        id: 'coverage-sync',
        label: 'Inventory and manifest stay synced to generator output',
        checked: expectedPages > 0 && inventoryCount === expectedPages && manifestCount === expectedPages,
        detail: `${formatCount(inventoryCount)} inventory rows and ${formatCount(manifestCount)} manifest rows are synced against ${formatCount(expectedPages)} generated page(s).`,
        value: `${formatCount(inventoryCount)} / ${formatCount(manifestCount)}`,
      }),
    ],
  });

  const governanceSection = finalizeSection({
    id: 'governance',
    title: 'Governance',
    description: 'Deterministic quality gates that no longer depend on manual backfill.',
    items: [
      createItem({
        id: 'quality-indexed',
        label: 'Programmatic pages are quality-approved and indexable',
        checked: manifestCount > 0
          && toCount(manifest.approved_quality_count) === manifestCount
          && toCount(manifest.indexed_count) === manifestCount
          && toCount(inventory.issue_count) === 0,
        detail: `${formatCount(manifest.approved_quality_count)} page(s) are quality-approved, ${formatCount(manifest.indexed_count)} are indexed, and ${formatCount(inventory.issue_count)} inventory issue flag(s) are open.`,
        value: `${formatCount(manifest.approved_quality_count)} / ${formatCount(manifestCount)}`,
      }),
      createItem({
        id: 'autonomous-review-policy',
        label: 'Autonomous review policy is fully applied',
        checked: manifestCount > 0
          && reviewOutstandingCount === 0
          && toCount(manifest.autonomous_review_count) === manifestCount,
        detail: reviewOutstandingCount === 0
          ? `${formatCount(manifest.autonomous_review_count)} generated page(s) are now automation-cleared with no pending backfill.`
          : `${formatCount(reviewOutstandingCount)} generated page(s) still have pending or legacy review state.`,
        value: reviewOutstandingCount === 0 ? 'Cleared' : `${formatCount(reviewOutstandingCount)} open`,
      }),
      createItem({
        id: 'citation-link-scaffold',
        label: 'Citation and internal-link scaffolds are present',
        checked: manifestCount > 0
          && toCount(manifest.total_citations) >= manifestCount
          && toCount(manifest.total_internal_links) >= manifestCount,
        detail: `${formatCount(manifest.total_citations)} citations and ${formatCount(manifest.total_internal_links)} internal links are recorded across generated pages.`,
        value: `${formatCount(manifest.total_citations)} / ${formatCount(manifest.total_internal_links)}`,
      }),
      createItem({
        id: 'rollout-batches',
        label: 'Automation rollout cadence is verified',
        checked: toCount(rollout.total) > 0 && Boolean(articleAutopublishSchedule && articleAutopublishSchedule.nextRunAt),
        detail: toCount(rollout.total) > 0
          ? `${formatCount(rollout.total)} rollout batch row(s) are on file. ${buildTimingDetail({
            schedule: articleAutopublishSchedule,
            nextLabel: 'Next autopublish window',
            noScheduleLabel: 'No verified autopublish schedule is available.',
          })}`
          : 'No rollout batches are registered yet.',
        value: formatCount(rollout.total),
        timingButtons: buildTimingButtons({
          lastLabel: 'Last done',
          lastAt: articleAutopublishSchedule && articleAutopublishSchedule.lastRunAt,
          nextLabel: 'Next scheduled',
          nextAt: articleAutopublishSchedule && articleAutopublishSchedule.nextRunAt,
        }),
      }),
    ],
  });

  const hasFreshVisibilityData = toCount(metrics.pages_count) > 0
    && isRecent(metrics.last_metric_date, 30, now)
    && metricSources.length > 0;
  const visibilityCollectorHealthy = Boolean(
    visibilityStep
    && isRecent(visibilityStep.finished_at || visibilityStep.started_at, 7, now)
    && (
      visibilityStep.status === 'success'
      || (
        visibilityStep.status === 'degraded'
        && /zero metric_rows/i.test(visibilityStep.error_message || '')
      )
    )
  );
  const visibilityState = hasFreshVisibilityData || visibilityCollectorHealthy
    ? 'healthy'
    : 'failed';
  const searchConsoleConnected = metricSources.some((source) => /^search-console/i.test(source));
  const telemetryIngestionHealthy = Boolean(
    toCount(requests.requests_7d) > 0
    && (
      toCount(vitals.samples_7d) > 0
      || (
        vitalsIngestionStep
        && vitalsIngestionStep.status === 'success'
        && isRecent(vitalsIngestionStep.finished_at || vitalsIngestionStep.started_at, 7, now)
      )
    )
  );
  const telemetryState = telemetryIngestionHealthy
    ? toCount(vitals.samples_7d) > 0 ? 'healthy' : 'awaiting_data'
    : 'failed';

  const monitoringSection = finalizeSection({
    id: 'monitoring',
    title: 'Signals & Monitoring',
    description: 'Autonomous observability with no hard dependency on external APIs.',
    items: [
      createItem({
        id: 'visibility-metrics',
        label: 'Visibility metrics refresh automatically',
        checked: visibilityState !== 'failed',
        state: visibilityState,
        detail: hasFreshVisibilityData
          ? `${formatCount(metrics.pages_count)} page(s) have fresh visibility metrics through ${formatDate(metrics.last_metric_date)} from ${formatSources(metricSources)}. ${buildTimingDetail({
            schedule: visibilitySyncSchedule,
            nextLabel: 'Next metrics sync',
            noScheduleLabel: 'No verified visibility-sync schedule is available.',
          })}`
          : visibilityCollectorHealthy
            ? 'Visibility collection is operational. Search Console is not connected and qualifying first-party page data has not arrived yet.'
            : 'Visibility collection has no recent successful execution and needs attention.',
        value: formatCount(metrics.pages_count),
        timingButtons: buildTimingButtons({
          lastLabel: 'Last done',
          lastAt: visibilitySyncSchedule && visibilitySyncSchedule.lastRunAt,
          nextLabel: 'Next scheduled',
          nextAt: visibilitySyncSchedule && visibilitySyncSchedule.nextRunAt,
        }),
      }),
      createItem({
        id: 'telemetry',
        label: 'Request logging and Core Web Vitals telemetry are active',
        checked: telemetryState !== 'failed',
        state: telemetryState,
        detail: telemetryIngestionHealthy
          ? `${formatCount(requests.requests_7d)} request event(s) confirm logging is active and the synthetic vitals probe passes. ${formatCount(vitals.samples_7d)} consented field sample(s) are available.`
          : `${formatCount(requests.requests_7d)} request event(s) are present, but the synthetic vitals ingestion probe is not recently healthy.`,
        value: `${formatCount(requests.requests_7d)} / ${formatCount(vitals.samples_7d)}`,
      }),
      createItem({
        id: 'performance-audits',
        label: 'Autonomous performance audits are fresh and critical-alert free',
        checked: toCount(performance.audits_30d) > 0
          && isRecent(performance.last_audit_at, 30, now)
          && toCount(alerts.critical_count) === 0,
        detail: toCount(performance.audits_30d) > 0
          ? `${formatCount(performance.audits_30d)} audit(s) were stored in the last 30 days, including ${formatCount(performance.fallback_count)} autonomous fallback run(s). Critical alerts open: ${formatCount(alerts.critical_count)}. ${buildTimingDetail({
            schedule: maintenanceSchedule,
            nextLabel: 'Next audit run',
            noScheduleLabel: 'No verified audit schedule is available.',
          })}`
          : 'No autonomous performance audit rows were stored in the last 30 days.',
        value: `${formatCount(performance.audits_30d)} audits`,
        timingButtons: buildTimingButtons({
          lastLabel: 'Last done',
          lastAt: performance && performance.last_audit_at,
          nextLabel: 'Next scheduled',
          nextAt: maintenanceSchedule && maintenanceSchedule.nextRunAt,
        }),
      }),
      createItem({
        id: 'growth-loop',
        label: 'Self-improving growth loop is active and applying safe refinements',
        checked: Boolean(
          latestGrowthRun
          && isRecent(latestGrowthRun.created_at, 7, now)
          && (
            toCount(latestGrowthRun.opportunities_count) === 0
            || toCount(latestGrowthRun.applied_override_count) > 0
            || toCount(latestGrowthRun.applied_page_count) > 0
          )
        ),
        detail: latestGrowthRun
          ? `${formatCount(latestGrowthRun.applied_page_count)} page(s) were adjusted in the latest run, with ${formatCount(latestGrowthRun.opportunities_count)} opportunities detected and ${formatCount(latestGrowthRun.high_confidence_count)} high-confidence actions. Sources: ${formatSources(growthPayload.sources)}. ${buildTimingDetail({
            schedule: maintenanceSchedule,
            nextLabel: 'Next growth-loop pass',
            noScheduleLabel: 'No verified growth-loop schedule is available.',
          })}`
          : 'No autonomous growth-loop run has been recorded yet.',
        value: latestGrowthRun
          ? `${formatCount(latestGrowthRun.applied_override_count)} active overrides`
          : 'Not recorded',
        timingButtons: buildTimingButtons({
          lastLabel: 'Last done',
          lastAt: latestGrowthRun && latestGrowthRun.created_at,
          nextLabel: 'Next scheduled',
          nextAt: maintenanceSchedule && maintenanceSchedule.nextRunAt,
        }),
      }),
    ],
  });

  const aeoSection = finalizeSection({
    id: 'aeo',
    title: 'AEO + GEO',
    description: 'Autonomous answer-engine and generative-engine readiness for answer surfaces, knowledge files, and AI-source observability.',
    items: [
      createItem({
        id: 'aeo-audit-freshness',
        label: 'Autonomous AEO audit refreshes on the maintenance cadence',
        checked: Boolean(latestAeoAudit && isRecent(latestAeoAudit.created_at, 7, now)),
        detail: latestAeoAudit
          ? `${formatCount(latestAeoAudit.answer_ready_pages)} of ${formatCount(latestAeoAudit.audited_pages)} answer surfaces cleared the latest AEO audit. ${buildTimingDetail({
            schedule: maintenanceSchedule,
            nextLabel: 'Next AEO audit',
            noScheduleLabel: 'No verified AEO schedule is available.',
          })}`
          : 'No autonomous AEO audit has been recorded yet.',
        timingButtons: buildTimingButtons({
          lastLabel: 'Last done',
          lastAt: latestAeoAudit && latestAeoAudit.created_at,
          nextLabel: 'Next scheduled',
          nextAt: maintenanceSchedule && maintenanceSchedule.nextRunAt,
        }),
      }),
      createItem({
        id: 'aeo-structured-data',
        label: 'Answer surfaces carry structured data and FAQ packaging',
        checked: toCount(latestAeoAudit && latestAeoAudit.audited_pages) > 0
          && toCount(latestAeoAudit.structured_data_pages) === toCount(latestAeoAudit.audited_pages)
          && toCount(latestAeoAudit.faq_schema_pages) === toCount(latestAeoAudit.audited_pages),
        detail: `${formatCount(latestAeoAudit && latestAeoAudit.structured_data_pages)} surface(s) have page and entity schema, and ${formatCount(latestAeoAudit && latestAeoAudit.faq_schema_pages)} expose FAQ answer packs. Structured-data coverage: ${formatPercent(aeoStructuredDataCoverage)}.`,
        value: `${formatCount(latestAeoAudit && latestAeoAudit.structured_data_pages)} / ${formatCount(latestAeoAudit && latestAeoAudit.faq_schema_pages)}`,
      }),
      createItem({
        id: 'aeo-signal-completeness',
        label: 'Citations, entity signals, and freshness cover every answer surface',
        checked: toCount(latestAeoAudit && latestAeoAudit.audited_pages) > 0
          && toCount(latestAeoAudit.citation_pages) === toCount(latestAeoAudit.audited_pages)
          && toCount(latestAeoAudit.entity_pages) === toCount(latestAeoAudit.audited_pages)
          && toCount(latestAeoAudit.freshness_pages) === toCount(latestAeoAudit.audited_pages)
          && toCount(latestAeoAudit.answer_ready_pages) === toCount(latestAeoAudit.audited_pages),
        detail: `${formatCount(latestAeoAudit && latestAeoAudit.citation_pages)} surface(s) expose citations, ${formatCount(latestAeoAudit && latestAeoAudit.entity_pages)} retain entity/contact signals, and ${formatCount(latestAeoAudit && latestAeoAudit.freshness_pages)} carry freshness metadata. Answer-ready coverage: ${formatPercent(aeoAnswerReadyCoverage)}.`,
        value: `${formatCount(latestAeoAudit && latestAeoAudit.answer_ready_pages)} ready`,
      }),
      createItem({
        id: 'aeo-llms-files',
        label: 'llms.txt knowledge files stay published from the toolkit build',
        checked: Boolean(latestAeoAudit && latestAeoAudit.llms_txt_present && latestAeoAudit.llms_full_txt_present),
        detail: latestAeoAudit && latestAeoAudit.llms_txt_present && latestAeoAudit.llms_full_txt_present
          ? 'llms.txt and llms-full.txt are present in the live site root and refreshed by the toolkit build pipeline.'
          : 'One or both llms knowledge files are missing from the live site root.',
        value: latestAeoAudit && latestAeoAudit.llms_txt_present && latestAeoAudit.llms_full_txt_present
          ? 'Published'
          : 'Missing',
      }),
      createItem({
        id: 'geo-audit-score',
        label: 'Generative-engine optimization is audited as a first-class toolkit capability',
        checked: Boolean(
          latestGeoAudit
          && isRecent(latestGeoAudit.created_at, 7, now)
          && toCount(latestGeoAudit.score) === toCount(latestGeoAudit.max_score)
        ),
        detail: latestGeoAudit
          ? `${formatCount(latestGeoAudit.score)} of ${formatCount(latestGeoAudit.max_score)} GEO checks passed. ${formatCount(latestGeoAudit.tracked_ai_sources)} AI source families are mapped inside the toolkit, with ${formatCount(latestGeoAudit.ai_referral_events_30d)} AI referral event(s) and ${formatCount(latestGeoAudit.ai_crawler_events_30d)} AI crawler event(s) observed in the last 30 days. ${buildTimingDetail({
            schedule: maintenanceSchedule,
            nextLabel: 'Next GEO audit',
            noScheduleLabel: 'No verified GEO schedule is available.',
          })}`
          : 'No autonomous GEO audit has been recorded yet.',
        value: latestGeoAudit
          ? `${formatCount(latestGeoAudit.score)} / ${formatCount(latestGeoAudit.max_score)}`
          : 'Not recorded',
        timingButtons: buildTimingButtons({
          lastLabel: 'Last done',
          lastAt: latestGeoAudit && latestGeoAudit.created_at,
          nextLabel: 'Next scheduled',
          nextAt: maintenanceSchedule && maintenanceSchedule.nextRunAt,
        }),
      }),
    ],
  });

  const sections = [foundationSection, governanceSection, monitoringSection, aeoSection];
  const completedChecks = sections.reduce((sum, section) => sum + section.completed, 0);
  const totalChecks = sections.reduce((sum, section) => sum + section.total, 0);
  const attentionItems = sections.flatMap((section) =>
    section.items
      .filter((item) => !item.checked)
      .map((item) => ({
        ...item,
        sectionId: section.id,
        sectionTitle: section.title,
      }))
  );
  const awaitingItems = sections.flatMap((section) =>
    section.items
      .filter((item) => item.state === 'awaiting_data')
      .map((item) => ({
        ...item,
        sectionId: section.id,
        sectionTitle: section.title,
      }))
  );
  const optionalDataItems = [
    ...awaitingItems,
    ...(!searchConsoleConnected ? [{
      id: 'search-console-connector',
      label: 'Google Search Console visibility',
      checked: true,
      state: 'awaiting_data',
      detail: 'Search Console is not connected. First-party visibility collection remains operational and is kept distinct from Google impressions and clicks.',
      value: 'Not connected',
      timingButtons: [],
      sectionId: 'monitoring',
      sectionTitle: 'Signals & Monitoring',
    }] : []),
  ];
  const healthTone = deriveHealthTone(completedChecks, totalChecks, attentionItems.length);
  const healthLabel = healthTone === 'healthy'
    ? 'Healthy'
    : healthTone === 'attention'
      ? 'Needs attention'
      : 'Needs action';
  const foundationScore = toRatioScore(foundationSection.completed, foundationSection.total);
  const governanceScore = toRatioScore(governanceSection.completed, governanceSection.total);
  const monitoringScore = toRatioScore(monitoringSection.completed, monitoringSection.total);
  const aeoScore = toRatioScore(aeoSection.completed, aeoSection.total);
  const coverageScore = averageScore([
    toRatioScore(inventoryCount, expectedPages),
    toRatioScore(manifestCount, expectedPages),
    toRatioScore(toCount(latestAeoAudit && latestAeoAudit.answer_ready_pages), toCount(latestAeoAudit && latestAeoAudit.audited_pages)),
  ]);
  const growthActionScore = latestGrowthRun
    ? toCount(latestGrowthRun.opportunities_count) === 0
      ? 100
      : toRatioScore(
        toCount(latestGrowthRun.applied_page_count) + toCount(latestGrowthRun.high_confidence_count),
        toCount(latestGrowthRun.opportunities_count)
      )
    : 0;
  const momentumScore = averageScore([
    isRecent(latestGrowthRun && latestGrowthRun.created_at, 7, now) ? 100 : 0,
    visibilityState !== 'failed' ? 100 : 0,
    toCount(alerts.critical_count) === 0 ? 100 : clampScore(100 - (toCount(alerts.critical_count) * 20)),
    growthActionScore,
  ]);
  const heroRadarPoints = [
    {
      id: 'foundation',
      label: 'Foundation',
      shortLabel: 'Foundation',
      value: foundationScore,
    },
    {
      id: 'governance',
      label: 'Governance',
      shortLabel: 'Governance',
      value: governanceScore,
    },
    {
      id: 'monitoring',
      label: 'Signals & Monitoring',
      shortLabel: 'Signals',
      value: monitoringScore,
    },
    {
      id: 'aeo',
      label: 'AEO',
      shortLabel: 'AEO',
      value: aeoScore,
    },
    {
      id: 'geo',
      label: 'GEO',
      shortLabel: 'GEO',
      value: geoScore,
    },
    {
      id: 'coverage',
      label: 'Programmatic coverage',
      shortLabel: 'Coverage',
      value: coverageScore,
    },
    {
      id: 'growth',
      label: 'Growth loop',
      shortLabel: 'Growth',
      value: momentumScore,
    },
  ];
  const heroRadarScore = averageScore(heroRadarPoints.map((point) => point.value));
  const unhealthyPillarCount = heroRadarPoints.filter((point) => point.value < 90).length;
  const checkOperations = {
    'visibility-metrics': {
      stepKey: 'visibility-sync',
      ownerSubsystem: 'visibility',
      recommendedAction: 'Inspect the visibility-sync step and confirm request events produce metric rows.',
    },
    telemetry: {
      stepKey: 'vitals-ingestion',
      ownerSubsystem: 'telemetry',
      recommendedAction: 'Verify field-vitals consent and routing; use the synthetic probe only for ingestion health.',
    },
    'performance-audits': {
      stepKey: 'performance-audit',
      ownerSubsystem: 'performance',
      recommendedAction: 'Inspect the performance step; a PageSpeed or heuristic audit row must be persisted.',
    },
    'growth-loop': {
      stepKey: 'growth-loop',
      ownerSubsystem: 'growth',
      recommendedAction: 'Run the growth step against fresh visibility inputs and inspect its recorded output.',
    },
    'aeo-audit-freshness': {
      stepKey: 'aeo-audit',
      ownerSubsystem: 'aeo',
      recommendedAction: 'Run the AEO audit from the deployed build and verify a fresh audit row is written.',
    },
    'geo-audit-score': {
      stepKey: 'geo-audit',
      ownerSubsystem: 'geo',
      recommendedAction: 'Run the GEO audit after AEO and verify its fresh readiness record.',
    },
  };
  const enrichedAttentionItems = attentionItems.map((item) => {
    const operation = checkOperations[item.id] || {};
    const execution = operation.stepKey ? maintenanceStepMap.get(operation.stepKey) : null;
    return {
      ...item,
      cause: execution?.error_message || item.detail,
      ownerSubsystem: operation.ownerSubsystem || item.sectionId,
      recommendedAction: operation.recommendedAction || 'Inspect the latest check detail and maintenance output.',
      execution: execution ? {
        stepKey: execution.step_key,
        status: execution.status,
        outputCounts: execution.output_counts || {},
        lastAttemptAt: toIsoTimestamp(execution.finished_at || execution.started_at),
        lastSuccessfulRunAt: toIsoTimestamp(execution.last_success_at),
        lastFailedAttemptAt: toIsoTimestamp(execution.last_failed_at),
        codeVersion: execution.code_version || null,
        deploymentVersion: execution.deployment_version || null,
      } : null,
      nextRetryAt: operation.stepKey === 'visibility-sync'
        ? toIsoTimestamp(visibilitySyncSchedule && visibilitySyncSchedule.nextRunAt)
        : toIsoTimestamp(maintenanceSchedule && maintenanceSchedule.nextRunAt),
    };
  });
  const heroRadarTimingButtons = buildTimingButtons({
    lastLabel: 'Last done',
    lastAt: latestAeoAudit && latestAeoAudit.created_at
      ? latestAeoAudit.created_at
      : latestBuild && latestBuild.validation_passed
        ? latestBuild.created_at
        : null,
    nextLabel: 'Next scheduled',
    nextAt: maintenanceSchedule && maintenanceSchedule.nextRunAt,
  });

  return {
    ok: true,
    generatedAt: now.toISOString(),
    summary: {
      completedChecks,
      totalChecks,
      attentionCount: attentionItems.length,
      awaitingDataCount: optionalDataItems.length,
      failedCheckCount: attentionItems.length,
      unhealthyPillarCount,
      completionRate: Number((completedChecks / Math.max(totalChecks, 1)).toFixed(3)),
      healthTone,
      healthLabel,
      statusCopy: attentionItems.length === 0
        ? optionalDataItems.length > 0
          ? `Every operational check is complete. ${formatCount(optionalDataItems.length)} optional data source(s) are still collecting or awaiting setup.`
          : 'Every report-card check is complete right now.'
        : `${formatCount(attentionItems.length)} report-card check(s) still need work.`,
      expectedProgrammaticPages: expectedPages,
      trackedProgrammaticPages: inventoryCount,
      livePosts: toCount(blogPosts.total),
      criticalAlerts: toCount(alerts.critical_count),
      visibilityPages30d: toCount(metrics.pages_count),
      searchConsolePages30d: toCount(metrics.pages_count),
      requestEvents7d: toCount(requests.requests_7d),
      vitalsSamples7d: toCount(vitals.samples_7d),
      aeoAnswerReadySurfaces: toCount(latestAeoAudit && latestAeoAudit.answer_ready_pages),
      aeoAuditedSurfaces: toCount(latestAeoAudit && latestAeoAudit.audited_pages),
      lastSuccessfulBuildAt: latestBuild && latestBuild.validation_passed
        ? toIsoTimestamp(latestBuild.created_at)
        : null,
      lastAeoAuditAt: latestAeoAudit ? toIsoTimestamp(latestAeoAudit.created_at) : null,
      lastGeoAuditAt: latestGeoAudit ? toIsoTimestamp(latestGeoAudit.created_at) : null,
      lastGrowthRunAt: latestGrowthRun ? toIsoTimestamp(latestGrowthRun.created_at) : null,
      growthActiveOverrides: toCount(latestGrowthRun && latestGrowthRun.applied_override_count),
      growthPagesAdjusted: toCount(latestGrowthRun && latestGrowthRun.applied_page_count),
      nextMaintenanceRunAt: maintenanceSchedule ? maintenanceSchedule.nextRunAt : null,
      nextVisibilitySyncAt: visibilitySyncSchedule ? visibilitySyncSchedule.nextRunAt : null,
      reportRefreshPolicy: 'Auto-refreshes every 5 minutes while this page stays open.',
    },
    visibility: {
      integrationStatus: searchConsoleConnected ? 'connected' : 'not_configured',
      dataAvailability: hasFreshVisibilityData ? 'available' : 'awaiting_data',
      lastSuccessfulSyncAt: visibilityCollectorHealthy
        ? toIsoTimestamp(visibilityStep.finished_at || visibilityStep.started_at)
        : null,
      pageCount: toCount(metrics.pages_count),
      sources: metricSources,
    },
    telemetry: {
      ingestionStatus: telemetryIngestionHealthy ? 'healthy' : 'failed',
      fieldDataStatus: toCount(vitals.samples_7d) > 0 ? 'available' : 'collecting',
      realSampleCount: toCount(vitals.samples_7d),
      syntheticProbeStatus: vitalsIngestionStep && vitalsIngestionStep.status === 'success'
        ? 'healthy'
        : 'failed',
    },
    growth: {
      operatingState: latestGrowthRun
        && isRecent(latestGrowthRun.created_at, 7, now)
        && toCount(latestGrowthRun.opportunities_count) === 0
        ? 'ready_idle'
        : 'active',
    },
    heroRadar: {
      title: 'SEO performance globe',
      description: 'A live globe-style view of build, governance, monitoring, AEO, GEO, coverage, and growth-loop readiness.',
      healthTone,
      healthLabel,
      statusCopy: unhealthyPillarCount === 0
        ? optionalDataItems.length > 0
          ? `All live pillars are operational. ${formatCount(optionalDataItems.length)} optional data source(s) are awaiting setup or sufficient data.`
          : 'The toolkit is holding healthy across every live pillar right now.'
        : `${formatCount(attentionItems.length)} check(s) across ${formatCount(unhealthyPillarCount)} pillar(s) still need attention.`,
      score: heroRadarScore,
      points: heroRadarPoints,
      trendLabel: unhealthyPillarCount === 0
        ? `Operating at ${formatCount(heroRadarScore)}% across ${formatCount(heroRadarPoints.length)} live pillars`
        : `${formatCount(unhealthyPillarCount)} of ${formatCount(heroRadarPoints.length)} pillar(s) need work`,
      periodLabel: `Live execution snapshot from ${formatDateTime(now)}.`,
      timingButtons: heroRadarTimingButtons,
    },
    highlights: [
      {
        id: 'completion',
        label: 'Checklist completion',
        value: `${formatCount(completedChecks)} / ${formatCount(totalChecks)}`,
        detail: healthLabel,
      },
      {
        id: 'programmatic-coverage',
        label: 'Programmatic coverage',
        value: `${formatCount(inventoryCount)} / ${formatCount(manifestCount)}`,
        detail: 'Inventory and manifest rows',
      },
      {
        id: 'live-posts',
        label: 'Live blog posts',
        value: formatCount(blogPosts.total),
        detail: 'Stored article inventory',
      },
      {
        id: 'critical-alerts',
        label: 'Open critical alerts',
        value: formatCount(alerts.critical_count),
        detail: 'Unresolved critical SEO alerts',
      },
      {
        id: 'aeo-ready',
        label: 'AEO-ready surfaces',
        value: `${formatCount(latestAeoAudit && latestAeoAudit.answer_ready_pages)} / ${formatCount(latestAeoAudit && latestAeoAudit.audited_pages)}`,
        detail: latestAeoAudit ? `${formatPercent(aeoAnswerReadyCoverage)} answer-engine coverage` : 'Awaiting first AEO audit',
      },
      {
        id: 'latest-build',
        label: 'Latest successful build',
        value: latestBuild && latestBuild.validation_passed
          ? formatDateTime(latestBuild.created_at)
          : 'Not recorded',
        detail: latestBuild && latestBuild.validation_passed
          ? `${formatCount(latestBuild.canonical_count)} canonical pages validated`
          : 'Awaiting first validated build',
      },
    ],
    failedCheckCount: attentionItems.length,
    unhealthyPillarCount,
    attentionItems: enrichedAttentionItems,
    awaitingItems: optionalDataItems,
    sections,
    automationSchedules: Object.values(schedules).map((schedule) => ({
      id: schedule.id,
      label: schedule.label,
      description: schedule.description,
      timerUnit: schedule.timerUnit,
      serviceUnit: schedule.serviceUnit,
      onCalendar: schedule.onCalendar,
      onCalendarDisplay: schedule.onCalendarDisplay,
      lastRunAt: schedule.lastRunAt,
      nextRunAt: schedule.nextRunAt,
      activeState: schedule.activeState,
      subState: schedule.subState,
      result: schedule.result,
      verified: schedule.verified,
    })),
    diagnostics: {
      auditIssuesCount,
      canonicalTitlesChecked: toCount(pageValidation.checkedCanonicalTitles),
      canonicalHeadingsChecked: toCount(pageValidation.checkedCanonicalHeadings),
      inventoryCount,
      manifestCount,
      reviewOutstandingCount,
      metricsSources: metricSources,
      metricsPages30d: toCount(metrics.pages_count),
      impressions30d: toCount(metrics.impressions_30d),
      clicks30d: toCount(metrics.clicks_30d),
      requestEvents7d: toCount(requests.requests_7d),
      vitalsSamples7d: toCount(vitals.samples_7d),
      aeoAuditedSurfaces: toCount(latestAeoAudit && latestAeoAudit.audited_pages),
      aeoAnswerReadySurfaces: toCount(latestAeoAudit && latestAeoAudit.answer_ready_pages),
      aeoStructuredDataPages: toCount(latestAeoAudit && latestAeoAudit.structured_data_pages),
      aeoFaqSchemaPages: toCount(latestAeoAudit && latestAeoAudit.faq_schema_pages),
      aeoCitationPages: toCount(latestAeoAudit && latestAeoAudit.citation_pages),
      aeoEntityPages: toCount(latestAeoAudit && latestAeoAudit.entity_pages),
      aeoFreshnessPages: toCount(latestAeoAudit && latestAeoAudit.freshness_pages),
      geoScore: toCount(latestGeoAudit && latestGeoAudit.score),
      geoMaxScore: toCount(latestGeoAudit && latestGeoAudit.max_score),
      geoReadinessPercent: geoScore,
      geoTrackedAiSources: toCount(latestGeoAudit && latestGeoAudit.tracked_ai_sources),
      geoObservedAiSources: geoObservedAiSources,
      geoObservedAiSourceCount: geoObservedAiSources.length,
      geoAiReferralEvents30d: toCount(latestGeoAudit && latestGeoAudit.ai_referral_events_30d),
      geoAiCrawlerEvents30d: toCount(latestGeoAudit && latestGeoAudit.ai_crawler_events_30d),
      geoUserAgentCaptureRate,
      geoReferrerCaptureRate,
      llmsTxtPresent: Boolean(latestAeoAudit && latestAeoAudit.llms_txt_present),
      llmsFullTxtPresent: Boolean(latestAeoAudit && latestAeoAudit.llms_full_txt_present),
      lastAeoAuditAt: latestAeoAudit ? toIsoTimestamp(latestAeoAudit.created_at) : null,
      lastGeoAuditAt: latestGeoAudit ? toIsoTimestamp(latestGeoAudit.created_at) : null,
      lastGrowthRunAt: latestGrowthRun ? toIsoTimestamp(latestGrowthRun.created_at) : null,
      growthActiveOverrides: toCount(latestGrowthRun && latestGrowthRun.applied_override_count),
      growthPagesAdjusted: toCount(latestGrowthRun && latestGrowthRun.applied_page_count),
      growthHighConfidenceActions: toCount(latestGrowthRun && latestGrowthRun.high_confidence_count),
      growthSources: Array.isArray(growthPayload.sources) ? growthPayload.sources : [],
      nextMaintenanceRunAt: maintenanceSchedule ? maintenanceSchedule.nextRunAt : null,
      nextVisibilitySyncAt: visibilitySyncSchedule ? visibilitySyncSchedule.nextRunAt : null,
      nextAutopublishRunAt: articleAutopublishSchedule ? articleAutopublishSchedule.nextRunAt : null,
      nextAutoArticleGenerationRunAt: autoArticleGenerationSchedule ? autoArticleGenerationSchedule.nextRunAt : null,
      openAlerts: {
        critical: toCount(alerts.critical_count),
        warning: toCount(alerts.warning_count),
        info: toCount(alerts.info_count),
      },
    },
  };
}

module.exports = {
  buildSeoReportCard,
};
