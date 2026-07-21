const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const TOOLKIT_ROOT = path.resolve(__dirname);

const PORTABLE_BRAND_ENV = {
  ALLOWED_ORIGIN: 'https://example.test',
  SITE_ORIGIN: 'https://example.test',
  SEO_NGINX_LOG_PATH: '/var/log/nginx/example.access.log',
  SEO_TOOLKIT_PROFILE: 'generic',
  SEO_TOOLKIT_BRAND_NAME: 'Example Advisory',
  SEO_TOOLKIT_BRAND_DESCRIPTOR: 'advisory and compliance services',
  SEO_TOOLKIT_BRAND_FOCUS_AREAS: 'advisory, compliance, finance workflows, and knowledge systems',
  SEO_TOOLKIT_CONTACT_EMAIL: 'hello@example.test',
  SEO_TOOLKIT_CONTACT_PHONE: '+1 555 010 0100',
  SEO_TOOLKIT_OFFICE_ADDRESS_LINE1: '100 Example Street',
  SEO_TOOLKIT_OFFICE_ADDRESS_LINE2: 'Suite 200, Example City, Example State 10001, United States',
  SEO_TOOLKIT_PRIMARY_CITY: 'Example City',
  SEO_TOOLKIT_PRIMARY_LOCATION_SLUG: 'example-city',
  SEO_TOOLKIT_REGION_NAME: 'Example State',
  SEO_TOOLKIT_POSTAL_CODE: '10001',
  SEO_TOOLKIT_COUNTRY_CODE: 'US',
  SEO_TOOLKIT_COUNTRY_NAME: 'United States',
  SEO_TOOLKIT_SERVICE_AREA: 'United States',
  SEO_TOOLKIT_OFFICE_LABEL: 'Example City office',
  SEO_TOOLKIT_EDITORIAL_DESK_LABEL: 'Example Advisory Editorial Desk',
  SEO_TOOLKIT_FOUNDED_YEAR: '2004',
  SEO_TOOLKIT_DOMAIN_REGISTERED_ON: '2024-01-15',
  SEO_TOOLKIT_SERVICE_PREFIX: 'example-toolkit',
  SEO_TOOLKIT_SERVICE_USER: 'deploy',
  SEO_TOOLKIT_SERVICE_GROUP: 'deploy',
};

function run(command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: options.cwd,
    env: options.env,
    encoding: 'utf8',
  });

  if (result.status !== 0) {
    const output = [result.stdout, result.stderr].filter(Boolean).join('\n').trim();
    throw new Error(`${command} ${args.join(' ')} failed:\n${output}`);
  }

  return result.stdout.trim();
}

function shouldCopy(sourcePath) {
  const relativePath = path.relative(TOOLKIT_ROOT, sourcePath);
  if (!relativePath || relativePath.startsWith('..')) {
    return true;
  }

  const segments = relativePath.split(path.sep);
  if (segments.includes('node_modules')) {
    return false;
  }

  if (segments.includes('generated-runtime') || segments.includes('generated-systemd') || segments.includes('site-root')) {
    return false;
  }

  const basename = path.basename(sourcePath);
  if (basename === '.env') {
    return false;
  }

  if (/\.bak-\d+$/i.test(basename)) {
    return false;
  }

  return true;
}

function buildPortableEnv(isolatedToolkitRoot, siteRoot) {
  return {
    ...process.env,
    ...PORTABLE_BRAND_ENV,
    SITE_ROOT: siteRoot,
    SEO_TOOLKIT_IMAGE_STORAGE_ROOT: path.join(siteRoot, 'assets', 'seo-toolkit', 'blog'),
    SEO_TOOLKIT_IMAGE_PUBLIC_BASE: '/assets/seo-toolkit/blog',
    SEO_TOOLKIT_SYSTEMD_OUTPUT_DIR: path.join(isolatedToolkitRoot, 'generated-systemd'),
  };
}

