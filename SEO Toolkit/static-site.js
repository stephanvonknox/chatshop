require('./env');

const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const sharp = require('sharp');
const {
  BRAND_ICON_PATH,
  BRAND_FOCUS_AREAS,
  BRAND_INITIALS,
  BRAND_LOGO_PATH,
  BRAND_NAME,
  CONSENT_STORAGE_KEY,
  CONTENT_LANGUAGE,
  CONTACT,
  COUNTRY_CODE,
  DEFAULT_SOCIAL_IMAGE_URL,
  DISPLAY_TIME_ZONE,
  EDITORIAL_DESK_LABEL,
  OG_LOCALE,
  OFFICE_ADDRESS,
  OFFICE_ADDRESS_LINE1,
  ORGANIZATION_SCHEMA_TYPE,
  POSTAL_CODE,
  PRIMARY_CITY,
  PRIMARY_HREFLANG,
  REGION_NAME,
  SERVICE_AREA,
  SITE_ORIGIN,
  TOOLKIT_PROFILE,
} = require('./tenant-config');
const {
  SEO_TITLE_HARD_MAX,
  normalizeWhitespace,
  buildPostMetaTitle,
  buildArchiveMetaTitle,
  buildMetaDescription,
  assessTitleQuality,
} = require('./shared/seo-title-policy');
const { ensureSiteRootScaffold } = require('./site-scaffold');
const { PUBLISH_ROOT, SITE_ROOT } = require('./toolkit-paths');
const {
  buildPageInventory,
  getIndexablePages,
  getPageFamilies,
  buildMetaTitle,
  buildPageDescription,
} = require('./programmatic-seo');
const {
  ABOUT_PAGE,
  EDITORIAL_POLICY,
} = require('./pseo-config');
const {
  renderLlmsFullTxt,
  renderLlmsTxt,
} = require('./aeo-artifacts');
const { normalizeStoredImageMetadata } = require('./article-image-governance');
const {
  estimateReadTimeMinutes,
  slugToLabel,
} = require('./pseo-governance');

const BLOG_DIR = path.join(SITE_ROOT, 'blog');
const SERVICES_DIR = path.join(SITE_ROOT, 'services');
const LOCATIONS_DIR = path.join(SITE_ROOT, 'locations');
const ABOUT_DIR = path.join(SITE_ROOT, 'about');
const EDITORIAL_POLICY_DIR = path.join(SITE_ROOT, 'editorial-policy');
const SITEMAPS_DIR = path.join(SITE_ROOT, 'sitemaps');
const HOMEPAGE_PATH = path.join(SITE_ROOT, 'index.html');
const GENERATED_DIR = path.join(SITE_ROOT, 'generated');
const GENERATED_BLOG_IMAGE_DIR = path.join(GENERATED_DIR, 'blog');
const DEFAULT_SOCIAL_IMAGE = DEFAULT_SOCIAL_IMAGE_URL;
const ARTICLE_IMAGE_WIDTH = 1200;
const ARTICLE_IMAGE_HEIGHT = 630;
const BLOG_PAGE_SIZE = Math.max(1, Number(process.env.BLOG_PAGE_SIZE || 10));
const GOOGLE_SITE_VERIFICATION = String(process.env.GOOGLE_SITE_VERIFICATION || '').trim();
const BING_SITE_VERIFICATION = String(process.env.BING_SITE_VERIFICATION || '').trim();
const GOOGLE_VERIFICATION_FILE = String(process.env.GOOGLE_VERIFICATION_FILE || '').trim();
const BING_VERIFICATION_FILE = String(process.env.BING_VERIFICATION_FILE || '').trim();

const CATEGORY_LABELS = {
  tax: 'Tax Planning',
  gst: 'GST Updates',
  compliance: 'Compliance',
  audit: 'Audit',
  strategy: 'Strategy',
  operations: 'Operations',
  finance: 'Finance Ops',
  risk: 'Risk & Governance',
  customer: 'Customer Experience',
  knowledge: 'Knowledge Systems',
  insights: 'Insights',
};

const BLOG_ARCHIVE_COPY = TOOLKIT_PROFILE === 'thanu'
  ? {
      eyebrow: 'Tax. Compliance. Audit. Advisory.',
      title: (pageNumber) => pageNumber === 1
        ? 'Practical insights for businesses navigating regulation and growth.'
        : `Practical insights for businesses navigating regulation and growth - page ${pageNumber}.`,
      sectionCopy: 'Advice on tax planning, GST, audit readiness, registrations, and compliance changes that affect Indian businesses and professionals.',
      emptyCardTitle: 'Tax, GST & Compliance Insights',
      archiveDescription: `Expert ${BRAND_FOCUS_AREAS} guidance from ${BRAND_NAME}. Browse practical insights for businesses, NGOs, and individuals.`,
    }
  : TOOLKIT_PROFILE === 'ecomom'
  ? {
      eyebrow: 'Honey. Ghee. Wellness. Recipes.',
      title: (pageNumber) => pageNumber === 1
        ? 'Guides on pure honey, organic ghee, wellness tips, and natural recipes.'
        : `Guides on pure honey, organic ghee, wellness tips, and natural recipes - page ${pageNumber}.`,
      sectionCopy: 'Articles covering honey varieties, ghee benefits, wellness routines, and recipes for health-conscious families.',
      emptyCardTitle: 'Honey & Wellness Insights',
      archiveDescription: `${BRAND_FOCUS_AREAS} guides and recipes from ${BRAND_NAME}. Tips for health-conscious families.`,
    }
  : {
      eyebrow: 'Strategy. Systems. Delivery. Answers.',
      title: (pageNumber) => pageNumber === 1
        ? 'Practical insights for teams improving operations, service delivery, and knowledge systems.'
        : `Practical insights for teams improving operations, service delivery, and knowledge systems - page ${pageNumber}.`,
      sectionCopy: 'Guides on strategy, operations, finance workflows, customer experience, and knowledge systems that help teams move from ideas into repeatable execution.',
      emptyCardTitle: 'Latest Insights & Resources',
      archiveDescription: `Expert ${BRAND_FOCUS_AREAS} guidance from ${BRAND_NAME}. Browse practical insights for teams improving workflows, reporting, customer experience, and answer systems.`,
    };

function escapeHtml(value = '') {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function decodeHtmlEntities(value = '') {
  return String(value)
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

function escapeXml(value = '') {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

function stripUnsafeImageSources(html = '') {
  return String(html).replace(/<img\b([^>]*)\bsrc=["']data:[^"']+["']([^>]*)>/gi, '');
}

function getMetaDescription(post) {
  return buildMetaDescription(post.excerpt || post.content || '', {
    stripHtml: true,
    maxLength: 158,
    fallback: `Professional ${BRAND_FOCUS_AREAS} guidance from ${BRAND_NAME}.`,
  });
}

function toAbsoluteUrl(value = '') {
  if (!value) {
    return DEFAULT_SOCIAL_IMAGE;
  }

  if (/^data:/i.test(value)) {
    return DEFAULT_SOCIAL_IMAGE;
  }

  if (/^https?:\/\//i.test(value)) {
    return value;
  }

  const normalized = value.replace(/^\.?\//, '');
  return `${SITE_ORIGIN}/${normalized}`;
}

function toPublicPath(value = '') {
  if (!value) {
    return BRAND_LOGO_PATH;
  }

  if (/^https?:\/\//i.test(value)) {
    const url = new URL(value);
    return url.pathname;
  }

  return `/${value.replace(/^\/+/, '').replace(/^\.?\//, '')}`;
}

function formatDisplayDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return '';
  }

  return new Intl.DateTimeFormat(PRIMARY_HREFLANG, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: DISPLAY_TIME_ZONE,
  }).format(date);
}

function formatHomepageCardDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return 'Latest update';
  }

  return new Intl.DateTimeFormat(PRIMARY_HREFLANG, {
    month: 'long',
    year: 'numeric',
    timeZone: DISPLAY_TIME_ZONE,
  }).format(date);
}

function formatIsoDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return new Date().toISOString().slice(0, 10);
  }

  return date.toISOString().slice(0, 10);
}

function getPublishedDateSortValue(value) {
  if (value instanceof Date && !Number.isNaN(value.getTime())) {
    return value.getTime();
  }

  const parsed = new Date(value);
  if (!Number.isNaN(parsed.getTime())) {
    return parsed.getTime();
  }

  return 0;
}

function comparePostsByPublishedDateDesc(left = {}, right = {}) {
  const publishedDateDifference = getPublishedDateSortValue(right.date) - getPublishedDateSortValue(left.date);
  if (publishedDateDifference !== 0) {
    return publishedDateDifference;
  }

  const idDifference = Number(right.id || 0) - Number(left.id || 0);
  if (idDifference !== 0) {
    return idDifference;
  }

  return String(left.slug || '').localeCompare(String(right.slug || ''));
}

function trimExcerpt(value = '', maxLength = 120) {
  const normalized = normalizeWhitespace(String(value || ''));
  if (normalized.length <= maxLength) {
    return normalized;
  }

  const clipped = normalized.slice(0, maxLength - 3).replace(/\s+\S*$/, '');
  return `${clipped.trim() || normalized.slice(0, maxLength - 3).trim()}...`;
}

function splitTitleLines(value = '', maxChars = 28, maxLines = 3) {
  const words = normalizeWhitespace(String(value || '')).split(' ');
  const lines = [];
  let current = '';

  for (const word of words) {
    const next = current ? `${current} ${word}` : word;
    if (next.length <= maxChars || !current) {
      current = next;
    } else {
      lines.push(current);
      current = word;
    }
  }

  if (current) {
    lines.push(current);
  }

  const limited = lines.slice(0, maxLines);
  if (lines.length > maxLines) {
    limited[maxLines - 1] = trimExcerpt(limited[maxLines - 1], maxChars);
  }
  return limited;
}

function getCanonicalUrl(pathname) {
  return `${SITE_ORIGIN}${pathname}`;
}

function getCategoryLabel(category) {
  return CATEGORY_LABELS[category] || 'Insights';
}

function renderVerificationMetaTags() {
  const tags = [];

  if (GOOGLE_SITE_VERIFICATION) {
    tags.push(`<meta name="google-site-verification" content="${escapeHtml(GOOGLE_SITE_VERIFICATION)}">`);
  }

  if (BING_SITE_VERIFICATION) {
    tags.push(`<meta name="msvalidate.01" content="${escapeHtml(BING_SITE_VERIFICATION)}">`);
  }

  return tags.join('\n    ');
}

function getHreflangAlternates(pathname) {
  const canonicalUrl = getCanonicalUrl(pathname);
  return [
    { hrefLang: PRIMARY_HREFLANG, href: canonicalUrl },
    { hrefLang: 'en', href: canonicalUrl },
    { hrefLang: 'x-default', href: canonicalUrl },
  ];
}

function getBlogIndexPath(pageNumber) {
  return pageNumber <= 1 ? '/blog' : `/blog/page/${pageNumber}`;
}

function paginatePosts(posts, pageSize = BLOG_PAGE_SIZE) {
  const pages = [];
  for (let index = 0; index < posts.length; index += pageSize) {
    pages.push(posts.slice(index, index + pageSize));
  }
  return pages.length ? pages : [[]];
}

function renderSeoRuntimeScript(pathname) {
  return `<script>
(() => {
    const canonicalPath = ${JSON.stringify(pathname)};
    const consentKey = ${JSON.stringify(CONSENT_STORAGE_KEY)};
    const pendingMetrics = new Map();
    const thresholds = {
        LCP: { good: 2500, poor: 4000 },
        CLS: { good: 0.1, poor: 0.25 },
        INP: { good: 200, poor: 500 },
        FCP: { good: 1800, poor: 3000 },
        TTFB: { good: 800, poor: 1800 }
    };

    function getConsent() {
        try {
            return window.localStorage.getItem(consentKey) || 'unset';
        } catch (_error) {
            return 'unset';
        }
    }

    function setConsent(value) {
        try {
            window.localStorage.setItem(consentKey, value);
        } catch (_error) {}
        const banner = document.getElementById('cookieConsentBanner');
        if (banner) {
            banner.hidden = true;
        }
        if (value === 'accepted') {
            flushPendingMetrics();
        } else {
            pendingMetrics.clear();
        }
    }

    function renderBanner() {
        if (getConsent() !== 'unset' || document.getElementById('cookieConsentBanner')) return;
        const banner = document.createElement('div');
        banner.id = 'cookieConsentBanner';
        banner.setAttribute('role', 'dialog');
        banner.setAttribute('aria-live', 'polite');
        banner.style.cssText = 'position:fixed;left:16px;right:16px;bottom:16px;z-index:9999;background:#0A1A2F;color:#FFFCF5;padding:14px 16px;border-radius:16px;box-shadow:0 18px 48px rgba(10,26,47,0.24);display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;font-family:Georgia,serif;';
        banner.innerHTML = '<div style="max-width:820px;"><strong>Cookie notice</strong> This site uses essential cookies and an optional performance cookie to measure Core Web Vitals for SEO quality. No advertising or cross-site tracking is used.</div><div style="display:flex;gap:8px;flex-wrap:wrap;"><button type="button" data-consent="accept" style="padding:10px 14px;border-radius:999px;border:none;background:#C4A267;color:#0A1A2F;font-weight:700;cursor:pointer;">Allow performance</button><button type="button" data-consent="reject" style="padding:10px 14px;border-radius:999px;border:1px solid rgba(255,255,255,0.24);background:transparent;color:#FFFCF5;font-weight:700;cursor:pointer;">Essential only</button></div>';
        document.body.appendChild(banner);
        banner.querySelector('[data-consent="accept"]').addEventListener('click', () => setConsent('accepted'));
        banner.querySelector('[data-consent="reject"]').addEventListener('click', () => setConsent('rejected'));
    }

    function getRating(metricName, value) {
        const threshold = thresholds[metricName];
        if (!threshold) return 'needs-improvement';
        if (value <= threshold.good) return 'good';
        if (value > threshold.poor) return 'poor';
        return 'needs-improvement';
    }

    function submitMetric(payload) {
        const body = new Blob([JSON.stringify(payload)], { type: 'application/json' });
        if (!navigator.sendBeacon || !navigator.sendBeacon('/api/seo/vitals', body)) {
            fetch('/api/seo/vitals', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
                keepalive: true
            }).catch(() => {});
        }
    }

    function flushPendingMetrics() {
        for (const payload of pendingMetrics.values()) {
            submitMetric(payload);
        }
        pendingMetrics.clear();
    }

    function emitMetric(metricName, value, metadata) {
        if (!Number.isFinite(value)) return;
        const payload = {
            canonicalPath,
            metricName,
            metricValue: Number(value.toFixed(4)),
            metricRating: getRating(metricName, value),
            metadata: metadata || {}
        };

        if (getConsent() !== 'accepted') {
            pendingMetrics.set(metricName, payload);
            return;
        }

        submitMetric(payload);
    }

    function observePaintMetrics() {
        if (!('PerformanceObserver' in window)) return;
        try {
            new PerformanceObserver((list) => {
                for (const entry of list.getEntries()) {
                    if (entry.name === 'first-contentful-paint') {
                        emitMetric('FCP', entry.startTime, { entryType: entry.entryType });
                    }
                }
            }).observe({ type: 'paint', buffered: true });
        } catch (_error) {}

        try {
            let clsValue = 0;
            new PerformanceObserver((list) => {
                for (const entry of list.getEntries()) {
                    if (!entry.hadRecentInput) {
                        clsValue += entry.value || 0;
                    }
                }
                emitMetric('CLS', clsValue, { entryCount: list.getEntries().length });
            }).observe({ type: 'layout-shift', buffered: true });
        } catch (_error) {}

        try {
            new PerformanceObserver((list) => {
                const entries = list.getEntries();
                const lastEntry = entries[entries.length - 1];
                if (lastEntry) {
                    emitMetric('LCP', lastEntry.startTime, { element: lastEntry.element ? lastEntry.element.tagName : null });
                }
            }).observe({ type: 'largest-contentful-paint', buffered: true });
        } catch (_error) {}

        try {
            new PerformanceObserver((list) => {
                const interactions = list.getEntries().filter((entry) => entry.interactionId);
                if (interactions.length) {
                    const worst = interactions.reduce((max, entry) => Math.max(max, entry.duration || 0), 0);
                    emitMetric('INP', worst, { interactionCount: interactions.length });
                }
            }).observe({ type: 'event', buffered: true, durationThreshold: 40 });
        } catch (_error) {}
    }

    const navigationEntry = performance.getEntriesByType('navigation')[0];
    if (navigationEntry && Number.isFinite(navigationEntry.responseStart)) {
        emitMetric('TTFB', navigationEntry.responseStart, { transferSize: navigationEntry.transferSize || 0 });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', renderBanner, { once: true });
    } else {
        renderBanner();
    }

    observePaintMetrics();
})();
</script>`;
}

