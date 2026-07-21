const path = require('path');
const {
  BRAND_NAME,
  COUNTRY_NAME,
  DOMAIN_REGISTERED_ON,
  FOUNDED_YEAR,
  PRIMARY_CITY,
  REGION_NAME,
  replaceTenantTextDeep,
} = require('./tenant-config');

const taxonomy = require(path.join(__dirname, 'data', 'pseo', 'taxonomy_v1.json'));

const PROGRAMMATIC_SEO_VERSION = 'pseo_2_0';
const CONTENT_PHILOSOPHY_VERSION = 'content_philosophy_v1';
const TAXONOMY_VERSION = 'taxonomy_v1';
const PROGRAMMATIC_SCHEMA_VERSION = 'service_page_v2';
const DEFAULT_ROLLOUT_BATCH = 'legacy-foundation';

const TWO_QUESTION_TEST = [
  'Would this page still be useful if search engines did not exist?',
  'If a user bookmarked this page and returned in six months, would it still solve a real document, deadline, or decision problem?'
];

const CONTENT_PHILOSOPHY_STATEMENT = `${BRAND_NAME} publishes programmatic pages to help businesses, founders, NRIs, and charitable organisations complete real tax and compliance work with fewer errors, cleaner records, and faster decisions. Every page must solve a practical workflow problem, preserve value after the first visit, and be specific enough that a client, promoter, or finance lead would forward it to a colleague instead of treating it as SEO filler.`;

function formatDateForPolicy(value) {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toISOString().slice(0, 10);
}

function addMonths(value, months) {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }

  parsed.setUTCMonth(parsed.getUTCMonth() + months);
  return parsed.toISOString().slice(0, 10);
}

const CONTENT_TYPE_MATRIX = [
  {
    content_type: 'service_hub',
    search_intent: 'commercial',
    user_action_on_page: 'Request a scoped consultation for a broad service line',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: [
      'lead form',
      'related pillar pages',
      'faq block',
      'citations'
    ],
    min_word_count: 450,
    required_schema_markup: [
      'BreadcrumbList',
      'Service',
      'FAQPage'
    ],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'lead form'
  },
  {
    content_type: 'service_variant',
    search_intent: 'commercial',
    user_action_on_page: 'Validate fit for a specific filing or registration workflow',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: [
      'lead form',
      'related service links',
      'faq block',
      'citations'
    ],
    min_word_count: 450,
    required_schema_markup: [
      'BreadcrumbList',
      'Service',
      'FAQPage'
    ],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'lead form'
  },
  {
    content_type: 'local_service',
    search_intent: 'commercial',
    user_action_on_page: 'Compare local trust signals and request a meeting or remote workflow',
    passes_2q_test: true,
    spam_risk: 'medium',
    engagement_mechanism: [
      'lead form',
      'local proof block',
      'related service links',
      'faq block'
    ],
    min_word_count: 420,
    required_schema_markup: [
      'BreadcrumbList',
      'LocalBusiness',
      'FAQPage'
    ],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'lead form'
  },
  {
    content_type: 'blog_article',
    search_intent: 'informational',
    user_action_on_page: 'Read guidance, save the article, and move into the related service when needed',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: [
      'related articles',
      'feedback widget',
      'service link'
    ],
    min_word_count: 700,
    required_schema_markup: [
      'BreadcrumbList',
      'Article'
    ],
    min_internal_links: 2,
    min_faqs: 0,
    required_interactive_element: 'feedback widget'
  },
  {
    content_type: 'institutional_page',
    search_intent: 'navigational',
    user_action_on_page: 'Validate site trust, editorial policy, and contactability',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: [
      'policy links',
      'contact details',
      'trust narrative'
    ],
    min_word_count: 350,
    required_schema_markup: [
      'WebPage',
      'BreadcrumbList'
    ],
    min_internal_links: 2,
    min_faqs: 0,
    required_interactive_element: 'internal navigation'
  }
];

const EDITORIAL_POLICY = replaceTenantTextDeep({
  headline: 'Structured content, human accountability, and transparent quality gates',
  summary: `${BRAND_NAME} publishes structured finance and compliance pages with versioned taxonomy, deterministic metadata, citations, and review routing.`,
  sections: [
    {
      title: 'Quality Philosophy',
      body: [
        CONTENT_PHILOSOPHY_STATEMENT,
        'Every new page concept is checked against the two-question test before it enters the production queue.'
      ]
    },
    {
      title: 'Generation Rules',
      body: [
        'Pages are built from strict schemas with deterministic titles, controlled metadata, and taxonomy-driven context rather than freeform AI prose.',
        'Structured validation, similarity checks, and content quality scoring happen before a page is eligible for publication.'
      ]
    },
    {
      title: 'Finance And Compliance Review',
      body: [
        'Tax, GST, payroll, NRI, and NGO compliance topics are treated as YMYL content and are routed into the internal review workflow.',
        'Legacy pages remain live while they are backfilled into the specialist review queue, and new page types inherit the same review rules from launch.'
      ]
    },
    {
      title: 'Verification And Crawl Readiness',
      body: [
        `The public domain is tracked from ${formatDateForPolicy(DOMAIN_REGISTERED_ON)} and clears the six-month pSEO rollout threshold on ${addMonths(DOMAIN_REGISTERED_ON, 6)}.`,
        'Google Search Console domain verification is backed by a live DNS TXT record, and the site build now supports both Google and Bing verification meta tags or file drops from environment configuration.'
      ]
    },
    {
      title: 'Feedback And Corrections',
      body: [
        'Every rendered page includes a feedback channel so users can mark a page as helpful or suggest corrections.',
        'Feedback trends feed the monthly content audit, the quarterly taxonomy review, and page-level refresh decisions.'
      ]
    }
  ]
});

const ABOUT_PAGE = replaceTenantTextDeep({
  headline: `Built in ${PRIMARY_CITY}, structured for national search intent, and operated with a long-term quality bar.`,
  summary: `${BRAND_NAME} has served tax, audit, accounting, and compliance clients since ${FOUNDED_YEAR}. The public site combines human-written institutional pages, service-specific static pages, and tightly governed supporting content intended to reduce friction for real client work.`,
  highlights: [
    `Established in ${FOUNDED_YEAR} and serving clients across ${COUNTRY_NAME} and abroad.`,
    `Public domain registered on ${formatDateForPolicy(DOMAIN_REGISTERED_ON)}, clearing the six-month threshold for scaled rollout by ${addMonths(DOMAIN_REGISTERED_ON, 6)}.`,
    `Office presence in ${PRIMARY_CITY}, ${REGION_NAME} with remote-friendly workflows.`,
    'Practice areas covering income tax, GST, accounting, NGO compliance, NRI work, registrations, payroll, and TDS.',
    'Programmatic pages are limited to intents where the firm has real service capability, internal proof, and a human review path.',
    'Search-console readiness includes live Google verification at the DNS level and environment-driven support for Bing verification tokens or files.'
  ]
});

module.exports = {
  ABOUT_PAGE,
  CONTENT_PHILOSOPHY_STATEMENT,
  CONTENT_PHILOSOPHY_VERSION,
  CONTENT_TYPE_MATRIX,
  DEFAULT_ROLLOUT_BATCH,
  EDITORIAL_POLICY,
  PROGRAMMATIC_SCHEMA_VERSION,
  PROGRAMMATIC_SEO_VERSION,
  TAXONOMY_VERSION,
  TWO_QUESTION_TEST,
  taxonomy,
};
