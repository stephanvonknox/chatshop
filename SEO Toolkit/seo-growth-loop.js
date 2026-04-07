require('./env');

const { applySchema, createPool } = require('./preflight');
const { buildPageDescription, buildPageInventory } = require('./programmatic-seo');
const { syncPageInventory } = require('./seo-ops');
const { BRAND_NAME } = require('./tenant-config');
const {
  buildMetaDescription,
  normalizeWhitespace,
  stripHtml,
} = require('./shared/seo-title-policy');
const {
  readGrowthOverridesSnapshot,
  writeGrowthOverridesSnapshot,
} = require('./seo-growth-overrides');

function tokenize(value = '') {
  return Array.from(new Set(
    normalizeWhitespace(stripHtml(String(value || '')))
      .toLowerCase()
      .split(/[^a-z0-9]+/)
      .filter((token) => token && token.length > 2)
  ));
}

function toTitleCase(value = '') {
  return normalizeWhitespace(String(value || ''))
    .toLowerCase()
    .replace(/\b[a-z]/g, (character) => character.toUpperCase());
}

function overlapRatio(leftTokens, rightTokens) {
  const left = new Set(Array.isArray(leftTokens) ? leftTokens : []);
  const right = new Set(Array.isArray(rightTokens) ? rightTokens : []);
  if (left.size === 0 || right.size === 0) {
    return 0;
  }

  const intersectionSize = Array.from(left).filter((token) => right.has(token)).length;
  return intersectionSize / Math.max(left.size, right.size);
}

function buildPageSearchSurface(page = {}) {
  return [
    page.name,
    page.metaTitleBase,
    page.metaDescriptionOverride,
    page.intro,
    page.audience,
    page.scope,
    Array.isArray(page.keywords) ? page.keywords.join(' ') : '',
    Array.isArray(page.faq) ? page.faq.map((item) => `${item.question} ${item.answer}`).join(' ') : '',
  ].filter(Boolean).join(' ');
}

function isQueryCovered(page, query) {
  const queryTokens = tokenize(query);
  if (queryTokens.length === 0) {
    return true;
  }

  const pageTokens = tokenize(buildPageSearchSurface(page));
  const queryTokenSet = new Set(queryTokens);
  const coveredTokenCount = queryTokens.filter((token) => pageTokens.includes(token)).length;
  return (coveredTokenCount / queryTokenSet.size) >= 0.68;
}

function classifyQueryIntent(query = '') {
  const normalized = String(query || '').toLowerCase();
  if (/(price|pricing|cost|fees|quote)/.test(normalized)) {
    return 'pricing';
  }
  if (/(document|documents|required|requirement|eligibility|proof)/.test(normalized)) {
    return 'documents';
  }
  if (/(how long|timeline|turnaround|when|deadline|time)/.test(normalized)) {
    return 'timeline';
  }
  if (/(remote|online|virtual|distance)/.test(normalized)) {
    return 'remote';
  }
  if (/^(how|what|why|who|when|where|which|can|should|is|does)\b/.test(normalized)) {
    return 'question';
  }
  return 'general';
}

function buildIntentModifier(intent) {
  if (intent === 'pricing') {
    return 'Scope, Pricing & Timeline';
  }
  if (intent === 'documents') {
    return 'Documents, Scope & Timeline';
  }
  if (intent === 'timeline') {
    return 'Timeline, Steps & FAQs';
  }
  if (intent === 'remote') {
    return 'Remote Process & FAQs';
  }
  return 'Scope, Timeline & FAQs';
}

function buildOpportunityTitle(page, query = '') {
  const baseName = normalizeWhitespace(page.name || page.metaTitleBase || '');
  if (!baseName) {
    return '';
  }

  const intent = classifyQueryIntent(query);
  const baseTokens = new Set(tokenize(baseName));
  const queryTokens = tokenize(query).filter((token) => !baseTokens.has(token));
  if (queryTokens.length > 0 && queryTokens.length <= 4) {
    return `${baseName}: ${toTitleCase(queryTokens.join(' '))}`;
  }

  return `${baseName}: ${buildIntentModifier(intent)}`;
}

