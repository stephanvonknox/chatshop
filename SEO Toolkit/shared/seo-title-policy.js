(function (root, factory) {
  const api = factory();

  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  }

  root.SeoToolkitTitlePolicy = api;
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  function normalizeWhitespace(value = '') {
    return String(value).replace(/\s+/g, ' ').trim();
  }

  function readNodeTenantConfig() {
    if (!(typeof module === 'object' && module.exports) || typeof require !== 'function') {
      return {};
    }

    try {
      const tenantConfig = require('../tenant-config');
      return {
        brandDescriptor: normalizeWhitespace(
          tenantConfig.BRAND_DESCRIPTOR || tenantConfig.BRAND_FOCUS_AREAS || ''
        ),
        brandName: normalizeWhitespace(tenantConfig.BRAND_NAME || ''),
      };
    } catch (error) {
      return {};
    }
  }

  function getRuntimeTenantConfig() {
    const rootConfig = typeof globalThis !== 'undefined' && globalThis.SeoToolkitTenantConfig
      ? globalThis.SeoToolkitTenantConfig
      : {};
    const nodeConfig = readNodeTenantConfig();
    const env = typeof process !== 'undefined' && process && process.env
      ? process.env
      : {};
    const defaultBrandDescriptor = 'strategy, operations, and digital delivery services';
    const defaultBrandName = 'SEO Toolkit Starter';

    return {
      brandDescriptor: normalizeWhitespace(
        rootConfig.brandDescriptor
        || env.SEO_TOOLKIT_BRAND_DESCRIPTOR
        || nodeConfig.brandDescriptor
        || defaultBrandDescriptor
      ),
      brandName: normalizeWhitespace(
        rootConfig.brandName
        || env.SEO_TOOLKIT_BRAND_NAME
        || nodeConfig.brandName
        || defaultBrandName
      ),
    };
  }

  const tenantConfig = getRuntimeTenantConfig();
  const BRAND_NAME = tenantConfig.brandName || 'SEO Toolkit Starter';
  const BRAND_DESCRIPTOR = tenantConfig.brandDescriptor || 'strategy, operations, and digital delivery services';
  const BRAND_SUFFIX = ` | ${BRAND_NAME}`;
  const SEO_TITLE_RECOMMENDED_MIN = 50;
  const SEO_TITLE_RECOMMENDED_MAX = 60;
  const SEO_TITLE_HARD_MAX = 66;
  const SEO_DESCRIPTION_RECOMMENDED_MIN = 120;
  const SEO_DESCRIPTION_RECOMMENDED_MAX = 158;
  const SEO_DESCRIPTION_HARD_MAX = 170;
  const GENERIC_PATTERNS = [
    /^article$/i,
    /^blog post$/i,
    /^post$/i,
    /^insights(?:,|\s|&)?.*article$/i,
    /^generic(?:,|\s|&)?.*article$/i,
    /^untitled$/i,
    /^new post$/i,
    /^sample post$/i,
  ];
  const GENERIC_DESCRIPTION_PATTERNS = [
    /^lorem ipsum/i,
    /^coming soon/i,
    /^write an excerpt/i,
    /^sample description/i,
    /^description here/i,
    /^read more/i,
  ];

  function escapeRegExp(value = '') {
    return String(value).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  function stripHtml(value = '') {
    return String(value)
      .replace(/<script[\s\S]*?<\/script>/gi, ' ')
      .replace(/<style[\s\S]*?<\/style>/gi, ' ')
      .replace(/<[^>]+>/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function truncateTitle(value, maxLength) {
    const normalized = normalizeWhitespace(value);
    if (normalized.length <= maxLength) {
      return normalized;
    }

    const cutoff = Math.max(1, maxLength - 3);
    const slice = normalized.slice(0, cutoff + 1);
    const boundary = slice.lastIndexOf(' ');
    const clipped = boundary >= Math.floor(cutoff * 0.6) ? slice.slice(0, boundary) : normalized.slice(0, cutoff);
    return `${clipped.trim()}...`;
  }

  function humanizeSlug(value = '') {
    return normalizeWhitespace(String(value)
      .replace(/[-_]+/g, ' ')
      .replace(/\b\w/g, function (character) { return character.toUpperCase(); }));
  }

  function titleContainsBrand(value = '') {
    return new RegExp(escapeRegExp(BRAND_NAME), 'i').test(value);
  }

  function isGenericTitle(value = '') {
    const normalized = normalizeWhitespace(value);
    if (!normalized) {
      return true;
    }

    return GENERIC_PATTERNS.some(function (pattern) {
      return pattern.test(normalized);
    });
  }

  function isGenericDescription(value = '') {
    const normalized = normalizeWhitespace(value);
    if (!normalized) {
      return true;
    }

    return GENERIC_DESCRIPTION_PATTERNS.some(function (pattern) {
      return pattern.test(normalized);
    });
  }

  function buildBrandedTitle(preferredTitle, options = {}) {
    const hardMax = Number(options.hardMax || SEO_TITLE_HARD_MAX);
    const fallbackTitle = normalizeWhitespace(options.fallbackTitle || BRAND_NAME) || BRAND_NAME;
    const preferred = normalizeWhitespace(preferredTitle || fallbackTitle);

    if (!preferred) {
      return BRAND_NAME;
    }

    if (titleContainsBrand(preferred)) {
      return truncateTitle(preferred, hardMax);
    }

    const baseLimit = Math.max(20, hardMax - BRAND_SUFFIX.length);
    const trimmedBase = truncateTitle(preferred, baseLimit).replace(/\s*[-|:]\s*$/, '');
    return `${trimmedBase}${BRAND_SUFFIX}`;
  }

  function buildPostMetaTitle(post = {}) {
    return buildBrandedTitle(post.seoTitle || post.seo_title || post.title, {
      fallbackTitle: BRAND_NAME,
    });
  }

  function buildArchiveMetaTitle() {
    return buildBrandedTitle('Insights & Resources');
  }

  function truncateDescription(value, maxLength = SEO_DESCRIPTION_RECOMMENDED_MAX) {
    const normalized = normalizeWhitespace(value);
    if (normalized.length <= maxLength) {
      return normalized;
    }

    const cutoff = Math.max(1, maxLength - 3);
    const slice = normalized.slice(0, cutoff + 1);
    const boundary = slice.lastIndexOf(' ');
    const clipped = boundary >= Math.floor(cutoff * 0.6) ? slice.slice(0, boundary) : normalized.slice(0, cutoff);
    return `${clipped.trim()}...`;
  }

  function buildMetaDescription(value, options = {}) {
    const source = options.stripHtml ? stripHtml(value) : normalizeWhitespace(value);
    const fallback = normalizeWhitespace(options.fallback || `Professional ${BRAND_DESCRIPTOR} guidance from ${BRAND_NAME}.`);
    const preferred = source || fallback;
    const maxLength = Number(options.maxLength || SEO_DESCRIPTION_RECOMMENDED_MAX);
    return truncateDescription(preferred, maxLength);
  }

  function buildSlugFallbackTitle(slug) {
    const readableSlug = humanizeSlug(slug);
    if (!readableSlug) {
      return buildArchiveMetaTitle();
    }

    return buildBrandedTitle(readableSlug, {
      fallbackTitle: 'Blog Article',
    });
  }

  function assessTitleQuality(title, options = {}) {
    const normalized = normalizeWhitespace(title);
    const minLength = Number(options.minLength || 20);
    const maxLength = Number(options.maxLength || SEO_TITLE_HARD_MAX);
    const requireBrand = options.requireBrand !== false;
    const issues = [];

    if (!normalized) {
      issues.push('Missing title');
    } else {
      if (normalized.length < minLength) {
        issues.push(`Title too short (${normalized.length} chars)`);
      }

      if (normalized.length > maxLength) {
        issues.push(`Title too long (${normalized.length} chars)`);
      }

      if (requireBrand && !titleContainsBrand(normalized)) {
        issues.push('Brand missing from title');
      }

      if (isGenericTitle(normalized)) {
        issues.push('Title is too generic');
      }
    }

    return {
      ok: issues.length === 0,
      normalized,
      issues,
      length: normalized.length,
    };
  }

  function assessDescriptionQuality(description, options = {}) {
    const normalized = normalizeWhitespace(description);
    const minLength = Number(options.minLength || 70);
    const maxLength = Number(options.maxLength || SEO_DESCRIPTION_HARD_MAX);
    const issues = [];

    if (!normalized) {
      issues.push('Missing meta description');
    } else {
      if (normalized.length < minLength) {
        issues.push(`Meta description too short (${normalized.length} chars)`);
      }

      if (normalized.length > maxLength) {
        issues.push(`Meta description too long (${normalized.length} chars)`);
      }

      if (isGenericDescription(normalized)) {
        issues.push('Meta description is too generic');
      }
    }

    return {
      ok: issues.length === 0,
      normalized,
      issues,
      length: normalized.length,
    };
  }

  return {
    BRAND_NAME,
    BRAND_SUFFIX,
    BRAND_DESCRIPTOR,
    SEO_TITLE_RECOMMENDED_MIN,
    SEO_TITLE_RECOMMENDED_MAX,
    SEO_TITLE_HARD_MAX,
    SEO_DESCRIPTION_RECOMMENDED_MIN,
    SEO_DESCRIPTION_RECOMMENDED_MAX,
    SEO_DESCRIPTION_HARD_MAX,
    normalizeWhitespace,
    stripHtml,
    truncateTitle,
    truncateDescription,
    humanizeSlug,
    isGenericTitle,
    isGenericDescription,
    buildBrandedTitle,
    buildPostMetaTitle,
    buildArchiveMetaTitle,
    buildMetaDescription,
    buildSlugFallbackTitle,
    assessTitleQuality,
    assessDescriptionQuality,
  };
}));
