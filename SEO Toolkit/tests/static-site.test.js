const test = require('node:test');
const assert = require('node:assert/strict');
const {
  comparePostsByPublishedDateDesc,
  renderProgrammaticPage,
  renderHomepageBlogCards,
  renderBlogPost,
  renderBlogIndex,
} = require('../static-site');
const { BRAND_NAME, PRIMARY_HREFLANG, SITE_ORIGIN } = require('../tenant-config');
const { buildPageInventory } = require('../programmatic-seo');

function escapeRegExp(value = '') {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

test('rendered programmatic page contains canonical SEO primitives', () => {
  const page = buildPageInventory().find((candidate) => candidate.pageFamily === 'service_hub');
  const html = renderProgrammaticPage(page);

  assert.match(html, new RegExp(`<title>.*${escapeRegExp(BRAND_NAME)}<\\/title>`, 'i'));
  assert.match(html, new RegExp(`<link rel="canonical" href="${escapeRegExp(SITE_ORIGIN)}${escapeRegExp(page.canonicalPath)}">`, 'i'));
  assert.match(html, new RegExp(`<h1>${escapeRegExp(page.name).replace(/&/g, '&amp;')}<\\/h1>`, 'i'));
  assert.match(html, /FAQPage/i);
  assert.match(html, /Primary Sources/i);
  assert.match(html, /Was This Helpful\?/i);
  assert.match(html, /editorial policy/i);
  assert.match(html, /google-site-verification/i);
  assert.doesNotMatch(html, /\$\{/);
});

test('homepage blog cards include every published post without a frontend slice', () => {
  const html = renderHomepageBlogCards([
    {
      slug: 'alpha-post',
      title: 'Alpha Post',
      excerpt: 'Alpha excerpt',
      date: '2026-01-10',
    },
    {
      slug: 'beta-post',
      title: 'Beta Post',
      excerpt: 'Beta excerpt',
      date: '2026-01-11',
    },
    {
      slug: 'gamma-post',
      title: 'Gamma Post',
      excerpt: 'Gamma excerpt',
      date: '2026-01-12',
    },
    {
      slug: 'delta-post',
      title: 'Delta Post',
      excerpt: 'Delta excerpt',
      date: '2026-01-13',
    },
  ]);

  assert.match(html, /\/blog\/alpha-post/);
  assert.match(html, /\/blog\/beta-post/);
  assert.match(html, /\/blog\/gamma-post/);
  assert.match(html, /\/blog\/delta-post/);
  assert.equal((html.match(/class="blog-card reveal"/g) || []).length, 4);
});

test('blog post rendering emits article-specific image SEO metadata', async () => {
  const html = await renderBlogPost({
    id: 999,
    slug: 'gst-control-checklist-for-fast-growing-teams',
    title: 'GST Control Checklist for Fast-Growing Teams',
    excerpt: 'A practical GST checklist covering reconciliations, invoice support, and notice-readiness steps for teams scaling filing volume.',
    category: 'gst',
    date: '2026-03-11',
    author: BRAND_NAME,
    image: '',
    content: '<p>Body copy</p>',
  }, []);

  assert.match(html, /generated\/blog\/gst-control-checklist-for-fast-growing-teams\.png/);
  assert.match(html, /generated\/blog\/gst-control-checklist-for-fast-growing-teams\.webp/);
  assert.match(html, /og:image:alt/i);
  assert.match(html, /twitter:image:alt/i);
  assert.match(html, /ImageObject/i);
  assert.match(html, /width="1200"/i);
  assert.match(html, /height="630"/i);
  assert.match(html, /<picture>/i);
  assert.match(html, /Was This Helpful\?/i);
  assert.match(html, /\/api\/pseo\/feedback/i);
});

test('blog post rendering emits license and credit metadata for sourced article images', async () => {
  const html = await renderBlogPost({
    id: 1001,
    slug: 'sourced-tax-planning-checklist',
    title: 'Tax Planning Checklist for Fast-Moving Teams',
    excerpt: 'A checklist for keeping tax documents, invoice evidence, and planning notes ready before filing deadlines stack up.',
    category: 'tax',
    date: '2026-03-12',
    author: BRAND_NAME,
    image: '/assets/seo-toolkit/blog/sourced-tax-planning-checklist.jpg',
    imageMetadata: {
      kind: 'sourced',
      provider: 'rawpixel',
      creator: 'Jane Doe',
      creatorUrl: 'https://example.test/creator',
      license: 'cc0',
      licenseUrl: 'https://creativecommons.org/publicdomain/zero/1.0/',
      acquireLicensePage: 'https://example.test/license-page',
      sourceTitle: 'Tax documents on an office desk',
      alt: 'Tax documents and calculator on an office desk',
      caption: 'Tax documents on an office desk. Jane Doe via rawpixel.',
      width: 1600,
      height: 900,
      socialWidth: 1200,
      socialHeight: 630,
      mimeType: 'image/jpeg',
      socialMimeType: 'image/jpeg',
      webpPublicPath: '/assets/seo-toolkit/blog/sourced-tax-planning-checklist.webp',
      socialPublicPath: '/assets/seo-toolkit/blog/sourced-tax-planning-checklist-social.jpg',
      copyrightNotice: 'Tax documents on an office desk by Jane Doe via rawpixel (CC0)',
    },
    content: '<p>Body copy</p>',
  }, []);

  assert.match(html, /<link rel="license" href="https:\/\/creativecommons\.org\/publicdomain\/zero\/1\.0\/">/i);
  assert.match(html, /creditText/i);
  assert.match(html, /acquireLicensePage/i);
  assert.match(html, /copyrightNotice/i);
  assert.match(html, /Image credit:/i);
  assert.match(html, /sourced-tax-planning-checklist-social\.jpg/i);
  assert.match(html, /Jane Doe/i);
});

test('blog pagination emits canonical prev next and hreflang links', async () => {
  const html = await renderBlogIndex([
    {
      id: 1,
      slug: 'alpha-checklist',
      title: 'Alpha Checklist for Compliance Teams',
      excerpt: 'Alpha excerpt with enough detail to render a realistic archive card for SEO pagination coverage.',
      category: 'compliance',
      date: '2026-03-11',
      author: BRAND_NAME,
      image: '',
      content: '<p>Alpha body</p>',
    },
  ], {
    pageNumber: 2,
    totalPages: 3,
  });

  assert.match(html, new RegExp(`<link rel="canonical" href="${escapeRegExp(SITE_ORIGIN)}\\/blog\\/page\\/2">`, 'i'));
  assert.match(html, new RegExp(`<link rel="prev" href="${escapeRegExp(SITE_ORIGIN)}\\/blog">`, 'i'));
  assert.match(html, new RegExp(`<link rel="next" href="${escapeRegExp(SITE_ORIGIN)}\\/blog\\/page\\/3">`, 'i'));
  assert.match(html, new RegExp(`hreflang="${escapeRegExp(PRIMARY_HREFLANG)}"`, 'i'));
  assert.match(html, /hreflang="x-default"/i);
  assert.match(html, /Blog Archive - Page 2/i);
});

test('blog archive sorting keeps the latest published posts first', () => {
  const posts = [
    { id: 101, slug: 'mid-march', date: new Date('2026-03-11T00:00:00Z') },
    { id: 150, slug: 'latest-b', date: new Date('2026-03-15T00:00:00Z') },
    { id: 149, slug: 'latest-a', date: new Date('2026-03-15T00:00:00Z') },
    { id: 99, slug: 'older', date: new Date('2026-03-10T00:00:00Z') },
  ];

  const sorted = [...posts].sort(comparePostsByPublishedDateDesc);

  assert.deepEqual(
    sorted.map((post) => post.slug),
    ['latest-b', 'latest-a', 'mid-march', 'older']
  );
});

test('generated pages include consent and vitals runtime hooks', () => {
  const page = buildPageInventory().find((candidate) => candidate.pageFamily === 'local_service');
  const html = renderProgrammaticPage(page);

  assert.match(html, /cookieConsentBanner/i);
  assert.match(html, /\/api\/seo\/vitals/i);
  assert.match(html, /navigator\.sendBeacon/i);
  assert.match(html, /Quality gate \d+\/100/i);
});
