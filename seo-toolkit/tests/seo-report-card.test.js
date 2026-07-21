const test = require('node:test');
const assert = require('node:assert/strict');

const { buildSeoReportCard } = require('../seo-report-card');
const { buildTimerDefinitions } = require('../systemd-schedule');

const TEST_PREFIX = 'test-toolkit';
const testTimers = buildTimerDefinitions(TEST_PREFIX);

test('buildSeoReportCard summarizes completed and pending SEO Toolkit checks', async () => {
  const scheduleProvider = async () => ({
    maintenance: {
      id: 'maintenance',
      label: 'SEO maintenance',
      description: 'Rebuilds, validates, imports crawl logs, and runs audits.',
      timerUnit: testTimers.maintenance.timerUnit,
      serviceUnit: testTimers.maintenance.serviceUnit,
      onCalendar: '*-*-* 02:35:00 UTC',
      onCalendarDisplay: 'Daily at 02:35 UTC',
      lastRunAt: '2026-03-15T02:35:08.000Z',
      nextRunAt: '2026-03-16T02:35:00.000Z',
      activeState: 'active',
      subState: 'waiting',
      result: 'success',
      verified: true,
    },
    visibilitySync: {
      id: 'visibilitySync',
      label: 'Visibility metrics sync',
      description: 'Refreshes Search Console data or the autonomous observability fallback.',
      timerUnit: testTimers.visibilitySync.timerUnit,
      serviceUnit: testTimers.visibilitySync.serviceUnit,
      onCalendar: '*-*-* 03:20:00 UTC',
      onCalendarDisplay: 'Daily at 03:20 UTC',
      lastRunAt: '2026-03-15T03:20:04.000Z',
      nextRunAt: '2026-03-16T03:20:00.000Z',
      activeState: 'active',
      subState: 'waiting',
      result: 'success',
      verified: true,
    },
    articleAutopublish: {
      id: 'articleAutopublish',
      label: 'Article backlog autopublisher',
      description: 'Publishes approved backlog articles on the recurring cadence.',
      timerUnit: testTimers.articleAutopublish.timerUnit,
      serviceUnit: testTimers.articleAutopublish.serviceUnit,
      onCalendar: '*-*-* *:00/10:00',
      onCalendarDisplay: 'Every 10 minutes',
      lastRunAt: '2026-03-15T14:30:00.000Z',
      nextRunAt: '2026-03-15T14:40:00.000Z',
      activeState: 'active',
      subState: 'waiting',
      result: 'success',
      verified: true,
    },
    autoArticleGeneration: {
      id: 'autoArticleGeneration',
      label: 'Automatic article generation',
      description: 'Generates new backlog content on the weekly automation window.',
      timerUnit: testTimers.autoArticleGeneration.timerUnit,
      serviceUnit: testTimers.autoArticleGeneration.serviceUnit,
      onCalendar: 'Mon *-*-* 04:10:00 UTC',
      onCalendarDisplay: 'Every Monday at 04:10 UTC',
      lastRunAt: null,
      nextRunAt: '2026-03-16T04:10:00.000Z',
      activeState: 'active',
      subState: 'waiting',
      result: 'success',
      verified: true,
    },
  });

  const results = [
    { rows: [{ total: 146, last_updated: '2026-03-15T14:20:00.000Z' }] },
    { rows: [{ total: 22, indexed_count: 22, approved_count: 0, issue_count: 0, last_updated: '2026-03-15T14:25:00.000Z' }] },
    { rows: [{ total: 22, approved_quality_count: 22, autonomous_review_count: 22, review_cleared_count: 22, review_outstanding_count: 0, indexed_count: 22, total_citations: 44, total_internal_links: 110, avg_quality_score: '92.00', last_updated: '2026-03-15T14:30:00.000Z' }] },
    { rows: [{ total: 1, active_count: 1, last_activity: '2026-03-12T10:00:00.000Z' }] },
    { rows: [{ rows_count: 16, pages_count: 16, last_metric_date: '2026-03-15', impressions_30d: '77', clicks_30d: '54', sources: ['autonomous-observability'] }] },
    { rows: [{ samples_7d: 178, pages_7d: 28, last_seen: '2026-03-14T18:29:23.848Z' }] },
    { rows: [{ audits_30d: 4, fallback_count: 4, last_audit_at: '2026-03-15T14:32:00.000Z' }] },
    { rows: [{ critical_count: 0, warning_count: 0, info_count: 20 }] },
    { rows: [{ validation_passed: true, canonical_count: 189, sitemap_count: 5, duration_ms: 3180, created_at: '2026-03-15T14:37:33.791Z' }] },
    { rows: [{ audit_scope: 'answer_surfaces', eligible_pages: 22, audited_pages: 22, structured_data_pages: 22, faq_schema_pages: 22, citation_pages: 22, entity_pages: 22, freshness_pages: 22, answer_ready_pages: 22, llms_txt_present: true, llms_full_txt_present: true, payload: { answerReadyCoverage: 1, structuredDataCoverage: 1 }, created_at: '2026-03-15T14:33:00.000Z' }] },
    { rows: [{ audit_scope: 'generative_engine_readiness', audited_pages: 22, answer_ready_pages: 22, structured_data_pages: 22, faq_schema_pages: 22, citation_pages: 22, entity_pages: 22, freshness_pages: 22, llms_txt_present: true, llms_full_txt_present: true, request_events_7d: 640, ai_referral_events_30d: 12, ai_crawler_events_30d: 48, tracked_ai_sources: 7, score: 10, max_score: 10, payload: { observedAiSources: ['OpenAI', 'Perplexity'], userAgentCaptureRate: 1, referrerCaptureRate: 0.15 }, created_at: '2026-03-15T14:34:00.000Z' }] },
    { rows: [{ requests_7d: 640, last_request_at: '2026-03-15T14:35:00.000Z' }] },
    { rows: [{ run_mode: 'autonomous', opportunities_count: 12, applied_override_count: 6, applied_page_count: 6, high_confidence_count: 4, payload: { sources: ['autonomous-query-model'] }, created_at: '2026-03-15T14:36:00.000Z' }] },
  ];

  const queryClient = {
    async query() {
      const nextResult = results.shift();
      assert.ok(nextResult, 'unexpected query execution');
      return nextResult;
    },
  };

  const report = await buildSeoReportCard(queryClient, {
    now: '2026-03-15T15:00:00.000Z',
    expectedPages: new Array(22).fill({}),
    auditStoredPostsFn: async () => [],
    scheduleProvider,
    validateSiteSeoFn: async () => ({
      ok: true,
      checkedCanonicalTitles: 189,
      checkedCanonicalHeadings: 189,
    }),
  });

  assert.equal(report.ok, true);
  assert.equal(report.summary.completedChecks, 17);
  assert.equal(report.summary.totalChecks, 17);
  assert.equal(report.summary.healthTone, 'healthy');
  assert.equal(report.summary.livePosts, 146);
  assert.equal(report.summary.criticalAlerts, 0);
  assert.equal(report.summary.visibilityPages30d, 16);
  assert.equal(report.summary.aeoAnswerReadySurfaces, 22);
  assert.equal(report.summary.lastGeoAuditAt, '2026-03-15T14:34:00.000Z');
  assert.equal(report.summary.growthActiveOverrides, 6);
  assert.equal(report.summary.nextMaintenanceRunAt, '2026-03-16T02:35:00.000Z');
  assert.ok(report.heroRadar);
  assert.equal(report.heroRadar.title, 'SEO performance globe');
  assert.equal(report.heroRadar.score, 99);
  assert.equal(report.heroRadar.timingButtons.length, 2);
  assert.equal(report.heroRadar.points.length, 7);
  assert.deepEqual(
    report.heroRadar.points.map((point) => point.shortLabel),
    ['Foundation', 'Governance', 'Signals', 'AEO', 'GEO', 'Coverage', 'Growth']
  );
  assert.deepEqual(
    report.heroRadar.points.map((point) => point.value),
    [100, 100, 100, 100, 100, 100, 96]
  );

  const foundationSection = report.sections.find((section) => section.id === 'foundation');
  const governanceSection = report.sections.find((section) => section.id === 'governance');
  const monitoringSection = report.sections.find((section) => section.id === 'monitoring');
  const aeoSection = report.sections.find((section) => section.id === 'aeo');

  assert.equal(foundationSection.completed, 4);
  assert.equal(governanceSection.completed, 4);
  assert.equal(monitoringSection.completed, 4);
  assert.equal(aeoSection.title, 'AEO + GEO');
  assert.equal(aeoSection.completed, 5);

  const reviewPolicyItem = governanceSection.items.find((item) => item.id === 'autonomous-review-policy');
  const rolloutItem = governanceSection.items.find((item) => item.id === 'rollout-batches');
  const metricsItem = monitoringSection.items.find((item) => item.id === 'visibility-metrics');
  const performanceItem = monitoringSection.items.find((item) => item.id === 'performance-audits');
  const growthLoopItem = monitoringSection.items.find((item) => item.id === 'growth-loop');
  const aeoAuditItem = aeoSection.items.find((item) => item.id === 'aeo-audit-freshness');
  const aeoLlmsItem = aeoSection.items.find((item) => item.id === 'aeo-llms-files');
  const geoAuditItem = aeoSection.items.find((item) => item.id === 'geo-audit-score');

  assert.equal(reviewPolicyItem.checked, true);
  assert.equal(rolloutItem.checked, true);
  assert.equal(metricsItem.checked, true);
  assert.equal(performanceItem.checked, true);
  assert.equal(growthLoopItem.checked, true);
  assert.equal(aeoAuditItem.checked, true);
  assert.equal(aeoLlmsItem.checked, true);
  assert.equal(geoAuditItem.checked, true);
  assert.equal(geoAuditItem.value, '10 / 10');
  assert.equal(report.attentionItems.length, 0);
  assert.equal(report.failedCheckCount, 0);
  assert.equal(report.unhealthyPillarCount, 0);
  assert.equal(report.summary.failedCheckCount, 0);
  assert.equal(report.visibility.dataAvailability, 'available');
  assert.equal(report.telemetry.ingestionStatus, 'healthy');
  assert.equal(report.telemetry.fieldDataStatus, 'available');
  assert.equal(report.automationSchedules.length, 4);
  assert.match(metricsItem.detail, new RegExp(`verified through ${TEST_PREFIX}-search-console-sync\\.timer`, 'i'));
  assert.equal(Array.isArray(metricsItem.timingButtons), true);
  assert.equal(metricsItem.timingButtons.length, 2);
  assert.equal(metricsItem.timingButtons[0].label, 'Last done');
  assert.equal(metricsItem.timingButtons[1].label, 'Next scheduled');
  assert.equal(growthLoopItem.value, '6 active overrides');
  assert.match(growthLoopItem.detail, /high-confidence actions/i);
  assert.equal(aeoAuditItem.timingButtons.length, 2);
  assert.equal(report.diagnostics.geoScore, 10);
  assert.equal(report.diagnostics.geoTrackedAiSources, 7);
  assert.deepEqual(report.diagnostics.geoObservedAiSources, ['OpenAI', 'Perplexity']);
});

