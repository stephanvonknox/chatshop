require('./env');

const fs = require('fs');
const path = require('path');

function normalizeWhitespace(value = '') {
  return String(value || '').replace(/\s+/g, ' ').trim();
}

function normalizeOrigin(value = '') {
  const fallback = 'https://www.example.com';

  try {
    return new URL(String(value || fallback)).origin.replace(/\/+$/, '');
  } catch (_error) {
    return fallback;
  }
}

function normalizePath(value = '', fallback = '/') {
  const normalized = String(value || fallback).trim();
  if (!normalized) {
    return fallback;
  }
  return normalized.startsWith('/') ? normalized : `/${normalized}`;
}

function slugify(value = '') {
  return normalizeWhitespace(value)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    || 'local';
}

function escapeRegExp(value = '') {
  return String(value || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

const GENERIC_DEFAULTS = {
  siteOrigin: 'https://www.example.com',
  brandName: 'SEO Toolkit Starter',
  brandDescriptor: 'strategy, operations, and digital delivery services',
  brandFocusAreas: 'strategy, operations, finance workflows, customer experience, and knowledge systems',
  brandLogoPath: '/brand-logo.jpg',
  brandIconPath: '/brand-icon.png',
  contactEmail: 'hello@example.com',
  contactPhone: '+1 555 010 0100',
  officeAddressLine1: '100 Example Street',
  officeAddressLine2: 'Suite 200, Example City, Example State 10001, United States',
  primaryCity: 'Example City',
  regionName: 'Example State',
  postalCode: '10001',
  countryCode: 'US',
  countryName: 'United States',
  serviceArea: 'United States and remote engagements',
  foundedYear: '2004',
  domainRegisteredOn: '2024-01-15',
  primaryHreflang: 'en-US',
  contentLanguage: 'en-US',
  organizationSchemaType: 'ProfessionalService',
  displayTimeZone: 'UTC',
  literalReplacements: [],
};

function loadProfileFromDisk(profileName) {
  const profilePath = path.join(__dirname, 'profiles', `${profileName}.json`);
  try {
    const raw = fs.readFileSync(profilePath, 'utf8');
    return JSON.parse(raw);
  } catch (_error) {
    return null;
  }
}

function resolveProfile(envValue) {
  const requested = String(envValue || '').trim().toLowerCase() || 'generic';

  const loaded = loadProfileFromDisk(requested);
  if (loaded) {
    return { name: requested, defaults: { ...GENERIC_DEFAULTS, ...loaded } };
  }

  return { name: 'generic', defaults: GENERIC_DEFAULTS };
}

const { name: TOOLKIT_PROFILE, defaults: ACTIVE_PROFILE_DEFAULTS } = resolveProfile(
  process.env.SEO_TOOLKIT_PROFILE
);

function getProfileDefault(key) {
  return ACTIVE_PROFILE_DEFAULTS[key];
}

const SITE_ORIGIN = normalizeOrigin(process.env.SITE_ORIGIN || getProfileDefault('siteOrigin'));
const SITE_HOSTNAME = new URL(SITE_ORIGIN).hostname;
const SITE_HOSTNAME_BARE = SITE_HOSTNAME.replace(/^www\./i, '');
const BRAND_NAME = normalizeWhitespace(process.env.SEO_TOOLKIT_BRAND_NAME || getProfileDefault('brandName')) || getProfileDefault('brandName');
const BRAND_DESCRIPTOR = normalizeWhitespace(
  process.env.SEO_TOOLKIT_BRAND_DESCRIPTOR || getProfileDefault('brandDescriptor')
);
const BRAND_FOCUS_AREAS = normalizeWhitespace(
  process.env.SEO_TOOLKIT_BRAND_FOCUS_AREAS || getProfileDefault('brandFocusAreas')
);
const BRAND_LOGO_PATH = normalizePath(process.env.SEO_TOOLKIT_BRAND_LOGO_PATH || getProfileDefault('brandLogoPath'), getProfileDefault('brandLogoPath'));
const BRAND_ICON_PATH = normalizePath(process.env.SEO_TOOLKIT_BRAND_ICON_PATH || getProfileDefault('brandIconPath'), getProfileDefault('brandIconPath'));
const CONTACT_EMAIL = normalizeWhitespace(process.env.SEO_TOOLKIT_CONTACT_EMAIL || getProfileDefault('contactEmail'));
const CONTACT_PHONE = normalizeWhitespace(process.env.SEO_TOOLKIT_CONTACT_PHONE || getProfileDefault('contactPhone'));
const CONTACT = {
  email: CONTACT_EMAIL,
  phone: CONTACT_PHONE,
};
const OFFICE_ADDRESS_LINE1 = normalizeWhitespace(process.env.SEO_TOOLKIT_OFFICE_ADDRESS_LINE1 || getProfileDefault('officeAddressLine1'));
const OFFICE_ADDRESS_LINE2 = normalizeWhitespace(
  process.env.SEO_TOOLKIT_OFFICE_ADDRESS_LINE2 || getProfileDefault('officeAddressLine2')
);
const PRIMARY_CITY = normalizeWhitespace(process.env.SEO_TOOLKIT_PRIMARY_CITY || getProfileDefault('primaryCity')) || getProfileDefault('primaryCity');
const PRIMARY_LOCATION_SLUG = normalizeWhitespace(process.env.SEO_TOOLKIT_PRIMARY_LOCATION_SLUG || slugify(PRIMARY_CITY));
const REGION_NAME = normalizeWhitespace(process.env.SEO_TOOLKIT_REGION_NAME || getProfileDefault('regionName')) || getProfileDefault('regionName');
const POSTAL_CODE = normalizeWhitespace(process.env.SEO_TOOLKIT_POSTAL_CODE || getProfileDefault('postalCode')) || getProfileDefault('postalCode');
const COUNTRY_CODE = normalizeWhitespace(process.env.SEO_TOOLKIT_COUNTRY_CODE || getProfileDefault('countryCode')) || getProfileDefault('countryCode');
const COUNTRY_NAME = normalizeWhitespace(process.env.SEO_TOOLKIT_COUNTRY_NAME || getProfileDefault('countryName')) || getProfileDefault('countryName');
const SERVICE_AREA = normalizeWhitespace(process.env.SEO_TOOLKIT_SERVICE_AREA || getProfileDefault('serviceArea')) || getProfileDefault('serviceArea');
const OFFICE_LABEL = normalizeWhitespace(process.env.SEO_TOOLKIT_OFFICE_LABEL || `${PRIMARY_CITY} office`) || `${PRIMARY_CITY} office`;
const EDITORIAL_DESK_LABEL = normalizeWhitespace(
  process.env.SEO_TOOLKIT_EDITORIAL_DESK_LABEL || `${BRAND_NAME} Editorial Desk`
) || `${BRAND_NAME} Editorial Desk`;
const FOUNDED_YEAR = normalizeWhitespace(process.env.SEO_TOOLKIT_FOUNDED_YEAR || getProfileDefault('foundedYear')) || getProfileDefault('foundedYear');
const DOMAIN_REGISTERED_ON = normalizeWhitespace(process.env.SEO_TOOLKIT_DOMAIN_REGISTERED_ON || getProfileDefault('domainRegisteredOn')) || getProfileDefault('domainRegisteredOn');
const PRIMARY_HREFLANG = normalizeWhitespace(process.env.SEO_TOOLKIT_PRIMARY_HREFLANG || getProfileDefault('primaryHreflang')) || getProfileDefault('primaryHreflang');
const CONTENT_LANGUAGE = normalizeWhitespace(process.env.SEO_TOOLKIT_CONTENT_LANGUAGE || getProfileDefault('contentLanguage')) || PRIMARY_HREFLANG;
const OG_LOCALE = normalizeWhitespace(process.env.SEO_TOOLKIT_OG_LOCALE || PRIMARY_HREFLANG.replace(/-/g, '_')) || PRIMARY_HREFLANG.replace(/-/g, '_');
const ORGANIZATION_SCHEMA_TYPE = normalizeWhitespace(
  process.env.SEO_TOOLKIT_ORGANIZATION_SCHEMA_TYPE || getProfileDefault('organizationSchemaType')
) || getProfileDefault('organizationSchemaType');
const DISPLAY_TIME_ZONE = normalizeWhitespace(
  process.env.SEO_TOOLKIT_DISPLAY_TIMEZONE || getProfileDefault('displayTimeZone')
) || getProfileDefault('displayTimeZone');
const CONSENT_STORAGE_KEY = normalizeWhitespace(
  process.env.SEO_TOOLKIT_CONSENT_STORAGE_KEY || `${slugify(BRAND_NAME)}-cookie-consent-v1`
) || `${slugify(BRAND_NAME)}-cookie-consent-v1`;
const DEFAULT_NGINX_LOG_PATH = process.env.SEO_NGINX_LOG_PATH
  || `/var/log/nginx/${SITE_HOSTNAME_BARE}.seo.access.log`;
const SEARCH_CONSOLE_SITE_URL = normalizeWhitespace(
  process.env.SEARCH_CONSOLE_SITE_URL || `${SITE_ORIGIN}/`
);
const DEFAULT_SOCIAL_IMAGE_URL = `${SITE_ORIGIN}${BRAND_LOGO_PATH}`;
const BRAND_INITIALS = BRAND_NAME
  .split(/\s+/)
  .filter(Boolean)
  .slice(0, 2)
  .map((part) => part[0].toUpperCase())
  .join('') || 'ST';
const OFFICE_ADDRESS = [OFFICE_ADDRESS_LINE1, OFFICE_ADDRESS_LINE2].filter(Boolean).join(', ');

const RUNTIME_VARS = {
  '{{SITE_ORIGIN}}': SITE_ORIGIN,
  '{{SITE_HOSTNAME}}': SITE_HOSTNAME,
  '{{SITE_HOSTNAME_BARE}}': SITE_HOSTNAME_BARE,
  '{{CONTACT_EMAIL}}': CONTACT_EMAIL,
  '{{CONTACT_PHONE}}': CONTACT_PHONE,
  '{{OFFICE_ADDRESS_LINE1}}': OFFICE_ADDRESS_LINE1,
  '{{OFFICE_ADDRESS_LINE2}}': OFFICE_ADDRESS_LINE2,
  '{{OFFICE_LABEL}}': OFFICE_LABEL,
  '{{BRAND_NAME}}': BRAND_NAME,
  '{{PRIMARY_CITY}}': PRIMARY_CITY,
  '{{REGION_NAME}}': REGION_NAME,
  '{{POSTAL_CODE}}': POSTAL_CODE,
  '{{COUNTRY_NAME}}': COUNTRY_NAME,
};

function resolveReplacementTarget(value) {
  if (typeof value === 'string' && RUNTIME_VARS[value] !== undefined) {
    return RUNTIME_VARS[value];
  }
  return value;
}

const profileReplacements = Array.isArray(ACTIVE_PROFILE_DEFAULTS.literalReplacements)
  ? ACTIVE_PROFILE_DEFAULTS.literalReplacements
  : [];

const DEFAULT_LITERAL_REPLACEMENTS = profileReplacements.map(
  ([source, target]) => [source, resolveReplacementTarget(target)]
);

function replaceTenantText(value = '') {
  let nextValue = String(value || '');

  for (const [source, target] of DEFAULT_LITERAL_REPLACEMENTS) {
    if (!source || target === undefined || target === null || source === String(target)) {
      continue;
    }
    nextValue = nextValue.replace(new RegExp(escapeRegExp(source), 'g'), String(target));
  }

  return nextValue;
}

function replaceTenantTextDeep(value) {
  if (typeof value === 'string') {
    return replaceTenantText(value);
  }

  if (Array.isArray(value)) {
    return value.map((entry) => replaceTenantTextDeep(entry));
  }

  if (!value || typeof value !== 'object') {
    return value;
  }

  return Object.fromEntries(
    Object.entries(value).map(([key, entry]) => [key, replaceTenantTextDeep(entry)])
  );
}

module.exports = {
  BRAND_DESCRIPTOR,
  BRAND_FOCUS_AREAS,
  BRAND_ICON_PATH,
  BRAND_INITIALS,
  BRAND_LOGO_PATH,
  BRAND_NAME,
  CONSENT_STORAGE_KEY,
  CONTACT,
  CONTACT_EMAIL,
  CONTACT_PHONE,
  CONTENT_LANGUAGE,
  COUNTRY_CODE,
  COUNTRY_NAME,
  DEFAULT_NGINX_LOG_PATH,
  DEFAULT_SOCIAL_IMAGE_URL,
  DISPLAY_TIME_ZONE,
  DOMAIN_REGISTERED_ON,
  EDITORIAL_DESK_LABEL,
  FOUNDED_YEAR,
  OFFICE_ADDRESS,
  OFFICE_ADDRESS_LINE1,
  OFFICE_ADDRESS_LINE2,
  OFFICE_LABEL,
  OG_LOCALE,
  ORGANIZATION_SCHEMA_TYPE,
  POSTAL_CODE,
  PRIMARY_CITY,
  PRIMARY_HREFLANG,
  PRIMARY_LOCATION_SLUG,
  REGION_NAME,
  SEARCH_CONSOLE_SITE_URL,
  SERVICE_AREA,
  SITE_HOSTNAME,
  SITE_HOSTNAME_BARE,
  SITE_ORIGIN,
  TOOLKIT_PROFILE,
  normalizeWhitespace,
  replaceTenantText,
  replaceTenantTextDeep,
  slugify,
};
