const fs = require('fs');
const dotenv = require('dotenv');
const { DEFAULT_NGINX_LOG_PATH } = require('./tenant-config');
const { createPool, applySchema } = require('./preflight');
const { decorateRequestMetadata } = require('./geo-signals');
const { createSeoAlert, getCursor, recordRequestEvent, resolveAlerts, upsertCursor } = require('./seo-observability');

dotenv.config();

const LOG_PATH = process.env.SEO_NGINX_LOG_PATH || DEFAULT_NGINX_LOG_PATH;
const CURSOR_KEY = 'nginx_seo_access_log_offset';

function normalizeRequestPath(pathname = '/') {
  const normalized = String(pathname || '/').replace(/\/+$/, '');
  return normalized || '/';
}

function shouldTrackPath(requestUrl) {
  try {
    const url = new URL(requestUrl);
    if (/\.(?:png|webp|jpg|jpeg|gif|ico|woff2?|css|js)$/i.test(url.pathname)) {
      return false;
    }
    return /^(\/|\/blog|\/services|\/locations|\/sitemap\.xml|\/sitemaps\/|\/robots\.txt|\/privacy)/.test(url.pathname);
  } catch (_error) {
    return false;
  }
}

function parseLine(line) {
  const parts = line.split('|');
  if (parts.length < 8) {
    return null;
  }

  const [msec, ipAddress, requestMethod, requestUrl, statusCode, requestTimeSeconds, referrer, userAgent] = parts;
  if (!shouldTrackPath(requestUrl)) {
    return null;
  }

  const numericStatus = Number(statusCode);
  return {
    requestMethod,
    requestPath: normalizeRequestPath(new URL(requestUrl).pathname),
    statusCode: numericStatus,
    requestTimeMs: Number(requestTimeSeconds || 0) * 1000,
    referrer: referrer === '-' ? '' : referrer,
    userAgent: userAgent === '-' ? '' : userAgent,
    ipAddress,
    metadata: decorateRequestMetadata({
      requestUrl,
      requestTimestampMs: Number(msec || 0),
    }, {
      referrer: referrer === '-' ? '' : referrer,
      userAgent: userAgent === '-' ? '' : userAgent,
    }),
  };
}

async function main() {
  if (!fs.existsSync(LOG_PATH)) {
    throw new Error(`Nginx SEO access log not found at ${LOG_PATH}`);
  }

  const pool = createPool();
  try {
    await applySchema(pool);
    const stats = fs.statSync(LOG_PATH);
    let offset = Number(await getCursor(pool, CURSOR_KEY) || 0);
    if (Number.isNaN(offset) || offset < 0 || offset > stats.size) {
      offset = 0;
    }

    const fd = fs.openSync(LOG_PATH, 'r');
    try {
      const bytesToRead = stats.size - offset;
      if (bytesToRead <= 0) {
        console.log('Nginx SEO access log import complete. No new lines.');
        return;
      }
      const buffer = Buffer.alloc(bytesToRead);
      fs.readSync(fd, buffer, 0, bytesToRead, offset);
      const lines = buffer.toString('utf8').split('\n').filter(Boolean);
      let imported = 0;
      let notFoundCount = 0;

      for (const line of lines) {
        const parsed = parseLine(line);
        if (!parsed) {
          continue;
        }

        const eventType = parsed.statusCode >= 500
          ? 'server_error'
          : parsed.statusCode === 404
            ? 'not_found'
            : parsed.statusCode >= 300 && parsed.statusCode < 400
              ? 'redirect'
              : 'crawler_asset';

        if (parsed.statusCode === 404) {
          notFoundCount += 1;
        }

        await recordRequestEvent(pool, {
          eventSource: 'nginx',
          eventType,
          ...parsed,
        });
        imported += 1;
      }

      await upsertCursor(pool, CURSOR_KEY, String(stats.size));
      if (notFoundCount > 25) {
        await createSeoAlert(pool, {
          severity: 'warning',
          alertType: '404_spike',
          message: `High 404 volume detected in nginx crawl log: ${notFoundCount} requests since the last import`,
          metadata: { notFoundCount },
        });
      } else {
        await resolveAlerts(pool, '404_spike');
      }
      console.log(`Nginx SEO access log import complete. Imported ${imported} crawl events.`);
    } finally {
      fs.closeSync(fd);
    }
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error(`Nginx SEO log import failed: ${error.message}`);
  process.exit(1);
});

module.exports = {
  normalizeRequestPath,
  parseLine,
  shouldTrackPath,
};
