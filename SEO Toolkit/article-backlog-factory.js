const { buildMetaDescription } = require('./shared/seo-title-policy');
const { taxonomy } = require('./pseo-config');
const { serviceSpecs, slugify } = require('./automated-article-factory');

const ARTICLE_BACKLOG_VERSION = 'article_backlog_v1';
const TOPIC_ARTICLE_BACKLOG_VERSION = 'article_backlog_topic_v1';
const DEFAULT_BACKLOG_TARGET = 10000;
const DEFAULT_TOPIC_ARTICLE_COUNT = 10;

const articleFamilies = [
  { key: 'record-pack', label: 'record pack', promise: 'prepare the file before work stalls' },
  { key: 'control-checklist', label: 'control checklist', promise: 'surface review gaps before they become follow-up work' },
  { key: 'mistake-patterns', label: 'mistake patterns', promise: 'remove the recurring failures that slow the workflow down' },
  { key: 'review-workflow', label: 'review workflow', promise: 'turn scattered inputs into one review-ready pack' },
  { key: 'deadline-prep', label: 'deadline prep', promise: 'reduce last-minute deadline pressure' },
  { key: 'handoff-plan', label: 'handoff plan', promise: 'clarify ownership between founders, finance, and advisors' },
  { key: 'tool-playbook', label: 'tool playbook', promise: 'use the working tool without losing the evidence trail' },
  { key: 'notice-ready', label: 'notice-ready brief', promise: 'keep the working file defensible if a query lands' },
  { key: 'reconciliation-guide', label: 'reconciliation guide', promise: 'keep the books, returns, and evidence aligned' },
  { key: 'working-paper-pack', label: 'working-paper pack', promise: 'keep explanations with the numbers, not outside them' },
  { key: 'month-end-routine', label: 'month-end routine', promise: 'close the cycle without carrying unresolved items forward' },
  { key: 'year-end-routine', label: 'year-end routine', promise: 'protect end-of-cycle readiness before major review periods' },
  { key: 'escalation-triggers', label: 'escalation triggers', promise: 'know when a normal task has become a risk item' },
  { key: 'question-led-review', label: 'question-led review', promise: 'answer the decision questions before work goes live' },
];

const stopWords = new Set([
  'a', 'an', 'and', 'are', 'as', 'at', 'be', 'because', 'before', 'by', 'for',
  'from', 'in', 'into', 'is', 'it', 'of', 'on', 'or', 'only', 'so', 'that',
  'the', 'their', 'them', 'this', 'to', 'when', 'with', 'without',
]);

