const {
  buildBrandedTitle,
  buildMetaDescription,
  normalizeWhitespace,
  stripHtml,
} = require('./shared/seo-title-policy');
const {
  enrichProgrammaticPages,
  getTaxonomyEntry,
} = require('./pseo-governance');
const {
  BRAND_NAME,
  COUNTRY_NAME,
} = require('./tenant-config');
const {
  serviceHubs,
} = require('./profile-data.ecomom');
const { applyGrowthOverrides } = require('./seo-growth-overrides');

function tokenize(value) {
  return new Set(
    normalizeWhitespace(stripHtml(String(value || '')))
      .toLowerCase()
      .split(/[^a-z0-9]+/)
      .filter((token) => token && token.length > 2)
  );
}

function getJaccardSimilarity(left, right) {
  const intersection = new Set([...left].filter((token) => right.has(token)));
  const union = new Set([...left, ...right]);
  if (union.size === 0) {
    return 0;
  }

  return intersection.size / union.size;
}

function buildMetaTitle(page) {
  return buildBrandedTitle(page.metaTitleBase || page.name);
}

function buildPageDescription(page) {
  if (normalizeWhitespace(page.metaDescriptionOverride || '').length > 0) {
    return buildMetaDescription(page.metaDescriptionOverride, {
      maxLength: 160,
      fallback: `${page.name} from ${BRAND_NAME}.`,
    });
  }

  const source = [
    page.intro,
    page.timeline,
    page.scope ? `Scope: ${page.scope}` : '',
  ].filter(Boolean).join(' ');

  return buildMetaDescription(source, {
    maxLength: 160,
    fallback: `${page.name} from ${BRAND_NAME}.`,
  });
}

function buildRelatedPaths(basePaths, nicheSlug, fallbackPath) {
  const taxonomyEntry = getTaxonomyEntry(nicheSlug);
  const pillarPaths = taxonomyEntry && Array.isArray(taxonomyEntry.pillar_pages)
    ? taxonomyEntry.pillar_pages
    : [];

  return Array.from(new Set([
    ...(Array.isArray(basePaths) ? basePaths : []),
    ...pillarPaths,
    fallbackPath,
    '/about',
    '/editorial-policy',
  ].filter(Boolean))).slice(0, 6);
}

function getPageTokens(page) {
  const text = [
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
  ].join(' ');

  return tokenize(text);
}

function assignUniqueness(pages) {
  return pages.map((page) => {
    const siblings = pages.filter((candidate) => candidate !== page && candidate.pageFamily === page.pageFamily);
    const pageTokens = getPageTokens(page);
    const maxSimilarity = siblings.reduce((currentMax, sibling) => (
      Math.max(currentMax, getJaccardSimilarity(pageTokens, getPageTokens(sibling)))
    ), 0);

    return {
      ...page,
      uniquenessScore: Number((1 - maxSimilarity).toFixed(3)),
    };
  });
}

function buildEligibility(page) {
  const contentModules = [
    page.intro,
    page.audience,
    Array.isArray(page.eligibility) ? page.eligibility.join(' ') : '',
    Array.isArray(page.documents) ? page.documents.join(' ') : '',
    Array.isArray(page.process) ? page.process.join(' ') : '',
    page.timeline,
    Array.isArray(page.penalties) ? page.penalties.join(' ') : '',
    page.scope,
    page.proof,
    Array.isArray(page.faq) && page.faq.length ? page.faq.map((item) => `${item.question}${item.answer}`).join(' ') : '',
    page.cta,
  ].filter((value) => normalizeWhitespace(value).length > 0);

  const eligibilityIssues = [];
  if (contentModules.length < 6) {
    eligibilityIssues.push('insufficient unique content modules');
  }
  if ((page.uniquenessScore || 0) < 0.4) {
    eligibilityIssues.push('uniqueness score below 0.4');
  }

  return {
    ...page,
    moduleCount: contentModules.length,
    publishStatus: page.publishStatus || (eligibilityIssues.length === 0 ? 'indexed' : 'noindex'),
    eligibilityIssues,
  };
}

function createHubPage(definition) {
  return {
    ...definition,
    slug: definition.slug,
    nicheSlug: definition.taxonomySlug || definition.slug,
    pageFamily: 'service_hub',
    canonicalPath: `/services/${definition.slug}`,
    parentPath: '/services',
    metaTitleBase: `${definition.name} in ${COUNTRY_NAME}`,
    relatedPaths: buildRelatedPaths(
      serviceHubs
        .filter((candidate) => candidate.slug !== definition.slug)
        .map((candidate) => `/services/${candidate.slug}`),
      definition.slug,
      '/blog'
    ),
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Services', path: '/services' },
      { name: definition.name, path: `/services/${definition.slug}` },
    ],
  };
}

function buildPageInventory() {
  const pages = applyGrowthOverrides(serviceHubs.map(createHubPage));
  return enrichProgrammaticPages(assignUniqueness(pages).map(buildEligibility));
}

function getIndexablePages() {
  return buildPageInventory().filter((page) => page.publishStatus === 'indexed');
}

function getPageFamilies() {
  return {
    service_hub: 'Service Hub',
    service_variant: 'Service Variant',
    local_service: 'Local Service',
  };
}

module.exports = {
  buildMetaTitle,
  buildPageDescription,
  buildPageInventory,
  getIndexablePages,
  getPageFamilies,
};
