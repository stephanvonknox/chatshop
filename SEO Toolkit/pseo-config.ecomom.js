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

const taxonomy = require(path.join(__dirname, 'data', 'pseo', 'taxonomy_ecomom_v1.json'));

const PROGRAMMATIC_SEO_VERSION = 'pseo_ecomom_1_0';
const CONTENT_PHILOSOPHY_VERSION = 'content_philosophy_ecomom_v1';
const TAXONOMY_VERSION = 'taxonomy_ecomom_v1';
const PROGRAMMATIC_SCHEMA_VERSION = 'product_page_v1';
const DEFAULT_ROLLOUT_BATCH = 'ecomom-foundation';

const TWO_QUESTION_TEST = [
  'Would this page still be useful if search engines did not exist?',
  'If a buyer bookmarked this page and returned in six months, would it still answer a real question about honey, ghee, or natural wellness?'
];

const CONTENT_PHILOSOPHY_STATEMENT = `${BRAND_NAME} publishes informational and product pages to help health-conscious consumers choose the right honey, ghee, and natural wellness products with confidence. Every page must answer a real buying or health question, provide verifiable sourcing details, and be specific enough that a customer would share it instead of treating it as SEO filler.`;

function formatDateForPolicy(value) {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toISOString().slice(0, 10);
}

function addMonths(value, months) {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  parsed.setUTCMonth(parsed.getUTCMonth() + months);
  return parsed.toISOString().slice(0, 10);
}

const CONTENT_TYPE_MATRIX = [
  {
    content_type: 'product_hub',
    search_intent: 'commercial',
    user_action_on_page: 'Browse a product category and select the right honey or ghee variant',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['product cards', 'comparison table', 'faq block', 'add to cart'],
    min_word_count: 400,
    required_schema_markup: ['BreadcrumbList', 'Product', 'FAQPage'],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'product listing'
  },
  {
    content_type: 'product_variant',
    search_intent: 'commercial',
    user_action_on_page: 'Evaluate a specific honey or ghee product and add to cart',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['product detail', 'reviews', 'faq block', 'add to cart'],
    min_word_count: 400,
    required_schema_markup: ['BreadcrumbList', 'Product', 'FAQPage', 'Review'],
    min_internal_links: 3,
    min_faqs: 3,
    required_interactive_element: 'add to cart'
  },
  {
    content_type: 'wellness_guide',
    search_intent: 'informational',
    user_action_on_page: 'Learn evidence-based wellness uses for honey or ghee and explore related products',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['related products', 'related articles', 'faq block', 'citations'],
    min_word_count: 500,
    required_schema_markup: ['BreadcrumbList', 'Article', 'FAQPage'],
    min_internal_links: 3,
    min_faqs: 2,
    required_interactive_element: 'related products'
  },
  {
    content_type: 'recipe_page',
    search_intent: 'informational',
    user_action_on_page: 'Follow a recipe using honey or ghee and discover the recommended product',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['recipe steps', 'product link', 'related recipes', 'feedback widget'],
    min_word_count: 450,
    required_schema_markup: ['BreadcrumbList', 'Recipe'],
    min_internal_links: 2,
    min_faqs: 0,
    required_interactive_element: 'feedback widget'
  },
  {
    content_type: 'blog_article',
    search_intent: 'informational',
    user_action_on_page: 'Read guidance about honey, ghee, or natural food topics and explore related products',
    passes_2q_test: true,
    spam_risk: 'low',
    engagement_mechanism: ['related articles', 'feedback widget', 'product link'],
    min_word_count: 600,
    required_schema_markup: ['BreadcrumbList', 'Article'],
    min_internal_links: 2,
    min_faqs: 0,
    required_interactive_element: 'feedback widget'
  }
];

const EDITORIAL_POLICY = replaceTenantTextDeep({
  headline: 'Honest content, transparent sourcing, and quality-first product information',
  summary: `${BRAND_NAME} publishes product and wellness pages with verified sourcing details, evidence-based health information, and transparent quality standards.`,
  sections: [
    {
      title: 'Quality Philosophy',
      body: [
        CONTENT_PHILOSOPHY_STATEMENT,
        'Every new page concept is checked against the two-question test before it enters the production queue.'
      ]
    },
    {
      title: 'Content Standards',
      body: [
        'Product pages include verifiable sourcing details, NMR or purity test references where applicable, and accurate nutritional information.',
        'Health-related content includes medical disclaimers and links to published research rather than unsubstantiated claims.'
      ]
    },
    {
      title: 'Health Claims Policy',
      body: [
        'Honey and ghee wellness content is treated as YMYL where health outcomes are discussed.',
        'No page claims honey or ghee can cure, treat, or prevent any disease. Evidence-based benefits are presented with citations.'
      ]
    },
    {
      title: 'Verification And Crawl Readiness',
      body: [
        `The public domain has been tracked since ${formatDateForPolicy(DOMAIN_REGISTERED_ON)}.`,
        'Site builds support Google and Bing verification meta tags from environment configuration.'
      ]
    },
    {
      title: 'Feedback And Corrections',
      body: [
        'Every rendered page includes a feedback channel so users can report inaccuracies or suggest improvements.',
        'Feedback trends feed the monthly content audit and page-level refresh decisions.'
      ]
    }
  ]
});

const ABOUT_PAGE = replaceTenantTextDeep({
  headline: `Pure forest honey and organic ghee, ethically sourced and delivered with care to health-conscious families across ${COUNTRY_NAME}.`,
  summary: `${BRAND_NAME} offers pure forest honey, organic ghee, and natural wellness products. The site combines curated product pages, wellness guides, and tightly governed informational content to help buyers make confident, informed choices.`,
  highlights: [
    `Serving health-conscious families across ${COUNTRY_NAME}.`,
    `Products sourced from trusted beekeepers and dairy farms.`,
    `Transparent quality testing and certification for every product.`,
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