function buildOpportunityDescription(page, query = '') {
  const fallback = buildPageDescription(page);
  const intent = classifyQueryIntent(query);
  const querySentence = normalizeWhitespace(query)
    ? `${toTitleCase(query)}`
    : page.name;
  const normalizedScope = normalizeWhitespace(page.scope || '').replace(/[.]+$/, '');

  let supportingLine = `${page.name} covers ${normalizedScope.toLowerCase()}.`;
  if (intent === 'documents') {
    supportingLine = `${page.name} explains the documents, eligibility checks, and next steps teams usually need.`;
  } else if (intent === 'timeline') {
    supportingLine = `${page.name} explains the working steps, turnaround factors, and the fastest next action.`;
  } else if (intent === 'pricing') {
    supportingLine = `${page.name} explains what changes the scope, effort, and decision path before work starts.`;
  } else if (intent === 'remote') {
    supportingLine = `${page.name} explains the remote workflow, inputs, and how the work moves without delays.`;
  }

  return buildMetaDescription(
    `${querySentence}. Work through the next step with ${BRAND_NAME}. ${supportingLine} ${normalizeWhitespace(page.timeline || '')}`,
    {
      maxLength: 160,
      fallback,
    }
  );
}

function buildFaqQuestion(page, query = '') {
  const normalizedQuery = normalizeWhitespace(query);
  const intent = classifyQueryIntent(normalizedQuery);
  if (!normalizedQuery) {
    return `What should a team prepare before starting ${page.name}?`;
  }

  if (intent === 'question') {
    return normalizedQuery.endsWith('?')
      ? toTitleCase(normalizedQuery)
      : `${toTitleCase(normalizedQuery)}?`;
  }

  if (intent === 'documents') {
    return `What documents are usually needed for ${page.name}?`;
  }

  if (intent === 'pricing') {
    return `What changes the scope for ${page.name}?`;
  }

  if (intent === 'timeline') {
    return `How long does ${page.name.toLowerCase()} usually take?`;
  }

  if (intent === 'remote') {
    return `Can ${page.name.toLowerCase()} be handled remotely?`;
  }

  return `How does ${page.name.toLowerCase()} help with ${normalizedQuery}?`;
}

function buildFaqAnswer(page, query = '') {
  const intent = classifyQueryIntent(query);
  if (intent === 'documents') {
    const documents = Array.isArray(page.documents) ? page.documents.slice(0, 2) : [];
    if (documents.length > 0) {
      return `Most teams start with ${documents.join(' and ').toLowerCase()}. The exact list depends on the case, but the work moves faster when records are assembled before review begins.`;
    }
    return `The exact document set depends on the case, but the work moves faster when records are assembled before review begins and the decision owner is clear early.`;
  }

  if (intent === 'pricing') {
    return `The scope changes with complexity, record quality, turnaround pressure, and how much follow-up the case needs. The fastest next step is to share the current situation so the work can be scoped accurately.`;
  }

  if (intent === 'timeline') {
    return `${page.timeline} The timeline gets smoother when the records, dependencies, and decision owner are clear from the beginning.`;
  }

  if (intent === 'remote') {
    return `Yes. ${page.name} can usually be delivered through a document-led workflow as long as the inputs, approvals, and review checkpoints are organized early.`;
  }

  return `${page.name} is most useful when ${normalizeWhitespace(page.audience || '').toLowerCase()}. The work typically covers ${normalizeWhitespace(page.scope || '').toLowerCase()} and moves faster when the next step is scoped before deadlines tighten.`;
}

function dedupeFaqAdditions(items = []) {
  const seen = new Set();
  return items.reduce((result, item) => {
    const question = normalizeWhitespace(item && item.question ? item.question : '');
    const answer = normalizeWhitespace(item && item.answer ? item.answer : '');
    if (!question || !answer) {
      return result;
    }

    const key = question.toLowerCase();
    if (seen.has(key)) {
      return result;
    }

    seen.add(key);
    result.push({ question, answer });
    return result;
  }, []);
}

function buildFaqAdditions(page, opportunities = []) {
  const existingQuestions = new Set(
    (Array.isArray(page.faq) ? page.faq : [])
      .map((item) => normalizeWhitespace(item.question || '').toLowerCase())
      .filter(Boolean)
  );

  return dedupeFaqAdditions(
    opportunities
      .filter((opportunity) => opportunity.searchQuery || opportunity.actionType === 'clarity_refresh')
      .slice(0, 2)
      .map((opportunity) => {
        const question = buildFaqQuestion(page, opportunity.searchQuery || '');
        if (existingQuestions.has(question.toLowerCase())) {
          return null;
        }

        return {
          question,
          answer: buildFaqAnswer(page, opportunity.searchQuery || ''),
        };
      })
  );
}

