require('./env');

const {
  BRAND_DESCRIPTOR,
  BRAND_NAME,
  CONTACT,
  OFFICE_ADDRESS,
  PRIMARY_CITY,
  SITE_HOSTNAME,
  SITE_ORIGIN,
} = require('./tenant-config');
const {
  buildPageDescription,
  getIndexablePages,
} = require('./programmatic-seo');

function normalizeWhitespace(value = '') {
  return String(value || '').replace(/\s+/g, ' ').trim();
}

function toCanonicalUrl(pathname = '/') {
  if (pathname === '/') {
    return `${SITE_ORIGIN}/`;
  }
  return `${SITE_ORIGIN}${String(pathname || '').replace(/\/+$/, '')}`;
}

function trimLine(value = '', maxLength = 220) {
  const normalized = normalizeWhitespace(value);
  if (normalized.length <= maxLength) {
    return normalized;
  }

  return `${normalized.slice(0, Math.max(maxLength - 3, 1)).replace(/\s+\S*$/, '').trim()}...`;
}

function selectFeaturedPages(pages = []) {
  const preferredFamilies = ['service_hub', 'service_variant', 'local_service'];
  const selected = [];

  for (const family of preferredFamilies) {
    for (const page of pages.filter((candidate) => candidate.pageFamily === family)) {
      if (selected.length >= 10) {
        return selected;
      }
      selected.push(page);
    }
  }

  return selected;
}

function buildStaticPages() {
  return [
    {
      canonicalPath: '/',
      name: 'Home',
      description: 'Firm overview, contact details, core service positioning, and FAQ entry point.',
    },
    {
      canonicalPath: '/services',
      name: 'Services',
      description: 'Index of service hubs and service variants generated from the toolkit.',
    },
    {
      canonicalPath: '/locations',
      name: 'Locations',
      description: `Index of ${PRIMARY_CITY} local-intent pages backed by office and service proof.`,
    },
    {
      canonicalPath: '/about',
      name: 'About',
      description: `Institutional proof and operating context for ${BRAND_NAME}.`,
    },
    {
      canonicalPath: '/editorial-policy',
      name: 'Editorial policy',
      description: 'Content governance, quality rules, and publishing boundaries.',
    },
    {
      canonicalPath: '/blog',
      name: 'Blog',
      description: 'Rendered blog archive with canonical HTML articles.',
    },
  ];
}

function renderLlmsTxt(options = {}) {
  const answerPages = Array.isArray(options.answerPages) && options.answerPages.length
    ? options.answerPages
    : getIndexablePages();
  const featuredPages = selectFeaturedPages(answerPages);
  const staticPages = buildStaticPages();
  const lines = [
    `# ${BRAND_NAME}`,
    '',
    `> ${BRAND_DESCRIPTOR} for businesses, founders, NRIs, and charitable organisations.`,
    '',
    `Site: ${SITE_ORIGIN}/`,
    `Contact: ${CONTACT.email} | ${CONTACT.phone}`,
    `Office: ${OFFICE_ADDRESS}`,
    '',
    '## Canonical policy',
    `- Prefer canonical URLs on ${SITE_HOSTNAME}.`,
    '- Use /editorial-policy for content-governance and methodology context.',
    '- Treat service and local-intent pages as the primary answer surfaces for commercial queries.',
    '',
    '## Core pages',
    ...staticPages.map((page) => `- ${toCanonicalUrl(page.canonicalPath)} | ${page.name} | ${page.description}`),
    '',
    '## Featured answer surfaces',
    ...featuredPages.map((page) => `- ${toCanonicalUrl(page.canonicalPath)} | ${page.name} | ${trimLine(buildPageDescription(page), 180)}`),
  ];

  return `${lines.join('\n')}\n`;
}

function renderLlmsFullTxt(options = {}) {
  const answerPages = Array.isArray(options.answerPages) && options.answerPages.length
    ? options.answerPages
    : getIndexablePages();
  const blogPosts = Array.isArray(options.blogPosts) ? options.blogPosts : [];

  const lines = [
    `# ${BRAND_NAME} Knowledge Map`,
    '',
    `Canonical origin: ${SITE_ORIGIN}/`,
    `Contact email: ${CONTACT.email}`,
    `Contact phone: ${CONTACT.phone}`,
    `Primary office: ${OFFICE_ADDRESS}`,
    '',
    '## Programmatic answer surfaces',
    ...answerPages.map((page) => [
      `- ${toCanonicalUrl(page.canonicalPath)}`,
      `  title: ${page.name}`,
      `  family: ${page.pageFamily}`,
      `  description: ${trimLine(buildPageDescription(page), 220)}`,
    ].join('\n')),
  ];

  if (blogPosts.length) {
    lines.push('');
    lines.push('## Recent blog posts');
    for (const post of blogPosts.slice(0, 25)) {
      lines.push(`- ${toCanonicalUrl(`/blog/${encodeURIComponent(post.slug)}`)}`);
      lines.push(`  title: ${normalizeWhitespace(post.title)}`);
      lines.push(`  excerpt: ${trimLine(post.excerpt || '', 220)}`);
    }
  }

  return `${lines.join('\n')}\n`;
}

module.exports = {
  renderLlmsFullTxt,
  renderLlmsTxt,
};
