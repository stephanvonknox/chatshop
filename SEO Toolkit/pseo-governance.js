const crypto = require('crypto');
const {
  BRAND_NAME,
  buildBrandedTitle,
  buildMetaDescription,
  normalizeWhitespace,
  stripHtml,
} = require('./shared/seo-title-policy');
const {
  CONTENT_PHILOSOPHY_VERSION,
  CONTENT_TYPE_MATRIX,
  DEFAULT_ROLLOUT_BATCH,
  PROGRAMMATIC_SCHEMA_VERSION,
  PROGRAMMATIC_SEO_VERSION,
  TAXONOMY_VERSION,
  TWO_QUESTION_TEST,
  taxonomy,
} = require('./pseo-config');

const TAXONOMY_BY_SLUG = new Map(taxonomy.map((entry) => [entry.slug, entry]));
const CONTENT_TYPE_BY_KEY = new Map(CONTENT_TYPE_MATRIX.map((entry) => [entry.content_type, entry]));
const CITATION_CATALOG = new Map([
  ['fssai honey standards', {
    label: 'FSSAI Honey Standards',
    url: 'https://www.fssai.gov.in/upload/uploadfiles/files/compendium.pdf',
  }],
  ['codex alimentarius honey standard', {
    label: 'Codex Alimentarius Honey Standard',
    url: 'https://www.fao.org/input/download/report/294/al85_20e.pdf',
  }],
  ['nmr profiling for honey authenticity', {
    label: 'NMR Profiling for Honey Authenticity',
    url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC8401782/',
  }],
  ['fssai ghee standards', {
    label: 'FSSAI Ghee Standards',
    url: 'https://www.fssai.gov.in/upload/uploadfiles/files/compendium.pdf',
  }],
  ['a2 milk protein research', {
    label: 'A2 Milk Protein Research',
    url: 'https://pubmed.ncbi.nlm.nih.gov/29580692/',
  }],
  ['ayurvedic pharmacopoeia', {
    label: 'Ayurvedic Pharmacopoeia of India',
    url: 'https://main.ayush.gov.in/ayurveda-pharmacopoeia-of-india/',
  }],
  ['national honey board research', {
    label: 'National Honey Board Research',
    url: 'https://honey.com/health-nutrition/research',
  }],
  ['pubmed studies on honey benefits', {
    label: 'PubMed Studies on Honey Benefits',
    url: 'https://pubmed.ncbi.nlm.nih.gov/33515914/',
  }],
  ['who guidelines on honey for cough', {
    label: 'WHO Advice on Honey for Cough Symptoms',
    url: 'https://platform.who.int/docs/default-source/mca-documents/policy-documents/guideline/SWZ-MN-78-01-GUIDELINE-2012-eng-Swaziland-STG-Booklet.pdf',
  }],
]);

function getTaxonomyEntry(slug) {
  return TAXONOMY_BY_SLUG.get(String(slug || '').trim()) || null;
}

function normalizeCitationEntry(entry) {
  if (!entry) {
    return null;
  }

  if (typeof entry === 'object' && !Array.isArray(entry)) {
    const label = normalizeWhitespace(entry.label || entry.title || '');
    const url = normalizeWhitespace(entry.url || entry.href || '');
    if (!label || !/^https?:\/\//i.test(url)) {
      return null;
    }
    return { label, url };
  }

  const label = normalizeWhitespace(entry);
  if (!label) {
    return null;
  }

  const catalogMatch = CITATION_CATALOG.get(label.toLowerCase());
  if (catalogMatch) {
    return catalogMatch;
  }

  return null;
}

function normalizeCitations(citations) {
  if (!Array.isArray(citations)) {
    return [];
  }

  return citations
    .map((entry) => normalizeCitationEntry(entry))
    .filter(Boolean)
    .slice(0, 3);
}

function getContentTypeDefinition(contentType) {
  return CONTENT_TYPE_BY_KEY.get(String(contentType || '').trim()) || null;
}

function countWords(value = '') {
  const text = normalizeWhitespace(stripHtml(value));
  if (!text) {
    return 0;
  }
  return text.split(/\s+/).filter(Boolean).length;
}

