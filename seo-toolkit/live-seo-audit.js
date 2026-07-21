require('./env');

const { SITE_ORIGIN } = require('./tenant-config');
const { buildPageInventory } = require('./programmatic-seo');

const ORIGIN = (process.env.SMOKE_SITE_ORIGIN || SITE_ORIGIN).replace(/\/+$/, '');
const USER_AGENT = 'seo-toolkit-live-audit/1.0';

function buildPageChecks() {
  const inventory = buildPageInventory();
  const firstService = inventory.find((page) => page.publishStatus === 'indexed' && page.pageFamily === 'service_hub');
  const firstLocal = inventory.find((page) => page.publishStatus === 'indexed' && page.pageFamily === 'local_service');

  return [
    { key: 'homepage', path: '/', expectedCanonical: `${ORIGIN}/` },
    { key: 'about', path: '/about', expectedCanonical: `${ORIGIN}/about` },
    { key: 'editorial_policy', path: '/editorial-policy', expectedCanonical: `${ORIGIN}/editorial-policy` },
    { key: 'blog_archive', path: '/blog', expectedCanonical: `${ORIGIN}/blog` },
    firstService ? { key: 'service_hub', path: firstService.canonicalPath, expectedCanonical: `${ORIGIN}${firstService.canonicalPath}` } : null,
    firstLocal ? { key: 'local_page', path: firstLocal.canonicalPath, expectedCanonical: `${ORIGIN}${firstLocal.canonicalPath}` } : null,
  ].filter(Boolean);
}

const CHILD_SITEMAPS = [
  '/sitemaps/services.xml',
  '/sitemaps/service-variants.xml',
  '/sitemaps/locations.xml',
  '/sitemaps/blog.xml',
  '/sitemaps/institutional.xml',
];

function extractFirst(html, pattern) {
  const match = String(html).match(pattern);
  return match ? match[1] : '';
}

function countMatches(html, pattern) {
  const matches = String(html).match(pattern);
  return matches ? matches.length : 0;
}

function stripScripts(html) {
  return String(html).replace(/<script[\s\S]*?<\/script>/gi, '');
}

function normalizeWhitespace(value) {
  return String(value || '').replace(/\s+/g, ' ').trim();
}