function buildPromotedRelatedPaths(page, allPages = [], primaryQuery = '') {
  const queryTokens = tokenize(primaryQuery);
  const currentPaths = Array.isArray(page.relatedPaths) ? page.relatedPaths : [];
  const candidates = allPages
    .filter((candidate) => candidate.canonicalPath !== page.canonicalPath)
    .map((candidate) => {
      const candidateTokens = tokenize([
        candidate.name,
        candidate.intro,
        Array.isArray(candidate.keywords) ? candidate.keywords.join(' ') : '',
      ].join(' '));
      const score = (
        (candidate.nicheSlug === page.nicheSlug ? 40 : 0)
        + (candidate.parentPath === page.parentPath ? 24 : 0)
        + (candidate.pageFamily !== page.pageFamily ? 6 : 0)
        + Math.round(overlapRatio(candidateTokens, queryTokens) * 20)
        + Math.round(Number(candidate.qualityScore || 0) / 10)
      );

      return {
        canonicalPath: candidate.canonicalPath,
        score,
      };
    })
    .sort((left, right) => right.score - left.score || left.canonicalPath.localeCompare(right.canonicalPath))
    .map((candidate) => candidate.canonicalPath);

  return Array.from(new Set([
    page.parentPath,
    ...candidates,
    ...currentPaths,
  ].filter(Boolean))).slice(0, 5);
}

function buildFreshnessNote(page, opportunities = []) {
  const topQueries = Array.from(new Set(
    opportunities
      .map((opportunity) => normalizeWhitespace(opportunity.searchQuery || ''))
      .filter(Boolean)
  )).slice(0, 2);
  if (topQueries.length === 0) {
    return `This page was refreshed automatically to tighten clarity, internal linking, and answer completeness for ${page.name}.`;
  }

  return `This page was refreshed automatically to strengthen coverage around ${topQueries.map((query) => toTitleCase(query)).join(' and ')}, tighten the next-step guidance, and keep the answer surface current.`;
}

function scoreOpportunity(opportunity = {}) {
  const impressions = Number(opportunity.impressions || 0);
  const ctr = Number(opportunity.ctr || 0);
  const averagePosition = Number(opportunity.averagePosition);
  const notHelpfulCount = Number(opportunity.notHelpfulCount || 0);
  const helpfulCount = Number(opportunity.helpfulCount || 0);
  const clickDelta = Number(opportunity.clickDelta || 0);

  let score = impressions * 0.8;
  if (opportunity.actionType === 'ctr_refresh') {
    score += Math.max(0, (0.06 - ctr) * 400);
  }
  if (opportunity.actionType === 'striking_distance' && Number.isFinite(averagePosition) && averagePosition > 0) {
    score += Math.max(0, (20 - averagePosition) * 2.5);
  }
  if (opportunity.actionType === 'coverage_gap') {
    score += 16;
  }
  if (opportunity.actionType === 'freshness_refresh') {
    score += Math.max(8, Math.abs(clickDelta) * 100);
  }
  if (opportunity.actionType === 'clarity_refresh') {
    score += (notHelpfulCount * 14) + Math.max(0, (notHelpfulCount - helpfulCount) * 10);
  }

  return Number(score.toFixed(3));
}