function slugToLabel(value = '') {
  return String(value || '')
    .replace(/^\/+/, '')
    .replace(/\/+/g, ' / ')
    .replace(/[-_]+/g, ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function countMatches(text, pattern) {
  const matches = String(text || '').match(pattern);
  return matches ? matches.length : 0;
}

function countSyllables(word = '') {
  const cleaned = String(word || '')
    .toLowerCase()
    .replace(/[^a-z]/g, '');
  if (!cleaned) {
    return 0;
  }

  if (cleaned.length <= 3) {
    return 1;
  }

  const stripped = cleaned.replace(/(?:e|es|ed)$/i, '');
  const groups = stripped.match(/[aeiouy]{1,2}/g);
  return Math.max(1, groups ? groups.length : 1);
}

function estimateReadTimeMinutes(text = '') {
  return Math.max(1, Math.ceil(countWords(text) / 225));
}

function calculateFleschKincaidGrade(text = '') {
  const normalized = normalizeWhitespace(stripHtml(text));
  if (!normalized) {
    return 0;
  }

  const sentences = normalized.split(/[.!?]+/).map((sentence) => sentence.trim()).filter(Boolean);
  const words = normalized.split(/\s+/).filter(Boolean);
  if (!sentences.length || !words.length) {
    return 0;
  }

  const syllables = words.reduce((total, word) => total + countSyllables(word), 0);
  const grade = (0.39 * (words.length / sentences.length)) + (11.8 * (syllables / words.length)) - 15.59;
  return Number(grade.toFixed(2));
}

function stableSampleDecision(seed, percentage = 10) {
  const digest = crypto.createHash('sha1').update(String(seed || '')).digest('hex');
  const value = parseInt(digest.slice(0, 8), 16) % 100;
  return value < percentage;
}

function buildPageText(page) {
  return [
    page.name,
    page.intro,
    page.audience,
    Array.isArray(page.eligibility) ? page.eligibility.join(' ') : '',
    Array.isArray(page.documents) ? page.documents.join(' ') : '',
    Array.isArray(page.process) ? page.process.join(' ') : '',
    page.timeline,
    Array.isArray(page.penalties) ? page.penalties.join(' ') : '',
    page.scope,
    page.proof,
    Array.isArray(page.faq) ? page.faq.map((item) => `${item.question} ${item.answer}`).join(' ') : '',
  ].filter(Boolean).join(' ');
}

function buildPageDescription(page) {
  return buildMetaDescription([
    page.intro,
    page.timeline,
    page.scope ? `Scope: ${page.scope}` : '',
  ].filter(Boolean).join(' '), {
    maxLength: 160,
    fallback: `${page.name} support from ${BRAND_NAME}.`,
  });
}

function buildPageTitle(page) {
  return buildBrandedTitle(page.metaTitleBase || page.name);
}

function deriveKeywords(page, taxonomyEntry) {
  const relatedTerms = (taxonomyEntry && Array.isArray(taxonomyEntry.vocabulary))
    ? taxonomyEntry.vocabulary.slice(0, 6)
    : [];
  const subtopicTerms = (taxonomyEntry && Array.isArray(taxonomyEntry.subtopics))
    ? taxonomyEntry.subtopics
      .map((entry) => typeof entry === 'string' ? entry : entry && entry.name)
      .filter(Boolean)
      .slice(0, 4)
    : [];
  const pathTerms = String(page.canonicalPath || '')
    .split('/')
    .map((segment) => segment.replace(/-/g, ' ').trim())
    .filter((segment) => segment && segment !== 'services' && segment !== 'locations');
  const pageTerms = [
    page.scope,
    page.audience,
    ...(Array.isArray(page.faq) ? page.faq.flatMap((item) => [item.question, item.answer]) : []),
  ]
    .flatMap((value) => normalizeWhitespace(String(value || ''))
      .toLowerCase()
      .split(/[^a-z0-9]+/))
    .filter((term) => term && term.length > 4)
    .slice(0, 6);

  return Array.from(new Set([
    normalizeWhitespace(page.name).toLowerCase(),
    normalizeWhitespace(page.metaTitleBase || '').toLowerCase(),
    normalizeWhitespace(String(page.nicheSlug || '').replace(/-/g, ' ')).toLowerCase(),
    taxonomyEntry ? normalizeWhitespace(taxonomyEntry.display_name || '').toLowerCase() : '',
    ...pathTerms.map((term) => normalizeWhitespace(term).toLowerCase()),
    ...pageTerms,
    ...relatedTerms.map((term) => normalizeWhitespace(term).toLowerCase()),
    ...subtopicTerms.map((term) => normalizeWhitespace(term).toLowerCase()),
  ].filter((term) => term && term.length > 2))).slice(0, 10);
}

function deriveProTips(page, taxonomyEntry) {
  const vocabulary = taxonomyEntry && Array.isArray(taxonomyEntry.vocabulary)
    ? taxonomyEntry.vocabulary
    : [];
  const firstTerm = vocabulary[0] || page.name;
  const secondTerm = vocabulary[1] || page.nicheSlug || page.name;
  const thirdTerm = vocabulary[2] || 'supporting records';

  return [
    `Start ${taxonomyEntry ? taxonomyEntry.display_name.toLowerCase() : page.name.toLowerCase()} work only after one owner has collected the core records needed for ${firstTerm}.`,
    `Treat ${secondTerm} as a review workflow rather than a last-day filing task so mismatches surface before deadlines tighten.`,
    `Write down the commercial or compliance reason behind unusual items instead of leaving the explanation inside email threads or memory.`,
    `Keep the latest working papers, acknowledgements, and follow-up notes together so the next filing cycle or notice response starts from evidence, not reconstruction.`,
    'If the issue affects a decision, deadline, approval, or customer outcome, escalate the ambiguity before submission instead of normalising rework into the monthly process.'
  ];
}

function buildSections(page) {
  return [
    {
      id: 'audience',
      title: 'Who This Page Is For',
      intro: `This ${page.name.toLowerCase()} page is written for users with a live operational need, not passive keyword research.`,
      items: [
        {
          title: page.name,
          description: page.audience,
        },
      ],
    },
    {
      id: 'eligibility',
      title: 'Who It Is For / Eligibility',
      intro: `Eligibility matters because the right workflow, records, and turnaround expectations depend on the exact ${page.name.toLowerCase()} context.`,
      items: page.eligibility.map((item, index) => ({
        title: `Eligibility ${index + 1}`,
        description: item,
      })),
    },
    {
      id: 'documents',
      title: 'Documents Required',
      intro: `Document quality usually determines speed more than portal activity, so the file needs to be complete before execution begins.`,
      items: page.documents.map((item, index) => ({
        title: `Document ${index + 1}`,
        description: item,
      })),
    },
    {
      id: 'process',
      title: 'Step-by-Step Process',
      intro: `The process below describes the work sequence users should expect when the file is handled with review discipline instead of reactive filing.`,
      items: page.process.map((item, index) => ({
        title: `Step ${index + 1}`,
        description: item,
      })),
    },
    {
      id: 'penalties',
      title: 'Penalties & Common Failure States',
      intro: `Most avoidable losses in this niche come from delay, poor records, or weak reconciliations rather than the filing action itself.`,
      items: page.penalties.map((item, index) => ({
        title: `Risk ${index + 1}`,
        description: item,
      })),
    },
  ];
}

function buildProgrammaticDocument(page) {
  const taxonomyEntry = getTaxonomyEntry(page.nicheSlug);
  const title = buildPageTitle(page);
  const description = buildPageDescription(page);
  const keywords = deriveKeywords(page, taxonomyEntry);
  const sections = buildSections(page);
  const proTips = deriveProTips(page, taxonomyEntry);
  const citations = normalizeCitations(
    (Array.isArray(page.citations) && page.citations.length ? page.citations : null)
    || (taxonomyEntry && Array.isArray(taxonomyEntry.citations) ? taxonomyEntry.citations : [])
  );
  const contentText = [
    page.intro,
    page.audience,
    page.timeline,
    page.scope,
    page.proof,
    ...page.eligibility,
    ...page.documents,
    ...page.process,
    ...page.penalties,
    ...proTips,
    ...page.faq.map((item) => `${item.question} ${item.answer}`),
  ].join(' ');

  return {
    meta: {
      content_type: page.pageFamily,
      niche_slug: page.nicheSlug,
      generated_at: new Date().toISOString(),
      schema_version: PROGRAMMATIC_SCHEMA_VERSION,
      taxonomy_version: TAXONOMY_VERSION,
      content_philosophy_version: CONTENT_PHILOSOPHY_VERSION,
      program_version: PROGRAMMATIC_SEO_VERSION,
    },
    seo: {
      title,
      meta_description: description,
      keywords,
      canonical_url: page.canonicalPath,
      title_template: page.metaTitleBase || page.name,
    },
    governance: {
      two_question_test: TWO_QUESTION_TEST,
      related_pages: page.relatedPaths || [],
      citations,
      ymyl: Boolean(taxonomyEntry && taxonomyEntry.regulatory_considerations && taxonomyEntry.regulatory_considerations.ymyl),
      search_intent: page.searchIntent,
    },
    content: {
      intro: page.intro,
      sections,
      timeline: page.timeline,
      scope: page.scope,
      trust_block: page.proof,
      pro_tips: proTips,
      faqs: page.faq,
      body_text: contentText,
    },
    schema_markup: {
      primary: page.pageFamily === 'local_service' ? 'LocalBusiness' : 'Service',
      secondary: page.faq.length ? ['BreadcrumbList', 'FAQPage'] : ['BreadcrumbList'],
    },
    quality_score: null,
  };
}

function validateProgrammaticDocument(document) {
  const errors = [];
  const fields = [
    document && document.meta && document.meta.content_type,
    document && document.meta && document.meta.niche_slug,
    document && document.seo && document.seo.title,
    document && document.seo && document.seo.meta_description,
    document && document.seo && document.seo.canonical_url,
    document && document.content && document.content.intro,
  ];

  if (fields.some((field) => !field)) {
    errors.push('missing required top-level fields');
  }

  if (!Array.isArray(document.content.sections) || document.content.sections.length < 4) {
    errors.push('expected at least four structured content sections');
  }

  if (!Array.isArray(document.content.pro_tips) || document.content.pro_tips.length !== 5) {
    errors.push('expected exactly five pro tips');
  }

  if (!Array.isArray(document.content.faqs) || document.content.faqs.length < 3) {
    errors.push('expected at least three faqs');
  }

  if (!Array.isArray(document.governance.citations) || document.governance.citations.length < 2) {
    errors.push('expected at least two linked citations');
  }

  if (!Array.isArray(document.seo.keywords) || document.seo.keywords.length < 4) {
    errors.push('expected at least four keywords');
  }

  if (!String(document.seo.canonical_url || '').startsWith('/')) {
    errors.push('canonical url must be an absolute site path');
  }

  const text = String(document.content.body_text || '');
  if (countWords(text) < 220) {
    errors.push('body text is too short for a durable service page');
  }

  const combinedTips = document.content.pro_tips.map((item) => normalizeWhitespace(item).toLowerCase());
  if (new Set(combinedTips).size !== combinedTips.length) {
    errors.push('pro tips must be unique');
  }

  if (/\[(?:niche|insert|placeholder)\]/i.test(text) || /\$\{/.test(text)) {
    errors.push('template remnant detected');
  }

  return {
    ok: errors.length === 0,
    errors,
  };
}

function scoreProgrammaticDocument(page, document) {
  const taxonomyEntry = getTaxonomyEntry(page.nicheSlug);
  const text = String(document.content.body_text || '');
  const totalWords = countWords(text);
  const uniquenessScore = page.uniquenessScore || 0;
  const uniquenessPoints = uniquenessScore < 0.15
    ? 0
    : Math.min(30, Math.round((uniquenessScore / 0.6) * 30));

  const vocabulary = taxonomyEntry && Array.isArray(taxonomyEntry.vocabulary)
    ? taxonomyEntry.vocabulary
    : [];
  const vocabularyHits = vocabulary.reduce((count, term) => {
    const pattern = new RegExp(`\\b${String(term).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'ig');
    return count + countMatches(text, pattern);
  }, 0);
  const vocabularyPer100Words = totalWords ? (vocabularyHits / totalWords) * 100 : 0;
  const specificityRatio = Math.min(vocabularyPer100Words / 0.3, 1);
  const specificityPoints = Math.max(0, Math.min(25, Math.round(specificityRatio * 25)));

  const gradeLevel = calculateFleschKincaidGrade(text);
  let readabilityPoints = 0;
  if (gradeLevel >= 8 && gradeLevel <= 12) {
    readabilityPoints = 20;
  } else if (gradeLevel >= 6 && gradeLevel < 8) {
    readabilityPoints = 12;
  } else if (gradeLevel > 12 && gradeLevel <= 14) {
    readabilityPoints = 12;
  }

  const statMatches = [
    ...(text.match(/\b\d+(?:\.\d+)?%/g) || []),
    ...(text.match(/\b\d+\s+out of\s+\d+\b/gi) || []),
  ];
  const fabricatedStatsPenalty = Math.min(15, statMatches.length * 5);
  const fabricatedStatsPoints = Math.max(0, 15 - fabricatedStatsPenalty);

  const structuralChecks = [
    Array.isArray(document.content.pro_tips) && document.content.pro_tips.length === 5,
    Array.isArray(document.content.faqs) && document.content.faqs.length >= 3,
    Array.isArray(document.governance.citations) && document.governance.citations.length >= 2,
    Array.isArray(page.relatedPaths) && page.relatedPaths.length >= 3,
  ];
  const structuralCompletenessPoints = Math.round((structuralChecks.filter(Boolean).length / structuralChecks.length) * 10);

  const total = uniquenessPoints + specificityPoints + readabilityPoints + fabricatedStatsPoints + structuralCompletenessPoints;
  const blockedReasons = [];
  if (uniquenessScore < 0.15) {
    blockedReasons.push('uniqueness similarity threshold failed');
  }
  if (total < 70) {
    blockedReasons.push('quality score below 70');
  }

  const qualityStatus = blockedReasons.length
    ? 'blocked'
    : total >= 80
      ? 'approved'
      : 'needs_review';

  return {
    total,
    qualityStatus,
    blockedReasons,
    dimensions: {
      uniqueness: uniquenessPoints,
      specificity: specificityPoints,
      readability: readabilityPoints,
      fabricated_stats: fabricatedStatsPoints,
      structural_completeness: structuralCompletenessPoints,
    },
    metrics: {
      gradeLevel,
      totalWords,
      vocabularyHits,
      vocabularyPer100Words: Number(vocabularyPer100Words.toFixed(3)),
      statMatches,
      readTimeMinutes: estimateReadTimeMinutes(text),
    },
  };
}

function enrichProgrammaticPages(pages) {
  return pages.map((page) => {
    const taxonomyEntry = getTaxonomyEntry(page.nicheSlug);
    const contentType = getContentTypeDefinition(page.pageFamily);
    const document = buildProgrammaticDocument(page);
    const validation = validateProgrammaticDocument(document);
    const quality = scoreProgrammaticDocument(page, document);
    const ymyl = Boolean(taxonomyEntry && taxonomyEntry.regulatory_considerations && taxonomyEntry.regulatory_considerations.ymyl);
    const validationIssues = validation.ok ? [] : validation.errors;
    const qualityIssues = quality.blockedReasons;
    const autonomousReviewEligible = validationIssues.length === 0
      && quality.qualityStatus === 'approved'
      && Array.isArray(document.governance.citations)
      && document.governance.citations.length >= 2
      && Array.isArray(page.relatedPaths)
      && page.relatedPaths.length >= 3
      && Array.isArray(document.content.faqs)
      && document.content.faqs.length >= 3;
    const requiresReview = autonomousReviewEligible
      ? false
      : (ymyl || stableSampleDecision(page.canonicalPath, 10));
    const reviewStatus = requiresReview ? 'pending' : 'not_required';
    const publishStatus = (validationIssues.length || quality.total < 70)
      ? 'noindex'
      : page.publishStatus;

    return {
      ...page,
      taxonomyVersion: TAXONOMY_VERSION,
      schemaVersion: PROGRAMMATIC_SCHEMA_VERSION,
      contentPhilosophyVersion: CONTENT_PHILOSOPHY_VERSION,
      programmaticSeoVersion: PROGRAMMATIC_SEO_VERSION,
      contentType: page.pageFamily,
      contentTypeDefinition: contentType,
      taxonomyEntry,
      keywords: document.seo.keywords,
      citations: document.governance.citations,
      proTips: document.content.pro_tips,
      qualityScore: quality.total,
      qualityStatus: quality.qualityStatus,
      qualityBreakdown: quality.dimensions,
      qualityMetrics: quality.metrics,
      validationIssues,
      qualityIssues,
      reviewRequired: requiresReview,
      reviewStatus,
      reviewRoute: requiresReview ? (ymyl ? 'expert_required' : 'sample_required') : 'autonomous_policy',
      rolloutBatch: DEFAULT_ROLLOUT_BATCH,
      readTimeMinutes: quality.metrics.readTimeMinutes,
      document,
      publishStatus,
      eligibilityIssues: [
        ...(page.eligibilityIssues || []),
        ...validationIssues,
        ...(quality.total < 70 ? ['quality score below threshold'] : []),
      ],
    };
  });
}

module.exports = {
  buildPageDescription,
  buildPageText,
  buildPageTitle,
  buildProgrammaticDocument,
  calculateFleschKincaidGrade,
  countWords,
  enrichProgrammaticPages,
  estimateReadTimeMinutes,
  getContentTypeDefinition,
  getTaxonomyEntry,
  scoreProgrammaticDocument,
  slugToLabel,
  validateProgrammaticDocument,
};
