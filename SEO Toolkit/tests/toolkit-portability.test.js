const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');

const { renderSystemdUnits } = require('../systemd-unit-renderer');
const { buildAllowedOrigins } = require('../security');

const TOOLKIT_ROOT = path.resolve(__dirname, '..');

test('portable scaffold can build a fresh site root from an isolated toolkit copy', () => {
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'seo-toolkit-portable-'));
  const isolatedToolkitRoot = path.join(tempRoot, 'SEO Toolkit');
  const siteRoot = path.join(tempRoot, 'site-root');
  const fixturePost = {
    id: 1,
    slug: 'portable-toolkit-checklist',
    title: 'Portable Toolkit Checklist for SEO Delivery',
    seoTitle: 'Portable Toolkit Checklist for SEO Delivery',
    excerpt: 'A portable verification post that proves the toolkit can scaffold and render a fresh site root without depending on parent folders.',
    category: 'insights',
    date: '2026-03-15',
    author: 'Example Advisory',
    image: '',
    content: '<p>Portable build body copy.</p>',
  };

  fs.cpSync(TOOLKIT_ROOT, isolatedToolkitRoot, {
    recursive: true,
    filter: (sourcePath) => !/[/\\](generated-runtime|generated-systemd|site-root|\.env)$/i.test(sourcePath),
  });

  const runner = [
    `process.env.SITE_ROOT = ${JSON.stringify(siteRoot)};`,
    `process.env.SITE_ORIGIN = 'https://example.test';`,
    `process.env.SEO_TOOLKIT_BRAND_NAME = 'Example Advisory';`,
    `process.env.SEO_TOOLKIT_BRAND_DESCRIPTOR = 'advisory and compliance services';`,
    `process.env.SEO_TOOLKIT_BRAND_FOCUS_AREAS = 'advisory, compliance, and accounting workflows';`,
    `process.env.SEO_TOOLKIT_CONTACT_EMAIL = 'hello@example.test';`,
    `process.env.SEO_TOOLKIT_CONTACT_PHONE = '+1 555 010 0100';`,
    `process.env.SEO_TOOLKIT_OFFICE_ADDRESS_LINE1 = '100 Example Street';`,
    `process.env.SEO_TOOLKIT_OFFICE_ADDRESS_LINE2 = 'Suite 200, Example City, Example State 10001, United States';`,
    `process.env.SEO_TOOLKIT_PRIMARY_CITY = 'Example City';`,
    `process.env.SEO_TOOLKIT_PRIMARY_LOCATION_SLUG = 'example-city';`,
    `process.env.SEO_TOOLKIT_REGION_NAME = 'Example State';`,
    `process.env.SEO_TOOLKIT_POSTAL_CODE = '10001';`,
    `process.env.SEO_TOOLKIT_COUNTRY_CODE = 'US';`,
    `process.env.SEO_TOOLKIT_COUNTRY_NAME = 'United States';`,
    `process.env.SEO_TOOLKIT_SERVICE_AREA = 'United States';`,
    `process.env.SEO_TOOLKIT_OFFICE_LABEL = 'Example City office';`,
    `process.env.SEO_TOOLKIT_EDITORIAL_DESK_LABEL = 'Example Advisory Editorial Desk';`,
    `process.env.SEO_TOOLKIT_FOUNDED_YEAR = '2004';`,
    `process.env.SEO_TOOLKIT_DOMAIN_REGISTERED_ON = '2024-01-15';`,
    `process.env.SEO_TOOLKIT_IMAGE_STORAGE_ROOT = ${JSON.stringify(path.join(siteRoot, 'assets', 'seo-toolkit', 'blog'))};`,
    `process.env.SEO_TOOLKIT_IMAGE_PUBLIC_BASE = '/assets/seo-toolkit/blog';`,
    `const { buildStaticSite } = require(${JSON.stringify(path.join(isolatedToolkitRoot, 'static-site.js'))});`,
    `buildStaticSite([${JSON.stringify(fixturePost)}]).then(() => process.exit(0)).catch((error) => { console.error(error.stack || error.message); process.exit(1); });`,
  ].join('\n');

  const result = spawnSync(process.execPath, ['-e', runner], {
    cwd: isolatedToolkitRoot,
    encoding: 'utf8',
    env: {
      ...process.env,
      SEO_TOOLKIT_PROFILE: '',
    },
  });

  assert.equal(result.status, 0, result.stderr || result.stdout);
  assert.equal(fs.existsSync(path.join(siteRoot, 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'privacy', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'about', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'editorial-policy', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'services', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'locations', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'blog', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'blog', fixturePost.slug, 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'services', 'strategy-advisory', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'locations', 'example-city', 'business-strategy-consultant', 'index.html')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'sitemap.xml')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'llms.txt')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'llms-full.txt')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'sitemaps', 'blog.xml')), true);
  assert.equal(fs.existsSync(path.join(siteRoot, 'services', 'income-tax-advisory')), false);
  assert.equal(fs.existsSync(path.join(siteRoot, 'locations', 'example-city', 'chartered-accountant')), false);

  const homepageHtml = fs.readFileSync(path.join(siteRoot, 'index.html'), 'utf8');
  const archiveHtml = fs.readFileSync(path.join(siteRoot, 'blog', 'index.html'), 'utf8');
  const llmsTxt = fs.readFileSync(path.join(siteRoot, 'llms.txt'), 'utf8');
  const locationHtml = fs.readFileSync(path.join(siteRoot, 'locations', 'index.html'), 'utf8');
  const servicesIndexHtml = fs.readFileSync(path.join(siteRoot, 'services', 'index.html'), 'utf8');
  const sharedTitlePolicyJs = fs.readFileSync(path.join(siteRoot, 'shared', 'seo-title-policy.js'), 'utf8');
  const legacyTenantTerms = /\b(?:income tax|gst|chartered accountant)\b/i;
  assert.match(homepageHtml, /portable-toolkit-checklist/i);
  assert.match(archiveHtml, /Portable Toolkit Checklist for SEO Delivery/i);
  assert.match(homepageHtml, /Example Advisory/i);
  assert.match(locationHtml, /Example City/i);
  assert.match(servicesIndexHtml, /Strategy Advisory/i);
  assert.match(llmsTxt, /Example Advisory/i);
  assert.match(llmsTxt, /editorial-policy/i);
  assert.match(llmsTxt, /services/i);
  assert.doesNotMatch(homepageHtml, /Thanu Associates/i);
  assert.doesNotMatch(llmsTxt, /Thanu Associates/i);
  assert.doesNotMatch(sharedTitlePolicyJs, /Thanu Associates/i);
  assert.doesNotMatch(homepageHtml, legacyTenantTerms);
  assert.doesNotMatch(servicesIndexHtml, legacyTenantTerms);
  assert.doesNotMatch(sharedTitlePolicyJs, legacyTenantTerms);

  fs.rmSync(tempRoot, { recursive: true, force: true });
});