function buildGrowthOpportunities({ page, queryMetrics = [], feedback = {} }) {
  const opportunities = [];
  const helpfulCount = Number(feedback.helpfulCount || 0);
  const notHelpfulCount = Number(feedback.notHelpfulCount || 0);

  for (const metric of queryMetrics) {
    const impressions = Number(metric.impressions30d || 0);
    const clicks = Number(metric.clicks30d || 0);
    const ctr = Number(metric.ctr30d || 0);
    const averagePosition = metric.averagePosition30d !== null && metric.averagePosition30d !== undefined
      ? Number(metric.averagePosition30d)
      : null;
    const searchQuery = normalizeWhitespace(metric.searchQuery || '');
    const impressions14d = Number(metric.impressions14d || 0);
    const impressionsPrev14d = Number(metric.impressionsPrev14d || 0);
    const clicks14d = Number(metric.clicks14d || 0);
    const clicksPrev14d = Number(metric.clicksPrev14d || 0);

    if (impressions >= 40 && ctr > 0 && ctr < 0.035) {
      opportunities.push({
        canonicalPath: page.canonicalPath,
        searchQuery,
        actionType: 'ctr_refresh',
        impressions,
        clicks,
        ctr,
        averagePosition,
        helpfulCount,
        notHelpfulCount,
      });
    }

    if (impressions >= 24 && averagePosition !== null && averagePosition >= 4 && averagePosition <= 20) {
      opportunities.push({
        canonicalPath: page.canonicalPath,
        searchQuery,
        actionType: 'striking_distance',
        impressions,
        clicks,
        ctr,
        averagePosition,
        helpfulCount,
        notHelpfulCount,
      });
    }

    if (impressions >= 18 && !isQueryCovered(page, searchQuery)) {
      opportunities.push({
        canonicalPath: page.canonicalPath,
        searchQuery,
        actionType: 'coverage_gap',
        impressions,
        clicks,
        ctr,
        averagePosition,
        helpfulCount,
        notHelpfulCount,
      });
    }

    if (impressionsPrev14d >= 20 && clicksPrev14d > 0 && clicks14d < (clicksPrev14d * 0.85)) {
      opportunities.push({
        canonicalPath: page.canonicalPath,
        searchQuery,
        actionType: 'freshness_refresh',
        impressions,
        clicks,
        ctr,
        averagePosition,
        clickDelta: clicks14d - clicksPrev14d,
        impressions14d,
        impressionsPrev14d,
        helpfulCount,
        notHelpfulCount,
      });
    }
  }

  if (notHelpfulCount >= 2 && notHelpfulCount >= helpfulCount) {
    opportunities.push({
      canonicalPath: page.canonicalPath,
      searchQuery: '',
      actionType: 'clarity_refresh',
      impressions: 0,
      clicks: 0,
      ctr: 0,
      averagePosition: null,
      helpfulCount,
      notHelpfulCount,
    });
  }

  return opportunities
    .map((opportunity) => ({
      ...opportunity,
      priorityScore: scoreOpportunity(opportunity),
    }))
    .sort((left, right) => right.priorityScore - left.priorityScore || String(left.searchQuery || '').localeCompare(String(right.searchQuery || '')));
}

function buildPageOverride({ page, opportunities = [], allPages = [] }) {
  if (!Array.isArray(opportunities) || opportunities.length === 0) {
    return null;
  }

  const topOpportunities = opportunities.slice(0, 4);
  const primaryOpportunity = topOpportunities.find((opportunity) => opportunity.searchQuery) || topOpportunities[0];
  const primaryQuery = normalizeWhitespace(primaryOpportunity && primaryOpportunity.searchQuery ? primaryOpportunity.searchQuery : '');
  const needsTitleRefresh = topOpportunities.some((opportunity) => ['ctr_refresh', 'striking_distance'].includes(opportunity.actionType));
  const needsFaqExpansion = topOpportunities.some((opportunity) => ['coverage_gap', 'clarity_refresh', 'striking_distance'].includes(opportunity.actionType));
  const needsFreshnessNote = topOpportunities.some((opportunity) => ['freshness_refresh', 'clarity_refresh', 'striking_distance'].includes(opportunity.actionType));
  const relatedPaths = buildPromotedRelatedPaths(page, allPages, primaryQuery);
  const faqAdditions = needsFaqExpansion ? buildFaqAdditions(page, topOpportunities) : [];
  const metaTitleBase = needsTitleRefresh ? buildOpportunityTitle(page, primaryQuery) : '';
  const metaDescription = (needsTitleRefresh || faqAdditions.length > 0 || needsFreshnessNote)
    ? buildOpportunityDescription(page, primaryQuery)
    : '';
  const freshnessNote = needsFreshnessNote ? buildFreshnessNote(page, topOpportunities) : '';

  if (
    !metaTitleBase
    && !metaDescription
    && faqAdditions.length === 0
    && relatedPaths.length === 0
    && !freshnessNote
  ) {
    return null;
  }

  return {
    metaTitleBase,
    metaDescription,
    faqAdditions,
    relatedPaths,
    freshnessNote,
    appliedAt: new Date().toISOString(),
    signals: {
      primaryQuery,
      actionTypes: Array.from(new Set(topOpportunities.map((opportunity) => opportunity.actionType))),
      topQueries: Array.from(new Set(topOpportunities.map((opportunity) => opportunity.searchQuery).filter(Boolean))).slice(0, 3),
      maxPriorityScore: topOpportunities[0] ? topOpportunities[0].priorityScore : 0,
    },
  };
}

