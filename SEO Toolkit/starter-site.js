const {
  BRAND_DESCRIPTOR,
  BRAND_FOCUS_AREAS,
  BRAND_NAME,
  CONTACT,
  CONTENT_LANGUAGE,
  COUNTRY_NAME,
  DEFAULT_SOCIAL_IMAGE_URL,
  OG_LOCALE,
  OFFICE_ADDRESS,
  PRIMARY_HREFLANG,
  SITE_ORIGIN,
} = require('./tenant-config');

function escapeHtml(value = '') {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function canonicalUrl(pathname = '/') {
  if (pathname === '/') {
    return `${SITE_ORIGIN}/`;
  }
  return `${SITE_ORIGIN}${String(pathname).replace(/\/+$/, '')}`;
}

function renderHead({ title, description, pathname, robots = 'index, follow' }) {
  const canonical = canonicalUrl(pathname);
  const noindex = robots.includes('noindex');
  const hreflang = noindex
    ? ''
    : `
    <link rel="alternate" hreflang="${PRIMARY_HREFLANG}" href="${canonical}">
    <link rel="alternate" hreflang="en" href="${canonical}">
    <link rel="alternate" hreflang="x-default" href="${canonical}">`;

  return `    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>${escapeHtml(title)}</title>
    <meta name="description" content="${escapeHtml(description)}">
    <meta name="robots" content="${escapeHtml(robots)}">
    <link rel="canonical" href="${canonical}">${hreflang}
    <meta property="og:type" content="website">
    <meta property="og:title" content="${escapeHtml(title)}">
    <meta property="og:description" content="${escapeHtml(description)}">
    <meta property="og:url" content="${canonical}">
    <meta property="og:site_name" content="${escapeHtml(BRAND_NAME)}">
    <meta property="og:locale" content="${escapeHtml(OG_LOCALE)}">
    <meta property="og:image" content="${escapeHtml(DEFAULT_SOCIAL_IMAGE_URL)}">
    <meta property="og:image:alt" content="${escapeHtml(`${BRAND_NAME} brand image`)}">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="${escapeHtml(title)}">
    <meta name="twitter:description" content="${escapeHtml(description)}">
    <meta name="twitter:image" content="${escapeHtml(DEFAULT_SOCIAL_IMAGE_URL)}">
    <meta name="twitter:image:alt" content="${escapeHtml(`${BRAND_NAME} brand image`)}">`;
}

function renderLayout({ title, description, pathname, eyebrow, heading, body, robots }) {
  return `<!DOCTYPE html>
<html lang="en">
<head>
${renderHead({ title, description, pathname, robots })}
    <meta http-equiv="Content-Language" content="${escapeHtml(CONTENT_LANGUAGE)}">
    <style>
      :root {
        color-scheme: light;
        --ink: #10243f;
        --accent: #c9a15c;
        --panel: #f7f3eb;
        --line: rgba(16, 36, 63, 0.14);
        --page: #f2efe8;
      }
      * { box-sizing: border-box; }
      body {
        margin: 0;
        font-family: Georgia, "Times New Roman", serif;
        background: linear-gradient(180deg, #fbf9f4 0%, var(--page) 100%);
        color: var(--ink);
      }
      .shell {
        width: min(1040px, calc(100% - 2rem));
        margin: 0 auto;
        padding: 2rem 0 4rem;
      }
      .hero {
        background: linear-gradient(135deg, #173155 0%, #26456e 100%);
        color: #fffcf5;
        border-radius: 28px;
        padding: 2rem;
        box-shadow: 0 28px 60px rgba(16, 36, 63, 0.18);
      }
      .eyebrow {
        display: inline-flex;
        padding: 0.35rem 0.75rem;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.12);
        letter-spacing: 0.08em;
        text-transform: uppercase;
        font-size: 0.72rem;
        font-weight: 700;
      }
      h1 {
        margin: 1rem 0 0.75rem;
        font-size: clamp(2rem, 5vw, 3.4rem);
        line-height: 1.05;
      }
      .lede {
        max-width: 52rem;
        font-size: 1.05rem;
        line-height: 1.7;
        color: rgba(255, 252, 245, 0.88);
      }
      .grid {
        display: grid;
        gap: 1rem;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        margin-top: 1.5rem;
      }
      .card {
        background: rgba(255, 252, 245, 0.94);
        border: 1px solid rgba(201, 161, 92, 0.24);
        border-radius: 20px;
        padding: 1.1rem 1.2rem;
        color: var(--ink);
      }
      .content {
        margin-top: 1.5rem;
        display: grid;
        gap: 1rem;
      }
      .panel {
        background: rgba(255, 255, 255, 0.78);
        border: 1px solid var(--line);
        border-radius: 20px;
        padding: 1.4rem;
      }
      .panel h2 {
        margin: 0 0 0.7rem;
        font-size: 1.25rem;
      }
      .panel p, .panel li {
        line-height: 1.7;
      }
      .links {
        display: flex;
        flex-wrap: wrap;
        gap: 0.8rem;
        margin-top: 1rem;
      }
      .links a {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-height: 2.8rem;
        padding: 0.75rem 1rem;
        border-radius: 999px;
        border: 1px solid rgba(201, 161, 92, 0.45);
        color: var(--ink);
        text-decoration: none;
        font-weight: 700;
        background: rgba(255, 252, 245, 0.84);
      }
      .blog-card {
        background: rgba(255, 255, 255, 0.82);
        border: 1px solid var(--line);
        border-radius: 20px;
        padding: 1.2rem;
      }
      .muted {
        color: rgba(16, 36, 63, 0.72);
      }
    </style>
</head>
<body>
  <main class="shell">
    <section class="hero">
      <div class="eyebrow">${escapeHtml(eyebrow)}</div>
      <h1>${escapeHtml(heading)}</h1>
      <p class="lede">${escapeHtml(description)}</p>
    </section>
    ${body}
  </main>
</body>
</html>`;
}

function renderCanonicalPage({ title, description, pathname, eyebrow, heading, body }) {
  return renderLayout({
    title,
    description,
    pathname,
    eyebrow,
    heading,
    body,
    robots: 'index, follow',
  });
}

function renderHelperPage({ title, description, pathname, canonicalPath }) {
  return renderLayout({
    title,
    description,
    pathname: canonicalPath,
    eyebrow: 'Legacy helper',
    heading: title,
    robots: 'noindex, follow',
    body: `
    <section class="content">
      <article class="panel">
        <p class="muted">This helper exists for compatibility while the canonical route stays at <a href="${escapeHtml(canonicalPath)}">${escapeHtml(canonicalUrl(canonicalPath))}</a>.</p>
      </article>
    </section>`,
  });
}

function renderHomePage() {
  const description = `${BRAND_NAME} helps clients with ${BRAND_FOCUS_AREAS} through governed pages, a canonical blog archive, and clear contact routes.`;
  const title = `Professional Services | ${BRAND_NAME}`;

  return renderCanonicalPage({
    title,
    description,
    pathname: '/',
    eyebrow: 'Starter site',
    heading: `${BRAND_NAME} SEO Toolkit Starter`,
    body: `
    <section class="content">
      <div class="grid">
        <article class="card">
          <strong>Brand</strong>
          <p>${escapeHtml(BRAND_NAME)}</p>
        </article>
        <article class="card">
          <strong>Primary office</strong>
          <p>${escapeHtml(OFFICE_ADDRESS)}</p>
        </article>
        <article class="card">
          <strong>Contact</strong>
          <p><a href="mailto:${escapeHtml(CONTACT.email)}">${escapeHtml(CONTACT.email)}</a><br><a href="tel:${escapeHtml(CONTACT.phone.replace(/\s+/g, ''))}">${escapeHtml(CONTACT.phone)}</a></p>
        </article>
      </div>
      <article class="panel">
        <h2>How this starter works</h2>
        <p>This scaffold is generated directly from the toolkit configuration so a fresh repo can boot with canonical pages, helper redirects, privacy copy, and blog placeholders without inheriting another firm’s branding.</p>
        <div class="links">
          <a href="/services">Services</a>
          <a href="/locations">Locations</a>
          <a href="/about">About</a>
          <a href="/editorial-policy">Editorial policy</a>
          <a href="/blog">Blog</a>
          <a href="/privacy">Privacy</a>
        </div>
      </article>
      <article class="panel">
        <h2>Latest insights</h2>
        <!-- BLOG_CARDS_START -->
<article class="blog-card reveal">
    <div class="muted">Live blog archive</div>
    <h3>Starter article placeholder</h3>
    <p>Open the canonical blog archive to browse the latest rendered articles from ${escapeHtml(BRAND_NAME)}.</p>
    <a href="/blog">Read on the blog</a>
</article>
        <!-- BLOG_CARDS_END -->
      </article>
    </section>`,
  });
}

function renderSimplePage({ pathname, title, eyebrow, heading, description, bullets = [] }) {
  return renderCanonicalPage({
    title,
    description,
    pathname,
    eyebrow,
    heading,
    body: `
    <section class="content">
      <article class="panel">
        <h2>${escapeHtml(heading)}</h2>
        <p>${escapeHtml(description)}</p>
        ${bullets.length ? `<ul>${bullets.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : ''}
      </article>
    </section>`,
  });
}

function renderRobotsTxt() {
  return `User-agent: *\nAllow: /\n\nSitemap: ${SITE_ORIGIN}/sitemap.xml\n`;
}

function buildStarterSiteFiles() {
  return {
    'index.html': renderHomePage(),
    'about/index.html': renderSimplePage({
      pathname: '/about',
      title: `About ${BRAND_NAME} | ${BRAND_NAME}`,
      eyebrow: 'About',
      heading: `About ${BRAND_NAME}`,
      description: `${BRAND_NAME} uses the SEO Toolkit starter as a configurable base for canonical service pages, editorial policy, and blog publishing flows.`,
      bullets: [
        `Primary market: ${COUNTRY_NAME}`,
        `Contact route: ${CONTACT.email}`,
        `Brand descriptor: ${BRAND_DESCRIPTOR}`,
      ],
    }),
    'editorial-policy/index.html': renderSimplePage({
      pathname: '/editorial-policy',
      title: `Editorial Policy | ${BRAND_NAME}`,
      eyebrow: 'Editorial policy',
      heading: 'Editorial Policy',
      description: `This starter keeps publishing rules explicit so generated pages, blog posts, and answer-engine artifacts stay reviewable and canonical.`,
      bullets: [
        'Structured metadata and canonical URLs are published by default.',
        'Legacy helper routes remain noindex.',
        'Content is expected to be updated through the toolkit, not ad hoc file edits.',
      ],
    }),
    'services/index.html': renderSimplePage({
      pathname: '/services',
      title: `Services | ${BRAND_NAME}`,
      eyebrow: 'Services',
      heading: 'Services',
      description: `${BRAND_NAME} can publish governed service pages here once the toolkit inventory is built.`,
    }),
    'locations/index.html': renderSimplePage({
      pathname: '/locations',
      title: `Locations | ${BRAND_NAME}`,
      eyebrow: 'Locations',
      heading: 'Locations',
      description: `${BRAND_NAME} can publish only those local-intent pages that are backed by real office and service proof.`,
    }),
    'blog/index.html': renderSimplePage({
      pathname: '/blog',
      title: `Blog Archive & Guidance | ${BRAND_NAME}`,
      eyebrow: 'Blog',
      heading: 'Blog Archive',
      description: `${BRAND_NAME} publishes canonical article pages and a paginated archive through the toolkit runtime.`,
    }),
    'privacy/index.html': renderSimplePage({
      pathname: '/privacy',
      title: `Privacy Policy | ${BRAND_NAME}`,
      eyebrow: 'Privacy',
      heading: 'Privacy Policy',
      description: `${BRAND_NAME} explains what data this site collects, how it is stored, and how visitors can request corrections or deletion.`,
      bullets: [
        'Only the minimum operational data needed for contact and analytics workflows is retained.',
        'Canonical policy and feedback routes are published in plain language.',
        `Questions can be sent to ${CONTACT.email}.`,
      ],
    }),
    'blog.html': renderHelperPage({
      title: `Blog Redirect Helper | ${BRAND_NAME}`,
      description: `Compatibility helper that points legacy blog requests to the canonical archive for ${BRAND_NAME}.`,
      pathname: '/blog.html',
      canonicalPath: '/blog',
    }),
    'blog-post.html': renderHelperPage({
      title: `Blog Post Helper | ${BRAND_NAME}`,
      description: `Compatibility helper that points legacy post requests to the canonical blog archive for ${BRAND_NAME}.`,
      pathname: '/blog-post.html',
      canonicalPath: '/blog',
    }),
    'privacy-policy.html': renderHelperPage({
      title: `Privacy Helper | ${BRAND_NAME}`,
      description: `Compatibility helper that points legacy privacy requests to the canonical privacy page for ${BRAND_NAME}.`,
      pathname: '/privacy-policy.html',
      canonicalPath: '/privacy',
    }),
    'robots.txt': renderRobotsTxt(),
  };
}

module.exports = {
  buildStarterSiteFiles,
};
