const {
  buildBrandedTitle,
  buildMetaDescription,
  normalizeWhitespace,
  stripHtml,
  humanizeSlug,
} = require('./shared/seo-title-policy');
const {
  enrichProgrammaticPages,
  getTaxonomyEntry,
} = require('./pseo-governance');
const {
  BRAND_NAME,
  CONTACT,
  COUNTRY_NAME,
  COUNTRY_CODE,
  OFFICE_ADDRESS,
  OFFICE_LABEL,
  PRIMARY_CITY,
  PRIMARY_LOCATION_SLUG,
  REGION_NAME,
  SERVICE_AREA,
  ORGANIZATION_SCHEMA_TYPE,
} = require('./tenant-config');
const {
  localIntentToNicheMap,
  localServices,
  locationDefinitions,
  parentLinks,
  serviceHubs,
  serviceVariants,
} = require('./profile-data.generic');
const { applyGrowthOverrides } = require('./seo-growth-overrides');

function slugify(value) {
  return String(value || '')
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
}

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
      fallback: `${page.name} support from ${BRAND_NAME}.`,
    });
  }

  const source = [
    page.intro,
    page.timeline,
    `Scope: ${page.scope}`,
  ].filter(Boolean).join(' ');

  return buildMetaDescription(source, {
    maxLength: 160,
    fallback: `${page.name} support from ${BRAND_NAME}.`,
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
    '/editorial-policy',
  ].filter(Boolean))).slice(0, 5);
}

function mapLocalIntentToNiche(serviceSlug) {
  return localIntentToNicheMap[String(serviceSlug || '').trim()] || serviceHubs[0].slug;
}

function getPageTokens(page) {
  const text = [
    page.name,
    page.intro,
    page.audience,
    page.eligibility.join(' '),
    page.documents.join(' '),
    page.process.join(' '),
    page.timeline,
    page.penalties.join(' '),
    page.scope,
    page.proof,
    page.faq.map((item) => `${item.question} ${item.answer}`).join(' '),
  ].join(' ');

  return tokenize(text);
}

function assignUniqueness(pages) {
  return pages.map((page) => {
    const siblings = pages.filter((candidate) => candidate !== page && candidate.pageFamily === page.pageFamily);
    const pageTokens = getPageTokens(page);
    const maxSimilarity = siblings.reduce((currentMax, sibling) => {
      return Math.max(currentMax, getJaccardSimilarity(pageTokens, getPageTokens(sibling)));
    }, 0);
    const uniquenessScore = Number((1 - maxSimilarity).toFixed(3));

    return {
      ...page,
      uniquenessScore,
    };
  });
}

function buildEligibility(page) {
  const contentModules = [
    page.intro,
    page.audience,
    page.eligibility.join(' '),
    page.documents.join(' '),
    page.process.join(' '),
    page.timeline,
    page.penalties.join(' '),
    page.scope,
    page.proof,
    page.faq.length ? page.faq.map((item) => `${item.question}${item.answer}`).join(' ') : '',
    page.cta,
  ].filter((value) => normalizeWhitespace(value).length > 0);
  const moduleCount = contentModules.length;
  const hasCommercialIntent = /commercial/.test(page.searchIntent);
  const eligibilityIssues = [];

  if (!hasCommercialIntent) {
    eligibilityIssues.push('search intent is not commercial enough');
  }

  if (moduleCount < 6) {
    eligibilityIssues.push('insufficient unique content modules');
  }

  if ((page.uniquenessScore || 0) < 0.4) {
    eligibilityIssues.push('uniqueness score below 0.4');
  }

  return {
    ...page,
    moduleCount,
    publishStatus: page.publishStatus || (eligibilityIssues.length === 0 ? 'indexed' : 'noindex'),
    eligibilityIssues,
  };
}