function decodeHtml(value) {
  return String(value)
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

async function fetchText(pathname) {
  const response = await fetch(`${ORIGIN}${pathname}`, {
    headers: { 'user-agent': USER_AGENT },
    redirect: 'follow',
  });
  const body = await response.text();
  return { response, body };
}

async function auditPage(definition) {
  const { response, body } = await fetchText(definition.path);
  const cleanBody = stripScripts(body);
  const title = normalizeWhitespace(decodeHtml(extractFirst(body, /<title>([\s\S]*?)<\/title>/i)));
  const canonical = normalizeWhitespace(decodeHtml(extractFirst(body, /<link[^>]+rel=["']canonical["'][^>]+href=["']([^"']+)["']/i)));
  const robots = normalizeWhitespace(decodeHtml(extractFirst(body, /<meta[^>]+name=["']robots["'][^>]+content=["']([^"']*)["']/i))).toLowerCase();
  const h1Count = countMatches(body, /<h1\b[^>]*>/gi);
  const placeholderLeak = /\$\{/.test(cleanBody);

  return {
    statusOk: response.ok,
    statusCode: response.status,
    title,
    canonical,
    canonicalOk: canonical === definition.expectedCanonical,
    noindexLeak: robots.includes('noindex'),
    h1Count,
    singleH1Ok: h1Count === 1,
    placeholderLeak,
  };
}

async function auditHealth() {
  const { response, body } = await fetchText('/health/seo');
  let parsed = null;
  try {
    parsed = JSON.parse(body);
  } catch (_error) {
    parsed = null;
  }

  return {
    statusOk: response.ok,
    statusCode: response.status,
    jsonOk: Boolean(parsed),
    okFlag: Boolean(parsed && parsed.ok === true),
    payload: parsed,
  };
}

async function auditSitemaps() {
  const sitemapIndex = await fetchText('/sitemap.xml');
  const indexBody = sitemapIndex.body;
  const indexOk = sitemapIndex.response.ok && /<sitemapindex/i.test(indexBody);

  const childResults = [];
  for (const pathname of CHILD_SITEMAPS) {
    const result = await fetchText(pathname);
    childResults.push({
      path: pathname,
      statusOk: result.response.ok,
      statusCode: result.response.status,
      xmlOk: /<urlset/i.test(result.body),
    });
  }

  return {
    indexStatusOk: sitemapIndex.response.ok,
    indexStatusCode: sitemapIndex.response.status,
    indexStructureOk: indexOk,
    children: childResults,
  };
}

function buildChecks(pageResults, sitemapResult, healthResult) {
  const checks = [];

  for (const [key, result] of Object.entries(pageResults)) {
    checks.push({ id: `${key}:status`, label: `${key} returns 200`, pass: result.statusOk, detail: `status=${result.statusCode}` });
    checks.push({ id: `${key}:canonical`, label: `${key} canonical is self-referential`, pass: result.statusOk && result.canonicalOk, detail: result.canonical || '(missing)' });
    checks.push({ id: `${key}:robots`, label: `${key} is indexable`, pass: result.statusOk && !result.noindexLeak, detail: result.noindexLeak ? 'noindex present' : 'indexable' });
    checks.push({ id: `${key}:h1`, label: `${key} has one H1`, pass: result.statusOk && result.singleH1Ok, detail: `h1_count=${result.h1Count}` });
    checks.push({ id: `${key}:placeholders`, label: `${key} has no template placeholders`, pass: result.statusOk && !result.placeholderLeak, detail: result.placeholderLeak ? 'placeholder detected' : 'clean' });
  }

  checks.push({ id: 'sitemap:index:status', label: 'sitemap.xml returns 200', pass: sitemapResult.indexStatusOk, detail: `status=${sitemapResult.indexStatusCode}` });
  checks.push({ id: 'sitemap:index:structure', label: 'sitemap.xml is a sitemap index', pass: sitemapResult.indexStructureOk, detail: sitemapResult.indexStructureOk ? 'sitemapindex' : 'invalid or missing' });
  for (const child of sitemapResult.children) {
    checks.push({ id: `${child.path}:status`, label: `${child.path} returns 200`, pass: child.statusOk, detail: `status=${child.statusCode}` });
    checks.push({ id: `${child.path}:xml`, label: `${child.path} is a urlset`, pass: child.xmlOk, detail: child.xmlOk ? 'urlset' : 'invalid or missing' });
  }

  checks.push({ id: 'health:status', label: '/health/seo returns 200', pass: healthResult.statusOk, detail: `status=${healthResult.statusCode}` });
  checks.push({ id: 'health:json', label: '/health/seo returns JSON', pass: healthResult.jsonOk, detail: healthResult.jsonOk ? 'json' : 'not json' });
  checks.push({ id: 'health:ok', label: '/health/seo reports ok=true', pass: healthResult.okFlag, detail: healthResult.jsonOk ? `ok=${healthResult.payload.ok}` : 'n/a' });

  return checks;
}

function summarize(checks) {
  const passed = checks.filter((check) => check.pass).length;
  const total = checks.length;
  const score = Math.round((passed / total) * 100);
  return { passed, total, score };
}

async function main() {
  const pageResults = {};
  for (const page of buildPageChecks()) {
    pageResults[page.key] = await auditPage(page);
  }

  const sitemapResult = await auditSitemaps();
  const healthResult = await auditHealth();
  const checks = buildChecks(pageResults, sitemapResult, healthResult);
  const summary = summarize(checks);

  const failed = checks.filter((check) => !check.pass);

  console.log(JSON.stringify({ origin: ORIGIN, summary, checks, pageResults, sitemapResult, healthResult }, null, 2));

  if (failed.length > 0) {
    process.exitCode = 1;
  }
}

main().catch((error) => {
  console.error(JSON.stringify({ origin: ORIGIN, fatal: error.message }, null, 2));
  process.exit(1);
});