function escapeHtml(value = '') {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function stripTrailingPeriod(value = '') {
  return String(value).trim().replace(/[.]+$/, '');
}

function toSentenceCase(value = '') {
  const normalized = stripTrailingPeriod(value);
  if (!normalized) {
    return '';
  }
  return normalized.charAt(0).toUpperCase() + normalized.slice(1);
}

function summarizePainPoint(value = '', maxWords = 6) {
  const words = stripTrailingPeriod(value)
    .toLowerCase()
    .replace(/[^a-z0-9\s]+/g, ' ')
    .split(/\s+/)
    .filter(Boolean)
    .filter((word) => !stopWords.has(word));

  return words.slice(0, maxWords).join(' ') || 'workflow gaps';
}

function tokenizeText(value = '') {
  return String(value || '')
    .toLowerCase()
    .replace(/[^a-z0-9\s]+/g, ' ')
    .split(/\s+/)
    .filter(Boolean)
    .filter((word) => !stopWords.has(word));
}

function buildHash(value = '') {
  let hash = 0;
  const normalized = String(value || '');
  for (let index = 0; index < normalized.length; index += 1) {
    hash = ((hash << 5) - hash) + normalized.charCodeAt(index);
    hash |= 0;
  }
  return Math.abs(hash);
}

function scoreTopicOverlap(topicTokens, values = [], weight = 1) {
  if (!topicTokens.length || !values.length) {
    return 0;
  }

  const corpus = tokenizeText(values.join(' '));
  if (!corpus.length) {
    return 0;
  }

  const corpusSet = new Set(corpus);
  let score = 0;
  for (const token of topicTokens) {
    if (corpusSet.has(token)) {
      score += weight;
    }
  }
  return score;
}

function chooseTopicContext(topic) {
  const normalizedTopic = toSentenceCase(topic.trim());
  const topicTokens = tokenizeText(normalizedTopic);
  const taxonomyBySlug = new Map(taxonomy.map((entry) => [entry.slug, entry]));

  const rankedServices = serviceSpecs
    .map((service) => {
      const taxonomyEntry = taxonomyBySlug.get(service.key);
      if (!taxonomyEntry) {
        return null;
      }

      const identityScore = scoreTopicOverlap(topicTokens, [
        service.key,
        service.category,
        service.shortLabel,
        service.readinessLabel,
        service.reviewLabel,
        service.serviceLinkText,
        taxonomyEntry.display_name,
      ], 9);

      const topicalScore = scoreTopicOverlap(topicTokens, [
        service.key,
        service.category,
        service.audience,
        service.intro,
        ...(service.records || []),
        ...(service.bottlenecks || []),
        ...(service.reviewSteps || []),
        taxonomyEntry.audience,
        ...(taxonomyEntry.vocabulary || []),
        ...(taxonomyEntry.example_tools || []),
        ...(taxonomyEntry.pain_points || []),
        ...((taxonomyEntry.subtopics || []).map((subtopic) => subtopic.name)),
      ], 3);

      const fallbackScore = service.key === serviceSpecs[0]?.key ? 1 : 0;

      return {
        service,
        taxonomyEntry,
        score: identityScore + topicalScore + fallbackScore,
      };
    })
    .filter(Boolean)
    .sort((left, right) => right.score - left.score || left.service.key.localeCompare(right.service.key));

  const selected = rankedServices[0] || null;
  if (!selected) {
    throw new Error('Unable to resolve a topic generation context.');
  }

  const matchedSubtopics = (selected.taxonomyEntry.subtopics || [])
    .map((subtopic) => ({
      subtopic,
      score: scoreTopicOverlap(topicTokens, [subtopic.name], 4),
    }))
    .sort((left, right) => right.score - left.score || left.subtopic.name.localeCompare(right.subtopic.name))
    .map((entry) => entry.subtopic);

  const matchedPainPoints = (selected.taxonomyEntry.pain_points || [])
    .map((painPoint) => ({
      painPoint,
      score: scoreTopicOverlap(topicTokens, [painPoint], 2),
    }))
    .sort((left, right) => right.score - left.score || left.painPoint.localeCompare(right.painPoint))
    .map((entry) => entry.painPoint);

  const matchedTools = (selected.taxonomyEntry.example_tools || [])
    .map((tool) => ({
      tool,
      score: scoreTopicOverlap(topicTokens, [tool], 2),
    }))
    .sort((left, right) => right.score - left.score || left.tool.localeCompare(right.tool))
    .map((entry) => entry.tool);

  return {
    normalizedTopic,
    topicTokens,
    service: selected.service,
    taxonomyEntry: selected.taxonomyEntry,
    rankedServices,
    matchedSubtopics,
    matchedPainPoints,
    matchedTools,
  };
}

function rotatePick(list, startIndex, count) {
  if (!Array.isArray(list) || list.length === 0 || count <= 0) {
    return [];
  }

  const picked = [];
  for (let offset = 0; offset < count; offset += 1) {
    picked.push(list[(startIndex + offset) % list.length]);
  }
  return picked;
}

function renderList(items) {
  return items.map((item) => `<li>${escapeHtml(item)}</li>`).join('\n');
}

function estimateWordCount(html = '') {
  return String(html)
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .split(' ')
    .filter(Boolean)
    .length;
}

function buildTitle(service, taxonomyEntry, family, subtopic, painPoint, tool) {
  const painLabel = summarizePainPoint(painPoint);
  return `${toSentenceCase(subtopic.name)}: ${family.label} for ${taxonomyEntry.display_name} with ${tool} around ${painLabel}`;
}

function buildExcerpt(service, taxonomyEntry, family, subtopic, painPoint, tool) {
  return buildMetaDescription(
    `${taxonomyEntry.display_name} ${family.label} for ${subtopic.name} using ${tool}. Built for ${taxonomyEntry.audience.toLowerCase()} with a focus on ${stripTrailingPeriod(painPoint).toLowerCase()} and document-first execution.`,
    { maxLength: 158, stripHtml: true }
  );
}

function buildQuestionList(subtopic, painPoint, tool, recordItems) {
  const leadRecord = recordItems[0] || 'the working papers';
  const followRecord = recordItems[1] || 'the supporting file';
  return [
    `What would an external reviewer need to see first if ${subtopic.name} is questioned?`,
    `Is ${leadRecord.toLowerCase()} preserved in the same working file as the ${tool} output?`,
    `Who owns the explanation if ${stripTrailingPeriod(painPoint).toLowerCase()} remains unresolved?`,
    `Would ${followRecord.toLowerCase()} still be easy to trace six months from now?`,
  ];
}

function buildContent(service, taxonomyEntry, family, subtopic, painPoint, tool, ordinalSeed) {
  const records = rotatePick(service.records, ordinalSeed, 4);
  const bottlenecks = rotatePick(service.bottlenecks, ordinalSeed + 1, 3);
  const reviewSteps = rotatePick(service.reviewSteps, ordinalSeed + 2, 4);
  const vocabulary = rotatePick(taxonomyEntry.vocabulary || [], ordinalSeed, 4);
  const questions = buildQuestionList(subtopic, painPoint, tool, records);
  const disclaimers = rotatePick(
    taxonomyEntry.regulatory_considerations?.disclaimer_requirements || [],
    ordinalSeed,
    Math.min(2, (taxonomyEntry.regulatory_considerations?.disclaimer_requirements || []).length)
  );
  const relatedPages = rotatePick(taxonomyEntry.pillar_pages || [], ordinalSeed, Math.min(3, (taxonomyEntry.pillar_pages || []).length));

  return `
<h2>${escapeHtml(toSentenceCase(subtopic.name))} for ${escapeHtml(taxonomyEntry.display_name)}</h2>
<p>${escapeHtml(service.intro)} This draft focuses on ${escapeHtml(subtopic.name)} for ${escapeHtml(taxonomyEntry.audience)} and uses ${escapeHtml(tool)} as the working context instead of broad, generic advice.</p>
<p>${escapeHtml(family.promise)} In this workflow, the main risk is ${escapeHtml(stripTrailingPeriod(painPoint).toLowerCase())}. That risk stays manageable only when the file, the explanation note, and the tool output stay together.</p>

<h3>Why this issue turns into rework</h3>
<p>${escapeHtml(stripTrailingPeriod(painPoint))}. For ${escapeHtml(taxonomyEntry.display_name)}, the operational failure is usually not theory in the abstract; it is weak handoff, missing working notes, or evidence that lives outside the main file.</p>
<ul>
${renderList(bottlenecks)}
</ul>

<h3>Records and support papers to keep ready</h3>
<p>For ${escapeHtml(subtopic.name)}, the working file should keep the evidence close to the review path. The items below should stay review-ready before the next cycle starts.</p>
<ul>
${renderList(records)}
</ul>

<h3>How ${escapeHtml(tool)} fits into the workflow</h3>
<p>${escapeHtml(tool)} is useful only when the output can be traced back to the source file, the explanation note, and the owner of the decision. In ${escapeHtml(taxonomyEntry.display_name)}, the surrounding vocabulary usually includes ${escapeHtml(vocabulary.join(', '))}.</p>
<p>That is why the tool should sit inside one controlled workflow, not operate as a detached export that someone has to explain later.</p>

<h3>Review steps before the next operating cycle</h3>
<ul>
${renderList(reviewSteps)}
</ul>

<h3>Questions that should be answered before sign-off</h3>
<ul>
${renderList(questions)}
</ul>

<h3>What to read next</h3>
<p>If this issue is already active, start with the core service page for <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> and then review the related pillar resources below.</p>
<ul>
${renderList(relatedPages.map((page) => page.replace(/^\/blog\//, '').replace(/-/g, ' ')))}
</ul>

<h3>Context note</h3>
<p>${escapeHtml(service.outcome)}</p>
${disclaimers.length ? `<h3>Compliance note</h3>\n<ul>\n${renderList(disclaimers)}\n</ul>` : ''}`.trim();
}

function buildQualityScore(taxonomyEntry, family, ordinalSeed) {
  const citationCount = Array.isArray(taxonomyEntry.citations) ? taxonomyEntry.citations.length : 0;
  const vocabularyCount = Array.isArray(taxonomyEntry.vocabulary) ? taxonomyEntry.vocabulary.length : 0;
  const pillarCount = Array.isArray(taxonomyEntry.pillar_pages) ? taxonomyEntry.pillar_pages.length : 0;
  return Math.min(96, 82 + citationCount + Math.min(4, pillarCount) + Math.min(5, Math.floor(vocabularyCount / 3)) + (ordinalSeed % 3));
}

function buildTopicArticleBacklogCandidates(topic, options = {}) {
  const count = Math.max(1, Math.min(Number(options.count || DEFAULT_TOPIC_ARTICLE_COUNT), DEFAULT_TOPIC_ARTICLE_COUNT));
  const generationKey = String(options.generationKey || `topic-${Date.now().toString(36)}`);
  const context = chooseTopicContext(topic);
  const topicHash = buildHash(`${context.normalizedTopic}:${generationKey}`);
  const subtopics = context.matchedSubtopics.length ? context.matchedSubtopics : [{ name: context.normalizedTopic }];
  const painPoints = context.matchedPainPoints.length ? context.matchedPainPoints : (context.taxonomyEntry.pain_points || []);
  const tools = context.matchedTools.length ? context.matchedTools : (context.taxonomyEntry.example_tools || []);
  const candidates = [];

  for (let index = 0; index < count; index += 1) {
    const family = articleFamilies[index % articleFamilies.length];
    const matchedSubtopic = subtopics[index % subtopics.length] || { name: context.normalizedTopic };
    const subtopic = {
      ...matchedSubtopic,
      name: context.normalizedTopic,
    };
    const painPoint = painPoints[index % Math.max(1, painPoints.length)] || `Unclear ownership and missing evidence around ${context.normalizedTopic.toLowerCase()}`;
    const tool = tools[index % Math.max(1, tools.length)] || context.service.shortLabel;
    const ordinalSeed = topicHash + index;
    const title = buildTitle(context.service, context.taxonomyEntry, family, subtopic, painPoint, tool);
    const contentHtml = buildContent(context.service, context.taxonomyEntry, family, subtopic, painPoint, tool, ordinalSeed);
    const wordCount = estimateWordCount(contentHtml);
    const topicSlug = slugify(context.normalizedTopic) || 'custom-topic';

    candidates.push({
      backlogKey: `topic:${topicSlug}:${generationKey}:${String(index + 1).padStart(2, '0')}`,
      serviceKey: context.service.key,
      nicheSlug: context.taxonomyEntry.slug,
      contentType: 'blog_article',
      articleFamily: family.key,
      primaryKeyword: context.normalizedTopic,
      supportingPainPoint: stripTrailingPeriod(painPoint),
      toolContext: tool,
      title,
      slug: slugify(`${context.normalizedTopic}-${family.key}-${index + 1}`),
      excerpt: buildExcerpt(context.service, context.taxonomyEntry, family, subtopic, painPoint, tool),
      category: context.service.category,
      contentHtml,
      qualityScore: Math.min(98, buildQualityScore(context.taxonomyEntry, family, ordinalSeed) + 1),
      reviewRequired: true,
      reviewStatus: 'pending',
      publishStatus: 'draft',
      rolloutPhase: 'pilot',
      sourceVersion: TOPIC_ARTICLE_BACKLOG_VERSION,
      wordCount,
      metadata: {
        audience: context.taxonomyEntry.audience,
        subtopic,
        tool,
        pillarPages: context.taxonomyEntry.pillar_pages || [],
        citations: context.taxonomyEntry.citations || [],
        familyLabel: family.label,
        requestedTopic: context.normalizedTopic,
        matchedTopicSubtopic: matchedSubtopic.name,
        generationKey,
      },
    });
  }

  return {
    serviceKey: context.service.key,
    serviceLabel: context.service.shortLabel,
    nicheSlug: context.taxonomyEntry.slug,
    normalizedTopic: context.normalizedTopic,
    candidates,
  };
}

function buildArticleBacklogCandidates(targetCount = DEFAULT_BACKLOG_TARGET) {
  const candidates = [];
  const seenBacklogKeys = new Set();
  const taxonomyBySlug = new Map(taxonomy.map((entry) => [entry.slug, entry]));

  for (const service of serviceSpecs) {
    const taxonomyEntry = taxonomyBySlug.get(service.key);
    if (!taxonomyEntry) {
      continue;
    }

    const tools = rotatePick(taxonomyEntry.example_tools || [], 0, Math.min(3, (taxonomyEntry.example_tools || []).length));
    if (tools.length === 0) {
      continue;
    }

    for (let familyIndex = 0; familyIndex < articleFamilies.length; familyIndex += 1) {
      const family = articleFamilies[familyIndex];
      for (let subtopicIndex = 0; subtopicIndex < taxonomyEntry.subtopics.length; subtopicIndex += 1) {
        const subtopic = taxonomyEntry.subtopics[subtopicIndex];
        for (let painIndex = 0; painIndex < taxonomyEntry.pain_points.length; painIndex += 1) {
          const painPoint = taxonomyEntry.pain_points[painIndex];
          for (let toolIndex = 0; toolIndex < tools.length; toolIndex += 1) {
            const tool = tools[toolIndex];
            const ordinalSeed = familyIndex + subtopicIndex + painIndex + toolIndex;
            const backlogKey = `${service.key}:${family.key}:${subtopicIndex}:${painIndex}:${toolIndex}`;

            if (seenBacklogKeys.has(backlogKey)) {
              continue;
            }

            const title = buildTitle(service, taxonomyEntry, family, subtopic, painPoint, tool);
            const contentHtml = buildContent(service, taxonomyEntry, family, subtopic, painPoint, tool, ordinalSeed);
            const wordCount = estimateWordCount(contentHtml);
            const rolloutPhase = candidates.length < 200
              ? 'pilot'
              : candidates.length < 1500
                ? 'phase1'
                : 'phase2';

            const candidate = {
              backlogKey,
              serviceKey: service.key,
              nicheSlug: taxonomyEntry.slug,
              contentType: 'blog_article',
              articleFamily: family.key,
              primaryKeyword: subtopic.name,
              supportingPainPoint: stripTrailingPeriod(painPoint),
              toolContext: tool,
              title,
              slug: slugify(`${title}-${tool}-${painIndex + 1}`),
              excerpt: buildExcerpt(service, taxonomyEntry, family, subtopic, painPoint, tool),
              category: service.category,
              contentHtml,
              qualityScore: buildQualityScore(taxonomyEntry, family, ordinalSeed),
              reviewRequired: true,
              reviewStatus: 'pending',
              publishStatus: 'draft',
              rolloutPhase,
              sourceVersion: ARTICLE_BACKLOG_VERSION,
              wordCount,
              metadata: {
                audience: taxonomyEntry.audience,
                subtopic,
                tool,
                pillarPages: taxonomyEntry.pillar_pages || [],
                citations: taxonomyEntry.citations || [],
                familyLabel: family.label,
              },
            };

            seenBacklogKeys.add(backlogKey);
            candidates.push(candidate);

            if (candidates.length >= targetCount) {
              return candidates;
            }
          }
        }
      }
    }
  }

  return candidates;
}

module.exports = {
  ARTICLE_BACKLOG_VERSION,
  DEFAULT_TOPIC_ARTICLE_COUNT,
  DEFAULT_BACKLOG_TARGET,
  TOPIC_ARTICLE_BACKLOG_VERSION,
  buildArticleBacklogCandidates,
  buildTopicArticleBacklogCandidates,
  chooseTopicContext,
  serviceSpecs,
};
