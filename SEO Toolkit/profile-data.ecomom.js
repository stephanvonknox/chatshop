const {
  BRAND_FOCUS_AREAS,
  BRAND_NAME,
  CONTACT,
  COUNTRY_NAME,
  DOMAIN_REGISTERED_ON,
  FOUNDED_YEAR,
  OFFICE_ADDRESS,
  OFFICE_LABEL,
  PRIMARY_CITY,
  PRIMARY_LOCATION_SLUG,
  REGION_NAME,
  SERVICE_AREA,
} = require('./tenant-config');

function createFaq(question, answer) {
  return { question, answer };
}

function createTaxonomyEntry({
  slug,
  displayName,
  parentCategory,
  audience,
  painPoints,
  subtopics,
  vocabulary,
  exampleTools,
  pillarPages,
  citations,
  disclaimerRequirements,
  ymyl = false,
}) {
  return {
    slug,
    display_name: displayName,
    parent_category: parentCategory,
    audience,
    pain_points: painPoints,
    monetization_models: [
      { model: 'Direct product sale', why: 'Buyers searching for honey or ghee are often ready to purchase with the right product information.' },
      { model: 'Subscription box', why: 'Regular honey consumers benefit from recurring delivery with variety.' },
      { model: 'Gift bundle', why: 'Honey and ghee gift sets meet seasonal and festival demand.' },
    ],
    market_dynamics: {
      demand_drivers: [
        'Growing consumer preference for natural and organic food products.',
        'Increasing awareness of health benefits of raw honey and A2 ghee.',
        'Festival and gifting seasons drive seasonal demand spikes.',
      ],
      notes: 'Pages should focus on product authenticity, sourcing transparency, and practical usage guidance.',
    },
    example_tools: exampleTools,
    vocabulary,
    subtopics: subtopics.map((name, index) => ({
      name,
      intent: index % 2 === 0 ? 'transactional' : 'informational',
    })),
    regulatory_considerations: {
      ymyl,
      disclaimer_requirements: disclaimerRequirements,
    },
    negative_intents: [
      'Unsubstantiated health cure claims',
      'Misleading purity or organic claims without certification',
      'Aggressive upselling without product transparency',
    ],
    pillar_pages: pillarPages,
    citations,
  };
}