function renderJsonLd(data) {
  return `<script type="application/ld+json">${JSON.stringify(data)}</script>`;
}

function extractRenderedTitle(html) {
  const match = String(html).match(/<title>([\s\S]*?)<\/title>/i);
  if (!match) {
    return '';
  }

  return normalizeWhitespace(decodeHtmlEntities(match[1]));
}

function validateRenderedTitle({ pathname, html, titleRegistry, minLength = 20 }) {
  const title = extractRenderedTitle(html);
  const assessment = assessTitleQuality(title, {
    minLength,
    maxLength: SEO_TITLE_HARD_MAX,
    requireBrand: true,
  });

  if (!assessment.ok) {
    throw new Error(`SEO title validation failed for ${pathname}: ${assessment.issues.join('; ')}`);
  }

  if (titleRegistry) {
    const titleKey = assessment.normalized.toLowerCase();
    const existingPath = titleRegistry.get(titleKey);
    if (existingPath) {
      throw new Error(`Duplicate SEO title detected for ${pathname} and ${existingPath}: ${assessment.normalized}`);
    }

    titleRegistry.set(titleKey, pathname);
  }

  return assessment.normalized;
}

function buildOrganizationJsonLd() {
  return {
    '@context': 'https://schema.org',
    '@type': ORGANIZATION_SCHEMA_TYPE,
    name: BRAND_NAME,
    url: SITE_ORIGIN,
    email: CONTACT.email,
    telephone: CONTACT.phone,
    foundingDate: process.env.SEO_TOOLKIT_FOUNDED_YEAR || '1986',
    address: {
      '@type': 'PostalAddress',
      streetAddress: OFFICE_ADDRESS_LINE1,
      addressLocality: PRIMARY_CITY,
      addressRegion: REGION_NAME,
      postalCode: POSTAL_CODE,
      addressCountry: COUNTRY_CODE,
    },
  };
}

function renderHead({
  title,
  description,
  pathname,
  type = 'website',
  image,
  robots = 'index, follow',
  jsonLd = [],
  prevPath = null,
  nextPath = null,
  alternates = null,
  publishedDate = null,
  lastModified = null,
}) {
  const canonicalUrl = getCanonicalUrl(pathname);
  const socialImage = toAbsoluteUrl(image && (image.socialUrl || image.url) ? (image.socialUrl || image.url) : image);
  const socialImageAlt = image && image.alt ? image.alt : title;
  const socialImageType = image && (image.socialMimeType || image.mimeType) ? (image.socialMimeType || image.mimeType) : 'image/jpeg';
  const socialImageWidth = image && (image.socialWidth || image.width) ? (image.socialWidth || image.width) : ARTICLE_IMAGE_WIDTH;
  const socialImageHeight = image && (image.socialHeight || image.height) ? (image.socialHeight || image.height) : ARTICLE_IMAGE_HEIGHT;
  const licenseLink = image && image.licenseUrl
    ? `<link rel="license" href="${escapeHtml(image.licenseUrl)}">`
    : '';
  const copyrightMeta = image && image.copyrightNotice
    ? `<meta name="copyright" content="${escapeHtml(image.copyrightNotice)}">`
    : '';
  const structuredData = Array.isArray(jsonLd) ? jsonLd.filter(Boolean) : [jsonLd].filter(Boolean);
  const hreflangAlternates = Array.isArray(alternates) && alternates.length ? alternates : getHreflangAlternates(pathname);
  const linkAlternates = hreflangAlternates
    .map((alternate) => `<link rel="alternate" hreflang="${escapeHtml(alternate.hrefLang)}" href="${escapeHtml(alternate.href)}">`)
    .join('\n    ');
  const paginationLinks = [
    prevPath ? `<link rel="prev" href="${escapeHtml(getCanonicalUrl(prevPath))}">` : '',
    nextPath ? `<link rel="next" href="${escapeHtml(getCanonicalUrl(nextPath))}">` : '',
  ].filter(Boolean).join('\n    ');
  const normalizedLastModified = lastModified ? formatIsoDate(lastModified) : null;
  const normalizedPublishedDate = publishedDate ? formatIsoDate(publishedDate) : normalizedLastModified;
  const globalStructuredData = [
    buildOrganizationJsonLd(),
    {
      '@context': 'https://schema.org',
      '@type': 'WebPage',
      name: title,
      description,
      url: canonicalUrl,
      datePublished: normalizedPublishedDate,
      dateModified: normalizedLastModified || normalizedPublishedDate,
      inLanguage: CONTENT_LANGUAGE,
      isPartOf: SITE_ORIGIN,
    },
  ];
  const allStructuredData = globalStructuredData.concat(structuredData);

  return `
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="Content-Language" content="${escapeHtml(CONTENT_LANGUAGE)}">
    <title>${escapeHtml(title)}</title>
    <meta name="description" content="${escapeHtml(description)}">
    <meta name="robots" content="${escapeHtml(robots)}">
    ${renderVerificationMetaTags()}
    <link rel="canonical" href="${escapeHtml(canonicalUrl)}">
    ${linkAlternates}
    ${paginationLinks}
    <link rel="icon" href="${escapeHtml(BRAND_ICON_PATH)}" type="image/png">
    <meta property="og:locale" content="${escapeHtml(OG_LOCALE)}">
    <meta property="og:type" content="${escapeHtml(type)}">
    <meta property="og:title" content="${escapeHtml(title)}">
    <meta property="og:description" content="${escapeHtml(description)}">
    <meta property="og:url" content="${escapeHtml(canonicalUrl)}">
    <meta property="og:site_name" content="${escapeHtml(BRAND_NAME)}">
    <meta property="og:image" content="${escapeHtml(socialImage)}">
    <meta property="og:image:secure_url" content="${escapeHtml(socialImage)}">
    <meta property="og:image:type" content="${escapeHtml(socialImageType)}">
    <meta property="og:image:width" content="${escapeHtml(String(socialImageWidth))}">
    <meta property="og:image:height" content="${escapeHtml(String(socialImageHeight))}">
    <meta property="og:image:alt" content="${escapeHtml(socialImageAlt)}">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="${escapeHtml(title)}">
    <meta name="twitter:description" content="${escapeHtml(description)}">
    <meta name="twitter:image" content="${escapeHtml(socialImage)}">
    <meta name="twitter:image:alt" content="${escapeHtml(socialImageAlt)}">
    ${licenseLink}
    ${copyrightMeta}
    ${normalizedLastModified ? `<meta name="last-modified" content="${escapeHtml(normalizedLastModified)}">` : ''}
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;600;700&family=Cormorant+Garamond:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        :root {
            --deep-navy: #0A1A2F;
            --navy-soft: #173458;
            --cream: #F8F4E9;
            --warm-white: #FFFCF5;
            --burnished-gold: #C4A267;
            --burnished-gold-dark: #9C7740;
            --charcoal: #313131;
            --line: rgba(10, 26, 47, 0.12);
            --shadow: 0 18px 48px rgba(10, 26, 47, 0.12);
            --success: #1d6f42;
            --success-soft: #e8f5ec;
        }
        * { box-sizing: border-box; }
        html { color-scheme: light; }
        body {
            margin: 0;
            font-family: 'Cormorant Garamond', serif;
            background:
                radial-gradient(circle at top, rgba(196, 162, 103, 0.14), transparent 28%),
                linear-gradient(180deg, #fbf8f0 0%, var(--cream) 100%);
            color: var(--charcoal);
            line-height: 1.7;
        }
        a { color: inherit; text-decoration: none; }
        img { max-width: 100%; display: block; }
        .site-shell { min-height: 100vh; }
        .nav {
            position: sticky;
            top: 0;
            z-index: 20;
            backdrop-filter: blur(16px);
            background: rgba(255, 252, 245, 0.9);
            border-bottom: 1px solid rgba(196, 162, 103, 0.24);
        }
        .nav-inner,
        .hero-inner,
        .content-inner,
        .footer-inner {
            width: min(1120px, calc(100% - 2rem));
            margin: 0 auto;
        }
        .nav-inner {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            padding: 0.9rem 0;
        }
        .brand {
            display: inline-flex;
            align-items: center;
            gap: 0.8rem;
            font-family: 'Playfair Display', serif;
            color: var(--deep-navy);
            font-size: 1.05rem;
            letter-spacing: 0.02em;
        }
        .brand img {
            width: 42px;
            height: 42px;
            object-fit: contain;
        }
        .nav-links {
            display: flex;
            align-items: center;
            gap: 1.2rem;
            flex-wrap: wrap;
            justify-content: flex-end;
            font-size: 1rem;
        }
        .nav-links a { color: var(--deep-navy); opacity: 0.84; }
        .nav-links a[aria-current="page"] {
            opacity: 1;
            color: var(--burnished-gold-dark);
            font-weight: 600;
        }
        .hero { padding: 4.8rem 0 2.5rem; }
        .hero-card {
            background: linear-gradient(140deg, var(--deep-navy) 0%, var(--navy-soft) 62%, #284f77 100%);
            color: var(--warm-white);
            border-radius: 28px;
            overflow: hidden;
            box-shadow: var(--shadow);
            position: relative;
            isolation: isolate;
        }
        .hero-card::before,
        .hero-card::after {
            content: '';
            position: absolute;
            border-radius: 999px;
            opacity: 0.18;
            pointer-events: none;
        }
        .hero-card::before {
            width: 360px;
            height: 360px;
            right: -120px;
            top: -150px;
            background: radial-gradient(circle, var(--burnished-gold) 0%, transparent 70%);
        }
        .hero-card::after {
            width: 260px;
            height: 260px;
            left: -100px;
            bottom: -120px;
            background: radial-gradient(circle, #ffffff 0%, transparent 72%);
        }
        .hero-inner { padding: 3.4rem 0 2rem; }
        .hero-copy {
            position: relative;
            z-index: 1;
            max-width: 760px;
            padding: 0 2rem 1rem;
        }
        .eyebrow {
            display: inline-flex;
            align-items: center;
            gap: 0.5rem;
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 999px;
            padding: 0.35rem 0.9rem;
            font-size: 0.92rem;
            letter-spacing: 0.03em;
            color: rgba(255, 255, 255, 0.88);
            background: rgba(255, 255, 255, 0.08);
        }
        h1, h2, h3, h4 {
            font-family: 'Playfair Display', serif;
            color: var(--deep-navy);
            margin: 0;
            line-height: 1.15;
        }
        .hero h1 {
            color: var(--warm-white);
            font-size: clamp(2.4rem, 5vw, 4.2rem);
            margin-top: 1rem;
        }
        .hero p {
            margin: 1.15rem 0 0;
            font-size: 1.15rem;
            color: rgba(255, 255, 255, 0.9);
            max-width: 62ch;
        }
        .hero-meta {
            display: flex;
            flex-wrap: wrap;
            gap: 0.8rem;
            margin-top: 1.6rem;
        }
        .hero-meta span {
            display: inline-flex;
            align-items: center;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.1);
            padding: 0.5rem 0.9rem;
            color: rgba(255, 255, 255, 0.92);
        }
        .content-inner { padding: 0 0 4rem; }
        .grid { display: grid; gap: 1.6rem; }
        .post-grid { grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }
        .two-col { grid-template-columns: minmax(0, 1.45fr) minmax(280px, 0.95fr); align-items: start; }
        .card,
        .article-card,
        .summary-card,
        .module-card,
        .cta-card,
        .lead-card {
            background: rgba(255, 252, 245, 0.92);
            border: 1px solid var(--line);
            border-radius: 22px;
            box-shadow: 0 8px 24px rgba(10, 26, 47, 0.06);
        }
        .summary-card,
        .lead-card,
        .module-card { overflow: hidden; height: 100%; }
        .summary-card:hover {
            transform: translateY(-4px);
            transition: transform 180ms ease, box-shadow 180ms ease;
            box-shadow: 0 18px 38px rgba(10, 26, 47, 0.12);
        }
        .summary-image,
        .article-cover-media {
            aspect-ratio: 16 / 9;
            background: linear-gradient(135deg, var(--deep-navy), var(--burnished-gold));
            overflow: hidden;
        }
        .article-cover { margin: 0; }
        .article-cover-media { aspect-ratio: 16 / 7; }
        .summary-image img,
        .article-cover-media img { width: 100%; height: 100%; object-fit: cover; }
        .article-cover-note {
            margin: 0;
            padding: 0.85rem 1.15rem 1rem;
            font-size: 0.9rem;
            color: rgba(23, 52, 88, 0.8);
            background: rgba(255, 252, 245, 0.98);
            border-top: 1px solid rgba(10, 26, 47, 0.08);
        }
        .article-cover-note a {
            color: var(--navy-soft);
            text-decoration: underline;
            text-underline-offset: 0.12em;
        }
        .summary-body,
        .module-card,
        .lead-card,
        .cta-card,
        .card { padding: 1.4rem; }
        .article-body { padding: 1.8rem; }
        .meta-row {
            display: flex;
            gap: 0.7rem;
            flex-wrap: wrap;
            align-items: center;
            color: var(--burnished-gold-dark);
            font-size: 0.98rem;
            margin-bottom: 0.8rem;
        }
        .pill {
            display: inline-flex;
            align-items: center;
            border-radius: 999px;
            padding: 0.2rem 0.7rem;
            background: rgba(196, 162, 103, 0.14);
            color: var(--burnished-gold-dark);
        }
        .summary-card h2,
        .summary-card h3 { font-size: 1.55rem; margin-bottom: 0.75rem; }
        .summary-card p,
        .lede,
        .article-content p,
        .article-content li,
        .body-copy,
        .module-list li,
        .help-copy { font-size: 1.08rem; }
        .cta-link {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            color: var(--burnished-gold-dark);
            font-weight: 600;
            margin-top: 0.8rem;
        }
        .article-layout { display: grid; gap: 1.5rem; grid-template-columns: minmax(0, 1fr); }
        .article-card { overflow: hidden; }
        .article-content h2,
        .article-content h3,
        .article-content h4 { margin: 1.6rem 0 0.7rem; }
        .article-content a {
            color: var(--burnished-gold-dark);
            text-decoration: underline;
            text-underline-offset: 0.15em;
        }
        .article-content blockquote {
            margin: 1.5rem 0;
            padding: 1rem 1.2rem;
            border-left: 4px solid var(--burnished-gold);
            background: rgba(196, 162, 103, 0.08);
            border-radius: 0 16px 16px 0;
        }
        .article-content ul,
        .article-content ol,
        .module-list { padding-left: 1.25rem; }
        .breadcrumb {
            display: flex;
            gap: 0.55rem;
            flex-wrap: wrap;
            color: rgba(255, 255, 255, 0.82);
            font-size: 0.98rem;
        }
        .breadcrumb a { color: rgba(255, 255, 255, 0.92); }
        .section-title { font-size: clamp(1.8rem, 3vw, 2.5rem); margin-bottom: 0.6rem; }
        .section-copy { margin: 0 0 1.6rem; max-width: 70ch; font-size: 1.08rem; }
        .stack { display: grid; gap: 1rem; }
        .module-card h2,
        .module-card h3,
        .lead-card h2,
        .cta-card h2 { margin-bottom: 0.8rem; }
        .module-list { margin: 0; }
        .module-list li + li { margin-top: 0.7rem; }
        .lead-form { display: grid; gap: 0.85rem; margin-top: 1rem; }
        .lead-form label {
            display: grid;
            gap: 0.35rem;
            color: var(--deep-navy);
            font-size: 0.98rem;
        }
        .lead-form input,
        .lead-form textarea {
            width: 100%;
            padding: 0.85rem 0.95rem;
            border-radius: 14px;
            border: 1px solid rgba(10, 26, 47, 0.16);
            background: rgba(255, 255, 255, 0.86);
            font: inherit;
            color: var(--charcoal);
        }
        .lead-form textarea { min-height: 120px; resize: vertical; }
        .lead-form button {
            appearance: none;
            border: none;
            border-radius: 999px;
            background: linear-gradient(135deg, var(--burnished-gold-dark), var(--burnished-gold));
            color: #fff;
            font: inherit;
            font-weight: 600;
            padding: 0.9rem 1.2rem;
            cursor: pointer;
        }
        .lead-status {
            display: none;
            border-radius: 14px;
            padding: 0.85rem 1rem;
            margin-top: 0.75rem;
            font-size: 0.98rem;
        }
        .lead-status[data-state="success"] {
            display: block;
            background: var(--success-soft);
            color: var(--success);
        }
        .lead-status[data-state="error"] {
            display: block;
            background: #fce9e9;
            color: #8f2727;
        }
        .meta-card {
            display: grid;
            gap: 0.9rem;
            padding: 1.2rem 1.4rem;
        }
        .meta-card-row {
            display: flex;
            align-items: center;
            gap: 0.9rem;
        }
        .meta-avatar {
            width: 56px;
            height: 56px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: linear-gradient(135deg, var(--deep-navy), var(--burnished-gold));
            color: var(--warm-white);
            font-family: 'Playfair Display', serif;
            font-size: 1.15rem;
            font-weight: 700;
        }
        .meta-card p {
            margin: 0;
        }
        .badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.55rem;
        }
        .badge-row span {
            display: inline-flex;
            align-items: center;
            border-radius: 999px;
            padding: 0.35rem 0.75rem;
            background: rgba(196, 162, 103, 0.14);
            color: var(--burnished-gold-dark);
            font-size: 0.96rem;
        }
        .cta-list {
            display: grid;
            gap: 0.6rem;
            margin: 1rem 0 0;
        }
        .cta-list a {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            color: var(--burnished-gold-dark);
            font-weight: 600;
        }
        .pagination {
            display: flex;
            flex-wrap: wrap;
            gap: 0.6rem;
            margin-top: 1.6rem;
        }
        .pagination a {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-width: 2.5rem;
            padding: 0.65rem 0.95rem;
            border-radius: 999px;
            border: 1px solid rgba(10, 26, 47, 0.16);
            background: rgba(255, 255, 255, 0.88);
            color: var(--deep-navy);
            font-weight: 600;
        }
        .pagination a[aria-current="page"] {
            background: var(--deep-navy);
            color: var(--warm-white);
            border-color: var(--deep-navy);
        }
        .feedback-actions {
            display: flex;
            flex-wrap: wrap;
            gap: 0.65rem;
            margin-bottom: 0.85rem;
        }
        .feedback-actions button {
            appearance: none;
            border: 1px solid rgba(10, 26, 47, 0.14);
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.86);
            color: var(--deep-navy);
            font: inherit;
            font-weight: 600;
            padding: 0.7rem 1rem;
            cursor: pointer;
        }
        .feedback-actions button[aria-pressed="true"] {
            background: var(--deep-navy);
            color: var(--warm-white);
            border-color: var(--deep-navy);
        }
        .citation-list {
            margin: 0;
            padding-left: 1.2rem;
        }
        .citation-list li + li {
            margin-top: 0.55rem;
        }
        .citation-list a {
            color: var(--burnished-gold-dark);
            text-decoration: underline;
            text-underline-offset: 0.15em;
        }
        .footer {
            border-top: 1px solid rgba(196, 162, 103, 0.22);
            background: rgba(255, 252, 245, 0.92);
        }
        .footer-inner {
            padding: 1.6rem 0 2.4rem;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            gap: 1rem;
            color: rgba(49, 49, 49, 0.84);
        }
        .footer-links {
            display: flex;
            flex-wrap: wrap;
            gap: 0.8rem 1rem;
        }
        @media (max-width: 960px) {
            .two-col { grid-template-columns: minmax(0, 1fr); }
        }
        @media (max-width: 720px) {
            .nav-inner { align-items: flex-start; flex-direction: column; }
            .nav-links { justify-content: flex-start; }
            .hero-copy, .article-body { padding-left: 1.2rem; padding-right: 1.2rem; }
            .hero { padding-top: 2rem; }
        }
    </style>
    ${allStructuredData.map(renderJsonLd).join('\n    ')}
    ${renderSeoRuntimeScript(pathname)}
</head>`;
}