function mergeOverrideEntry(previous = {}, next = {}) {
  const relatedPaths = Array.from(new Set([
    ...(Array.isArray(next.relatedPaths) ? next.relatedPaths : []),
    ...(Array.isArray(previous.relatedPaths) ? previous.relatedPaths : []),
  ])).slice(0, 5);
  const faqAdditions = dedupeFaqAdditions([
    ...(Array.isArray(previous.faqAdditions) ? previous.faqAdditions : []),
    ...(Array.isArray(next.faqAdditions) ? next.faqAdditions : []),
  ]);

  return {
    metaTitleBase: normalizeWhitespace(next.metaTitleBase || previous.metaTitleBase || ''),
    metaDescription: normalizeWhitespace(next.metaDescription || previous.metaDescription || ''),
    freshnessNote: normalizeWhitespace(next.freshnessNote || previous.freshnessNote || ''),
    relatedPaths,
    faqAdditions,
    appliedAt: normalizeWhitespace(next.appliedAt || previous.appliedAt || ''),
    signals: {
      ...(previous.signals && typeof previous.signals === 'object' ? previous.signals : {}),
      ...(next.signals && typeof next.signals === 'object' ? next.signals : {}),
    },
  };
}

async function fetchGrowthLoopInputs(queryClient, lookbackDays = 30) {
  const boundedDays = Math.min(Math.max(Number(lookbackDays) || 30, 7), 90);
  const [queryMetricsResult, feedbackResult, sourceResult] = await Promise.all([
    queryClient.query(
      `SELECT canonical_path,
              search_query,
              COALESCE(SUM(impressions), 0)::int AS impressions_30d,
              COALESCE(SUM(clicks), 0)::int AS clicks_30d,
              CASE WHEN COALESCE(SUM(impressions), 0) > 0
                THEN ROUND((SUM(clicks)::numeric / SUM(impressions)::numeric), 5)
                ELSE 0
              END AS ctr_30d,
              ROUND(AVG(average_position) FILTER (WHERE average_position IS NOT NULL), 3) AS average_position_30d,
              COALESCE(SUM(impressions) FILTER (WHERE metric_date >= CURRENT_DATE - 13), 0)::int AS impressions_14d,
              COALESCE(SUM(impressions) FILTER (WHERE metric_date BETWEEN CURRENT_DATE - 27 AND CURRENT_DATE - 14), 0)::int AS impressions_prev_14d,
              COALESCE(SUM(clicks) FILTER (WHERE metric_date >= CURRENT_DATE - 13), 0)::int AS clicks_14d,
              COALESCE(SUM(clicks) FILTER (WHERE metric_date BETWEEN CURRENT_DATE - 27 AND CURRENT_DATE - 14), 0)::int AS clicks_prev_14d,
              MAX(metric_date) AS last_metric_date
       FROM seo_query_metrics
       WHERE metric_date >= CURRENT_DATE - ($1::int - 1)
       GROUP BY canonical_path, search_query
       ORDER BY SUM(impressions) DESC, canonical_path ASC, search_query ASC`,
      [boundedDays]
    ),
    queryClient.query(
      `SELECT canonical_path,
              COUNT(*) FILTER (WHERE response = 'helpful')::int AS helpful_count,
              COUNT(*) FILTER (WHERE response = 'not_helpful')::int AS not_helpful_count,
              MAX(created_at) AS last_feedback_at
       FROM pseo_feedback_events
       WHERE created_at >= NOW() - INTERVAL '120 days'
       GROUP BY canonical_path`
    ),
    queryClient.query(
      `SELECT ARRAY_REMOVE(ARRAY_AGG(DISTINCT source), NULL) AS sources
       FROM seo_query_metrics
       WHERE metric_date >= CURRENT_DATE - ($1::int - 1)`,
      [boundedDays]
    ),
  ]);

  const queryMap = new Map();
  for (const row of queryMetricsResult.rows) {
    const canonicalPath = normalizeWhitespace(row.canonical_path || '');
    if (!canonicalPath) {
      continue;
    }
    const list = queryMap.get(canonicalPath) || [];
    list.push({
      searchQuery: normalizeWhitespace(row.search_query || ''),
      impressions30d: Number(row.impressions_30d || 0),
      clicks30d: Number(row.clicks_30d || 0),
      ctr30d: Number(row.ctr_30d || 0),
      averagePosition30d: row.average_position_30d !== null && row.average_position_30d !== undefined
        ? Number(row.average_position_30d)
        : null,
      impressions14d: Number(row.impressions_14d || 0),
      impressionsPrev14d: Number(row.impressions_prev_14d || 0),
      clicks14d: Number(row.clicks_14d || 0),
      clicksPrev14d: Number(row.clicks_prev_14d || 0),
      lastMetricDate: row.last_metric_date || null,
    });
    queryMap.set(canonicalPath, list);
  }

  const feedbackMap = new Map();
  for (const row of feedbackResult.rows) {
    feedbackMap.set(row.canonical_path, {
      helpfulCount: Number(row.helpful_count || 0),
      notHelpfulCount: Number(row.not_helpful_count || 0),
      lastFeedbackAt: row.last_feedback_at || null,
    });
  }

  const sources = sourceResult.rows[0] && Array.isArray(sourceResult.rows[0].sources)
    ? sourceResult.rows[0].sources.filter(Boolean)
    : [];

  return {
    boundedDays,
    queryMap,
    feedbackMap,
    sources,
  };
}