const serviceHubs = [
  {
    slug: 'raw-honey',
    name: 'Raw & Forest Honey',
    searchIntent: 'commercial',
    audience: 'Health-conscious consumers seeking pure, unprocessed honey from trusted sources.',
    intro: `${BRAND_NAME} offers cold-extracted, NMR-tested raw honey sourced directly from forest beekeepers across ${COUNTRY_NAME}.`,
    eligibility: [
      'Buyers looking for genuine unprocessed honey without added sugar or flavoring.',
      'Families switching from commercial honey to pure forest honey.',
      'Fitness and wellness enthusiasts seeking natural energy sources.',
    ],
    documents: [
      'NMR purity test reports for each honey batch.',
      'FSSAI compliance certificates.',
      'Beekeeper sourcing and traceability records.',
    ],
    process: [
      'Honey harvested from forest apiaries using sustainable methods.',
      'Cold extraction to preserve enzymes, pollen, and nutritional value.',
      'NMR testing and quality checks before bottling.',
      'Direct delivery in food-grade packaging.',
    ],
    timeline: 'Seasonal harvests ensure peak quality — forest honey is typically collected during spring and monsoon blooms.',
    penalties: [
      'Commercial honey may be ultra-filtered, removing pollen and enzymes.',
      'Added sugar or corn syrup in cheaper honey reduces health benefits.',
      'Missing traceability means no accountability for quality.',
    ],
    scope: 'Wildflower honey, forest honey, single-origin honey, honeycomb, and seasonal varieties.',
    proof: `${BRAND_NAME} provides NMR-tested purity reports and direct beekeeper sourcing for every product sold across ${SERVICE_AREA}.`,
    faq: [
      createFaq('How do I know this honey is pure?', 'Every batch comes with NMR purity testing and FSSAI compliance. We publish test results on each product page.'),
      createFaq('Why does raw honey crystallise?', 'Crystallisation is natural and indicates unprocessed honey. You can gently warm the jar to restore liquid consistency.'),
      createFaq('Is this honey safe for children?', 'Yes, for children above 1 year old. Honey should not be given to infants under 12 months.'),
    ],
    cta: 'Browse our raw honey collection to find your perfect variety.',
  },
  {
    slug: 'organic-ghee',
    name: 'Organic & A2 Ghee',
    searchIntent: 'commercial',
    audience: 'Families, Ayurveda followers, and keto/paleo dieters seeking authentic bilona-churned ghee.',
    intro: `${BRAND_NAME} provides traditionally churned A2 cow ghee and organic ghee from grass-fed cattle.`,
    eligibility: [
      'Buyers who want bilona-method ghee, not industrially processed clarified butter.',
      'Health-conscious consumers following keto, paleo, or Ayurvedic diets.',
      'Families looking for pure cooking fat without vegetable oil adulteration.',
    ],
    documents: [
      'A2 milk certification from source dairy farms.',
      'FSSAI compliance and organic certification.',
      'Fatty acid profile and purity testing results.',
    ],
    process: [
      'A2 milk sourced from indigenous Gir or Sahiwal cows.',
      'Traditional bilona churning method to extract butter from curd.',
      'Slow-cooked to produce golden, granular ghee with natural aroma.',
      'Packed in airtight glass jars for maximum freshness.',
    ],
    timeline: 'Small-batch production ensures artisanal quality. Orders typically ship within 2–3 business days.',
    penalties: [
      'Mass-market ghee may contain vegetable oil or palm oil blends.',
      'A1 protein in regular ghee is linked to digestive discomfort for some individuals.',
      'Industrial processing strips the natural vitamins and fatty acid profile.',
    ],
    scope: 'A2 cow ghee, buffalo ghee, organic ghee, flavored ghee, and cooking ghee.',
    proof: `${BRAND_NAME} works directly with small dairy farms to ensure A2 cow milk sourcing and traditional preparation methods.`,
    faq: [
      createFaq('What makes A2 ghee different?', 'A2 ghee comes from cows that produce A2 beta-casein protein, which is easier to digest than the A1 variant found in most commercial dairy.'),
      createFaq('How should I store ghee?', 'Store in a cool, dry place away from direct sunlight. No refrigeration required for pure ghee — it stays fresh for 6–12 months.'),
      createFaq('Can ghee be used for high-heat cooking?', 'Yes. Ghee has a high smoke point (~250°C), making it ideal for frying, sautéing, and Indian cooking.'),
    ],
    cta: 'Explore our ghee collection for traditional, tested, and trusted quality.',
  },
  {
    slug: 'wellness-products',
    taxonomySlug: 'health-wellness',
    name: 'Wellness & Natural Health',
    searchIntent: 'informational',
    audience: 'Consumers exploring natural health solutions, Ayurveda practitioners, and parents seeking natural alternatives.',
    intro: `${BRAND_NAME} curates wellness content backed by research, traditional knowledge, and transparent sourcing to help you use honey and ghee for daily health.`,
    eligibility: [
      'People looking for evidence-based information on honey and ghee health benefits.',
      'Parents seeking natural remedies for common ailments (cough, immunity, skin care).',
      'Fitness enthusiasts interested in natural pre-workout energy and recovery.',
    ],
    documents: [],
    process: [
      'Research published health studies on honey and ghee benefits.',
      'Consult traditional Ayurvedic texts for historical usage context.',
      'Present balanced information with clear medical disclaimers.',
      'Link to recommended products where relevant.',
    ],
    timeline: 'Wellness guides are published weekly and updated monthly based on reader feedback and emerging research.',
    penalties: [],
    scope: 'Immunity, skin care, digestive health, fitness nutrition, Ayurvedic wellness, and seasonal health routines.',
    proof: `Every wellness guide includes citations from published research and notes where traditional knowledge differs from clinical evidence.`,
    faq: [
      createFaq('Are health claims about honey scientifically proven?', 'We cite published research for every health benefit mentioned. Where evidence is limited, we clearly note it as traditional use.'),
      createFaq('Can honey replace medical treatment?', 'No. Honey and ghee are complementary to medical care, not replacements. Always consult a doctor for health conditions.'),
      createFaq('Is this content reviewed by health professionals?', 'Wellness content follows our YMYL editorial policy and references peer-reviewed sources.'),
    ],
    cta: 'Read our wellness guides to learn how honey and ghee can support your daily health routine.',
  },
];

module.exports = {
  createFaq,
  createTaxonomyEntry,
  serviceHubs,
};
