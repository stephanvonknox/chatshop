const crypto = require('crypto');

function hashIp(value = '') {
  const normalized = String(value || '').trim();
  if (!normalized) {
    return null;
  }
  return crypto.createHash('sha256').update(normalized).digest('hex');
}

async function recordBuildRun(queryClient, payload = {}) {
  const metadata = payload.metadata && typeof payload.metadata === 'object' ? payload.metadata : {};
  await queryClient.query(
    `INSERT INTO seo_build_runs (
        trigger_source,
        validation_passed,
        canonical_count,
        sitemap_count,
        duration_ms,
        metadata
     )
     VALUES ($1, $2, $3, $4, $5, $6::jsonb)`,
    [
      payload.triggerSource || 'unknown',
      Boolean(payload.validationPassed),
      Number(payload.canonicalCount || 0),
      Number(payload.sitemapCount || 0),
      payload.durationMs !== undefined ? Number(payload.durationMs) : null,
      JSON.stringify(metadata),
    ]
  );
}

async function recordRequestEvent(queryClient, payload = {}) {
  const metadata = payload.metadata && typeof payload.metadata === 'object' ? payload.metadata : {};
  await queryClient.query(
    `INSERT INTO seo_request_events (
        event_source,
        event_type,
        request_method,
        request_path,
        status_code,
        request_time_ms,
        referrer,
        user_agent,
        ip_hash,
        metadata
     )
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb)`,
    [
      payload.eventSource || 'api',
      payload.eventType || 'request',
      payload.requestMethod || 'GET',
      payload.requestPath || '/',
      Number(payload.statusCode || 0),
      payload.requestTimeMs !== undefined ? Number(payload.requestTimeMs) : null,
      payload.referrer || null,
      payload.userAgent || null,
      hashIp(payload.ipAddress),
      JSON.stringify(metadata),
    ]
  );
}

async function upsertCursor(queryClient, cursorKey, cursorValue) {
  await queryClient.query(
    `INSERT INTO seo_monitor_cursors (cursor_key, cursor_value, updated_at)
     VALUES ($1, $2, NOW())
     ON CONFLICT (cursor_key) DO UPDATE SET
       cursor_value = EXCLUDED.cursor_value,
       updated_at = NOW()`,
    [cursorKey, String(cursorValue)]
  );
}

async function getCursor(queryClient, cursorKey) {
  const { rows } = await queryClient.query(
    'SELECT cursor_value FROM seo_monitor_cursors WHERE cursor_key = $1',
    [cursorKey]
  );
  return rows[0] ? rows[0].cursor_value : null;
}

async function createSeoAlert(queryClient, payload = {}) {
  const metadata = payload.metadata && typeof payload.metadata === 'object' ? payload.metadata : {};
  await queryClient.query(
    `INSERT INTO seo_alerts (severity, alert_type, canonical_path, message, metadata)
     VALUES ($1, $2, $3, $4, $5::jsonb)`,
    [
      payload.severity || 'warning',
      payload.alertType || 'general',
      payload.canonicalPath || null,
      payload.message || 'SEO anomaly detected',
      JSON.stringify(metadata),
    ]
  );
}

async function resolveAlerts(queryClient, alertType) {
  await queryClient.query(
    `UPDATE seo_alerts
     SET resolved_at = NOW()
     WHERE alert_type = $1
       AND resolved_at IS NULL`,
    [alertType]
  );
}

async function recordPerformanceAudit(queryClient, payload = {}) {
  const data = payload.payload && typeof payload.payload === 'object' ? payload.payload : {};
  await queryClient.query(
    `INSERT INTO seo_performance_audits (
        audited_url,
        strategy,
        performance_score,
        accessibility_score,
        best_practices_score,
        seo_score,
        lcp_ms,
        cls,
        inp_ms,
        ttfb_ms,
        payload
     )
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb)`,
    [
      payload.auditedUrl,
      payload.strategy || 'mobile',
      payload.performanceScore !== undefined ? Number(payload.performanceScore) : null,
      payload.accessibilityScore !== undefined ? Number(payload.accessibilityScore) : null,
      payload.bestPracticesScore !== undefined ? Number(payload.bestPracticesScore) : null,
      payload.seoScore !== undefined ? Number(payload.seoScore) : null,
      payload.lcpMs !== undefined ? Number(payload.lcpMs) : null,
      payload.cls !== undefined ? Number(payload.cls) : null,
      payload.inpMs !== undefined ? Number(payload.inpMs) : null,
      payload.ttfbMs !== undefined ? Number(payload.ttfbMs) : null,
      JSON.stringify(data),
    ]
  );
}

async function recordAeoAudit(queryClient, payload = {}) {
  const data = payload.payload && typeof payload.payload === 'object' ? payload.payload : {};
  await queryClient.query(
    `INSERT INTO seo_aeo_audits (
        audit_scope,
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
        payload
     )
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12::jsonb)`,
    [
      payload.auditScope || 'answer_surfaces',
      Number(payload.eligiblePages || 0),
      Number(payload.auditedPages || 0),
      Number(payload.structuredDataPages || 0),
      Number(payload.faqSchemaPages || 0),
      Number(payload.citationPages || 0),
      Number(payload.entityPages || 0),
      Number(payload.freshnessPages || 0),
      Number(payload.answerReadyPages || 0),
      Boolean(payload.llmsTxtPresent),
      Boolean(payload.llmsFullTxtPresent),
      JSON.stringify(data),
    ]
  );
}

async function recordGeoAudit(queryClient, payload = {}) {
  const data = payload.payload && typeof payload.payload === 'object' ? payload.payload : {};
  await queryClient.query(
    `INSERT INTO seo_geo_audits (
        audit_scope,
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
        payload
     )
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17::jsonb)`,
    [
      payload.auditScope || 'generative_engine_readiness',
      Number(payload.auditedPages || 0),
      Number(payload.answerReadyPages || 0),
      Number(payload.structuredDataPages || 0),
      Number(payload.faqSchemaPages || 0),
      Number(payload.citationPages || 0),
      Number(payload.entityPages || 0),
      Number(payload.freshnessPages || 0),
      Boolean(payload.llmsTxtPresent),
      Boolean(payload.llmsFullTxtPresent),
      Number(payload.requestEvents7d || 0),
      Number(payload.aiReferralEvents30d || 0),
      Number(payload.aiCrawlerEvents30d || 0),
      Number(payload.trackedAiSources || 0),
      Number(payload.score || 0),
      Number(payload.maxScore || 10),
      JSON.stringify(data),
    ]
  );
}

async function recordVitalMeasurement(queryClient, payload = {}) {
  const metadata = payload.metadata && typeof payload.metadata === 'object' ? payload.metadata : {};
  await queryClient.query(
    `INSERT INTO seo_vitals_measurements (
        canonical_path,
        metric_name,
        metric_value,
        metric_rating,
        user_agent,
        metadata
     )
     VALUES ($1, $2, $3, $4, $5, $6::jsonb)`,
    [
      payload.canonicalPath || '/',
      payload.metricName,
      Number(payload.metricValue),
      payload.metricRating || 'needs-improvement',
      payload.userAgent || null,
      JSON.stringify(metadata),
    ]
  );
}

module.exports = {
  createSeoAlert,
  getCursor,
  hashIp,
  recordAeoAudit,
  recordBuildRun,
  recordGeoAudit,
  recordPerformanceAudit,
  recordRequestEvent,
  recordVitalMeasurement,
  resolveAlerts,
  upsertCursor,
};
