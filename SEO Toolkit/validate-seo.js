require('./env');

const fs = require('fs');
const path = require('path');
const { renderBlogIndex, renderBlogPost, renderProgrammaticPage } = require('./static-site');
const { buildPageInventory } = require('./programmatic-seo');
const {
  assessTitleQuality,
  assessDescriptionQuality,
  normalizeWhitespace,
} = require('./shared/seo-title-policy');
const { BRAND_LOGO_PATH, BRAND_NAME, BRAND_FOCUS_AREAS, PRIMARY_HREFLANG, SITE_ORIGIN } = require('./tenant-config');
const { ensureSiteRootScaffold } = require('./site-scaffold');
const { SITE_ROOT } = require('./toolkit-paths');
const BLOG_DIR = path.join(SITE_ROOT, 'blog');
const GOOGLE_SITE_VERIFICATION = String(process.env.GOOGLE_SITE_VERIFICATION || '').trim();
const BING_SITE_VERIFICATION = String(process.env.BING_SITE_VERIFICATION || '').trim();
const GOOGLE_VERIFICATION_FILE = String(process.env.GOOGLE_VERIFICATION_FILE || '').trim();
const BING_VERIFICATION_FILE = String(process.env.BING_VERIFICATION_FILE || '').trim();

function decodeHtmlEntities(value = '') {
  return String(value)
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

function readIfExists(filePath) {
  if (!fs.existsSync(filePath)) {
    return null;
  }

  return fs.readFileSync(filePath, 'utf8');
}

function extractFirstMatch(html, pattern) {
  const match = String(html).match(pattern);
  return match ? normalizeWhitespace(decodeHtmlEntities(match[1])) : '';
}

function extractAllMatches(html, pattern) {
  const matches = [];
  for (const match of String(html).matchAll(pattern)) {
    matches.push(normalizeWhitespace(decodeHtmlEntities(match[1])));
  }
  return matches;
}

function extractTitle(html) {
  return extractFirstMatch(html, /<title>([\s\S]*?)<\/title>/i);
}

function extractCanonical(html) {
  return extractFirstMatch(html, /<link[^>]+rel=["']canonical["'][^>]+href=["']([^"']+)["']/i);
}

function extractMetaContent(html, attrName, attrValue) {
  const metaTags = String(html).match(/<meta\b[^>]*>/gi) || [];
  const readAttribute = (tag, name) => {
    const pattern = new RegExp(`\\b${name}\\s*=\\s*(["'])([\\s\\S]*?)\\1`, 'i');
    const match = tag.match(pattern);
    return match ? normalizeWhitespace(decodeHtmlEntities(match[2])) : '';
  };

  const matchingTag = metaTags.find(
    (tag) => readAttribute(tag, attrName).toLowerCase() === String(attrValue).toLowerCase()
  );
  return matchingTag ? readAttribute(matchingTag, 'content') : '';
}

function extractH1Values(html) {
  return extractAllMatches(html, /<h1\b[^>]*>([\s\S]*?)<\/h1>/gi);
}

function extractHreflangValues(html) {
  const values = [];
  for (const match of String(html).matchAll(/<link[^>]+rel=["']alternate["'][^>]+hreflang=["']([^"']+)["'][^>]+href=["']([^"']+)["']/gi)) {
    values.push({ hreflang: normalizeWhitespace(match[1]), href: normalizeWhitespace(match[2]) });
  }
  return values;
}

function countTag(html, pattern) {
  const matches = String(html).match(pattern);
  return matches ? matches.length : 0;
}

function stripScriptBlocks(html) {
  return String(html).replace(/<script[\s\S]*?<\/script>/gi, '');
}

function assert(condition, message) {
  if (!condition) {
    throw new Error(message);
  }
}

function validateCanonicalUrl(label, canonical, expectedCanonical) {
  assert(canonical, `${label}: missing canonical URL`);
  assert(/^https:\/\//i.test(canonical), `${label}: canonical must be absolute HTTPS`);
  assert(canonical === expectedCanonical, `${label}: canonical mismatch`);
}

function validatePage(definition, registries) {
  const {
    label,
    html,
    titleMin,
    titleMax,
    descriptionMin,
    descriptionMax,
    canonical,
    mustBeNoindex,
    isCanonicalPage,
    requireSingleH1,
  } = definition;
  const { titleRegistry, h1Registry } = registries;
  const title = extractTitle(html);
  const metaDescription = extractMetaContent(html, 'name', 'description');
  const resolvedCanonical = extractCanonical(html);
  const titleAssessment = assessTitleQuality(title, {
    minLength: titleMin,
    maxLength: titleMax,
    requireBrand: true,
  });
  const descriptionAssessment = assessDescriptionQuality(metaDescription, {
    minLength: descriptionMin,
    maxLength: descriptionMax,
  });
  const h1Values = extractH1Values(html);
  const hreflangValues = extractHreflangValues(html);

  assert(!stripScriptBlocks(html).includes('${'), `${label}: template placeholder leaked into rendered HTML`);
  assert(countTag(html, /<title>/gi) === 1, `${label}: expected exactly one <title> tag`);
  assert(countTag(html, /<link[^>]+rel=["']canonical["']/gi) === 1, `${label}: expected exactly one canonical link`);
  assert(titleAssessment.ok, `${label}: ${titleAssessment.issues.join('; ')}`);
  assert(descriptionAssessment.ok, `${label}: ${descriptionAssessment.issues.join('; ')}`);
  validateCanonicalUrl(label, resolvedCanonical, canonical);

  const robots = extractMetaContent(html, 'name', 'robots').toLowerCase();
  if (mustBeNoindex) {
    assert(robots.includes('noindex'), `${label}: helper page should be noindex`);
  } else if (robots) {
    assert(!robots.includes('noindex'), `${label}: canonical page should not be noindex`);
  }

  const ogTitle = extractMetaContent(html, 'property', 'og:title');
  if (ogTitle) {
    assert(ogTitle === title, `${label}: og:title must match <title>`);
  }

  const twitterTitle = extractMetaContent(html, 'name', 'twitter:title');
  if (twitterTitle) {
    assert(twitterTitle === title, `${label}: twitter:title must match <title>`);
  }

  const ogDescription = extractMetaContent(html, 'property', 'og:description');
  if (ogDescription) {
    assert(ogDescription === metaDescription, `${label}: og:description must match meta description`);
  }

  const twitterDescription = extractMetaContent(html, 'name', 'twitter:description');
  if (twitterDescription) {
    assert(twitterDescription === metaDescription, `${label}: twitter:description must match meta description`);
  }

  const ogUrl = extractMetaContent(html, 'property', 'og:url');
  if (ogUrl) {
    assert(ogUrl === canonical, `${label}: og:url must match canonical`);
  }

  const ogImage = extractMetaContent(html, 'property', 'og:image');
  if (ogImage) {
    assert(/^https:\/\//i.test(ogImage), `${label}: og:image must be absolute HTTPS`);
    assert(!/^data:/i.test(ogImage), `${label}: og:image cannot be a data URI`);
  }

  const ogImageAlt = extractMetaContent(html, 'property', 'og:image:alt');
  if (ogImage) {
    assert(Boolean(ogImageAlt), `${label}: og:image:alt is required when og:image is present`);
  }

  const twitterImage = extractMetaContent(html, 'name', 'twitter:image');
  if (twitterImage) {
    assert(/^https:\/\//i.test(twitterImage), `${label}: twitter:image must be absolute HTTPS`);
    assert(!/^data:/i.test(twitterImage), `${label}: twitter:image cannot be a data URI`);
  }

  const twitterImageAlt = extractMetaContent(html, 'name', 'twitter:image:alt');
  if (twitterImage) {
    assert(Boolean(twitterImageAlt), `${label}: twitter:image:alt is required when twitter:image is present`);
  }

  if (requireSingleH1) {
    assert(h1Values.length === 1, `${label}: expected exactly one <h1>`);
    assert(Boolean(h1Values[0]), `${label}: H1 cannot be empty`);
  }

  if (isCanonicalPage) {
    assert(hreflangValues.length >= 2, `${label}: expected hreflang alternates`);
    assert(hreflangValues.some((entry) => entry.hreflang === PRIMARY_HREFLANG && entry.href === canonical), `${label}: missing ${PRIMARY_HREFLANG} hreflang self-reference`);
    assert(hreflangValues.some((entry) => entry.hreflang === 'x-default' && entry.href === canonical), `${label}: missing x-default hreflang`);
    const titleKey = title.toLowerCase();
    const existingTitle = titleRegistry.get(titleKey);
    assert(!existingTitle, `${label}: duplicate canonical title already used by ${existingTitle}`);
    titleRegistry.set(titleKey, label);

    if (requireSingleH1) {
      const h1Key = h1Values[0].toLowerCase();
      const existingH1 = h1Registry.get(h1Key);
      assert(!existingH1, `${label}: duplicate canonical H1 already used by ${existingH1}`);
      h1Registry.set(h1Key, label);
    }
  }
}

function getArticleHtmlSet() {
  if (!fs.existsSync(BLOG_DIR)) {
    return [];
  }

  return fs.readdirSync(BLOG_DIR, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => ({
      slug: entry.name,
      html: readIfExists(path.join(BLOG_DIR, entry.name, 'index.html')),
    }))
    .filter((entry) => entry.html);
}

function validateSitemaps() {
  const sitemapIndex = readIfExists(path.join(SITE_ROOT, 'sitemap.xml'));
  assert(sitemapIndex, 'sitemap.xml is missing');
  assert(/<sitemapindex/i.test(sitemapIndex), 'sitemap.xml must be a sitemap index');
  assert(readIfExists(path.join(SITE_ROOT, 'sitemap.xml.gz')), 'sitemap.xml.gz is missing');
  ['services.xml', 'service-variants.xml', 'locations.xml', 'blog.xml', 'institutional.xml'].forEach((name) => {
    const xml = readIfExists(path.join(SITE_ROOT, 'sitemaps', name));
    assert(xml, `missing child sitemap ${name}`);
    assert(/<urlset/i.test(xml), `${name}: expected <urlset>`);
    assert(readIfExists(path.join(SITE_ROOT, 'sitemaps', `${name}.gz`)), `missing compressed child sitemap ${name}.gz`);
  });
}

function validateVerificationState(homepageHtml) {
  if (GOOGLE_SITE_VERIFICATION) {
    assert(
      extractMetaContent(homepageHtml, 'name', 'google-site-verification') === GOOGLE_SITE_VERIFICATION,
      'homepage: missing or incorrect Google verification meta tag'
    );
  }

  if (BING_SITE_VERIFICATION) {
    assert(
      extractMetaContent(homepageHtml, 'name', 'msvalidate.01') === BING_SITE_VERIFICATION,
      'homepage: missing or incorrect Bing verification meta tag'
    );
  }

  for (const source of [GOOGLE_VERIFICATION_FILE, BING_VERIFICATION_FILE]) {
    if (!source) {
      continue;
    }

    const expectedPath = path.join(SITE_ROOT, path.basename(path.resolve(source)));
    assert(fs.existsSync(expectedPath), `verification file missing from site root: ${path.basename(expectedPath)}`);
  }
}

async function validateSiteSeo() {
  ensureSiteRootScaffold();
  const registries = {
    titleRegistry: new Map(),
    h1Registry: new Map(),
  };
  const homepageHtml = fs.readFileSync(path.join(SITE_ROOT, 'index.html'), 'utf8');
  const privacyHtml = fs.readFileSync(path.join(SITE_ROOT, 'privacy', 'index.html'), 'utf8');
  const aboutHtml = fs.readFileSync(path.join(SITE_ROOT, 'about', 'index.html'), 'utf8');
  const editorialPolicyHtml = fs.readFileSync(path.join(SITE_ROOT, 'editorial-policy', 'index.html'), 'utf8');
  const blogHelperHtml = fs.readFileSync(path.join(SITE_ROOT, 'blog.html'), 'utf8');
  const blogPostHelperHtml = fs.readFileSync(path.join(SITE_ROOT, 'blog-post.html'), 'utf8');
  const privacyHelperHtml = fs.readFileSync(path.join(SITE_ROOT, 'privacy-policy.html'), 'utf8');
  const servicesIndexHtml = fs.readFileSync(path.join(SITE_ROOT, 'services', 'index.html'), 'utf8');
  const locationsIndexHtml = fs.readFileSync(path.join(SITE_ROOT, 'locations', 'index.html'), 'utf8');
  const blogIndexHtml = readIfExists(path.join(BLOG_DIR, 'index.html')) || await renderBlogIndex([]);
  const paginatedBlogPages = fs.existsSync(path.join(BLOG_DIR, 'page'))
    ? fs.readdirSync(path.join(BLOG_DIR, 'page'), { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => ({
        pageNumber: Number(entry.name),
        html: readIfExists(path.join(BLOG_DIR, 'page', entry.name, 'index.html')),
      }))
      .filter((entry) => entry.html)
    : [];
  const articlePages = getArticleHtmlSet();
  const indexableProgrammaticPages = buildPageInventory().filter((page) => page.publishStatus === 'indexed');

  validatePage({
    label: 'Homepage',
    html: homepageHtml,
    titleMin: 35,
    titleMax: 66,
    descriptionMin: 110,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/`,
    mustBeNoindex: false,
    isCanonicalPage: true,
    requireSingleH1: true,
  }, registries);
  validateVerificationState(homepageHtml);

  validatePage({
    label: 'About page',
    html: aboutHtml,
    titleMin: 30,
    titleMax: 66,
    descriptionMin: 100,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/about`,
    mustBeNoindex: false,
    isCanonicalPage: true,
    requireSingleH1: true,
  }, registries);

  validatePage({
    label: 'Editorial policy page',
    html: editorialPolicyHtml,
    titleMin: 30,
    titleMax: 66,
    descriptionMin: 100,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/editorial-policy`,
    mustBeNoindex: false,
    isCanonicalPage: true,
    requireSingleH1: true,
  }, registries);

  validatePage({
    label: 'Privacy page',
    html: privacyHtml,
    titleMin: 30,
    titleMax: 66,
    descriptionMin: 90,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/privacy`,
    mustBeNoindex: false,
    isCanonicalPage: true,
    requireSingleH1: true,
  }, registries);

  validatePage({
    label: 'Services index',
    html: servicesIndexHtml,
    titleMin: 35,
    titleMax: 66,
    descriptionMin: 100,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/services`,
    mustBeNoindex: false,
    isCanonicalPage: true,
    requireSingleH1: true,
  }, registries);

  validatePage({
    label: 'Locations index',
    html: locationsIndexHtml,
    titleMin: 35,
    titleMax: 66,
    descriptionMin: 100,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/locations`,
    mustBeNoindex: false,
    isCanonicalPage: true,
    requireSingleH1: true,
  }, registries);

  validatePage({
    label: 'Blog archive',
    html: blogIndexHtml,
    titleMin: 35,
    titleMax: 66,
    descriptionMin: 100,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/blog`,
    mustBeNoindex: false,
    isCanonicalPage: true,
    requireSingleH1: true,
  }, registries);

  for (const paginatedPage of paginatedBlogPages) {
    validatePage({
      label: `Blog archive page ${paginatedPage.pageNumber}`,
      html: paginatedPage.html,
      titleMin: 35,
      titleMax: 66,
      descriptionMin: 100,
      descriptionMax: 170,
      canonical: `${SITE_ORIGIN}/blog/page/${paginatedPage.pageNumber}`,
      mustBeNoindex: false,
      isCanonicalPage: true,
      requireSingleH1: true,
    }, registries);
  }

  for (const page of indexableProgrammaticPages) {
    const pageHtml = readIfExists(path.join(SITE_ROOT, page.canonicalPath, 'index.html')) || renderProgrammaticPage(page);
    validatePage({
      label: `Programmatic ${page.canonicalPath}`,
      html: pageHtml,
      titleMin: 35,
      titleMax: 66,
      descriptionMin: 100,
      descriptionMax: 170,
      canonical: `${SITE_ORIGIN}${page.canonicalPath}`,
      mustBeNoindex: false,
      isCanonicalPage: true,
      requireSingleH1: true,
    }, registries);
  }

  if (articlePages.length === 0) {
    const samplePostHtml = await renderBlogPost({
      title: 'Operational Readiness Checklist for Growing Teams',
      excerpt: `A practical readiness checklist covering the working files, review notes, and control points teams should keep visible while improving ${BRAND_FOCUS_AREAS}.`,
      category: 'insights',
      date: '2026-03-10',
      author: BRAND_NAME,
      image: BRAND_LOGO_PATH,
      content: '<p>Sample article body for SEO validation.</p>',
      slug: 'operational-readiness-checklist-for-growing-teams',
    }, []);

    validatePage({
      label: 'Blog article template',
      html: samplePostHtml,
      titleMin: 35,
      titleMax: 66,
      descriptionMin: 110,
      descriptionMax: 170,
      canonical: `${SITE_ORIGIN}/blog/operational-readiness-checklist-for-growing-teams`,
      mustBeNoindex: false,
      isCanonicalPage: true,
      requireSingleH1: true,
    }, registries);
  } else {
    for (const article of articlePages) {
      validatePage({
        label: `Blog article /blog/${article.slug}`,
        html: article.html,
        titleMin: 35,
        titleMax: 66,
        descriptionMin: 110,
        descriptionMax: 170,
        canonical: `${SITE_ORIGIN}/blog/${article.slug}`,
        mustBeNoindex: false,
        isCanonicalPage: true,
        requireSingleH1: true,
      }, registries);
    }
  }

  validatePage({
    label: 'Legacy blog helper',
    html: blogHelperHtml,
    titleMin: 20,
    titleMax: 66,
    descriptionMin: 70,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/blog`,
    mustBeNoindex: true,
    isCanonicalPage: false,
    requireSingleH1: false,
  }, registries);

  validatePage({
    label: 'Legacy blog post helper',
    html: blogPostHelperHtml,
    titleMin: 20,
    titleMax: 66,
    descriptionMin: 70,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/blog`,
    mustBeNoindex: true,
    isCanonicalPage: false,
    requireSingleH1: false,
  }, registries);

  validatePage({
    label: 'Legacy privacy helper',
    html: privacyHelperHtml,
    titleMin: 20,
    titleMax: 66,
    descriptionMin: 70,
    descriptionMax: 170,
    canonical: `${SITE_ORIGIN}/privacy`,
    mustBeNoindex: true,
    isCanonicalPage: false,
    requireSingleH1: false,
  }, registries);

  validateSitemaps();

  return {
    ok: true,
    checkedCanonicalTitles: registries.titleRegistry.size,
    checkedCanonicalHeadings: registries.h1Registry.size,
  };
}

if (require.main === module) {
  validateSiteSeo()
    .then((result) => {
      console.log(`SEO validation passed. Canonical titles checked: ${result.checkedCanonicalTitles}. Canonical headings checked: ${result.checkedCanonicalHeadings}.`);
    })
    .catch((error) => {
      console.error(`SEO validation failed: ${error.message}`);
      process.exit(1);
    });
}

module.exports = {
  validateSiteSeo,
};
