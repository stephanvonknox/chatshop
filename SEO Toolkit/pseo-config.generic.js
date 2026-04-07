const {
  ABOUT_PAGE,
  CONTENT_PHILOSOPHY_STATEMENT,
  EDITORIAL_POLICY,
  taxonomy,
} = require('./profile-data.generic');

const PROGRAMMATIC_SEO_VERSION = 'pseo_3_0_generic';
const CONTENT_PHILOSOPHY_VERSION = 'content_philosophy_v2_generic';
const TAXONOMY_VERSION = 'taxonomy_generic_v1';
const PROGRAMMATIC_SCHEMA_VERSION = 'service_page_v3';
const DEFAULT_ROLLOUT_BATCH = 'portable-generic-foundation';

const TWO_QUESTION_TEST = [
  'Would this page still be useful if search engines did not exist?',
  'If a user bookmarked this page and returned in six months, would it still solve a real workflow, answer, or decision problem?'
];

const CONTENT_TYPE_MATRIX = [
  {
    content_type: 'service_hub',
    search_intent: 'commercial',
    user_action_on_page: 'Request a scoped consultation for a broad service line',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['lead form', 'related pages', 'faq block', 'citations'],
    min_word_count: 450,
    required_schema_markup: ['BreadcrumbList', 'Service', 'FAQPage'],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'lead form',
  },
  {
    content_type: 'service_variant',
    search_intent: 'commercial',
    user_action_on_page: 'Validate fit for a specific delivery workflow',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['lead form', 'related service links', 'faq block', 'citations'],
    min_word_count: 450,
    required_schema_markup: ['BreadcrumbList', 'Service', 'FAQPage'],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'lead form',
  },
  {
    content_type: 'local_service',
    search_intent: 'commercial',
    user_action_on_page: 'Compare local trust signals and request a meeting or remote workflow',
    passes_2q_test: true,
    spam_risk: 'medium',
    engagement_mechanism: ['lead form', 'local proof block', 'related service links', 'faq block'],
    min_word_count: 420,
    required_schema_markup: ['BreadcrumbList', 'LocalBusiness', 'FAQPage'],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'lead form',
  },
  {
    content_type: 'blog_article',
    search_intent: 'informational',
    user_action_on_page: 'Read guidance, save the article, and move into the related service when needed',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['related articles', 'feedback widget', 'service link'],
    min_word_count: 700,
    required_schema_markup: ['BreadcrumbList', 'Article'],
    min_internal_links: 2,
    min_faqs: 0,
    required_interactive_element: 'feedback widget',
  },
  {
    content_type: 'institutional_page',
    search_intent: 'navigational',
    user_action_on_page: 'Validate site trust, editorial policy, and contactability',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['policy links', 'contact details', 'trust narrative'],
    min_word_count: 350,
    required_schema_markup: ['WebPage', 'BreadcrumbList'],
    min_internal_links: 2,
    min_faqs: 0,
    required_interactive_element: 'internal navigation',
  },
];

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