function renderResponsiveImage(asset, { alt, loading = 'lazy', decoding = 'async', fetchpriority = 'auto', className = '' } = {}) {
  const imgClass = className ? ` class="${className}"` : '';
  const imgTag = `<img src="${escapeHtml(asset.publicPath)}" alt="${escapeHtml(alt || asset.alt || '')}" loading="${escapeHtml(loading)}" decoding="${escapeHtml(decoding)}" fetchpriority="${escapeHtml(fetchpriority)}" width="${asset.width}" height="${asset.height}"${imgClass}>`;

  if (asset.webpPublicPath) {
    return `<picture>
        <source srcset="${escapeHtml(asset.webpPublicPath)}" type="image/webp">
        ${imgTag}
    </picture>`;
  }

  return imgTag;
}

function buildStructuredImageObject(asset) {
  const imageObject = {
    '@type': 'ImageObject',
    url: asset.socialUrl || asset.url,
    contentUrl: asset.url,
    width: asset.socialWidth || asset.width,
    height: asset.socialHeight || asset.height,
    caption: asset.caption || asset.alt,
    representativeOfPage: true,
  };

  if (asset.creditText) {
    imageObject.creditText = asset.creditText;
  }
  if (asset.copyrightNotice) {
    imageObject.copyrightNotice = asset.copyrightNotice;
  }
  if (asset.licenseUrl) {
    imageObject.license = asset.licenseUrl;
  }
  if (asset.acquireLicensePage) {
    imageObject.acquireLicensePage = asset.acquireLicensePage;
  }
  if (asset.creatorName) {
    imageObject.creator = {
      '@type': 'Person',
      name: asset.creatorName,
    };
    if (asset.creatorUrl) {
      imageObject.creator.url = asset.creatorUrl;
    }
  }

  return imageObject;
}

function renderArticleImageCredit(asset) {
  if (!asset || !asset.creditText) {
    return '';
  }

  const creatorHtml = asset.creatorName
    ? (asset.creatorUrl
      ? `<a href="${escapeHtml(asset.creatorUrl)}" rel="nofollow noopener noreferrer" target="_blank">${escapeHtml(asset.creatorName)}</a>`
      : escapeHtml(asset.creatorName))
    : escapeHtml(asset.creditText);
  const sourceHtml = asset.acquireLicensePage
    ? `<a href="${escapeHtml(asset.acquireLicensePage)}" rel="nofollow noopener noreferrer" target="_blank">${escapeHtml(asset.sourceProvider || 'source')}</a>`
    : escapeHtml(asset.sourceProvider || 'source');
  const licenseHtml = asset.licenseUrl
    ? `<a href="${escapeHtml(asset.licenseUrl)}" rel="nofollow noopener noreferrer" target="_blank">${escapeHtml(asset.licenseLabel || 'license')}</a>`
    : escapeHtml(asset.licenseLabel || '');

  return `<figcaption class="article-cover-note">Image credit: ${creatorHtml} via ${sourceHtml}${licenseHtml ? `, ${licenseHtml}` : ''}.</figcaption>`;
}

function renderNav(currentPage) {
  const links = [
    { href: '/', label: 'Home', id: 'home' },
    { href: '/services', label: 'Services', id: 'services' },
    { href: '/about', label: 'About', id: 'about' },
    { href: '/blog', label: 'Blog', id: 'blog' },
    { href: '/#contact', label: 'Contact', id: 'contact' },
  ];

  return `
    <nav class="nav">
        <div class="nav-inner">
            <a class="brand" href="/" aria-label="${escapeHtml(`${BRAND_NAME} home`)}">
                <img src="${escapeHtml(BRAND_LOGO_PATH)}" alt="${escapeHtml(`${BRAND_NAME} logo`)}">
                <span>${escapeHtml(BRAND_NAME)}</span>
            </a>
            <div class="nav-links">
                ${links
                  .map((link) => `<a href="${link.href}"${link.id === currentPage ? ' aria-current="page"' : ''}>${link.label}</a>`)
                  .join('')}
            </div>
        </div>
    </nav>`;
}

function renderFooter() {
  return `
    <footer class="footer">
        <div class="footer-inner">
            <div>
                <strong>${escapeHtml(BRAND_NAME)}</strong><br>
                ${escapeHtml(OFFICE_ADDRESS)}
            </div>
            <div class="footer-links">
                <a href="tel:${escapeHtml(CONTACT.phone.replace(/\s+/g, ''))}">${escapeHtml(CONTACT.phone)}</a>
                <a href="mailto:${escapeHtml(CONTACT.email)}">${escapeHtml(CONTACT.email)}</a>
                <a href="/about">About</a>
                <a href="/editorial-policy">Editorial Policy</a>
                <a href="/privacy">Privacy Policy</a>
            </div>
        </div>
    </footer>`;
}

