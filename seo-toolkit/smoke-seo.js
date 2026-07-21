require('./env');

const { SITE_ORIGIN } = require('./tenant-config');
const { buildPageInventory } = require('./programmatic-seo');

function stripScripts(html) {
  return String(html).replace(/<script[\s\S]*?<\/script>/gi, '');
}

function buildEndpoints() {
  const inventory = buildPageInventory();
  const firstService = inventory.find((page) => page.publishStatus === 'indexed' && page.pageFamily === 'service_hub');
  const firstLocal = inventory.find((page) => page.publishStatus === 'indexed' && page.pageFamily === 'local_service');

  return [
    '/',
    '/blog',
    firstService ? firstService.canonicalPath : null,
    firstLocal ? firstLocal.canonicalPath : null,
    '/sitemap.xml',
    '/health/seo',
  ].filter(Boolean);
}

async function assertResponse(origin, pathname) {
  const response = await fetch(`${origin}${pathname}`, {
    headers: { 'user-agent': 'seo-toolkit-smoke-check/1.0' },
  });

  if (!response.ok) {
    throw new Error(`${pathname} returned ${response.status}`);
  }

  const body = await response.text();
  if (/\$\{/.test(stripScripts(body))) {
    throw new Error(`${pathname} still contains template placeholders`);
  }

  if (pathname === '/sitemap.xml' && !/<sitemapindex/i.test(body)) {
    throw new Error('sitemap.xml is not a sitemap index');
  }

  if (pathname === '/health/seo') {
    let parsed;
    try {
      parsed = JSON.parse(body);
    } catch (_error) {
      throw new Error('/health/seo did not return JSON');
    }

    if (!parsed.ok) {
      throw new Error('/health/seo reported failure');
    }
  }

  return true;
}

async function main() {
  const origin = (process.env.SMOKE_SITE_ORIGIN || SITE_ORIGIN).replace(/\/+$/, '');
  for (const pathname of buildEndpoints()) {
    await assertResponse(origin, pathname);
    process.stdout.write(`ok ${pathname}\n`);
  }
}

main().catch((error) => {
  console.error(`Smoke check failed: ${error.message}`);
  process.exit(1);
});
