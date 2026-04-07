const crypto = require('crypto');
const rateLimit = require('express-rate-limit');
const sanitizeHtml = require('sanitize-html');
const { SITE_ORIGIN } = require('./tenant-config');

const SAFE_TAGS = [
  'p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'blockquote', 'a', 'h2', 'h3', 'h4', 'img', 'table', 'thead', 'tbody', 'tr', 'th', 'td'
];

const SAFE_ATTRIBUTES = {
  a: ['href', 'title', 'target', 'rel'],
  img: ['src', 'alt', 'title', 'width', 'height', 'loading', 'decoding'],
  th: ['scope'],
};

function buildAllowedOrigins() {
  const configured = String(process.env.ALLOWED_ORIGIN || '').split(',').map((value) => value.trim()).filter(Boolean);
  const defaults = [];
  const siteOrigin = String(process.env.SITE_ORIGIN || '').trim();
  if (siteOrigin) {
    try {
      const normalizedOrigin = new URL(siteOrigin).origin;
      defaults.push(normalizedOrigin);
      const parsed = new URL(normalizedOrigin);
      if (parsed.hostname.startsWith('www.')) {
        defaults.push(`${parsed.protocol}//${parsed.hostname.replace(/^www\./, '')}`);
      }
    } catch (_error) {}
  }

  if (defaults.length === 0) {
    defaults.push(SITE_ORIGIN);
    try {
      const parsed = new URL(SITE_ORIGIN);
      if (parsed.hostname.startsWith('www.')) {
        defaults.push(`${parsed.protocol}//${parsed.hostname.replace(/^www\./, '')}`);
      }
    } catch (_error) {}
  }

  return [...new Set(configured.concat(defaults))];
}

function createCorsOriginValidator() {
  const allowedOrigins = buildAllowedOrigins();
  return (origin, callback) => {
    if (!origin || allowedOrigins.includes(origin)) {
      callback(null, origin || allowedOrigins[0]);
      return;
    }
    callback(new Error('Origin not allowed by CORS'));
  };
}

function parseCookies(cookieHeader = '') {
  return String(cookieHeader || '')
    .split(';')
    .map((part) => part.trim())
    .filter(Boolean)
    .reduce((accumulator, part) => {
      const separatorIndex = part.indexOf('=');
      if (separatorIndex === -1) {
        return accumulator;
      }
      const key = part.slice(0, separatorIndex).trim();
      const value = part.slice(separatorIndex + 1).trim();
      accumulator[key] = decodeURIComponent(value);
      return accumulator;
    }, {});
}

function createCsrfSecret() {
  return crypto.randomBytes(32).toString('hex');
}

function signCsrfToken(secret, userAgent = '') {
  return crypto.createHmac('sha256', secret).update(String(userAgent || '')).digest('hex');
}

function readCsrfSecret(req) {
  const cookies = parseCookies(req.headers.cookie || '');
  return cookies.ta_csrf_secret || null;
}

function setCsrfCookie(res, secret) {
  const parts = [
    `ta_csrf_secret=${encodeURIComponent(secret)}`,
    'Path=/',
    'HttpOnly',
    'Secure',
    'SameSite=Lax',
    'Max-Age=2592000',
  ];
  res.setHeader('Set-Cookie', parts.join('; '));
}

function issueCsrfToken(req, res) {
  const existingSecret = readCsrfSecret(req);
  const secret = existingSecret || createCsrfSecret();
  if (!existingSecret) {
    setCsrfCookie(res, secret);
  }
  return signCsrfToken(secret, req.headers['user-agent'] || '');
}

function requireCsrf(req, res, next) {
  if (['GET', 'HEAD', 'OPTIONS'].includes(req.method)) {
    next();
    return;
  }

  const secret = readCsrfSecret(req);
  const headerToken = String(req.get('X-CSRF-Token') || '').trim();
  if (!secret || !headerToken) {
    res.status(403).json({ message: 'Missing CSRF token' });
    return;
  }

  const expectedToken = signCsrfToken(secret, req.headers['user-agent'] || '');
  const receivedBuffer = Buffer.from(headerToken);
  const expectedBuffer = Buffer.from(expectedToken);
  if (receivedBuffer.length !== expectedBuffer.length || !crypto.timingSafeEqual(receivedBuffer, expectedBuffer)) {
    res.status(403).json({ message: 'Invalid CSRF token' });
    return;
  }

  next();
}

function sanitizeRichHtml(html = '') {
  return sanitizeHtml(String(html || ''), {
    allowedTags: SAFE_TAGS,
    allowedAttributes: SAFE_ATTRIBUTES,
    allowedSchemes: ['http', 'https', 'mailto', 'tel'],
    allowedSchemesAppliedToAttributes: ['href', 'src'],
    allowProtocolRelative: false,
    transformTags: {
      a: sanitizeHtml.simpleTransform('a', { rel: 'noopener noreferrer' }, true),
    },
    exclusiveFilter(frame) {
      if (frame.tag === 'img') {
        const src = String(frame.attribs.src || '').trim();
        return !src || /^data:/i.test(src) || (!/^https?:\/\//i.test(src) && !src.startsWith('/'));
      }
      return false;
    },
  });
}

function sanitizeText(value = '') {
  return String(value || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
}

function createLimiter(options = {}) {
  return rateLimit({
    windowMs: options.windowMs,
    limit: options.limit,
    standardHeaders: true,
    legacyHeaders: false,
    message: { message: options.message || 'Rate limit exceeded' },
    skip: options.skip,
  });
}

module.exports = {
  buildAllowedOrigins,
  createCorsOriginValidator,
  createLimiter,
  issueCsrfToken,
  parseCookies,
  readCsrfSecret,
  requireCsrf,
  sanitizeRichHtml,
  sanitizeText,
};