function main() {
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'seo-toolkit-verify-'));
  const isolatedToolkitRoot = path.join(tempRoot, 'SEO Toolkit');
  const siteRoot = path.join(tempRoot, 'site-root');
  const fixturePost = {
    id: 1,
    slug: 'portable-toolkit-checklist',
    title: 'Portable Toolkit Checklist for SEO Delivery',
    seoTitle: 'Portable Toolkit Checklist for SEO Delivery',
    excerpt: 'A portable verification post that proves the toolkit can bootstrap and render a fresh site root without depending on parent folders.',
    category: 'insights',
    date: '2026-03-15',
    author: 'Example Advisory',
    image: '',
    content: '<p>Portable build body copy.</p>',
  };

  try {
    fs.cpSync(TOOLKIT_ROOT, isolatedToolkitRoot, {
      recursive: true,
      filter: shouldCopy,
    });

    const env = buildPortableEnv(isolatedToolkitRoot, siteRoot);

    run('npm', ['ci', '--omit=dev'], {
      cwd: isolatedToolkitRoot,
      env,
    });

    run('npm', ['run', 'bootstrap:portable'], {
      cwd: isolatedToolkitRoot,
      env,
    });

    const buildRunner = [
      `process.env.SITE_ROOT = ${JSON.stringify(siteRoot)};`,
      `const { buildStaticSite } = require(${JSON.stringify(path.join(isolatedToolkitRoot, 'static-site.js'))});`,
      `buildStaticSite([${JSON.stringify(fixturePost)}]).then(() => process.exit(0)).catch((error) => { console.error(error.stack || error.message); process.exit(1); });`,
    ].join('\n');

    run(process.execPath, ['-e', buildRunner], {
      cwd: isolatedToolkitRoot,
      env,
    });

    const homepageHtml = fs.readFileSync(path.join(siteRoot, 'index.html'), 'utf8');
    const servicesHtml = fs.readFileSync(path.join(siteRoot, 'services', 'index.html'), 'utf8');
    const llmsTxt = fs.readFileSync(path.join(siteRoot, 'llms.txt'), 'utf8');
    const systemdUnit = fs.readFileSync(
      path.join(isolatedToolkitRoot, 'generated-systemd', 'example-toolkit-blog-api.service'),
      'utf8'
    );

    assert.equal(fs.existsSync(path.join(siteRoot, 'about', 'index.html')), true);
    assert.equal(fs.existsSync(path.join(siteRoot, 'blog', 'portable-toolkit-checklist', 'index.html')), true);
    assert.equal(fs.existsSync(path.join(siteRoot, 'editorial-policy', 'index.html')), true);
    assert.equal(fs.existsSync(path.join(siteRoot, 'locations', 'index.html')), true);
    assert.equal(fs.existsSync(path.join(siteRoot, 'privacy', 'index.html')), true);
    assert.equal(fs.existsSync(path.join(siteRoot, 'services', 'strategy-advisory', 'index.html')), true);
    assert.equal(fs.existsSync(path.join(isolatedToolkitRoot, 'node_modules', 'sharp')), true);
    assert.match(homepageHtml, /Example Advisory/i);
    assert.match(homepageHtml, /portable-toolkit-checklist/i);
    assert.match(servicesHtml, /Strategy Advisory/i);
    assert.match(llmsTxt, /Example Advisory/i);
    assert.doesNotMatch(homepageHtml, /Thanu Associates/i);
    assert.doesNotMatch(homepageHtml, /\b(?:GST|income tax|chartered accountant)\b/i);
    assert.doesNotMatch(llmsTxt, /Thanu Associates/i);
    assert.match(systemdUnit, new RegExp(`WorkingDirectory=${path.join(isolatedToolkitRoot).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`));
    assert.match(systemdUnit, new RegExp(`Environment=SITE_ROOT=${path.join(siteRoot).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`));
    assert.match(systemdUnit, /ExecStart=\/usr\/bin\/env node server\.js/);

    console.log(JSON.stringify({
      ok: true,
      verifiedFrom: isolatedToolkitRoot,
      siteRoot,
      checks: [
        'isolated copy without node_modules',
        'fresh npm ci in temp workspace',
        'portable bootstrap',
        'generic site render',
        'systemd units rooted in copied toolkit',
        'no tenant leakage in generated pages',
      ],
    }, null, 2));
  } finally {
    fs.rmSync(tempRoot, { recursive: true, force: true });
  }
}

main();
