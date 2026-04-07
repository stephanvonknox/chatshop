require('./env');
const { getAccessToken } = require('./google-search-console');
const { SEARCH_CONSOLE_SITE_URL, SITE_ORIGIN } = require('./tenant-config');

const SITEMAP_URL = `${SITE_ORIGIN}/sitemap.xml`;

async function pingBing() {
  const response = await fetch(`https://www.bing.com/ping?sitemap=${encodeURIComponent(SITEMAP_URL)}`);
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Bing sitemap ping failed: ${body}`);
  }
}

async function submitGoogleSitemap() {
  const clientEmail = process.env.GSC_CLIENT_EMAIL;
  const privateKey = (process.env.GSC_PRIVATE_KEY || '').replace(/\\n/g, '\n');
  if (!clientEmail || !privateKey) {
    return { skipped: true, reason: 'Missing Google Search Console credentials' };
  }

  const accessToken = await getAccessToken(clientEmail, privateKey, 'https://www.googleapis.com/auth/webmasters');
  const response = await fetch(`https://searchconsole.googleapis.com/webmasters/v3/sites/${encodeURIComponent(SEARCH_CONSOLE_SITE_URL)}/sitemaps/${encodeURIComponent(SITEMAP_URL)}`, {
    method: 'PUT',
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Google sitemap submit failed: ${body}`);
  }

  return { skipped: false };
}

async function main() {
  const results = [];

  try {
    await pingBing();
    results.push('Bing notified');
  } catch (error) {
    results.push(`Bing skipped: ${error.message}`);
  }

  try {
    const googleResult = await submitGoogleSitemap();
    if (googleResult.skipped) {
      results.push(`Google skipped: ${googleResult.reason}`);
    } else {
      results.push('Google notified');
    }
  } catch (error) {
    results.push(`Google skipped: ${error.message}`);
  }

  console.log(`Sitemap notification complete. ${results.join('. ')}`);
}

main().catch((error) => {
  console.error(`Sitemap notification failed: ${error.message}`);
  process.exit(1);
});