test('buildSeoReportCard reports validation failures instead of rejecting the API request', async () => {
  const results = [
    { rows: [{ total: 0, last_updated: null }] },
    { rows: [{ total: 0, indexed_count: 0, approved_count: 0, issue_count: 0, last_updated: null }] },
    { rows: [{ total: 0, approved_quality_count: 0, autonomous_review_count: 0, review_cleared_count: 0, review_outstanding_count: 0, indexed_count: 0, total_citations: 0, total_internal_links: 0, avg_quality_score: 0, last_updated: null }] },
    { rows: [{ total: 0, active_count: 0, last_activity: null }] },
    { rows: [{ rows_count: 0, pages_count: 0, last_metric_date: null, impressions_30d: 0, clicks_30d: 0, sources: [] }] },
    { rows: [{ samples_7d: 0, pages_7d: 0, last_seen: null }] },
    { rows: [{ audits_30d: 0, fallback_count: 0, last_audit_at: null }] },
    { rows: [{ critical_count: 0, warning_count: 0, info_count: 0 }] },
    { rows: [] },
    { rows: [] },
    { rows: [] },
    { rows: [{ requests_7d: 0, last_request_at: null }] },
    { rows: [] },
  ];
  const queryClient = {
    async query() {
      return results.shift();
    },
  };

  const report = await buildSeoReportCard(queryClient, {
    expectedPages: [],
    auditStoredPostsFn: async () => [],
    scheduleProvider: async () => ({}),
    validateSiteSeoFn: async () => {
      throw new Error('Privacy page: Meta description too short (28 chars)');
    },
  });

  const validationItem = report.sections
    .flatMap((section) => section.items)
    .find((item) => item.id === 'canonical-validation');

  assert.equal(report.ok, true);
  assert.equal(validationItem.checked, false);
  assert.match(validationItem.detail, /Privacy page: Meta description too short/);
  assert.equal(report.attentionItems.length, report.failedCheckCount);
  assert.ok(report.attentionItems.length > 5, 'all failed checks are returned without truncation');
  assert.match(report.heroRadar.statusCopy, /check\(s\).*pillar\(s\)/i);
});
