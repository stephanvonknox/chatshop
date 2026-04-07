require('./env');

const { createPool, applySchema } = require('./preflight');
const { AI_SOURCE_RULES, classifyAiSignal } = require('./geo-signals');
const { createSeoAlert, recordGeoAudit, resolveAlerts } = require('./seo-observability');

function toCount(value) {
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : 0;
}

function isRecent(value, days, now = new Date()) {
  if (!value) {
    return false;
  }

  const timestamp = new Date(value);
  if (Number.isNaN(timestamp.getTime())) {
    return false;
  }

  return (now.getTime() - timestamp.getTime()) <= (days * 24 * 60 * 60 * 1000);
}

function normalizePayload(value) {
  return value && typeof value === 'object' ? value : {};
}

function hydrateClassification(row = {}) {
  const metadata = normalizePayload(row.metadata);
  if (metadata.aiSource || metadata.aiSourceLabel) {
    const signalType = String(metadata.aiSignalType || 'none');
    return {
      sourceId: metadata.aiSource || null,
      sourceLabel: metadata.aiSourceLabel || null,
      signalType,
      matchedOn: metadata.aiMatchedOn || null,
      isAiReferral: signalType === 'referral' || signalType === 'hybrid',
      isAiCrawler: signalType === 'crawler' || signalType === 'hybrid',
    };
  }

  return classifyAiSignal({
    referrer: row.referrer || '',
    userAgent: row.user_agent || row.userAgent || '',
  });
}

function summarizeGeoAudit({ latestAeoAudit, requestRows = [], now = new Date() }) {
  const aeoPayload = normalizePayload(latestAeoAudit && latestAeoAudit.payload);
  const llmsState = normalizePayload(aeoPayload.llmsState);
  const auditedPages = toCount(latestAeoAudit && latestAeoAudit.audited_pages);
  const answerReadyPages = toCount(latestAeoAudit && latestAeoAudit.answer_ready_pages);
  const structuredDataPages = toCount(latestAeoAudit && latestAeoAudit.structured_data_pages);
  const faqSchemaPages = toCount(latestAeoAudit && latestAeoAudit.faq_schema_pages);
  const citationPages = toCount(latestAeoAudit && latestAeoAudit.citation_pages);
  const entityPages = toCount(latestAeoAudit && latestAeoAudit.entity_pages);
  const freshnessPages = toCount(latestAeoAudit && latestAeoAudit.freshness_pages);

  let requestEvents7d = 0;
  let referrerEvents7d = 0;
  let userAgentEvents7d = 0;
  let aiReferralEvents30d = 0;
  let aiCrawlerEvents30d = 0;
  const observedAiSources = new Set();
  const aiSourceBreakdown = {};
  const aiTopPaths = {};

  for (const row of requestRows) {
    const createdAt = new Date(row.created_at);
    const within7d = !Number.isNaN(createdAt.getTime())
      && (now.getTime() - createdAt.getTime()) <= (7 * 24 * 60 * 60 * 1000);

    if (within7d) {
      requestEvents7d += 1;
      if (String(row.referrer || '').trim()) {
        referrerEvents7d += 1;
      }
      if (String(row.user_agent || '').trim()) {
        userAgentEvents7d += 1;
      }
    }

    const classification = hydrateClassification(row);
    if (!classification.sourceLabel) {
      continue;
    }

    observedAiSources.add(classification.sourceLabel);
    if (!aiSourceBreakdown[classification.sourceLabel]) {
      aiSourceBreakdown[classification.sourceLabel] = {
        label: classification.sourceLabel,
        referrals: 0,
        crawlers: 0,
      };
    }

    if (classification.isAiReferral) {
      aiReferralEvents30d += 1;
      aiSourceBreakdown[classification.sourceLabel].referrals += 1;
    }
    if (classification.isAiCrawler) {
      aiCrawlerEvents30d += 1;
      aiSourceBreakdown[classification.sourceLabel].crawlers += 1;
    }

    const pathKey = String(row.request_path || '/');
    aiTopPaths[pathKey] = (aiTopPaths[pathKey] || 0) + 1;
  }

  const sortedAiSources = Object.values(aiSourceBreakdown)
    .sort((left, right) => (right.referrals + right.crawlers) - (left.referrals + left.crawlers));
  const topAiPaths = Object.entries(aiTopPaths)
    .sort((left, right) => right[1] - left[1])
    .slice(0, 5)
    .map(([requestPath, events]) => ({ requestPath, events }));

  const userAgentCaptureRate = requestEvents7d > 0 ? Number((userAgentEvents7d / requestEvents7d).toFixed(3)) : 0;
  const referrerCaptureRate = requestEvents7d > 0 ? Number((referrerEvents7d / requestEvents7d).toFixed(3)) : 0;

  const scoreChecks = [
    {
      id: 'fresh-geo-baseline',
      label: 'Recent answer-engine baseline exists',
      passed: Boolean(latestAeoAudit && isRecent(latestAeoAudit.created_at, 7, now)),
    },
    {
      id: 'answer-ready-coverage',
      label: 'Answer-ready coverage is complete',
      passed: auditedPages > 0 && answerReadyPages === auditedPages,
    },
    {
      id: 'structured-data-coverage',
      label: 'Structured data covers every answer surface',
      passed: auditedPages > 0 && structuredDataPages === auditedPages,
    },
    {
      id: 'faq-packaging',
      label: 'FAQ packaging covers every answer surface',
      passed: auditedPages > 0 && faqSchemaPages === auditedPages,
    },
    {
      id: 'citation-coverage',
      label: 'Citation coverage is complete',
      passed: auditedPages > 0 && citationPages === auditedPages,
    },
    {
      id: 'entity-coverage',
      label: 'Entity and contact signals are complete',
      passed: auditedPages > 0 && entityPages === auditedPages,
    },
    {
      id: 'freshness-coverage',
      label: 'Freshness signals are complete',
      passed: auditedPages > 0 && freshnessPages === auditedPages,
    },
    {
      id: 'llms-txt',
      label: 'llms.txt is published with canonical guidance',
      passed: Boolean(
        latestAeoAudit
        && latestAeoAudit.llms_txt_present
        && llmsState.llmsTxtLines > 0
        && llmsState.llmsTxtMentionsEditorialPolicy
        && llmsState.llmsTxtMentionsServices
      ),
    },
    {
      id: 'llms-full',
      label: 'llms-full.txt is published with the knowledge map',
      passed: Boolean(
        latestAeoAudit
        && latestAeoAudit.llms_full_txt_present
        && llmsState.llmsFullTxtLines > 0
      ),
    },
    {
      id: 'telemetry-classification',
      label: 'AI-source telemetry and classification are active',
      passed: requestEvents7d > 0 && userAgentCaptureRate > 0 && AI_SOURCE_RULES.length >= 6,
    },
  ];

  const score = scoreChecks.filter((check) => check.passed).length;

  return {
    auditScope: 'generative_engine_readiness',
    auditedPages,
    answerReadyPages,
    structuredDataPages,
    faqSchemaPages,
    citationPages,
    entityPages,
    freshnessPages,
    llmsTxtPresent: Boolean(latestAeoAudit && latestAeoAudit.llms_txt_present),
    llmsFullTxtPresent: Boolean(latestAeoAudit && latestAeoAudit.llms_full_txt_present),
    requestEvents7d,
    aiReferralEvents30d,
    aiCrawlerEvents30d,
    trackedAiSources: AI_SOURCE_RULES.length,
    score,
    maxScore: scoreChecks.length,
    payload: {
      llmsState,
      scoreChecks,
      userAgentCaptureRate,
      referrerCaptureRate,
      referrerEvents7d,
      userAgentEvents7d,
      observedAiSources: Array.from(observedAiSources).sort(),
      observedAiSourceCount: observedAiSources.size,
      aiSourceBreakdown: sortedAiSources,
      topAiPaths,
    },
  };
}