function renderLeadForm({ title, message, pageFamily, canonicalPath }) {
  return `
    <section class="lead-card">
        <h2>${escapeHtml(title)}</h2>
        <p class="help-copy">${escapeHtml(message)}</p>
        <form class="lead-form" data-lead-form data-page-family="${escapeHtml(pageFamily)}" data-canonical-path="${escapeHtml(canonicalPath)}">
            <input type="hidden" name="pageFamily" value="${escapeHtml(pageFamily)}">
            <input type="hidden" name="landingPath" value="${escapeHtml(canonicalPath)}">
            <label>
                Name
                <input type="text" name="name" required placeholder="Your name">
            </label>
            <label>
                Email
                <input type="email" name="email" required placeholder="you@example.com">
            </label>
            <label>
                Phone
                <input type="tel" name="phone" placeholder="Optional phone number">
            </label>
            <label>
                Message
                <textarea name="message" required placeholder="Tell us what you need help with"></textarea>
            </label>
            <button type="submit">Request Consultation</button>
            <div class="lead-status" aria-live="polite"></div>
        </form>
    </section>`;
}

function renderBylineCard({ label, readTimeMinutes, lastUpdated, qualityScore, reviewStatus }) {
  return `
    <section class="cta-card meta-card">
        <div class="meta-card-row">
            <div class="meta-avatar" aria-hidden="true">${escapeHtml(BRAND_INITIALS)}</div>
            <div>
                <p><strong>${escapeHtml(label)}</strong></p>
                <p>${escapeHtml(`${readTimeMinutes} min read`)} · Updated ${escapeHtml(formatDisplayDate(lastUpdated || new Date()))}</p>
            </div>
        </div>
        <div class="badge-row">
            <span>${escapeHtml(`Quality gate ${qualityScore}/100`)}</span>
            <span>${escapeHtml(reviewStatus === 'approved' ? 'Specialist reviewed' : 'Editorial policy applied')}</span>
        </div>
        <p class="help-copy">Structured by ${escapeHtml(BRAND_NAME)} under the public <a href="/editorial-policy">editorial policy</a> for ${escapeHtml(BRAND_FOCUS_AREAS)}.</p>
    </section>`;
}

function renderProTipsSection(proTips) {
  if (!Array.isArray(proTips) || !proTips.length) {
    return '';
  }

  return `
    <section class="module-card">
        <h2>Pro Tips</h2>
        <ul class="module-list">
            ${proTips.map((tip) => `<li>${escapeHtml(tip)}</li>`).join('')}
        </ul>
    </section>`;
}

function renderFreshnessSection(page) {
  if (!normalizeWhitespace(page && page.freshnessNote ? page.freshnessNote : '')) {
    return '';
  }

  const refreshedAt = page && page.growthOptimizedAt
    ? formatDisplayDate(page.growthOptimizedAt)
    : formatDisplayDate(page.updatedAt || new Date());

  return `
    <section class="module-card">
        <h2>Recent Update</h2>
        <p class="body-copy">${escapeHtml(page.freshnessNote)}</p>
        <p class="help-copy">Refreshed ${escapeHtml(refreshedAt)} through the toolkit improvement loop.</p>
    </section>`;
}

function renderCitationSection(citations) {
  const normalizedCitations = Array.isArray(citations)
    ? citations.filter((citation) => citation && citation.label && citation.url)
    : [];

  if (!normalizedCitations.length) {
    return '';
  }

  return `
    <section class="cta-card">
        <h2>Primary Sources</h2>
        <ol class="citation-list">
            ${normalizedCitations.map((citation) => `<li><a href="${escapeHtml(citation.url)}" rel="noopener noreferrer">${escapeHtml(citation.label)}</a></li>`).join('')}
        </ol>
    </section>`;
}

function renderFeedbackWidget({ canonicalPath, pageFamily }) {
  return `
    <section class="cta-card">
        <h2>Was This Helpful?</h2>
        <form class="lead-form" data-feedback-form data-page-family="${escapeHtml(pageFamily)}" data-canonical-path="${escapeHtml(canonicalPath)}">
            <input type="hidden" name="response" value="">
            <div class="feedback-actions" role="group" aria-label="Page feedback">
                <button type="button" data-feedback-response="helpful" aria-pressed="false">Yes</button>
                <button type="button" data-feedback-response="not_helpful" aria-pressed="false">No</button>
            </div>
            <label>
                Suggest an improvement
                <textarea name="suggestion" placeholder="Optional: tell us what was missing, unclear, or inaccurate"></textarea>
            </label>
            <button type="submit">Send Feedback</button>
            <div class="lead-status" aria-live="polite"></div>
        </form>
    </section>`;
}

function renderInteractionScript() {
  return `
    <script>
        (() => {
            let csrfTokenPromise;
            const getCsrfToken = async () => {
                if (!csrfTokenPromise) {
                    csrfTokenPromise = fetch('/api/session/csrf', { credentials: 'same-origin' })
                        .then((response) => response.json())
                        .then((payload) => payload.csrfToken);
                }
                return csrfTokenPromise;
            };
            const leadForms = document.querySelectorAll('[data-lead-form]');
            leadForms.forEach((form) => {
                form.addEventListener('submit', async (event) => {
                    event.preventDefault();
                    const status = form.querySelector('.lead-status');
                    const payload = Object.fromEntries(new FormData(form).entries());
                    payload.pageFamily = form.dataset.pageFamily || payload.pageFamily || '';
                    payload.landingPath = form.dataset.canonicalPath || payload.landingPath || '';
                    payload.referrer = document.referrer || '';

                    status.removeAttribute('data-state');
                    status.textContent = '';

                    try {
                        const csrfToken = await getCsrfToken();
                        const response = await fetch('/api/leads', {
                            method: 'POST',
                            credentials: 'same-origin',
                            headers: {
                                'Content-Type': 'application/json',
                                'X-CSRF-Token': csrfToken
                            },
                            body: JSON.stringify(payload),
                        });
                        const data = await response.json().catch(() => ({}));
                        if (!response.ok) {
                            throw new Error(data.message || 'Failed to submit your request.');
                        }

                        form.reset();
                        status.dataset.state = 'success';
                        status.textContent = ${JSON.stringify(`Your request was recorded. ${BRAND_NAME} will follow up shortly.`)};
                    } catch (error) {
                        status.dataset.state = 'error';
                        status.textContent = error.message || 'Failed to submit your request.';
                    }
                });
            });

            const feedbackForms = document.querySelectorAll('[data-feedback-form]');
            feedbackForms.forEach((form) => {
                const status = form.querySelector('.lead-status');
                const responseField = form.querySelector('input[name="response"]');
                const buttons = form.querySelectorAll('[data-feedback-response]');
                buttons.forEach((button) => {
                    button.addEventListener('click', () => {
                        responseField.value = button.dataset.feedbackResponse || '';
                        buttons.forEach((candidate) => {
                            candidate.setAttribute('aria-pressed', candidate === button ? 'true' : 'false');
                        });
                    });
                });

                form.addEventListener('submit', async (event) => {
                    event.preventDefault();
                    status.removeAttribute('data-state');
                    status.textContent = '';
                    if (!responseField.value) {
                        status.dataset.state = 'error';
                        status.textContent = 'Choose Yes or No before sending feedback.';
                        return;
                    }

                    try {
                        const csrfToken = await getCsrfToken();
                        const payload = Object.fromEntries(new FormData(form).entries());
                        payload.pageFamily = form.dataset.pageFamily || payload.pageFamily || '';
                        payload.canonicalPath = form.dataset.canonicalPath || payload.canonicalPath || '';
                        const response = await fetch('/api/pseo/feedback', {
                            method: 'POST',
                            credentials: 'same-origin',
                            headers: {
                                'Content-Type': 'application/json',
                                'X-CSRF-Token': csrfToken
                            },
                            body: JSON.stringify(payload),
                        });
                        const data = await response.json().catch(() => ({}));
                        if (!response.ok) {
                            throw new Error(data.message || 'Failed to submit your feedback.');
                        }

                        form.reset();
                        buttons.forEach((button) => button.setAttribute('aria-pressed', 'false'));
                        status.dataset.state = 'success';
                        status.textContent = 'Feedback recorded. Thank you for helping improve the page.';
                    } catch (error) {
                        status.dataset.state = 'error';
                        status.textContent = error.message || 'Failed to submit your feedback.';
                    }
                });
            });
        })();
    </script>`;
}

function renderModuleCard(title, listItems) {
  return `
    <section class="module-card">
        <h2>${escapeHtml(title)}</h2>
        <ul class="module-list">
            ${listItems.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}
        </ul>
    </section>`;
}

function renderFaqSection(faqItems) {
  if (!faqItems.length) {
    return '';
  }

  return `
    <section class="module-card">
        <h2>Frequently Asked Questions</h2>
        <div class="stack">
            ${faqItems.map((item) => `
                <article>
                    <h3>${escapeHtml(item.question)}</h3>
                    <p class="body-copy">${escapeHtml(item.answer)}</p>
                </article>`).join('')}
        </div>
    </section>`;
}

function renderRelatedLinks(relatedPaths) {
  if (!relatedPaths.length) {
    return '';
  }

  return `
    <section class="cta-card">
        <h2>Related Pages</h2>
        <div class="cta-list">
            ${relatedPaths.map((href) => `<a href="${href}">${escapeHtml(slugToLabel(href) || 'Home')}<span aria-hidden="true">→</span></a>`).join('')}
        </div>
    </section>`;
}

function renderProgrammaticPage(page) {
  const description = buildPageDescription(page);
  const title = buildMetaTitle(page);
  const breadcrumbJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: page.breadcrumbs.map((item, index) => ({
      '@type': 'ListItem',
      position: index + 1,
      name: item.name,
      item: `${SITE_ORIGIN}${item.path}`,
    })),
  };
  const schemaType = page.pageFamily === 'local_service' ? 'LocalBusiness' : 'Service';
  const mainJsonLd = page.pageFamily === 'local_service'
    ? {
        '@context': 'https://schema.org',
        '@type': 'LocalBusiness',
        name: BRAND_NAME,
        url: `${SITE_ORIGIN}${page.canonicalPath}`,
        image: [DEFAULT_SOCIAL_IMAGE],
        description,
        telephone: CONTACT.phone,
        email: CONTACT.email,
        address: {
          '@type': 'PostalAddress',
          streetAddress: OFFICE_ADDRESS_LINE1,
          addressLocality: PRIMARY_CITY,
          addressRegion: REGION_NAME,
          postalCode: POSTAL_CODE,
          addressCountry: COUNTRY_CODE,
        },
        areaServed: page.location ? page.location.name : PRIMARY_CITY,
      }
    : {
        '@context': 'https://schema.org',
        '@type': schemaType,
        name: page.name,
        provider: {
          '@type': ORGANIZATION_SCHEMA_TYPE,
          name: BRAND_NAME,
          url: SITE_ORIGIN,
        },
        serviceType: page.name,
        areaServed: SERVICE_AREA,
        description,
        url: `${SITE_ORIGIN}${page.canonicalPath}`,
      };
  const faqJsonLd = page.faq.length
    ? {
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        mainEntity: page.faq.map((item) => ({
          '@type': 'Question',
          name: item.question,
          acceptedAnswer: {
            '@type': 'Answer',
            text: item.answer,
          },
        })),
      }
    : null;

  const localProof = page.pageFamily === 'local_service'
    ? renderModuleCard('Local Proof', [
        page.localProof.officeLabel,
        page.localProof.officeAddress,
        page.localProof.serviceModel,
        ...page.localProof.trustSignals,
      ])
    : '';
  const readTimeMinutes = page.readTimeMinutes || estimateReadTimeMinutes([
    page.intro,
    page.audience,
    page.timeline,
    page.scope,
    page.proof,
  ].join(' '));

  return `<!DOCTYPE html>
<html lang="en">
${renderHead({
  title,
  description,
  pathname: page.canonicalPath,
  type: page.pageFamily === 'local_service' ? 'website' : 'service',
  jsonLd: [breadcrumbJsonLd, mainJsonLd].concat(faqJsonLd ? [faqJsonLd] : []),
  publishedDate: page.updatedAt || new Date(),
  lastModified: page.updatedAt || new Date(),
})}
<body>
    <div class="site-shell">
        ${renderNav('services')}
        <section class="hero">
            <div class="hero-inner">
                <div class="hero-card">
                    <div class="hero-copy">
                        <div class="breadcrumb">
                            ${page.breadcrumbs.map((item, index) => index === page.breadcrumbs.length - 1
                              ? `<span>${escapeHtml(item.name)}</span>`
                              : `<a href="${item.path}">${escapeHtml(item.name)}</a><span>/</span>`).join('')}
                        </div>
                        <div class="eyebrow">${escapeHtml(page.pageFamily.replace(/_/g, ' '))}</div>
                        <h1>${escapeHtml(page.name)}</h1>
                        <p class="lede">${escapeHtml(page.intro)}</p>
                        <div class="hero-meta">
                            <span>${escapeHtml(page.audience)}</span>
                            <span>${escapeHtml(`Quality ${page.qualityScore || 0}/100`)}</span>
                            <span>${escapeHtml(`Updated ${formatDisplayDate(page.updatedAt || new Date())}`)}</span>
                        </div>
                    </div>
                </div>
            </div>
        </section>
        <main class="content-inner stack">
            <section class="grid two-col">
                <div class="stack">
                    <section class="module-card">
                        <h2>Who This Page Is For</h2>
                        <p class="body-copy">${escapeHtml(page.audience)}</p>
                    </section>
                    ${renderModuleCard('Who It Is For / Eligibility', page.eligibility)}
                    ${renderModuleCard('Documents Required', page.documents)}
                    ${renderModuleCard('Step-by-Step Process', page.process)}
                    <section class="module-card">
                        <h2>Timelines & Deadlines</h2>
                        <p class="body-copy">${escapeHtml(page.timeline)}</p>
                    </section>
                    ${renderModuleCard('Penalties & Common Failure States', page.penalties)}
                    <section class="module-card">
                        <h2>Scope of ${escapeHtml(BRAND_NAME)} Service</h2>
                        <p class="body-copy">${escapeHtml(page.scope)}</p>
                    </section>
                    ${renderFreshnessSection(page)}
                    ${renderProTipsSection(page.proTips || [])}
                    <section class="module-card">
                        <h2>Trust & Proof Block</h2>
                        <p class="body-copy">${escapeHtml(page.proof)}</p>
                    </section>
                    ${localProof}
                    ${renderFaqSection(page.faq)}
                </div>
                <div class="stack">
                    ${renderBylineCard({
                      label: EDITORIAL_DESK_LABEL,
                      readTimeMinutes,
                      lastUpdated: page.updatedAt || new Date(),
                      qualityScore: page.qualityScore || 0,
                      reviewStatus: page.reviewStatus || 'not_required',
                    })}
                    ${renderLeadForm({
                      title: `Talk to ${BRAND_NAME}`,
                      message: page.cta || 'Share your requirement and the team will outline the next step.',
                      pageFamily: page.pageFamily,
                      canonicalPath: page.canonicalPath,
                    })}
                    ${renderRelatedLinks(page.relatedPaths || [])}
                    ${renderCitationSection(page.citations || [])}
                    ${renderFeedbackWidget({
                      canonicalPath: page.canonicalPath,
                      pageFamily: page.pageFamily,
                    })}
                    <section class="cta-card">
                        <h2>Contact</h2>
                        <p class="body-copy">Phone: <a href="tel:${escapeHtml(CONTACT.phone.replace(/\s+/g, ''))}">${escapeHtml(CONTACT.phone)}</a></p>
                        <p class="body-copy">Email: <a href="mailto:${escapeHtml(CONTACT.email)}">${escapeHtml(CONTACT.email)}</a></p>
                        <p class="body-copy">Office: ${escapeHtml(OFFICE_ADDRESS)}</p>
                    </section>
                </div>
            </section>
        </main>
        ${renderFooter()}
    </div>
    ${renderInteractionScript()}
</body>
</html>`;
}