test('systemd renderer emits portable units rooted in the toolkit folder', () => {
  const units = renderSystemdUnits({
    nginxLogPath: '/var/log/nginx/example.access.log',
    serviceGroup: 'deploy',
    servicePrefix: 'example',
    serviceUser: 'deploy',
    siteRoot: '/srv/www/example-site',
    toolkitRoot: '/opt/example/SEO Toolkit',
  });

  assert.match(units['example-blog-api.service'], /WorkingDirectory=\/opt\/example\/SEO Toolkit/);
  assert.match(units['example-blog-api.service'], /Environment="SITE_ROOT=\/srv\/www\/example-site"/);
  assert.match(units['example-blog-api.service'], /ExecStart=\/usr\/bin\/env node server\.js/);
  assert.match(units['example-auto-article-generator.service'], /ExecStart=\/usr\/bin\/env bash run-auto-article-generator\.sh/);
  assert.match(units['example-seo-maintenance.service'], /ReadWritePaths=\/opt\/example\/SEO\\ Toolkit \/srv\/www\/example-site \/var\/log\/nginx/);
  assert.match(units['example-search-console-sync.timer'], /OnCalendar=\*-\*-\* 03:20:00 UTC/);
});

test('cors defaults follow SITE_ORIGIN when ALLOWED_ORIGIN is not provided', () => {
  const originalAllowedOrigin = process.env.ALLOWED_ORIGIN;
  const originalSiteOrigin = process.env.SITE_ORIGIN;

  delete process.env.ALLOWED_ORIGIN;
  process.env.SITE_ORIGIN = 'https://www.example.com/path';

  try {
    const origins = buildAllowedOrigins();
    assert.deepEqual(origins, ['https://www.example.com', 'https://example.com']);
  } finally {
    if (originalAllowedOrigin === undefined) {
      delete process.env.ALLOWED_ORIGIN;
    } else {
      process.env.ALLOWED_ORIGIN = originalAllowedOrigin;
    }

    if (originalSiteOrigin === undefined) {
      delete process.env.SITE_ORIGIN;
    } else {
      process.env.SITE_ORIGIN = originalSiteOrigin;
    }
  }
});