async function runGeoAudit(options = {}) {
  const queryClient = options.queryClient || createPool();
  const ownsPool = !options.queryClient;
  const now = options.now ? new Date(options.now) : new Date();

  try {
    await applySchema(queryClient);

    const [
      latestAeoResult,
      requestRowsResult,
    ] = await Promise.all([
      queryClient.query(
        `SELECT audit_scope,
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
        `SELECT request_path,
                referrer,
                user_agent,
                metadata,
                created_at
         FROM seo_request_events
         WHERE created_at >= NOW() - INTERVAL '30 days'`
      ),
    ]);

    const latestAeoAudit = latestAeoResult.rows[0] || null;
    const requestRows = Array.isArray(requestRowsResult.rows) ? requestRowsResult.rows : [];
    const summary = summarizeGeoAudit({ latestAeoAudit, requestRows, now });

    await recordGeoAudit(queryClient, summary);

    if (summary.score === summary.maxScore) {
      await resolveAlerts(queryClient, 'geo_readiness_regression');
    } else {
      await createSeoAlert(queryClient, {
        severity: 'warning',
        alertType: 'geo_readiness_regression',
        message: `GEO audit is at ${summary.score} / ${summary.maxScore}.`,
        metadata: {
          score: summary.score,
          maxScore: summary.maxScore,
          observedAiSources: summary.payload.observedAiSources,
        },
      });
    }

    return summary;
  } finally {
    if (ownsPool) {
      await queryClient.end();
    }
  }
}

async function main() {
  const result = await runGeoAudit();
  console.log(
    `Autonomous GEO audit complete: ${result.score} / ${result.maxScore}. AI sources mapped: ${result.trackedAiSources}. AI referrals 30d: ${result.aiReferralEvents30d}. AI crawlers 30d: ${result.aiCrawlerEvents30d}.`
  );
}

if (require.main === module) {
  main().catch((error) => {
    console.error(`GEO audit failed: ${error.message}`);
    process.exit(1);
  });
}

module.exports = {
  runGeoAudit,
  summarizeGeoAudit,
};