function createHubPage(definition) {
  return {
    ...definition,
    slug: definition.slug,
    nicheSlug: definition.slug,
    pageFamily: 'service_hub',
    canonicalPath: `/services/${definition.slug}`,
    parentPath: '/services',
    metaTitleBase: `${definition.name} in ${COUNTRY_NAME}`,
    relatedPaths: buildRelatedPaths(parentLinks[definition.slug], definition.slug, '/blog'),
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Services', path: '/services' },
      { name: definition.name, path: `/services/${definition.slug}` },
    ],
  };
}

function createVariantPage(definition) {
  const parent = serviceHubs.find((service) => service.slug === definition.serviceSlug);
  return {
    ...definition,
    nicheSlug: definition.serviceSlug,
    pageFamily: 'service_variant',
    canonicalPath: `/services/${definition.serviceSlug}/${definition.slug}`,
    parentPath: `/services/${definition.serviceSlug}`,
    metaTitleBase: `${definition.name} in ${COUNTRY_NAME}`,
    parentName: parent ? parent.name : humanizeSlug(definition.serviceSlug),
    relatedPaths: buildRelatedPaths([
      `/services/${definition.serviceSlug}`,
      ...serviceVariants
        .filter((candidate) => candidate.serviceSlug === definition.serviceSlug && candidate.slug !== definition.slug)
        .slice(0, 2)
        .map((candidate) => `/services/${candidate.serviceSlug}/${candidate.slug}`),
    ], definition.serviceSlug, '/blog'),
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Services', path: '/services' },
      { name: parent ? parent.name : humanizeSlug(definition.serviceSlug), path: `/services/${definition.serviceSlug}` },
      { name: definition.name, path: `/services/${definition.serviceSlug}/${definition.slug}` },
    ],
  };
}

function createLocalPage(definition) {
  const location = locationDefinitions[definition.locationSlug];
  const nicheSlug = definition.nicheSlug || mapLocalIntentToNiche(definition.serviceSlug);
  return {
    ...definition,
    nicheSlug,
    pageFamily: 'local_service',
    canonicalPath: `/locations/${definition.locationSlug}/${definition.serviceSlug}`,
    parentPath: `/locations/${definition.locationSlug}`,
    metaTitleBase: definition.name,
    location,
    relatedPaths: buildRelatedPaths([
      `/services/${nicheSlug}`,
      '/services/operations-workflows',
      '/services/knowledge-systems',
      '/services/strategy-advisory',
    ], nicheSlug, '/blog'),
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Locations', path: '/locations' },
      { name: location ? location.name : humanizeSlug(definition.locationSlug), path: `/locations/${definition.locationSlug}` },
      { name: definition.name, path: `/locations/${definition.locationSlug}/${definition.serviceSlug}` },
    ],
    localProof: {
      officeAddress: OFFICE_ADDRESS,
      officeLabel: location ? location.officeLabel : OFFICE_LABEL,
      serviceModel: location ? location.serviceModel : '',
      trustSignals: location ? location.trustSignals : [],
    },
  };
}

function buildPageInventory() {
  const pages = applyGrowthOverrides([
    ...serviceHubs.map(createHubPage),
    ...serviceVariants.map(createVariantPage),
    ...localServices.map(createLocalPage),
  ]);

  return enrichProgrammaticPages(assignUniqueness(pages).map(buildEligibility));
}

function getIndexablePages() {
  return buildPageInventory().filter((page) => page.publishStatus === 'indexed');
}

function getPageFamilies() {
  return {
    service_hub: 'services',
    service_variant: 'service-variants',
    local_service: 'locations',
  };
}

module.exports = {
  BRAND_NAME,
  CONTACT,
  COUNTRY_CODE,
  COUNTRY_NAME,
  OFFICE_ADDRESS,
  OFFICE_LABEL,
  ORGANIZATION_SCHEMA_TYPE,
  PRIMARY_CITY,
  PRIMARY_LOCATION_SLUG,
  REGION_NAME,
  SERVICE_AREA,
  buildMetaTitle,
  buildPageDescription,
  buildPageInventory,
  getIndexablePages,
  getPageFamilies,
  localServices,
  locationDefinitions,
  serviceHubs,
  serviceVariants,
  slugify,
};