async function recordGrowthRun(queryClient, payload = {}) {
  const result = await queryClient.query(
    `INSERT INTO seo_growth_runs (
        run_mode,
        opportunities_count,
        applied_override_count,
        applied_page_count,
        high_confidence_count,
        payload
     )
     VALUES ($1, $2, $3, $4, $5, $6::jsonb)
     RETURNING id, created_at`,
    [
      payload.runMode || 'autonomous',
      Number(payload.opportunitiesCount || 0),
      Number(payload.appliedOverrideCount || 0),
      Number(payload.appliedPageCount || 0),
      Number(payload.highConfidenceCount || 0),
      JSON.stringify(payload.data && typeof payload.data === 'object' ? payload.data : {}),
    ]
  );

  return result.rows[0];
}

async function recordGrowthActions(queryClient, runId, actions = []) {
  for (const action of actions) {
    await queryClient.query(
      `INSERT INTO seo_growth_actions (
          run_id,
          canonical_path,
          search_query,
          action_type,
          action_status,
          priority_score,
          proposed_value,
          evidence,
          metadata
       )
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9::jsonb)`,
      [
        runId,
        action.canonicalPath,
        action.searchQuery || null,
        action.actionType,
        action.actionStatus || 'applied',
        Number(action.priorityScore || 0),
        action.proposedValue || null,
        JSON.stringify(action.evidence && typeof action.evidence === 'object' ? action.evidence : {}),
        JSON.stringify(action.metadata && typeof action.metadata === 'object' ? action.metadata : {}),
      ]
    );
  }
}