function renderProgrammaticIndexPage({ title, heroTitle, heroCopy, pathname, pages, eyebrow, metaTitleBase }) {
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'CollectionPage',
    name: title,
    url: `${SITE_ORIGIN}${pathname}`,
    description: heroCopy,
    mainEntity: {
      '@type': 'ItemList',
      itemListElement: pages.map((page, index) => ({
        '@type': 'ListItem',
        position: index + 1,
        name: page.name,
        url: `${SITE_ORIGIN}${page.canonicalPath}`,
      })),
    },
  };

  return `<!DOCTYPE html>
<html lang="en">
${renderHead({
  title: buildMetaTitle({ name: title, metaTitleBase: metaTitleBase || title }),
  description: heroCopy,
  pathname,
  type: 'website',
  jsonLd,
  lastModified: pages[0] ? pages[0].updatedAt || new Date() : new Date(),
})}
<body>
    <div class="site-shell">
        ${renderNav('services')}
        <section class="hero">
            <div class="hero-inner">
                <div class="hero-card">
                    <div class="hero-copy">
                        <div class="eyebrow">${escapeHtml(eyebrow)}</div>
                        <h1>${escapeHtml(heroTitle)}</h1>
                        <p>${escapeHtml(heroCopy)}</p>
                        <div class="hero-meta">
                            <span>${pages.length} indexable pages</span>
                            <span>Canonical static output</span>
                        </div>
                    </div>
                </div>
            </div>
        </section>
        <main class="content-inner">
            <section>
                <div class="grid post-grid">
                    ${pages.map((page) => `
                        <a class="summary-card" href="${page.canonicalPath}">
                            <article class="summary-body">
                                <div class="meta-row">
                                    <span class="pill">${escapeHtml(page.pageFamily.replace(/_/g, ' '))}</span>
                                    <span>${escapeHtml(`Uniqueness ${Math.round((page.uniquenessScore || 0) * 100)}%`)}</span>
                                </div>
                                <h2>${escapeHtml(page.name)}</h2>
                                <p>${escapeHtml(buildPageDescription(page))}</p>
                                <span class="cta-link">Open page<span aria-hidden="true">→</span></span>
                            </article>
                        </a>`).join('')}
                </div>
            </section>
        </main>
        ${renderFooter()}
    </div>
</body>
</html>`;
}

function renderInstitutionalPage({ pathname, title, heroTitle, heroCopy, eyebrow, sections }) {
  const breadcrumbJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: [
      { '@type': 'ListItem', position: 1, name: 'Home', item: SITE_ORIGIN },
      { '@type': 'ListItem', position: 2, name: heroTitle, item: `${SITE_ORIGIN}${pathname}` },
    ],
  };
  const pageJsonLd = pathname === '/about'
    ? {
        '@context': 'https://schema.org',
        '@type': 'AboutPage',
        name: title,
        url: `${SITE_ORIGIN}${pathname}`,
        description: heroCopy,
      }
    : {
        '@context': 'https://schema.org',
        '@type': 'WebPage',
        name: title,
        url: `${SITE_ORIGIN}${pathname}`,
        description: heroCopy,
      };

  return `<!DOCTYPE html>
<html lang="en">
${renderHead({
  title,
  description: heroCopy,
  pathname,
  type: 'website',
  jsonLd: [breadcrumbJsonLd, pageJsonLd],
  publishedDate: new Date(),
  lastModified: new Date(),
})}
<body>
    <div class="site-shell">
        ${renderNav('about')}
        <section class="hero">
            <div class="hero-inner">
                <div class="hero-card">
                    <div class="hero-copy">
                        <div class="breadcrumb">
                            <a href="/">Home</a>
                            <span>/</span>
                            <span>${escapeHtml(heroTitle)}</span>
                        </div>
                        <div class="eyebrow">${escapeHtml(eyebrow)}</div>
                        <h1>${escapeHtml(heroTitle)}</h1>
                        <p>${escapeHtml(heroCopy)}</p>
                    </div>
                </div>
            </div>
        </section>
        <main class="content-inner stack">
            ${sections.map((section) => `
                <section class="module-card">
                    <h2>${escapeHtml(section.title)}</h2>
                    ${section.body.map((paragraph) => `<p class="body-copy">${paragraph}</p>`).join('')}
                </section>`).join('')}
        </main>
        ${renderFooter()}
    </div>
</body>
</html>`;
}

function renderBlogPagination(pageNumber, totalPages) {
  if (totalPages <= 1) {
    return '';
  }

  const items = [];
  if (pageNumber > 1) {
    items.push(`<a href="${pageNumber === 2 ? '/blog' : getBlogIndexPath(pageNumber - 1)}" rel="prev">Previous</a>`);
  }
  for (let current = 1; current <= totalPages; current += 1) {
    const href = getBlogIndexPath(current);
    items.push(`<a href="${href}"${current === pageNumber ? ' aria-current="page"' : ''}>${current}</a>`);
  }
  if (pageNumber < totalPages) {
    items.push(`<a href="${getBlogIndexPath(pageNumber + 1)}" rel="next">Next</a>`);
  }

  return `
        <nav class="pagination" aria-label="Blog pages">
            ${items.join('')}
        </nav>`;
}

async function renderBlogIndex(posts, options = {}) {
  const pageNumber = Math.max(1, Number(options.pageNumber || 1));
  const totalPages = Math.max(1, Number(options.totalPages || 1));
  const pathname = getBlogIndexPath(pageNumber);
  const blogJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'CollectionPage',
    name: pageNumber === 1 ? `${BRAND_NAME} Blog` : `${BRAND_NAME} Blog - Page ${pageNumber}`,
    url: `${SITE_ORIGIN}${pathname}`,
    description: `Expert ${BRAND_FOCUS_AREAS} insights from ${BRAND_NAME}.`,
    isPartOf: SITE_ORIGIN,
    mainEntity: {
      '@type': 'ItemList',
      itemListElement: posts.map((post, index) => ({
        '@type': 'ListItem',
        position: ((pageNumber - 1) * BLOG_PAGE_SIZE) + index + 1,
        url: `${SITE_ORIGIN}/blog/${post.slug}`,
        name: post.title,
      })),
    },
  };

  const content = posts.length
    ? (await Promise.all(posts.map(async (post) => {
        const description = getMetaDescription(post);
        const imageAsset = await resolvePostImageAsset(post);
        const image = `<div class="summary-image">${renderResponsiveImage(imageAsset, { alt: imageAsset.alt, loading: 'lazy', decoding: 'async' })}</div>`;

        return `
          <a class="summary-card" href="/blog/${encodeURIComponent(post.slug)}">
              ${image}
              <article class="summary-body">
                  <div class="meta-row">
                      <time datetime="${formatIsoDate(post.date)}">${escapeHtml(formatDisplayDate(post.date))}</time>
                      <span class="pill">${escapeHtml(getCategoryLabel(post.category))}</span>
                  </div>
                  <h2>${escapeHtml(post.title)}</h2>
                  <p>${escapeHtml(description)}</p>
                  <span class="cta-link">Read the article<span aria-hidden="true">→</span></span>
              </article>
          </a>`;
      }))).join('')
    : `
        <section class="card">
            <h2 class="section-title">New articles are on the way</h2>
            <p class="section-copy">The blog archive is configured and indexable. Publish the first article from the admin panel and this page, the sitemap, and each article page will update automatically.</p>
        </section>`;

  return `<!DOCTYPE html>
<html lang="en">
${renderHead({
  title: pageNumber === 1 ? buildArchiveMetaTitle() : `Page ${pageNumber} | ${buildArchiveMetaTitle()}`,
  description: BLOG_ARCHIVE_COPY.archiveDescription,
  pathname,
  type: 'website',
  jsonLd: blogJsonLd,
  prevPath: pageNumber > 1 ? getBlogIndexPath(pageNumber - 1) : null,
  nextPath: pageNumber < totalPages ? getBlogIndexPath(pageNumber + 1) : null,
  lastModified: posts[0] ? posts[0].updatedAt || posts[0].date : new Date(),
})}
<body>
    <div class="site-shell">
        ${renderNav('blog')}
        <section class="hero">
            <div class="hero-inner">
                <div class="hero-card">
                    <div class="hero-copy">
                        <div class="eyebrow">${escapeHtml(BLOG_ARCHIVE_COPY.eyebrow)}</div>
                        <h1>${escapeHtml(BLOG_ARCHIVE_COPY.title(pageNumber))}</h1>
                        <p>Every article is published as fully rendered HTML with clean canonicals, structured data, and sitemap coverage so search engines can discover and index content directly.</p>
                        <div class="hero-meta">
                            <span>${posts.length} published article${posts.length === 1 ? '' : 's'}</span>
                            <span>Updated automatically from the live blog database</span>
                        </div>
                    </div>
                </div>
            </div>
        </section>
        <main class="content-inner">
            <section>
                <h2 class="section-title">${pageNumber === 1 ? 'Latest Articles' : `Blog Archive - Page ${pageNumber}`}</h2>
                <p class="section-copy">${escapeHtml(BLOG_ARCHIVE_COPY.sectionCopy)}</p>
                <div class="grid post-grid">
                    ${content}
                </div>
                ${renderBlogPagination(pageNumber, totalPages)}
            </section>
        </main>
        ${renderFooter()}
    </div>
</body>
</html>`;
}

function getPostServicePath(post) {
  if (!post || !post.slug) {
    return TOOLKIT_PROFILE === 'thanu' ? '/services/income-tax-advisory' : '/services/strategy-advisory';
  }

  const slug = String(post.slug);
  if (TOOLKIT_PROFILE === 'thanu') {
    if (/gst/i.test(slug)) {
      return '/services/gst-compliance';
    }
    if (/notice|income-tax|itr/i.test(slug)) {
      return '/services/income-tax-advisory';
    }
    if (/ngo|fcra|80g|12a/i.test(slug)) {
      return '/services/ngo-fcra-compliance';
    }
    if (/nri|foreign|overseas|property-sale/i.test(slug)) {
      return '/services/nri-tax-advisory';
    }
    if (/bookkeeping|accounting|ledger|month-end|year-end-closing|audit-preparation|audit-readiness|statutory-audit|management-reporting|cash-flow/i.test(slug)) {
      return '/services/accounting-bookkeeping';
    }
    if (/director-kyc|roc|mca|annual-return/i.test(slug)) {
      return '/services/business-setup-tds-payroll';
    }
    if (/company-registration|llp|partnership|proprietorship|udyam|pan|tan|tds|payroll/i.test(slug)) {
      return '/services/business-setup-tds-payroll';
    }
    return '/services/income-tax-advisory';
  }

  if (/strategy|planning|positioning|market/i.test(slug)) {
    return '/services/strategy-advisory';
  }
  if (/workflow|automation|playbook|handoff|operations/i.test(slug)) {
    return '/services/operations-workflows';
  }
  if (/dashboard|forecast|reporting|finance|scenario/i.test(slug)) {
    return '/services/finance-operations';
  }
  if (/risk|control|policy|governance|approval/i.test(slug)) {
    return '/services/risk-controls';
  }
  if (/customer|journey|onboarding|retention|service/i.test(slug)) {
    return '/services/customer-experience';
  }
  if (/knowledge|answer|faq|documentation|wiki/i.test(slug)) {
    return '/services/knowledge-systems';
  }
  return '/services/strategy-advisory';
}

