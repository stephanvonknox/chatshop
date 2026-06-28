require('./env');

const { getAccessToken } = require('./google-search-console');
const { hasSearchConsoleCredentials, querySearchConsole } = require('./sync-search-console');

async function verifySearchConsoleAccess(options = {}) {
  const env = options.env || process.env;
  const getAccessTokenFn = options.getAccessTokenFn || getAccessToken;
  const querySearchConsoleFn = options.querySearchConsoleFn || querySearchConsole;

  if (!hasSearchConsoleCredentials(env)) {
    const missing = ['GSC_CLIENT_EMAIL', 'GSC_PRIVATE_KEY']
      .concat((env.SEARCH_CONSOLE_SITE_URL || env.SITE_ORIGIN) ? [] : ['SEARCH_CONSOLE_SITE_URL'])
      .filter((key) => !env[key] && !(key === 'SEARCH_CONSOLE_SITE_URL' && env.SITE_ORIGIN));
    const error = new Error(`Search Console credentials are incomplete. Missing: ${missing.join(', ')}.`);
    error.code = 'credentials_missing';
    throw error;
  }

  const property = env.SEARCH_CONSOLE_SITE_URL || env.SITE_ORIGIN;
  try {
    const privateKey = String(env.GSC_PRIVATE_KEY).replace(/\\n/g, '\n');
    const accessToken = await getAccessTokenFn(env.GSC_CLIENT_EMAIL, privateKey);
    const rows = await querySearchConsoleFn(accessToken, property, 1, ['date']);
    return {
      ok: true,
      property,
      responseStatus: rows.length > 0 ? 'success_with_data' : 'success_no_data',
      rowCount: rows.length,
    };
  } catch (cause) {
    const error = new Error(`Search Console read-only preflight failed for ${property}.`);
    error.code = 'access_failed';
    error.cause = cause;
    throw error;
  }
}

if (require.main === module) {
  verifySearchConsoleAccess()
    .then((result) => {
      console.log(`Search Console preflight passed for ${result.property}: ${result.responseStatus}.`);
    })
    .catch((error) => {
      console.error(`${error.code || 'preflight_failed'}: ${error.message}`);
      process.exit(1);
    });
}

module.exports = { verifySearchConsoleAccess };
