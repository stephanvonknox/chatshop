const test = require('node:test');
const assert = require('node:assert/strict');

const {
  buildGrowthOpportunities,
  buildPageOverride,
  isQueryCovered,
} = require('../seo-growth-loop');

function createSamplePage() {
  return {
    canonicalPath: '/services/knowledge-systems/answer-center-design',
    parentPath: '/services/knowledge-systems',
    nicheSlug: 'knowledge-systems',
    pageFamily: 'service_variant',
    name: 'Answer Center Design',
    metaTitleBase: 'Answer Center Design in United States',
    intro: 'This page serves answer-center design intent where the goal is a governed resource hub, not just a loose set of blog posts.',
    audience: 'Teams that need public answer surfaces structured for both users and answer engines.',
    scope: 'FAQ systems, answer-center structure, citations, and answer-governance workflows.',
    timeline: 'Most teams start with an audit and then move into structure, ownership, and publishing improvements.',
    documents: ['Current FAQ list', 'Existing source material'],
    faq: [
      {
        question: 'Is this different from a blog strategy?',
        answer: 'Yes. The focus here is reusable answers, not an open-ended editorial calendar.',
      },
      {
        question: 'Can this improve AEO?',
        answer: 'Yes. A strong answer center gives the site cleaner structured answers and fresher source material.',
      },
      {
        question: 'Who should use this page?',
        answer: 'Teams that answer repeated questions and want those answers governed in one system.',
      },
    ],
    relatedPaths: [
      '/services/knowledge-systems',
      '/blog',
      '/editorial-policy',
    ],
    qualityScore: 84,
    keywords: ['answer center design', 'answer engine optimization', 'faq design'],
  };
}

test('isQueryCovered detects when a page already covers the query language', () => {
  const page = createSamplePage();
  assert.equal(isQueryCovered(page, 'answer center design'), true);
  assert.equal(isQueryCovered(page, 'faq governance workflow'), false);
});

test('buildGrowthOpportunities detects CTR, coverage, freshness, and clarity opportunities', () => {
  const page = createSamplePage();

  const opportunities = buildGrowthOpportunities({
    page,
    queryMetrics: [
      {
        searchQuery: 'answer engine optimization checklist',
        impressions30d: 92,
        clicks30d: 2,
        ctr30d: 0.02174,
        averagePosition30d: 8.4,
        impressions14d: 38,
        impressionsPrev14d: 41,
        clicks14d: 1,
        clicksPrev14d: 4,
      },
      {
        searchQuery: 'faq governance workflow',
        impressions30d: 26,
        clicks30d: 3,
        ctr30d: 0.11538,
        averagePosition30d: 11.2,
        impressions14d: 10,
        impressionsPrev14d: 9,
        clicks14d: 2,
        clicksPrev14d: 1,
      },
    ],
    feedback: {
      helpfulCount: 1,
      notHelpfulCount: 3,
    },
  });

  assert.ok(opportunities.some((opportunity) => opportunity.actionType === 'ctr_refresh'));
  assert.ok(opportunities.some((opportunity) => opportunity.actionType === 'striking_distance'));
  assert.ok(opportunities.some((opportunity) => opportunity.actionType === 'coverage_gap'));
  assert.ok(opportunities.some((opportunity) => opportunity.actionType === 'freshness_refresh'));
  assert.ok(opportunities.some((opportunity) => opportunity.actionType === 'clarity_refresh'));
});

test('buildPageOverride converts opportunities into safe page refinements', () => {
  const page = createSamplePage();
  const allPages = [
    page,
    {
      canonicalPath: '/services/knowledge-systems',
      parentPath: '/services',
      nicheSlug: 'knowledge-systems',
      pageFamily: 'service_hub',
      name: 'Knowledge Systems & Answer Design',
      intro: 'This hub covers answer design and governance.',
      keywords: ['knowledge systems', 'answer design'],
      qualityScore: 88,
    },
    {
      canonicalPath: '/services/knowledge-systems/knowledge-base-governance',
      parentPath: '/services/knowledge-systems',
      nicheSlug: 'knowledge-systems',
      pageFamily: 'service_variant',
      name: 'Knowledge Base Governance',
      intro: 'Govern documentation ownership and freshness.',
      keywords: ['knowledge base governance', 'faq governance workflow'],
      qualityScore: 87,
    },
  ];
  const opportunities = buildGrowthOpportunities({
    page,
    queryMetrics: [
      {
        searchQuery: 'answer engine optimization checklist',
        impressions30d: 92,
        clicks30d: 2,
        ctr30d: 0.02174,
        averagePosition30d: 8.4,
        impressions14d: 38,
        impressionsPrev14d: 41,
        clicks14d: 1,
        clicksPrev14d: 4,
      },
      {
        searchQuery: 'faq governance workflow',
        impressions30d: 26,
        clicks30d: 3,
        ctr30d: 0.11538,
        averagePosition30d: 11.2,
        impressions14d: 10,
        impressionsPrev14d: 9,
        clicks14d: 2,
        clicksPrev14d: 1,
      },
    ],
    feedback: {
      helpfulCount: 1,
      notHelpfulCount: 3,
    },
  });

  const override = buildPageOverride({
    page,
    opportunities,
    allPages,
  });

  assert.match(override.metaTitleBase, /Answer Center Design/i);
  assert.match(override.metaDescription, /Work through the next step/i);
  assert.ok(Array.isArray(override.faqAdditions));
  assert.ok(override.faqAdditions.length >= 1);
  assert.ok(Array.isArray(override.relatedPaths));
  assert.ok(override.relatedPaths.includes('/services/knowledge-systems'));
  assert.match(override.freshnessNote, /refreshed automatically/i);
  assert.equal(override.signals.primaryQuery, 'answer engine optimization checklist');
});