const ARTICLE_IMAGE_THEMES = TOOLKIT_PROFILE === 'thanu'
  ? {
      '/services/income-tax-advisory': {
        label: 'Income Tax Advisory',
        accent: '#8E9E5E',
        accentSoft: '#D9E4B8',
        ink: '#173458',
        panel: '#F6F1E1',
        icon: 'tax',
      },
      '/services/gst-compliance': {
        label: 'GST Compliance',
        accent: '#0F8B8D',
        accentSoft: '#BDE5E5',
        ink: '#14324A',
        panel: '#F2FBFB',
        icon: 'gst',
      },
      '/services/accounting-bookkeeping': {
        label: 'Accounting & Bookkeeping',
        accent: '#BE6E46',
        accentSoft: '#F2CFBF',
        ink: '#2B2430',
        panel: '#FFF7F1',
        icon: 'ledger',
      },
      '/services/ngo-fcra-compliance': {
        label: 'NGO & FCRA Compliance',
        accent: '#4D8C57',
        accentSoft: '#CBE4CE',
        ink: '#193126',
        panel: '#F3FBF4',
        icon: 'ngo',
      },
      '/services/nri-tax-advisory': {
        label: 'NRI Tax Advisory',
        accent: '#3F6EA6',
        accentSoft: '#C8D7EC',
        ink: '#17283D',
        panel: '#F5F8FD',
        icon: 'globe',
      },
      '/services/business-setup-tds-payroll': {
        label: 'Business Setup, TDS & Payroll',
        accent: '#9B5C7E',
        accentSoft: '#E7CBD9',
        ink: '#2E2130',
        panel: '#FFF7FB',
        icon: 'building',
      },
    }
  : {
      '/services/strategy-advisory': {
        label: 'Strategy Advisory',
        accent: '#3667A6',
        accentSoft: '#D6E3F4',
        ink: '#15263B',
        panel: '#F5F9FF',
        icon: 'globe',
      },
      '/services/operations-workflows': {
        label: 'Operations Workflows',
        accent: '#1E8C73',
        accentSoft: '#CCEEE5',
        ink: '#15332B',
        panel: '#F4FCFA',
        icon: 'ledger',
      },
      '/services/finance-operations': {
        label: 'Finance Operations',
        accent: '#AE6A2A',
        accentSoft: '#F0D5BA',
        ink: '#322113',
        panel: '#FFF8F2',
        icon: 'ledger',
      },
      '/services/risk-controls': {
        label: 'Risk & Controls',
        accent: '#8B5E9D',
        accentSoft: '#E4D3EB',
        ink: '#2C1F34',
        panel: '#FCF7FE',
        icon: 'building',
      },
      '/services/customer-experience': {
        label: 'Customer Experience',
        accent: '#BE5F52',
        accentSoft: '#F2D0CB',
        ink: '#351F1D',
        panel: '#FFF8F7',
        icon: 'ngo',
      },
      '/services/knowledge-systems': {
        label: 'Knowledge Systems',
        accent: '#6D7C35',
        accentSoft: '#DFE8BE',
        ink: '#212711',
        panel: '#FAFCEF',
        icon: 'tax',
      },
    };

function renderThemeIcon(icon, theme) {
  const accent = theme.accent;
  const ink = theme.ink;

  if (icon === 'gst') {
    return `
      <rect x="0" y="0" width="132" height="92" rx="18" fill="${theme.panel}" stroke="${accent}" stroke-width="4"/>
      <rect x="16" y="18" width="100" height="16" rx="8" fill="${theme.accentSoft}"/>
      <rect x="16" y="44" width="42" height="32" rx="8" fill="${accent}" opacity="0.92"/>
      <rect x="68" y="44" width="48" height="14" rx="7" fill="${ink}" opacity="0.85"/>
      <rect x="68" y="62" width="34" height="14" rx="7" fill="${theme.accentSoft}"/>
    `;
  }

  if (icon === 'ledger') {
    return `
      <rect x="0" y="0" width="132" height="92" rx="18" fill="${theme.panel}" stroke="${accent}" stroke-width="4"/>
      <rect x="16" y="18" width="24" height="58" rx="8" fill="${accent}"/>
      <rect x="48" y="28" width="24" height="48" rx="8" fill="${theme.accentSoft}"/>
      <rect x="80" y="12" width="36" height="64" rx="8" fill="${ink}" opacity="0.9"/>
    `;
  }

  if (icon === 'ngo') {
    return `
      <rect x="0" y="0" width="132" height="92" rx="18" fill="${theme.panel}" stroke="${accent}" stroke-width="4"/>
      <circle cx="42" cy="42" r="18" fill="${theme.accentSoft}"/>
      <circle cx="86" cy="42" r="18" fill="${accent}" opacity="0.92"/>
      <path d="M64 70 C72 54, 88 52, 94 60 C97 64, 96 73, 88 78 C77 85, 62 81, 56 72 C51 65, 53 56, 60 54 C65 53, 68 56, 70 60" fill="${ink}" opacity="0.9"/>
    `;
  }

  if (icon === 'globe') {
    return `
      <circle cx="66" cy="46" r="42" fill="${theme.panel}" stroke="${accent}" stroke-width="4"/>
      <ellipse cx="66" cy="46" rx="18" ry="42" fill="none" stroke="${accent}" stroke-width="4"/>
      <ellipse cx="66" cy="46" rx="34" ry="18" fill="none" stroke="${theme.accentSoft}" stroke-width="6"/>
      <path d="M24 46 H108 M66 4 V88" stroke="${ink}" stroke-width="4" opacity="0.88"/>
    `;
  }

  if (icon === 'building') {
    return `
      <rect x="10" y="18" width="44" height="64" rx="10" fill="${theme.accentSoft}"/>
      <rect x="58" y="6" width="64" height="76" rx="12" fill="${accent}" opacity="0.92"/>
      <rect x="72" y="18" width="12" height="12" rx="3" fill="${theme.panel}"/>
      <rect x="94" y="18" width="12" height="12" rx="3" fill="${theme.panel}"/>
      <rect x="72" y="38" width="12" height="12" rx="3" fill="${theme.panel}"/>
      <rect x="94" y="38" width="12" height="12" rx="3" fill="${theme.panel}"/>
      <rect x="84" y="58" width="16" height="24" rx="4" fill="${ink}" opacity="0.88"/>
    `;
  }

  return `
    <rect x="8" y="8" width="116" height="76" rx="18" fill="${theme.panel}" stroke="${accent}" stroke-width="4"/>
    <rect x="24" y="22" width="84" height="12" rx="6" fill="${theme.accentSoft}"/>
    <rect x="24" y="42" width="84" height="12" rx="6" fill="${accent}" opacity="0.92"/>
    <rect x="24" y="62" width="52" height="12" rx="6" fill="${ink}" opacity="0.88"/>
  `;
}

function buildArticleImageMeta(post) {
  const parentServicePath = getPostServicePath(post);
  const fallbackThemePath = TOOLKIT_PROFILE === 'thanu' ? '/services/income-tax-advisory' : '/services/strategy-advisory';
  const theme = ARTICLE_IMAGE_THEMES[parentServicePath] || ARTICLE_IMAGE_THEMES[fallbackThemePath];
  const title = normalizeWhitespace(post.title || `${BRAND_NAME} Article`);
  const subtitle = trimExcerpt(post.excerpt || theme.label, 86);
  const encodedSlug = encodeURIComponent(post.slug);
  const svgPublicPath = `/generated/blog/${encodedSlug}.svg`;
  const pngPublicPath = `/generated/blog/${encodedSlug}.png`;
  const webpPublicPath = `/generated/blog/${encodedSlug}.webp`;

  return {
    svgPublicPath,
    pngPublicPath,
    webpPublicPath,
    absoluteSvgUrl: `${SITE_ORIGIN}${svgPublicPath}`,
    absolutePngUrl: `${SITE_ORIGIN}${pngPublicPath}`,
    absoluteWebpUrl: `${SITE_ORIGIN}${webpPublicPath}`,
    alt: `${title} - ${theme.label} article cover`,
    width: ARTICLE_IMAGE_WIDTH,
    height: ARTICLE_IMAGE_HEIGHT,
    mimeType: 'image/png',
    theme,
    titleLines: splitTitleLines(title),
    subtitle,
  };
}

function renderGeneratedArticleImageSvg(post) {
  const imageMeta = buildArticleImageMeta(post);
  const { theme, titleLines, subtitle } = imageMeta;
  const lineStartY = 232;
  const lineHeight = 66;
  const titleMarkup = titleLines
    .map((line, index) => `<text x="84" y="${lineStartY + (index * lineHeight)}" font-family="Georgia, serif" font-size="50" font-weight="700" fill="${theme.ink}">${escapeXml(line)}</text>`)
    .join('\n');

  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${ARTICLE_IMAGE_WIDTH}" height="${ARTICLE_IMAGE_HEIGHT}" viewBox="0 0 ${ARTICLE_IMAGE_WIDTH} ${ARTICLE_IMAGE_HEIGHT}" role="img" aria-labelledby="title desc">
  <title id="title">${escapeXml(imageMeta.alt)}</title>
  <desc id="desc">${escapeXml(subtitle)}</desc>
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FCF8EE"/>
      <stop offset="100%" stop-color="${theme.panel}"/>
    </linearGradient>
    <linearGradient id="ribbon" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="${theme.accent}"/>
      <stop offset="100%" stop-color="${theme.ink}"/>
    </linearGradient>
  </defs>
  <rect width="${ARTICLE_IMAGE_WIDTH}" height="${ARTICLE_IMAGE_HEIGHT}" fill="url(#bg)"/>
  <circle cx="1080" cy="118" r="148" fill="${theme.accentSoft}" opacity="0.68"/>
  <circle cx="1020" cy="528" r="180" fill="${theme.accentSoft}" opacity="0.52"/>
  <rect x="0" y="0" width="${ARTICLE_IMAGE_WIDTH}" height="20" fill="url(#ribbon)"/>
  <rect x="74" y="72" width="320" height="42" rx="21" fill="${theme.accent}" opacity="0.92"/>
  <text x="98" y="101" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#ffffff" letter-spacing="1.2">${escapeXml(theme.label.toUpperCase())}</text>
  <g transform="translate(928 214)">
${renderThemeIcon(theme.icon, theme)}
  </g>
${titleMarkup}
  <text x="84" y="452" font-family="Arial, sans-serif" font-size="28" font-weight="600" fill="${theme.ink}" opacity="0.86">${escapeXml(subtitle)}</text>
  <rect x="84" y="500" width="348" height="3" rx="1.5" fill="${theme.accent}" opacity="0.72"/>
  <text x="84" y="552" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="${theme.ink}" opacity="0.92">${escapeXml(BRAND_NAME)}</text>
  <text x="84" y="584" font-family="Arial, sans-serif" font-size="18" font-weight="500" fill="${theme.ink}" opacity="0.72">Programmatic editorial cover generated from article topic and service intent</text>
</svg>`;
}

async function ensureGeneratedArticleImage(post) {
  const imageMeta = buildArticleImageMeta(post);
  const svgTargetPath = path.join(SITE_ROOT, imageMeta.svgPublicPath.replace(/^\/+/, ''));
  const pngTargetPath = path.join(SITE_ROOT, imageMeta.pngPublicPath.replace(/^\/+/, ''));
  const webpTargetPath = path.join(SITE_ROOT, imageMeta.webpPublicPath.replace(/^\/+/, ''));

  if (!fs.existsSync(svgTargetPath)) {
    writeFile(svgTargetPath, renderGeneratedArticleImageSvg(post));
  }

  if (!fs.existsSync(pngTargetPath) || !fs.existsSync(webpTargetPath)) {
    const svgBuffer = Buffer.from(renderGeneratedArticleImageSvg(post));
    if (!fs.existsSync(pngTargetPath)) {
      await sharp(svgBuffer).png({ compressionLevel: 9, quality: 100 }).toFile(pngTargetPath);
    }
    if (!fs.existsSync(webpTargetPath)) {
      await sharp(svgBuffer).webp({ quality: 92 }).toFile(webpTargetPath);
    }
  }

  return imageMeta;
}

async function resolvePostImageAsset(post) {
  const imageMetadata = normalizeStoredImageMetadata(post.imageMetadata);
  if (post.image && imageMetadata.kind === 'sourced') {
    return {
      url: toAbsoluteUrl(post.image),
      publicPath: toPublicPath(post.image),
      webpPublicPath: imageMetadata.webpPublicPath ? toPublicPath(imageMetadata.webpPublicPath) : '',
      socialUrl: imageMetadata.socialPublicPath ? toAbsoluteUrl(imageMetadata.socialPublicPath) : toAbsoluteUrl(post.image),
      sourceLandingUrl: imageMetadata.sourceLandingUrl || '',
      alt: imageMetadata.alt || `${normalizeWhitespace(post.title || BRAND_NAME)} - article image`,
      caption: imageMetadata.caption || imageMetadata.alt || `${normalizeWhitespace(post.title || BRAND_NAME)} - article image`,
      title: imageMetadata.sourceTitle || post.title,
      width: Number(imageMetadata.width || ARTICLE_IMAGE_WIDTH),
      height: Number(imageMetadata.height || ARTICLE_IMAGE_HEIGHT),
      socialWidth: Number(imageMetadata.socialWidth || ARTICLE_IMAGE_WIDTH),
      socialHeight: Number(imageMetadata.socialHeight || ARTICLE_IMAGE_HEIGHT),
      mimeType: imageMetadata.mimeType || 'image/jpeg',
      socialMimeType: imageMetadata.socialMimeType || imageMetadata.mimeType || 'image/jpeg',
      generated: false,
      sourceProvider: imageMetadata.provider || 'Openverse',
      creditText: imageMetadata.creator
        ? `${imageMetadata.creator} via ${imageMetadata.provider || 'Openverse'}`
        : `Source: ${imageMetadata.provider || 'Openverse'}`,
      creatorName: imageMetadata.creator || '',
      creatorUrl: imageMetadata.creatorUrl || '',
      licenseLabel: String(imageMetadata.license || '').toUpperCase() || 'CC0',
      licenseUrl: imageMetadata.licenseUrl || '',
      acquireLicensePage: imageMetadata.acquireLicensePage || '',
      copyrightNotice: imageMetadata.copyrightNotice || '',
    };
  }

  if (post.image && !/^data:/i.test(post.image)) {
    return {
      url: toAbsoluteUrl(post.image),
      publicPath: toPublicPath(post.image),
      alt: imageMetadata.alt || `${normalizeWhitespace(post.title || BRAND_NAME)} - article image`,
      caption: imageMetadata.caption || imageMetadata.alt || `${normalizeWhitespace(post.title || BRAND_NAME)} - article image`,
      title: imageMetadata.sourceTitle || post.title,
      width: ARTICLE_IMAGE_WIDTH,
      height: ARTICLE_IMAGE_HEIGHT,
      mimeType: /\.png$/i.test(post.image) ? 'image/png' : (/\.svg$/i.test(post.image) ? 'image/svg+xml' : 'image/jpeg'),
      generated: false,
    };
  }

  const imageMeta = await ensureGeneratedArticleImage(post);
  return {
    url: imageMeta.absolutePngUrl,
    publicPath: imageMeta.pngPublicPath,
    svgPublicPath: imageMeta.svgPublicPath,
    webpPublicPath: imageMeta.webpPublicPath,
    socialUrl: imageMeta.absolutePngUrl,
    alt: imageMeta.alt,
    caption: imageMeta.alt,
    title: post.title,
    width: imageMeta.width,
    height: imageMeta.height,
    mimeType: 'image/png',
    generated: true,
  };
}

async function renderBlogPost(post, relatedPosts) {
  const description = getMetaDescription(post);
  const canonicalPath = `/blog/${encodeURIComponent(post.slug)}`;
  const parentServicePath = getPostServicePath(post);
  const imageAsset = await resolvePostImageAsset(post);
  const readTimeMinutes = estimateReadTimeMinutes(`${post.title} ${post.excerpt} ${stripUnsafeImageSources(post.content)}`);
  const cover = `<figure class="article-cover"><div class="article-cover-media">${renderResponsiveImage(imageAsset, { alt: imageAsset.alt, loading: 'eager', fetchpriority: 'high', decoding: 'async' })}</div>${renderArticleImageCredit(imageAsset)}</figure>`;
  const breadcrumbJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: [
      { '@type': 'ListItem', position: 1, name: 'Home', item: SITE_ORIGIN },
      { '@type': 'ListItem', position: 2, name: 'Blog', item: `${SITE_ORIGIN}/blog` },
      { '@type': 'ListItem', position: 3, name: post.title, item: `${SITE_ORIGIN}${canonicalPath}` },
    ],
  };
  const articleJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: post.title,
    description,
    image: [buildStructuredImageObject(imageAsset)],
    datePublished: formatIsoDate(post.date),
    dateModified: formatIsoDate(post.updatedAt || post.date),
    mainEntityOfPage: `${SITE_ORIGIN}${canonicalPath}`,
    author: { '@type': 'Organization', name: post.author || BRAND_NAME },
    publisher: {
      '@type': 'Organization',
      name: BRAND_NAME,
      logo: { '@type': 'ImageObject', url: `${SITE_ORIGIN}${BRAND_ICON_PATH}` },
    },
    articleSection: getCategoryLabel(post.category),
  };
  const relatedMarkup = relatedPosts.length
    ? (await Promise.all(relatedPosts.map(async (relatedPost) => {
        const relatedImageAsset = await resolvePostImageAsset(relatedPost);
        return `
          <a class="summary-card" href="/blog/${encodeURIComponent(relatedPost.slug)}">
              <div class="summary-image">${renderResponsiveImage(relatedImageAsset, { alt: relatedImageAsset.alt, loading: 'lazy', decoding: 'async' })}</div>
              <article class="summary-body">
                  <div class="meta-row">
                      <time datetime="${formatIsoDate(relatedPost.date)}">${escapeHtml(formatDisplayDate(relatedPost.date))}</time>
                      <span class="pill">${escapeHtml(getCategoryLabel(relatedPost.category))}</span>
                  </div>
                  <h3>${escapeHtml(relatedPost.title)}</h3>
                  <p>${escapeHtml(getMetaDescription(relatedPost))}</p>
                  <span class="cta-link">Read next<span aria-hidden="true">→</span></span>
              </article>
          </a>`;
      }))).join('')
    : '<p class="section-copy">More articles in this category will appear here automatically as they are published.</p>';

  return `<!DOCTYPE html>
<html lang="en">
${renderHead({
  title: buildPostMetaTitle(post),
  description,
  pathname: canonicalPath,
  type: 'article',
  image: imageAsset,
  jsonLd: [breadcrumbJsonLd, articleJsonLd],
  publishedDate: post.date,
  lastModified: post.updatedAt || post.date,
})}
<body>
    <div class="site-shell">
        ${renderNav('blog')}
        <section class="hero">
            <div class="hero-inner">
                <div class="hero-card">
                    <div class="hero-copy">
                        <div class="breadcrumb">
                            <a href="/">Home</a>
                            <span>/</span>
                            <a href="/blog">Blog</a>
                            <span>/</span>
                            <span>${escapeHtml(post.title)}</span>
                        </div>
                        <div class="eyebrow">${escapeHtml(getCategoryLabel(post.category))}</div>
                        <h1>${escapeHtml(post.title)}</h1>
                        <p class="lede">${escapeHtml(description)}</p>
                        <div class="hero-meta">
                            <span>${escapeHtml(formatDisplayDate(post.date))}</span>
                            <span>By ${escapeHtml(post.author || BRAND_NAME)}</span>
                            <span>${escapeHtml(`${readTimeMinutes} min read`)}</span>
                            <span><a href="${parentServicePath}">Related service</a></span>
                        </div>
                    </div>
                </div>
            </div>
        </section>
        <main class="content-inner article-layout">
            <article class="article-card">
                ${cover}
                <div class="article-body">
                    <div class="article-content">
                        ${stripUnsafeImageSources(post.content)}
                    </div>
                </div>
            </article>
            <section class="grid two-col">
                <div class="stack">
                    <section>
                        <h2 class="section-title">Related Articles</h2>
                        <div class="grid post-grid">
                            ${relatedMarkup}
                        </div>
                    </section>
                </div>
                <div class="stack">
                    ${renderBylineCard({
                      label: post.author || BRAND_NAME,
                      readTimeMinutes,
                      lastUpdated: post.updatedAt || post.date,
                      qualityScore: 90,
                      reviewStatus: 'approved',
                    })}
                    <section class="cta-card">
                        <h2>Need help with this issue?</h2>
                        <p class="body-copy">This article supports the transaction page for the underlying service. If you need direct assistance, start with the related service page below.</p>
                        <div class="cta-list">
                            <a href="${parentServicePath}">Open the related service page<span aria-hidden="true">→</span></a>
                            <a href="/editorial-policy">Read the editorial policy<span aria-hidden="true">→</span></a>
                        </div>
                    </section>
                    ${renderFeedbackWidget({
                      canonicalPath,
                      pageFamily: 'blog_article',
                    })}
                </div>
            </section>
        </main>
        ${renderFooter()}
    </div>
    ${renderInteractionScript()}
</body>
</html>`;
}

function renderSitemap(entries) {
  const hasImageEntries = entries.some((entry) => entry.image && entry.image.loc);
  const xmlBody = entries
    .map(
      (entry) => {
        const imageBlock = entry.image && entry.image.loc
          ? `\n    <image:image>\n      <image:loc>${escapeXml(entry.image.loc)}</image:loc>\n      <image:title>${escapeXml(entry.image.title || '')}</image:title>\n      <image:caption>${escapeXml(entry.image.caption || entry.image.title || '')}</image:caption>\n    </image:image>`
          : '';
        return `  <url>\n    <loc>${escapeHtml(entry.loc)}</loc>\n    <lastmod>${entry.lastmod}</lastmod>\n    <changefreq>${entry.changefreq}</changefreq>\n    <priority>${entry.priority}</priority>${imageBlock}\n  </url>`;
      }
    )
    .join('\n\n');

  const imageNamespace = hasImageEntries ? ' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"' : '';
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"${imageNamespace}>\n\n${xmlBody}\n\n</urlset>\n`;
}