async function runSeoGrowthLoop(options = {}) {
  const queryClient = options.queryClient || createPool();
  const ownsPool = !options.queryClient;

  try {
    await applySchema(queryClient);
    await syncPageInventory(queryClient);

    const allPages = buildPageInventory().filter((page) => page.publishStatus !== 'pruned');
    const livePaths = new Set(allPages.map((page) => page.canonicalPath));
    const existingSnapshot = readGrowthOverridesSnapshot();
    const nextOverrides = Object.fromEntries(
      Object.entries(existingSnapshot.overrides || {}).filter(([canonicalPath]) => livePaths.has(canonicalPath))
    );
    const { boundedDays, feedbackMap, queryMap, sources } = await fetchGrowthLoopInputs(
      queryClient,
      options.lookbackDays || process.env.SEO_TOOLKIT_GROWTH_LOOKBACK_DAYS || 30
    );
    const pageOverridesApplied = [];
    const actionRows = [];

    for (const page of allPages) {
      const opportunities = buildGrowthOpportunities({
        page,
        queryMetrics: queryMap.get(page.canonicalPath) || [],
        feedback: feedbackMap.get(page.canonicalPath) || {},
      });
      if (opportunities.length === 0) {
        continue;
      }

      const override = buildPageOverride({
        page,
        opportunities,
        allPages,
      });
      if (!override) {
        continue;
      }

      nextOverrides[page.canonicalPath] = mergeOverrideEntry(
        existingSnapshot.overrides && existingSnapshot.overrides[page.canonicalPath]
          ? existingSnapshot.overrides[page.canonicalPath]
          : {},
        override
      );
      pageOverridesApplied.push(page.canonicalPath);
      opportunities.slice(0, 4).forEach((opportunity) => {
        actionRows.push({
          canonicalPath: page.canonicalPath,
          searchQuery: opportunity.searchQuery,
          actionType: opportunity.actionType,
          actionStatus: 'applied',
          priorityScore: opportunity.priorityScore,
          proposedValue: opportunity.actionType === 'ctr_refresh'
            ? nextOverrides[page.canonicalPath].metaTitleBase
            : opportunity.actionType === 'coverage_gap'
              ? nextOverrides[page.canonicalPath].faqAdditions.map((item) => item.question).join(' | ')
              : null,
          evidence: {
            impressions: opportunity.impressions || 0,
            clicks: opportunity.clicks || 0,
            ctr: opportunity.ctr || 0,
            averagePosition: opportunity.averagePosition,
            helpfulCount: opportunity.helpfulCount || 0,
            notHelpfulCount: opportunity.notHelpfulCount || 0,
            clickDelta: opportunity.clickDelta || 0,
          },
          metadata: {
            primaryQuery: nextOverrides[page.canonicalPath].signals.primaryQuery || '',
          },
        });
      });
    }

    const summary = {
      lookbackDays: boundedDays,
      sources,
      activeOverrideCount: Object.keys(nextOverrides).length,
      pagesAdjustedThisRun: pageOverridesApplied.length,
      opportunitiesDetected: actionRows.length,
      highConfidenceCount: actionRows.filter((action) => Number(action.priorityScore || 0) >= 60).length,
      topQueries: Array.from(new Set(actionRows.map((action) => normalizeWhitespace(action.searchQuery || '')).filter(Boolean))).slice(0, 5),
      topActionTypes: Array.from(new Set(actionRows.map((action) => action.actionType))).slice(0, 5),
    };

    const snapshot = writeGrowthOverridesSnapshot({
      generatedAt: new Date().toISOString(),
      summary,
      overrides: nextOverrides,
    });
    const runMode = sources.some((source) => /search-console/i.test(source)) ? 'search-console' : 'autonomous';
    const run = await recordGrowthRun(queryClient, {
      runMode,
      opportunitiesCount: summary.opportunitiesDetected,
      appliedOverrideCount: summary.activeOverrideCount,
      appliedPageCount: summary.pagesAdjustedThisRun,
      highConfidenceCount: summary.highConfidenceCount,
      data: {
        ...summary,
        snapshotPath: snapshot.generatedAt ? 'generated-runtime/seo-growth-overrides.json' : null,
      },
    });

    await recordGrowthActions(queryClient, run.id, actionRows);

    return {
      ok: true,
      runId: run.id,
      runMode,
      lookbackDays: boundedDays,
      opportunityCount: summary.opportunitiesDetected,
      activeOverrideCount: summary.activeOverrideCount,
      pageCount: summary.pagesAdjustedThisRun,
      highConfidenceCount: summary.highConfidenceCount,
      sources,
      snapshot,
    };
  } finally {
    if (ownsPool) {
      await queryClient.end();
    }
  }
}

async function main() {
  const result = await runSeoGrowthLoop();
  console.log(
    `SEO growth loop complete. Mode: ${result.runMode}. Opportunities: ${result.opportunityCount}. Active page overrides: ${result.activeOverrideCount}. Pages adjusted this run: ${result.pageCount}.`
  );
}

if (require.main === module) {
  main().catch((error) => {
    console.error(`SEO growth loop failed: ${error.message}`);
    process.exit(1);
  });
}

module.exports = {
  buildFaqAdditions,
  buildGrowthOpportunities,
  buildOpportunityDescription,
  buildOpportunityTitle,
  buildPageOverride,
  buildPromotedRelatedPaths,
  fetchGrowthLoopInputs,
  isQueryCovered,
  runSeoGrowthLoop,
};
