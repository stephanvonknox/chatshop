const { buildMetaDescription } = require('./shared/seo-title-policy');

function slugify(value) {
  return String(value || '')
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
}

function escapeHtml(value = '') {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function renderList(items) {
  return items.map((item) => `<li>${escapeHtml(item)}</li>`).join('\n');
}

const serviceSpecs = [
  {
    key: 'raw-honey',
    servicePath: '/honey/raw-honey',
    serviceLinkText: 'Raw & Unprocessed Honey',
    category: 'Honey',
    shortLabel: 'Raw Honey',
    audience: 'Health-conscious consumers and families seeking natural sweeteners',
    readinessLabel: 'Raw Honey Buying Guide',
    readinessAudience: 'health-conscious buyers',
    dueDateLabel: 'seasonal honey harvest and buying season',
    mistakeLabel: 'honey buying mistakes',
    reviewLabel: 'Raw Honey Quality Checklist',
    intro: 'Choosing genuine raw honey becomes harder when mass-market options dominate shelves and purity claims remain unverified.',
    records: [
      'Check for NMR testing reports or FSSAI compliance certificates before purchasing',
      'Look for single-origin labelling that traces honey back to a specific floral source',
      'Understand crystallisation as a natural sign of raw honey, not spoilage',
      'Store raw honey in a cool, dry place away from direct sunlight',
      'Compare pollen count and enzyme activity across different honey varieties',
      'Ask about the extraction method — cold-extracted preserves more nutrients',
    ],
    bottlenecks: [
      'Buying honey based on colour alone without checking purity test results',
      'Assuming all honey labelled "natural" or "organic" is genuinely raw',
      'Discarding crystallised honey thinking it has gone bad',
      'Ignoring floral source information when comparing honey varieties',
    ],
    reviewSteps: [
      'Verify the supplier provides third-party purity testing or NMR reports.',
      'Confirm the honey is cold-extracted and unheated during processing.',
      'Check for FSSAI licence and batch traceability on the label.',
      'Taste-test across different floral varieties to find the best fit.',
    ],
    outcome: 'Better honey choices start with understanding purity markers, sourcing transparency, and natural quality indicators — not marketing labels.',
  },
  {
    key: 'flavored-honey',
    servicePath: '/honey/flavored-honey',
    serviceLinkText: 'Infused & Flavored Honey',
    category: 'Honey',
    shortLabel: 'Flavored Honey',
    audience: 'Gourmet food lovers, gift buyers, and culinary explorers',
    readinessLabel: 'Flavored Honey Selection Guide',
    readinessAudience: 'food enthusiasts and gift buyers',
    dueDateLabel: 'festive gifting and seasonal cooking',
    mistakeLabel: 'flavored honey selection mistakes',
    reviewLabel: 'Infused Honey Quality Checklist',
    intro: 'Flavored honeys offer exciting taste profiles, but choosing between natural infusions and artificial flavoring requires careful attention.',
    records: [
      'Distinguish between naturally infused honey and artificially flavored products',
      'Check ingredient lists for added sugars, artificial colours, or synthetic flavours',
      'Match flavored honey types to specific uses — cooking, pairing, or direct consumption',
      'Store infused honey properly to preserve flavour potency and shelf life',
      'Look for artisanal producers who use real spices and herbs for infusion',
      'Consider honey pairing guides for cheese, tea, and dessert combinations',
    ],
    bottlenecks: [
      'Choosing flavored honey based on packaging without reading ingredient labels',
      'Using cooking-grade infused honey for direct consumption or vice versa',
      'Overlooking shelf-life differences between naturally and artificially flavored variants',
      'Buying gift sets without verifying the honey base quality',
    ],
    reviewSteps: [
      'Confirm the infusion uses real ingredients, not synthetic flavour compounds.',
      'Check how the honey base was sourced — raw and unprocessed is ideal.',
      'Taste-test small quantities before committing to large gift orders.',
      'Look for pairing guides or tasting notes from the producer.',
    ],
    outcome: 'The best flavored honeys combine a genuine raw honey base with real, natural infusions — not shortcuts or synthetic additives.',
  },
  {
    key: 'organic-ghee',
    servicePath: '/ghee/organic-ghee',
    serviceLinkText: 'Organic & A2 Ghee',
    category: 'Ghee',
    shortLabel: 'A2 Ghee',
    audience: 'Health-focused families, Ayurveda practitioners, and keto dieters',
    readinessLabel: 'Ghee Buying Guide',
    readinessAudience: 'health-focused families',
    dueDateLabel: 'festive cooking and bulk ghee purchases',
    mistakeLabel: 'ghee buying mistakes',
    reviewLabel: 'Ghee Purity Checklist',
    intro: 'Genuine A2 bilona ghee commands a premium, but without clear quality markers, buyers often pay more without getting the real product.',
    records: [
      'Verify A2 certification and understand the difference between A2, A1, and buffalo ghee',
      'Confirm the ghee is made using traditional bilona (hand-churned) method',
      'Check for FSSAI compliance and adulteration test certificates',
      'Look for grass-fed or pasture-raised cow sourcing claims with verification',
      'Understand smoke point differences for various cooking applications',
      'Store ghee in airtight glass containers away from moisture and direct heat',
    ],
    bottlenecks: [
      'Paying premium prices for "A2 ghee" without verifying the milk source certification',
      'Confusing bilona ghee with regular clarified butter made from cream separation',
      'Ignoring adulteration risks from vegetable oil or palm oil blending',
      'Buying bulk ghee without checking manufacturing and expiry dates',
    ],
    reviewSteps: [
      'Request A2 milk source certification or cow breed documentation from the supplier.',
      'Verify the bilona process is documented, not just claimed on the label.',
      'Check independent lab reports for adulteration with vegetable fats.',
      'Compare aroma, granularity, and colour across different batches for consistency.',
    ],
    outcome: 'Authentic ghee buying starts with verified sourcing, transparent processing methods, and batch-level traceability — not just marketing claims.',
  },
  {
    key: 'health-wellness',
    servicePath: '/wellness',
    serviceLinkText: 'Health & Wellness with Honey',
    category: 'Wellness',
    shortLabel: 'Honey Wellness',
    audience: 'Wellness seekers, natural remedy enthusiasts, and immunity-focused consumers',
    readinessLabel: 'Honey Wellness Guide',
    readinessAudience: 'wellness seekers',
    dueDateLabel: 'seasonal immunity and wellness preparation',
    mistakeLabel: 'honey wellness mistakes',
    reviewLabel: 'Honey Health Benefits Checklist',
    intro: 'Honey has been used in traditional wellness for centuries, but separating evidence-based benefits from marketing myths requires careful evaluation.',
    records: [
      'Use raw honey for wellness routines — heating above 40°C destroys beneficial enzymes',
      'Combine honey with warm water, lemon, or ginger for traditional immunity support',
      'Apply raw honey topically for minor skin soothing with proper patch testing first',
      'Choose Manuka or forest honey varieties for higher antioxidant activity',
      'Avoid giving honey to children under 12 months due to botulism risk',
      'Track seasonal consumption patterns to support immunity through climate changes',
    ],
    bottlenecks: [
      'Following social media claims about honey curing diseases without medical evidence',
      'Heating honey in boiling water, which destroys enzymes and reduces benefits',
      'Treating honey as a medicine replacement instead of a dietary supplement',
      'Ignoring individual allergies and sensitivities to specific honey types',
    ],
    reviewSteps: [
      'Consult a healthcare professional before using honey for specific health concerns.',
      'Choose raw, unprocessed varieties to retain maximum enzyme and antioxidant activity.',
      'Start with small quantities to check for allergic reactions.',
      'Combine honey with a balanced diet rather than relying on it as a standalone remedy.',
    ],
    outcome: 'Honey supports wellness best when used as part of a balanced routine — not as a miracle cure but as a time-tested natural supplement.',
  },
  {
    key: 'honey-recipes',
    servicePath: '/recipes',
    serviceLinkText: 'Honey & Ghee Recipes',
    category: 'Recipes',
    shortLabel: 'Honey Recipes',
    audience: 'Home cooks, baking enthusiasts, and healthy eating advocates',
    readinessLabel: 'Honey Cooking Guide',
    readinessAudience: 'home cooks and bakers',
    dueDateLabel: 'festive baking and seasonal cooking',
    mistakeLabel: 'honey cooking mistakes',
    reviewLabel: 'Honey Recipe Quality Checklist',
    intro: 'Cooking with honey offers natural sweetness and complex flavour, but understanding temperature sensitivity and substitution ratios is essential for good results.',
    records: [
      'Use honey as a 1:0.75 substitute for sugar (reduce liquid in recipe by 2 tablespoons per cup)',
      'Add honey to warm — not boiling — liquids to preserve flavour and nutrients',
      'Pair honey with ghee in traditional Indian recipes for richer taste profiles',
      'Use darker honey varieties (forest, buckwheat) for stronger flavour in baking',
      'Drizzle raw honey on finished dishes rather than cooking it into hot preparations',
      'Create honey-based marinades and dressings for salads and grilled dishes',
    ],
    bottlenecks: [
      'Substituting honey for sugar at 1:1 ratio without adjusting other liquids',
      'Baking with honey at high temperatures causing over-browning and bitter taste',
      'Using delicate floral honeys in strongly spiced dishes where the flavour gets lost',
      'Not adjusting cooking time when replacing sugar with honey in baked goods',
    ],
    reviewSteps: [
      'Test honey substitution ratios in small batches before scaling up recipes.',
      'Choose the right honey variety for each recipe — mild for baking, strong for marinades.',
      'Lower oven temperature by 10-15°C when baking with honey to prevent over-browning.',
      'Taste-test the honey before adding it to ensure the flavour profile matches the dish.',
    ],
    outcome: 'Great honey cooking comes from understanding each variety, respecting temperature limits, and matching flavour profiles to the dish being prepared.',
  },
  {
    key: 'beekeeping-sourcing',
    servicePath: '/sourcing',
    serviceLinkText: 'Beekeeping & Ethical Sourcing',
    category: 'Beekeeping',
    shortLabel: 'Ethical Sourcing',
    audience: 'Eco-conscious consumers, sustainable living advocates, and aspiring beekeepers',
    readinessLabel: 'Ethical Honey Sourcing Guide',
    readinessAudience: 'conscious buyers and sustainability advocates',
    dueDateLabel: 'seasonal beekeeping and harvest planning',
    mistakeLabel: 'honey sourcing mistakes',
    reviewLabel: 'Sustainable Beekeeping Checklist',
    intro: 'Ethical honey sourcing connects the health of bee colonies to the quality of honey on your table, but understanding the supply chain requires looking beyond the label.',
    records: [
      'Learn about the difference between commercial and small-scale beekeeping practices',
      'Understand how bee welfare practices directly affect honey quality and purity',
      'Check whether the producer follows sustainable harvesting (not over-extracting from hives)',
      'Look for traceability from hive location to final product packaging',
      'Support beekeepers who avoid antibiotics and synthetic chemicals in hive management',
      'Consider seasonal availability — genuine honey has harvest windows, not year-round production',
    ],
    bottlenecks: [
      'Assuming "farm-fresh" labels guarantee ethical beekeeping practices',
      'Ignoring the environmental impact of mass-produced honey on local bee populations',
      'Buying exclusively on price without considering the sourcing practices behind the product',
      'Not asking about harvest methods, hive health, or beekeeper welfare standards',
    ],
    reviewSteps: [
      'Visit or research the apiary to understand their beekeeping philosophy.',
      'Ask about harvest timing — ethical producers let bees keep enough honey for their colonies.',
      'Check for third-party sustainability or organic certifications.',
      'Support local beekeepers to reduce supply chain distance and improve traceability.',
    ],
    outcome: 'Ethical sourcing means supporting beekeepers who prioritise colony health, transparent practices, and sustainable harvesting — not just the lowest shelf price.',
  },
];

const patterns = [
  {
    key: 'records-ready',
    buildTitle: (service) => `${service.readinessLabel}: What ${service.readinessAudience} Should Know`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `A practical ${service.shortLabel.toLowerCase()} guide covering what ${service.audience.toLowerCase()} should look for, common pitfalls to avoid, and actionable steps for better decisions.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>Making informed choices means knowing what to look for before you buy — not after. This guide covers the essentials that every buyer should have ready.</p>
<h3>Key things to look for</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>Common pitfalls to avoid</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<h3>Practical steps for better choices</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<p>For more detailed guidance, explore our <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> page.</p>
<h3>Bottom line</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
  {
    key: 'seasonal-guide',
    buildTitle: (service) => `Preparing for ${service.dueDateLabel[0].toUpperCase()}${service.dueDateLabel.slice(1)}: A ${service.shortLabel} Guide`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `A seasonal guide for ${service.audience.toLowerCase()} covering how to prepare for ${service.dueDateLabel} with practical tips and quality checks.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>Seasonal planning helps you get the best quality products at the right time. Preparation before peak demand means better selection and fewer compromises.</p>
<h3>How to prepare</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>What usually goes wrong</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<h3>Steps to get ahead of the season</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<p>Learn more about seasonal availability on our <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> page.</p>
<h3>Bottom line</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
  {
    key: 'common-mistakes',
    buildTitle: (service) => `Common ${service.mistakeLabel} That Cost You Quality and Money`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `Common ${service.mistakeLabel} often stem from misleading labels, poor storage, and lack of quality verification. This guide shows ${service.audience.toLowerCase()} where to watch out.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>Most quality issues come not from bad products but from uninformed buying decisions. Knowing the common mistakes helps you avoid them consistently.</p>
<h3>Mistakes that cost quality and money</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<h3>What to look for instead</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>How to make better decisions</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<p>For a deeper look at quality standards, visit our <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> page.</p>
<h3>Bottom line</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
  {
    key: 'quality-checklist',
    buildTitle: (service) => `${service.reviewLabel} for ${service.audience}`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `A quality checklist for ${service.audience.toLowerCase()} covering verification steps, sourcing checks, and storage guidance to ensure you get genuine, high-quality products.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>A good quality checklist helps you verify claims before purchase, not after. Use these steps to evaluate any product in this category systematically.</p>
<h3>Quality checks to run</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<h3>What to verify on the label and packaging</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>Red flags to watch for</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<p>Browse our full range of verified products on the <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> page.</p>
<h3>Bottom line</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
];

function buildAutomatedArticleCandidates() {
  const candidates = [];

  for (const pattern of patterns) {
    for (const service of serviceSpecs) {
      const title = pattern.buildTitle(service);
      const excerpt = pattern.buildExcerpt(service);
      const content = pattern.buildContent(service, title);
      candidates.push({
        topicKey: `${service.key}:${pattern.key}`,
        serviceKey: service.key,
        servicePath: service.servicePath,
        serviceLinkText: service.serviceLinkText,
        title,
        excerpt,
        category: service.category,
        slug: slugify(title),
        content,
      });
    }
  }

  return candidates;
}

module.exports = {
  buildAutomatedArticleCandidates,
  serviceSpecs,
  slugify,
};