function renderSitemapIndex(entries) {
  const body = entries
    .map((entry) => `  <sitemap>\n    <loc>${escapeHtml(entry.loc)}</loc>\n    <lastmod>${entry.lastmod}</lastmod>\n  </sitemap>`)
    .join('\n\n');

  return `<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n\n${body}\n\n</sitemapindex>\n`;
}

function renderErrorPage({ statusCode, title, description }) {
  return `<!DOCTYPE html>
<html lang="en">
${renderHead({
  title: `${title} | ${BRAND_NAME}`,
  description,
  pathname: `/${statusCode}.html`,
  robots: 'noindex, follow',
  type: 'website',
})}
<body>
    <div class="site-shell">
        ${renderNav('home')}
        <main class="content-inner" style="padding-top:3rem;padding-bottom:5rem;">
            <section class="hero-card" style="padding:2.5rem;">
                <div class="hero-copy" style="padding:0;max-width:48rem;">
                    <div class="eyebrow">HTTP ${escapeHtml(String(statusCode))}</div>
                    <h1 style="margin-top:1rem;color:#FFFCF5;">${escapeHtml(title)}</h1>
                    <p>${escapeHtml(description)}</p>
                    <div class="cta-list">
                        <a href="/">Return to the homepage</a>
                        <a href="/blog">Open the blog archive</a>
                        <a href="/services">Browse service pages</a>
                    </div>
                </div>
            </section>
        </main>
        ${renderFooter()}
    </div>
</body>
</html>`;
}

function writeFile(targetPath, content) {
  fs.mkdirSync(path.dirname(targetPath), { recursive: true });
  fs.writeFileSync(targetPath, content, 'utf8');
}

function writeCompressedSibling(targetPath, content) {
  fs.mkdirSync(path.dirname(targetPath), { recursive: true });
  fs.writeFileSync(`${targetPath}.gz`, zlib.gzipSync(content, { level: zlib.constants.Z_BEST_COMPRESSION }));
}

function publishGeneratedSeoAssets() {
  if (!PUBLISH_ROOT || path.resolve(PUBLISH_ROOT) === path.resolve(SITE_ROOT)) {
    return;
  }

  const directoriesToPublish = [
    'about',
    'blog',
    'editorial-policy',
    'generated',
    'locations',
    'privacy',
    'services',
    'sitemaps',
  ];
  const filesToPublish = [
    '404.html',
    '50x.html',
    'llms-full.txt',
    'llms.txt',
    'robots.txt',
    'sitemap.xml',
    'sitemap.xml.gz',
  ];

  fs.mkdirSync(PUBLISH_ROOT, { recursive: true });

  for (const name of directoriesToPublish) {
    const sourcePath = path.join(SITE_ROOT, name);
    if (!fs.existsSync(sourcePath)) {
      continue;
    }

    const targetPath = path.join(PUBLISH_ROOT, name);
    fs.rmSync(targetPath, { recursive: true, force: true });
    fs.cpSync(sourcePath, targetPath, { recursive: true });
  }

  for (const name of filesToPublish) {
    const sourcePath = path.join(SITE_ROOT, name);
    if (!fs.existsSync(sourcePath)) {
      continue;
    }

    fs.copyFileSync(sourcePath, path.join(PUBLISH_ROOT, name));
  }
}

function renderHomepageBlogCards(posts) {
  if (!Array.isArray(posts) || posts.length === 0) {
    return [
      '<article class="blog-card reveal">',
      '    <div class="blog-date">Live blog archive</div>',
      `    <h3>${escapeHtml(BLOG_ARCHIVE_COPY.emptyCardTitle)}</h3>`,
      `    <p>Open the canonical blog archive to browse the latest rendered articles from ${escapeHtml(BRAND_NAME)}.</p>`,
      '    <a href="/blog" class="blog-link">Read on the Blog →</a>',
      '</article>',
    ].join('\n');
  }

  const cards = posts
    .slice(0, 3)
    .map((post) => [
      '<article class="blog-card reveal">',
      `    <div class="blog-date">${escapeHtml(formatHomepageCardDate(post.date))}</div>`,
      `    <h3>${escapeHtml(post.title)}</h3>`,
      `    <p>${escapeHtml(post.excerpt || `Read the canonical article on the ${BRAND_NAME} blog.`)}</p>`,
      `    <a href="/blog/${encodeURIComponent(post.slug)}" class="blog-link">Read More →</a>`,
      '</article>',
    ].join('\n'))
    .join('\n');

  const cta = '<p style="text-align:center;margin-top:1.5rem;"><a href="/blog" style="color:#c8102e;font-weight:600;">For more, go to our Blog section →</a></p>';
  return cards + '\n' + cta;
}

function syncHomepageBlogCards(posts) {
  if (!fs.existsSync(HOMEPAGE_PATH)) {
    return;
  }

  const homepageHtml = fs.readFileSync(HOMEPAGE_PATH, 'utf8');
  const markerPattern = /(<!-- BLOG_CARDS_START -->)([\s\S]*?)(<!-- BLOG_CARDS_END -->)/;
  if (!markerPattern.test(homepageHtml)) {
    return;
  }

  const nextHomepageHtml = homepageHtml.replace(
    markerPattern,
    `$1\n${renderHomepageBlogCards(posts)}\n            $3`
  );

  fs.writeFileSync(HOMEPAGE_PATH, nextHomepageHtml, 'utf8');
}

function syncHomepageVerificationMeta() {
  if (!fs.existsSync(HOMEPAGE_PATH)) {
    return;
  }

  const verificationMeta = renderVerificationMetaTags();
  if (!verificationMeta) {
    return;
  }

  const homepageHtml = fs.readFileSync(HOMEPAGE_PATH, 'utf8');
  const strippedHtml = homepageHtml
    .replace(/\s*<meta name="google-site-verification"[^>]*>\s*/ig, '\n')
    .replace(/\s*<meta name="msvalidate\.01"[^>]*>\s*/ig, '\n');

  const nextHomepageHtml = strippedHtml.replace(
    /(<meta name="description" content="[^"]*">)/i,
    `$1\n    ${verificationMeta}`
  );

  fs.writeFileSync(HOMEPAGE_PATH, nextHomepageHtml, 'utf8');
}

function syncVerificationFiles() {
  for (const source of [GOOGLE_VERIFICATION_FILE, BING_VERIFICATION_FILE]) {
    if (!source) {
      continue;
    }

    const resolvedPath = path.resolve(source);
    if (!fs.existsSync(resolvedPath) || !fs.statSync(resolvedPath).isFile()) {
      continue;
    }

    fs.mkdirSync(SITE_ROOT, { recursive: true });
    fs.copyFileSync(resolvedPath, path.join(SITE_ROOT, path.basename(resolvedPath)));
  }
}

function buildProgrammaticArtifacts(titleRegistry) {
  const allPages = buildPageInventory();
  const indexablePages = allPages.filter((page) => page.publishStatus === 'indexed');
  const familyMap = getPageFamilies();
  const grouped = {
    service_hub: indexablePages.filter((page) => page.pageFamily === 'service_hub'),
    service_variant: indexablePages.filter((page) => page.pageFamily === 'service_variant'),
    local_service: indexablePages.filter((page) => page.pageFamily === 'local_service'),
  };

  fs.rmSync(SERVICES_DIR, { recursive: true, force: true });
  fs.rmSync(LOCATIONS_DIR, { recursive: true, force: true });
  fs.rmSync(SITEMAPS_DIR, { recursive: true, force: true });

  for (const page of indexablePages) {
    const html = renderProgrammaticPage(page);
    validateRenderedTitle({ pathname: page.canonicalPath, html, titleRegistry, minLength: 35 });
    writeFile(path.join(SITE_ROOT, page.canonicalPath, 'index.html'), html);
  }

  const servicesIndexHtml = renderProgrammaticIndexPage({
    title: `Services | ${BRAND_NAME}`,
    heroTitle: TOOLKIT_PROFILE === 'thanu'
      ? 'Commercial service pages for distinct tax, GST, and business-compliance intent.'
      : 'Commercial service pages for distinct strategy, systems, and delivery workflows.',
    heroCopy: TOOLKIT_PROFILE === 'thanu'
      ? 'These pages are generated from structured service definitions and only published when they clear uniqueness and indexing gates.'
      : 'These pages are generated from structured service definitions and only published when they clear uniqueness, answer-quality, and indexing gates.',
    pathname: '/services',
    pages: grouped.service_hub.concat(grouped.service_variant),
    eyebrow: 'service clusters',
    metaTitleBase: TOOLKIT_PROFILE === 'thanu'
      ? 'Business Tax, GST & Compliance Services'
      : 'Strategy, Operations & Advisory Services',
  });
  validateRenderedTitle({ pathname: '/services', html: servicesIndexHtml, titleRegistry, minLength: 35 });
  writeFile(path.join(SERVICES_DIR, 'index.html'), servicesIndexHtml);

  const locationsIndexHtml = renderProgrammaticIndexPage({
    title: `Locations | ${BRAND_NAME}`,
    heroTitle: 'Local-intent pages only where the office, trust, and service model are real.',
    heroCopy: `${BRAND_NAME} limits local pSEO to pages that can be supported with genuine ${PRIMARY_CITY} proof instead of city-token duplication.`,
    pathname: '/locations',
    pages: grouped.local_service,
    eyebrow: 'local intent',
    metaTitleBase: TOOLKIT_PROFILE === 'thanu'
      ? `${PRIMARY_CITY} CA, Audit & GST Support`
      : `${PRIMARY_CITY} Advisory & Delivery Support`,
  });
  validateRenderedTitle({ pathname: '/locations', html: locationsIndexHtml, titleRegistry, minLength: 35 });
  writeFile(path.join(LOCATIONS_DIR, 'index.html'), locationsIndexHtml);

  const today = new Date().toISOString().slice(0, 10);
  const sitemapEntries = {
    services: grouped.service_hub.concat([{ canonicalPath: '/services', updatedAt: today }]).map((page) => ({
      loc: `${SITE_ORIGIN}${page.canonicalPath}`,
      lastmod: formatIsoDate(page.updatedAt || today),
      changefreq: 'monthly',
      priority: page.canonicalPath === '/services' ? '0.8' : '0.8',
    })),
    'service-variants': grouped.service_variant.map((page) => ({
      loc: `${SITE_ORIGIN}${page.canonicalPath}`,
      lastmod: formatIsoDate(page.updatedAt || today),
      changefreq: 'monthly',
      priority: '0.75',
    })),
    locations: grouped.local_service.concat([{ canonicalPath: '/locations', updatedAt: today }]).map((page) => ({
      loc: `${SITE_ORIGIN}${page.canonicalPath}`,
      lastmod: formatIsoDate(page.updatedAt || today),
      changefreq: 'monthly',
      priority: page.canonicalPath === '/locations' ? '0.7' : '0.82',
    })),
  };

  for (const [family, entries] of Object.entries(sitemapEntries)) {
    const sitemapContent = renderSitemap(entries);
    const targetPath = path.join(SITEMAPS_DIR, `${family}.xml`);
    writeFile(targetPath, sitemapContent);
    writeCompressedSibling(targetPath, sitemapContent);
  }

  return {
    allPages,
    indexablePages,
    grouped,
  };
}

function buildInstitutionalArtifacts(titleRegistry) {
  fs.rmSync(ABOUT_DIR, { recursive: true, force: true });
  fs.rmSync(EDITORIAL_POLICY_DIR, { recursive: true, force: true });

  const aboutSections = [
    {
      title: 'Why The Site Exists',
      body: [ABOUT_PAGE.summary],
    },
    {
      title: 'Operational Trust Signals',
      body: ABOUT_PAGE.highlights,
    },
    {
      title: 'How Programmatic Pages Are Governed',
      body: [
        'The firm only publishes programmatic service and local-intent pages where there is genuine service capability, supporting proof, and a clear internal link path back to human-written resources.',
        'The pSEO corpus is versioned against a niche taxonomy, a public editorial policy, and an internal review workflow instead of uncontrolled template multiplication.',
      ],
    },
  ];

  const editorialSections = EDITORIAL_POLICY.sections.map((section) => ({
    title: section.title,
    body: section.body,
  }));

  const aboutHtml = renderInstitutionalPage({
    pathname: '/about',
    title: `About ${BRAND_NAME} | ${BRAND_NAME}`,
    heroTitle: `About ${BRAND_NAME}`,
    heroCopy: ABOUT_PAGE.headline,
    eyebrow: 'institutional trust',
    sections: aboutSections,
  });
  validateRenderedTitle({ pathname: '/about', html: aboutHtml, titleRegistry, minLength: 35 });
  writeFile(path.join(ABOUT_DIR, 'index.html'), aboutHtml);

  const editorialHtml = renderInstitutionalPage({
    pathname: '/editorial-policy',
    title: `Editorial Policy | ${BRAND_NAME}`,
    heroTitle: 'Editorial Policy',
    heroCopy: EDITORIAL_POLICY.summary,
    eyebrow: 'quality system',
    sections: editorialSections,
  });
  validateRenderedTitle({ pathname: '/editorial-policy', html: editorialHtml, titleRegistry, minLength: 35 });
  writeFile(path.join(EDITORIAL_POLICY_DIR, 'index.html'), editorialHtml);

  return [
    { canonicalPath: '/about', updatedAt: new Date().toISOString().slice(0, 10) },
    { canonicalPath: '/editorial-policy', updatedAt: new Date().toISOString().slice(0, 10) },
  ];
}

async function buildBlogSitemapEntries(posts, totalPages = 1) {
  const today = new Date().toISOString().slice(0, 10);
  const latestBlogUpdate = posts.length
    ? formatIsoDate(posts[0].updatedAt || posts[0].date)
    : today;

  const baseEntries = [
    { loc: `${SITE_ORIGIN}/blog`, lastmod: latestBlogUpdate, changefreq: 'weekly', priority: '0.9' },
  ];

  if (totalPages > 1) {
    for (let pageNumber = 2; pageNumber <= totalPages; pageNumber += 1) {
      baseEntries.push({
        loc: `${SITE_ORIGIN}${getBlogIndexPath(pageNumber)}`,
        lastmod: latestBlogUpdate,
        changefreq: 'weekly',
        priority: '0.6',
      });
    }
  }

  const postEntries = await Promise.all(posts.map(async (post) => {
    const imageAsset = await resolvePostImageAsset(post);
    return {
      loc: `${SITE_ORIGIN}/blog/${post.slug}`,
      lastmod: formatIsoDate(post.updatedAt || post.date),
      changefreq: 'monthly',
      priority: '0.8',
      image: {
        loc: imageAsset.socialUrl || imageAsset.url,
        title: imageAsset.title || post.title,
        caption: imageAsset.caption || imageAsset.alt,
      },
    };
  }));

  return baseEntries.concat(postEntries);
}

function buildInstitutionalSitemapEntries(extraPages = []) {
  const today = new Date().toISOString().slice(0, 10);
  const entries = [
    { loc: `${SITE_ORIGIN}/`, lastmod: today, changefreq: 'monthly', priority: '1.0' },
    { loc: `${SITE_ORIGIN}/about`, lastmod: today, changefreq: 'monthly', priority: '0.7' },
    { loc: `${SITE_ORIGIN}/editorial-policy`, lastmod: today, changefreq: 'monthly', priority: '0.6' },
    { loc: `${SITE_ORIGIN}/privacy`, lastmod: today, changefreq: 'yearly', priority: '0.3' },
  ];

  for (const page of extraPages) {
    const loc = `${SITE_ORIGIN}${page.canonicalPath}`;
    if (!entries.some((entry) => entry.loc === loc)) {
      entries.push({
        loc,
        lastmod: formatIsoDate(page.updatedAt || today),
        changefreq: 'monthly',
        priority: '0.6',
      });
    }
  }

  return entries;
}

async function buildStaticSite(posts) {
  ensureSiteRootScaffold();
  const sortedPosts = [...posts].sort(comparePostsByPublishedDateDesc);

  fs.rmSync(BLOG_DIR, { recursive: true, force: true });
  fs.rmSync(GENERATED_BLOG_IMAGE_DIR, { recursive: true, force: true });
  fs.mkdirSync(BLOG_DIR, { recursive: true });
  fs.mkdirSync(GENERATED_BLOG_IMAGE_DIR, { recursive: true });

  const titleRegistry = new Map();
  const paginatedPosts = paginatePosts(sortedPosts);
  for (let pageIndex = 0; pageIndex < paginatedPosts.length; pageIndex += 1) {
    const pageNumber = pageIndex + 1;
    const pathname = getBlogIndexPath(pageNumber);
    const blogIndexHtml = await renderBlogIndex(paginatedPosts[pageIndex], {
      pageNumber,
      totalPages: paginatedPosts.length,
    });
    validateRenderedTitle({ pathname, html: blogIndexHtml, titleRegistry, minLength: 35 });
    const targetDir = pageNumber === 1
      ? BLOG_DIR
      : path.join(BLOG_DIR, 'page', String(pageNumber));
    writeFile(path.join(targetDir, 'index.html'), blogIndexHtml);
  }

  for (const post of sortedPosts) {
    const relatedPosts = sortedPosts
      .filter((candidate) => candidate.slug !== post.slug)
      .filter((candidate) => candidate.category === post.category)
      .slice(0, 3);

    const postHtml = await renderBlogPost(post, relatedPosts);
    validateRenderedTitle({ pathname: `/blog/${post.slug}`, html: postHtml, titleRegistry, minLength: 35 });
    writeFile(path.join(BLOG_DIR, post.slug, 'index.html'), postHtml);
  }

  syncHomepageBlogCards(sortedPosts);
  syncHomepageVerificationMeta();
  syncVerificationFiles();

  const programmatic = buildProgrammaticArtifacts(titleRegistry);
  const institutionalPages = buildInstitutionalArtifacts(titleRegistry);
  const blogEntries = await buildBlogSitemapEntries(sortedPosts, paginatedPosts.length);
  const blogSitemap = renderSitemap(blogEntries);
  writeFile(path.join(SITEMAPS_DIR, 'blog.xml'), blogSitemap);
  writeCompressedSibling(path.join(SITEMAPS_DIR, 'blog.xml'), blogSitemap);
  const institutionalSitemap = renderSitemap(buildInstitutionalSitemapEntries(institutionalPages));
  writeFile(path.join(SITEMAPS_DIR, 'institutional.xml'), institutionalSitemap);
  writeCompressedSibling(path.join(SITEMAPS_DIR, 'institutional.xml'), institutionalSitemap);
  writeFile(path.join(SITE_ROOT, 'llms.txt'), renderLlmsTxt({
    answerPages: programmatic.indexablePages,
  }));
  writeFile(path.join(SITE_ROOT, 'llms-full.txt'), renderLlmsFullTxt({
    answerPages: programmatic.indexablePages,
    blogPosts: sortedPosts,
  }));

  const sitemapIndexEntries = [
    { loc: `${SITE_ORIGIN}/sitemaps/services.xml`, lastmod: new Date().toISOString().slice(0, 10) },
    { loc: `${SITE_ORIGIN}/sitemaps/service-variants.xml`, lastmod: new Date().toISOString().slice(0, 10) },
    { loc: `${SITE_ORIGIN}/sitemaps/locations.xml`, lastmod: new Date().toISOString().slice(0, 10) },
    { loc: `${SITE_ORIGIN}/sitemaps/blog.xml`, lastmod: new Date().toISOString().slice(0, 10) },
    { loc: `${SITE_ORIGIN}/sitemaps/institutional.xml`, lastmod: new Date().toISOString().slice(0, 10) },
  ];
  const sitemapIndex = renderSitemapIndex(sitemapIndexEntries);
  writeFile(path.join(SITE_ROOT, 'sitemap.xml'), sitemapIndex);
  writeCompressedSibling(path.join(SITE_ROOT, 'sitemap.xml'), sitemapIndex);
  writeFile(path.join(SITE_ROOT, '404.html'), renderErrorPage({
    statusCode: 404,
    title: 'Page not found',
    description: 'The requested page does not exist, has moved, or should be accessed through its canonical route.',
  }));
  writeFile(path.join(SITE_ROOT, '50x.html'), renderErrorPage({
    statusCode: 503,
    title: 'Service temporarily unavailable',
    description: 'The site is available, but this request failed. Retry shortly or use one of the canonical navigation paths below.',
  }));
  publishGeneratedSeoAssets();

  return {
    postCount: sortedPosts.length,
    programmaticPages: programmatic.indexablePages,
    institutionalPages,
    llmsTxtPath: path.join(SITE_ROOT, 'llms.txt'),
    llmsFullTxtPath: path.join(SITE_ROOT, 'llms-full.txt'),
  };
}

async function buildStaticBlog(posts) {
  return buildStaticSite(posts);
}

module.exports = {
  buildStaticSite,
  buildStaticBlog,
  comparePostsByPublishedDateDesc,
  renderBlogIndex,
  renderBlogPost,
  renderProgrammaticPage,
  renderHomepageBlogCards,
  getPostServicePath,
};
