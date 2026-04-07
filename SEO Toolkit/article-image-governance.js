require('./env');

const fs = require('fs');
const path = require('path');
const sharp = require('sharp');
const { normalizeWhitespace } = require('./shared/seo-title-policy');
const { SITE_ORIGIN } = require('./tenant-config');
const { SITE_ROOT, TOOLKIT_ROOT } = require('./toolkit-paths');

const ARTICLE_IMAGE_TARGET_WIDTH = 1600;
const ARTICLE_IMAGE_TARGET_HEIGHT = 900;
const ARTICLE_SOCIAL_WIDTH = 1200;
const ARTICLE_SOCIAL_HEIGHT = 630;
const ARTICLE_IMAGE_MIN_WIDTH = Math.max(1200, Number(process.env.SEO_TOOLKIT_IMAGE_MIN_WIDTH || 1600));
const ARTICLE_IMAGE_MIN_HEIGHT = Math.max(630, Number(process.env.SEO_TOOLKIT_IMAGE_MIN_HEIGHT || 900));
const OPENVERSE_ENDPOINT = 'https://api.openverse.org/v1/images/';
const IMAGE_SYNC_ENABLED = !/^(0|false|no)$/i.test(String(process.env.SEO_TOOLKIT_SOURCE_ARTICLE_IMAGES || 'true'));
const IMAGE_STORAGE_ROOT = process.env.SEO_TOOLKIT_IMAGE_STORAGE_ROOT
  ? path.resolve(process.env.SEO_TOOLKIT_IMAGE_STORAGE_ROOT)
  : path.join(SITE_ROOT, 'assets', 'seo-toolkit', 'blog');

function normalizePublicBase(value = '', fallback = '/assets/seo-toolkit/blog') {
  const normalized = String(value || fallback).trim();
  if (!normalized) {
    return fallback;
  }
  return `/${normalized.replace(/^\/+/, '').replace(/\/+$/, '')}`;
}

function derivePublicBase() {
  if (process.env.SEO_TOOLKIT_IMAGE_PUBLIC_BASE) {
    return normalizePublicBase(process.env.SEO_TOOLKIT_IMAGE_PUBLIC_BASE);
  }

  const relativeToSiteRoot = path.relative(SITE_ROOT, IMAGE_STORAGE_ROOT);
  if (relativeToSiteRoot && !relativeToSiteRoot.startsWith('..') && !path.isAbsolute(relativeToSiteRoot)) {
    return normalizePublicBase(relativeToSiteRoot.split(path.sep).join('/'));
  }

  return '/assets/seo-toolkit/blog';
}

const IMAGE_PUBLIC_BASE = derivePublicBase();

const STOP_WORDS = new Set([
  'a', 'about', 'after', 'all', 'also', 'an', 'and', 'any', 'are', 'as', 'at',
  'be', 'before', 'between', 'both', 'but', 'by', 'can', 'checklist', 'covering',
  'do', 'each', 'for', 'from', 'get', 'guide', 'how', 'if', 'in', 'into', 'is',
  'it', 'its', 'more', 'need', 'of', 'on', 'or', 'our', 'out', 'practical',
  'should', 'so', 'steps', 'that', 'the', 'their', 'this', 'through', 'to',
  'under', 'using', 'what', 'when', 'why', 'with', 'your',
]);

const NEGATIVE_IMAGE_TOKENS = new Set([
  'abstract', 'banner', 'cartoon', 'celebrity', 'dictionary', 'drawing', 'flag',
  'government', 'historic', 'history', 'icon', 'illustration', 'logo', 'military',
  'painting', 'police', 'portrait', 'poster', 'president', 'signing', 'sticker',
  'vintage', 'wallpaper',
]);

const SCENE_IMAGE_TOKENS = [
  'accounting', 'business', 'calculator', 'compliance', 'desk', 'document',
  'documents', 'file', 'filing', 'finance', 'invoice', 'laptop', 'meeting',
  'office', 'paperwork', 'planning', 'review', 'spreadsheet', 'team', 'workflow',
  'work',
];

const PROVIDER_BONUS = {
  rawpixel: -0.25,
  stocksnap: 0.4,
  wikimedia: 0.1,
  flickr: 0.15,
};

const IMAGE_QUERY_PROFILES = [
  {
    id: 'tax-documents',
    match: /\b(gst|tax|tds|payroll|invoice|registration|filing|return|accounting|bookkeeping|finance)\b/i,
    queries: [
      'tax document',
      'tax documents office',
      'accounting documents desk',
      'accounting desk',
      'office desk documents',
      'office paperwork',
      'business document',
      'accounting finance',
      'invoice paperwork business',
      'finance paperwork office',
    ],
    keywords: ['tax', 'invoice', 'accounting', 'documents', 'paperwork', 'finance', 'office', 'desk', 'calculator'],
    altSeed: 'Business tax paperwork and calculator on an office desk',
  },
  {
    id: 'audit-controls',
    match: /\b(audit|review|risk|control|checklist|governance|compliance)\b/i,
    queries: [
      'business audit meeting office',
      'compliance review documents',
      'financial review desk office',
      'accounting desk',
      'team meeting office',
      'office paperwork',
      'writing papers',
      'business document',
      'business checklist paperwork',
    ],
    keywords: ['audit', 'review', 'compliance', 'documents', 'meeting', 'office', 'desk', 'business'],
    altSeed: 'Business audit and compliance documents prepared for a review meeting',
  },
  {
    id: 'business-setup',
    match: /\b(company|startup|setup|incorporation|llp|founder|business)\b/i,
    queries: [
      'business registration paperwork office',
      'startup documents meeting',
      'accounting desk',
      'team meeting office',
      'startup office work',
      'documents laptop desk',
      'business planning office documents',
    ],
    keywords: ['business', 'registration', 'documents', 'startup', 'office', 'meeting', 'planning'],
    altSeed: 'Business registration documents prepared for a startup planning meeting',
  },
  {
    id: 'strategy-operations',
    match: /\b(strategy|operations|workflow|process|delivery|knowledge|systems|customer)\b/i,
    queries: [
      'business strategy meeting office',
      'operations planning team office',
      'office work',
      'business planning office',
      'whiteboard planning',
      'flowchart whiteboard',
      'business team',
      'workflow planning desk business',
    ],
    keywords: ['strategy', 'operations', 'planning', 'team', 'office', 'workflow', 'business'],
    altSeed: 'Business team planning workflows and strategy in an office setting',
  },
];

function stripHtml(value = '') {
  return String(value || '').replace(/<[^>]+>/g, ' ');
}

function tokenize(value = '') {
  return normalizeWhitespace(String(value || ''))
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, ' ')
    .split(/\s+/)
    .filter((token) => {
      if (!token) {
        return false;
      }
      if (STOP_WORDS.has(token)) {
        return false;
      }
      if (/^\d+$/.test(token)) {
        return false;
      }
      return token.length >= 3 || ['gst', 'tds', 'llp', 'nri'].includes(token);
    });
}

function unique(values = []) {
  return [...new Set(values.filter(Boolean))];
}

function clipWords(value = '', maxWords = 14) {
  return normalizeWhitespace(String(value || '').split(/\s+/).slice(0, maxWords).join(' '));
}

function cleanSourceText(value = '', maxWords = 18) {
  return clipWords(stripHtml(value), maxWords);
}

function normalizeSentenceSpacing(value = '') {
  return normalizeWhitespace(String(value || '').replace(/\s+([.,;:!?])/g, '$1'));
}

function titleCase(value = '') {
  return normalizeWhitespace(value)
    .split(' ')
    .map((word) => word ? `${word.charAt(0).toUpperCase()}${word.slice(1)}` : '')
    .join(' ');
}

function normalizeStoredImageMetadata(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    return {};
  }

  return {
    ...value,
    sourceTitle: cleanSourceText(value.sourceTitle || value.title || '', 18),
    alt: cleanSourceText(value.alt || '', 18),
    caption: normalizeSentenceSpacing(stripHtml(value.caption || '')),
    copyrightNotice: normalizeSentenceSpacing(stripHtml(value.copyrightNotice || '')),
    creator: normalizeWhitespace(stripHtml(value.creator || '')),
    provider: normalizeWhitespace(stripHtml(value.provider || '')),
  };
}

function buildArticleImageQueries(post) {
  const text = `${post.title || ''} ${post.excerpt || ''} ${post.category || ''}`;
  const matchedProfiles = IMAGE_QUERY_PROFILES.filter((profile) => profile.match.test(text));
  const activeProfiles = matchedProfiles.length
    ? matchedProfiles
    : [IMAGE_QUERY_PROFILES[0], IMAGE_QUERY_PROFILES[1]];
  const titleTokens = unique(tokenize(post.title || '').slice(0, 5));
  const excerptTokens = unique(tokenize(post.excerpt || '').slice(0, 3));
  const compactTitleQuery = titleTokens.length >= 2
    ? `${titleTokens.slice(0, 4).join(' ')} office`
    : '';
  const compactExcerptQuery = excerptTokens.length >= 2
    ? `${excerptTokens.slice(0, 3).join(' ')} business`
    : '';

  return {
    articleTokens: unique(tokenize(text).slice(0, 16)),
    profileKeywords: unique(activeProfiles.flatMap((profile) => profile.keywords)),
    altSeed: activeProfiles[0].altSeed,
    queries: unique([
      compactTitleQuery,
      compactExcerptQuery,
      ...activeProfiles.flatMap((profile) => profile.queries),
    ]).slice(0, 8),
  };
}

function countMatches(leftTokens = [], rightTokens = []) {
  if (!leftTokens.length || !rightTokens.length) {
    return 0;
  }
  const rightSet = new Set(rightTokens);
  return leftTokens.reduce((count, token) => (rightSet.has(token) ? count + 1 : count), 0);
}

function normalizeCandidateTokens(candidate) {
  const tagTokens = Array.isArray(candidate.tags)
    ? candidate.tags.flatMap((tag) => tokenize(tag && tag.name ? tag.name : ''))
    : [];
  return unique(tokenize(`${candidate.title || ''} ${candidate.category || ''}`).concat(tagTokens));
}

function supportsProviderResolvedDownload(candidate) {
  const provider = String(candidate.provider || candidate.source || '').toLowerCase();
  const landingUrl = String(candidate.foreign_landing_url || candidate.sourceLandingUrl || '');
  return provider === 'stocksnap' && /stocksnap\.io\/photo\//i.test(landingUrl);
}

function isLikelyLowResDerivativeUrl(url = '') {
  const value = String(url || '');
  return /rawpixel\.com\/editor_1024\//i.test(value)
    || /cdn\.stocksnap\.io\/img-thumbs\/(?:960w|280h)\//i.test(value);
}

function buildCandidateDiversityKey(candidate) {
  return normalizeWhitespace(
    String(candidate.providerId || candidate.id || candidate.sourceUrl || candidate.url || candidate.foreign_landing_url || '')
  ).toLowerCase();
}

function buildCandidateFamilyKey(candidate) {
  const provider = normalizeWhitespace(String(candidate.provider || candidate.source || '')).toLowerCase() || 'unknown';
  const titleTokens = tokenize(cleanSourceText(candidate.title || candidate.sourceTitle || '', 8)).slice(0, 5);
  return `${provider}:${titleTokens.join('-') || buildCandidateDiversityKey(candidate)}`;
}

function scoreOpenverseCandidate(candidate, context, query, options = {}) {
  const width = Number(candidate.width || 0);
  const height = Number(candidate.height || 0);
  const candidateTokens = normalizeCandidateTokens(candidate);
  const queryTokens = tokenize(query);
  const profileMatches = countMatches(candidateTokens, context.profileKeywords);
  const articleMatches = countMatches(candidateTokens, context.articleTokens);
  const queryMatches = countMatches(candidateTokens, queryTokens);
  const sceneMatches = countMatches(candidateTokens, SCENE_IMAGE_TOKENS);
  const negativeMatches = countMatches(candidateTokens, [...NEGATIVE_IMAGE_TOKENS]);
  const providerResolvedDownload = supportsProviderResolvedDownload(candidate);
  const sourceUseCount = Math.max(
    0,
    Number(
      options.sourceUseCounts instanceof Map
        ? options.sourceUseCounts.get(buildCandidateDiversityKey(candidate)) || 0
        : 0
    )
  );
  const familyUseCount = Math.max(
    0,
    Number(
      options.familyUseCounts instanceof Map
        ? options.familyUseCounts.get(buildCandidateFamilyKey(candidate)) || 0
        : 0
    )
  );
  const aspectRatio = width > 0 && height > 0 ? width / height : 0;
  const derivativePenalty = isLikelyLowResDerivativeUrl(candidate.url) && !providerResolvedDownload ? 2.5 : 0;
  const resolutionScore = Math.min(width / ARTICLE_IMAGE_MIN_WIDTH, 2) * 0.55
    + Math.min(height / ARTICLE_IMAGE_MIN_HEIGHT, 2) * 0.45;
  const aspectScore = aspectRatio >= 1.15 && aspectRatio <= 2.2
    ? 0.9
    : aspectRatio >= 0.95 && aspectRatio <= 2.5
      ? 0.25
      : -0.5;
  const titleScore = candidate.title ? 0.45 : -0.2;
  const photographScore = String(candidate.category || '').toLowerCase() === 'photograph' ? 0.2 : 0;
  const fieldMatchScore = Array.isArray(candidate.fields_matched)
    ? Math.min(candidate.fields_matched.length, 3) * 0.18
    : 0;
  const providerScore = PROVIDER_BONUS[String(candidate.provider || '').toLowerCase()] || 0.08;
  const licenseScore = String(candidate.license || '').toLowerCase() === 'cc0' ? 0.5 : -1;
  const reusePenalty = sourceUseCount > 0
    ? 1.2 + (Math.log2(Math.min(sourceUseCount, 80) + 1) * 0.9)
    : 0;
  const familyPenalty = familyUseCount > 0
    ? 0.4 + (Math.log2(Math.min(familyUseCount, 80) + 1) * 0.35)
    : 0;
  const total = (articleMatches * 1.45)
    + (profileMatches * 1.1)
    + (queryMatches * 0.9)
    + (sceneMatches * 0.25)
    + resolutionScore
    + aspectScore
    + titleScore
    + photographScore
    + fieldMatchScore
    + providerScore
    + licenseScore
    - derivativePenalty
    - reusePenalty
    - familyPenalty
    - (negativeMatches * 0.95);
  const eligible = !candidate.mature
    && width >= ARTICLE_IMAGE_MIN_WIDTH
    && height >= ARTICLE_IMAGE_MIN_HEIGHT
    && (!isLikelyLowResDerivativeUrl(candidate.url) || providerResolvedDownload)
    && sceneMatches >= 1
    && (articleMatches + profileMatches + queryMatches) >= 2
    && total >= 4.6;

  return {
    eligible,
    total,
    width,
    height,
    articleMatches,
    profileMatches,
    queryMatches,
    sceneMatches,
    aspectRatio,
    candidateTokens,
    sourceUseCount,
    familyUseCount,
  };
}

async function fetchJson(url, fetchImpl) {
  const response = await fetchImpl(url, {
    headers: {
      'accept': 'application/json',
      'user-agent': `SEO Toolkit Image Sync/1.0 (+${SITE_ORIGIN})`,
    },
    signal: AbortSignal.timeout(15000),
  });

  if (!response.ok) {
    throw new Error(`Image provider request failed with ${response.status}`);
  }

  return response.json();
}

async function fetchBuffer(url, fetchImpl) {
  const response = await fetchImpl(url, {
    headers: {
      'accept': 'image/*,*/*;q=0.8',
      'user-agent': `SEO Toolkit Image Sync/1.0 (+${SITE_ORIGIN})`,
    },
    signal: AbortSignal.timeout(20000),
  });

  if (!response.ok) {
    throw new Error(`Image download failed with ${response.status}`);
  }

  return Buffer.from(await response.arrayBuffer());
}

async function downloadStocksnapImage(candidate, fetchImpl) {
  const landingUrl = String(candidate.foreign_landing_url || candidate.sourceLandingUrl || '');
  if (!landingUrl) {
    throw new Error('StockSnap landing URL missing');
  }

  const pageResponse = await fetchImpl(landingUrl, {
    headers: {
      'accept': 'text/html,application/xhtml+xml',
      'user-agent': `SEO Toolkit Image Sync/1.0 (+${SITE_ORIGIN})`,
    },
    signal: AbortSignal.timeout(15000),
  });

  if (!pageResponse.ok) {
    throw new Error(`StockSnap landing page failed with ${pageResponse.status}`);
  }

  const pageHtml = await pageResponse.text();
  const csrfMatch = pageHtml.match(/name="_csrf"\s+value="([^"]+)"/i);
  const photoIdMatch = pageHtml.match(/name="photoId"\s+value="([^"]+)"/i)
    || landingUrl.match(/-([A-Z0-9]+)$/i);
  if (!csrfMatch || !photoIdMatch) {
    throw new Error('StockSnap download form missing expected fields');
  }

  const cookieHeader = pageResponse.headers.get('set-cookie') || '';
  const downloadResponse = await fetchImpl('https://stocksnap.io/photo/download', {
    method: 'POST',
    headers: {
      'accept': 'image/*,*/*;q=0.8',
      'content-type': 'application/x-www-form-urlencoded',
      'user-agent': `SEO Toolkit Image Sync/1.0 (+${SITE_ORIGIN})`,
      ...(cookieHeader ? { cookie: cookieHeader } : {}),
    },
    body: new URLSearchParams({
      _csrf: csrfMatch[1],
      photoId: photoIdMatch[1],
    }),
    signal: AbortSignal.timeout(20000),
  });

  if (!downloadResponse.ok) {
    throw new Error(`StockSnap download failed with ${downloadResponse.status}`);
  }

  return Buffer.from(await downloadResponse.arrayBuffer());
}

async function fetchCandidateImageBuffer(candidate, fetchImpl = globalThis.fetch) {
  if (supportsProviderResolvedDownload(candidate)) {
    try {
      return await downloadStocksnapImage(candidate, fetchImpl);
    } catch (_error) {
      // If the provider flow changes, we still try the direct Openverse URL as a fallback.
    }
  }

  return fetchBuffer(candidate.url, fetchImpl);
}

async function searchOpenverseImages(query, fetchImpl = globalThis.fetch) {
  if (typeof fetchImpl !== 'function') {
    throw new Error('Global fetch is not available for article image sourcing.');
  }

  const url = new URL(OPENVERSE_ENDPOINT);
  url.searchParams.set('q', query);
  url.searchParams.set('license', 'cc0');
  url.searchParams.set('page_size', '18');
  url.searchParams.set('size', 'large');

  const payload = await fetchJson(url, fetchImpl);
  return Array.isArray(payload.results) ? payload.results : [];
}

function pickBestOpenverseCandidate(results, context, query, options = {}) {
  const scored = results
    .map((candidate) => ({ candidate, score: scoreOpenverseCandidate(candidate, context, query, options), query }))
    .filter((entry) => entry.score.eligible)
    .sort((left, right) => right.score.total - left.score.total);

  return scored[0] || null;
}

function buildGovernedImageAlt(candidate, context) {
  const sourceTitle = cleanSourceText(candidate.title || '', 12);
  const sourceTokens = tokenize(sourceTitle);
  const sourceTitleMatches = countMatches(sourceTokens, context.articleTokens) + countMatches(sourceTokens, context.profileKeywords);
  if (sourceTitle && sourceTokens.length >= 3 && countMatches(sourceTokens, [...NEGATIVE_IMAGE_TOKENS]) === 0 && sourceTitleMatches >= 2) {
    return titleCase(sourceTitle);
  }
  return context.altSeed;
}

function buildGovernedImageCaption(post, candidate, altText) {
  const sourceTitle = cleanSourceText(candidate.title || '', 18);
  const providerLabel = normalizeWhitespace(candidate.provider || candidate.source || 'Openverse');
  const creatorLabel = normalizeWhitespace(candidate.creator || '');
  const base = sourceTitle || altText;
  const credit = creatorLabel ? `${creatorLabel} via ${providerLabel}` : `Source: ${providerLabel}`;
  return normalizeSentenceSpacing(`${base}. ${credit}.`);
}

function buildImagePaths(post) {
  const baseFilename = post.slug;
  return {
    pageAbsolutePath: path.join(IMAGE_STORAGE_ROOT, `${baseFilename}.jpg`),
    webpAbsolutePath: path.join(IMAGE_STORAGE_ROOT, `${baseFilename}.webp`),
    socialAbsolutePath: path.join(IMAGE_STORAGE_ROOT, `${baseFilename}-social.jpg`),
    pagePublicPath: `${IMAGE_PUBLIC_BASE}/${baseFilename}.jpg`,
    webpPublicPath: `${IMAGE_PUBLIC_BASE}/${baseFilename}.webp`,
    socialPublicPath: `${IMAGE_PUBLIC_BASE}/${baseFilename}-social.jpg`,
  };
}

function buildCopyrightNotice(candidate) {
  const title = cleanSourceText(candidate.title || 'Image', 18);
  const creator = normalizeWhitespace(candidate.creator || '');
  const provider = normalizeWhitespace(candidate.provider || candidate.source || 'Openverse');
  const license = normalizeWhitespace(String(candidate.license || '').toUpperCase() || 'CC0');
  return creator
    ? `${title} by ${creator} via ${provider} (${license})`
    : `${title} via ${provider} (${license})`;
}

async function optimizeAndStoreImage(post, candidate, fetchImpl = globalThis.fetch) {
  const sourceBuffer = await fetchCandidateImageBuffer(candidate, fetchImpl);
  const metadata = await sharp(sourceBuffer).rotate().metadata();
  const width = Number(metadata.width || 0);
  const height = Number(metadata.height || 0);

  if (width < ARTICLE_IMAGE_MIN_WIDTH || height < ARTICLE_IMAGE_MIN_HEIGHT) {
    throw new Error(`Downloaded image is too small (${width}x${height})`);
  }

  const paths = buildImagePaths(post);
  fs.mkdirSync(path.dirname(paths.pageAbsolutePath), { recursive: true });

  const pipeline = sharp(sourceBuffer).rotate();
  await pipeline
    .clone()
    .resize(ARTICLE_IMAGE_TARGET_WIDTH, ARTICLE_IMAGE_TARGET_HEIGHT, {
      fit: 'cover',
      position: sharp.strategy.attention,
    })
    .jpeg({ quality: 90, mozjpeg: true, progressive: true })
    .toFile(paths.pageAbsolutePath);
  await pipeline
    .clone()
    .resize(ARTICLE_IMAGE_TARGET_WIDTH, ARTICLE_IMAGE_TARGET_HEIGHT, {
      fit: 'cover',
      position: sharp.strategy.attention,
    })
    .webp({ quality: 88 })
    .toFile(paths.webpAbsolutePath);
  await pipeline
    .clone()
    .resize(ARTICLE_SOCIAL_WIDTH, ARTICLE_SOCIAL_HEIGHT, {
      fit: 'cover',
      position: sharp.strategy.attention,
    })
    .jpeg({ quality: 90, mozjpeg: true, progressive: true })
    .toFile(paths.socialAbsolutePath);

  return paths;
}

function buildStoredImageRecord(post, candidate, context, paths, selection) {
  const altText = buildGovernedImageAlt(candidate, context);
  const caption = buildGovernedImageCaption(post, candidate, altText);
  return {
    kind: 'sourced',
    provider: candidate.provider || candidate.source || 'openverse',
    providerId: candidate.id || '',
    sourceUrl: candidate.url || '',
    sourceLandingUrl: candidate.foreign_landing_url || candidate.detail_url || '',
    creator: candidate.creator || '',
    creatorUrl: candidate.creator_url || '',
    license: candidate.license || 'cc0',
    licenseVersion: candidate.license_version || '',
    licenseUrl: candidate.license_url || '',
    acquireLicensePage: candidate.foreign_landing_url || candidate.detail_url || candidate.license_url || '',
    attributionText: normalizeWhitespace(candidate.attribution || ''),
    copyrightNotice: buildCopyrightNotice(candidate),
    searchQuery: selection.query,
    sourceTitle: cleanSourceText(candidate.title || '', 18),
    alt: altText,
    caption,
    width: ARTICLE_IMAGE_TARGET_WIDTH,
    height: ARTICLE_IMAGE_TARGET_HEIGHT,
    socialWidth: ARTICLE_SOCIAL_WIDTH,
    socialHeight: ARTICLE_SOCIAL_HEIGHT,
    mimeType: 'image/jpeg',
    socialMimeType: 'image/jpeg',
    webpPublicPath: paths.webpPublicPath,
    socialPublicPath: paths.socialPublicPath,
    topicalScore: Number(selection.score.total.toFixed(3)),
    originalWidth: Number(candidate.width || 0),
    originalHeight: Number(candidate.height || 0),
    syncedAt: new Date().toISOString(),
  };
}

function imageFilesExist(post, metadata) {
  if (!post.image) {
    return false;
  }
  const paths = buildImagePaths(post);
  const rootedImagePath = path.join(SITE_ROOT, String(post.image).replace(/^\/+/, ''));
  if (!fs.existsSync(rootedImagePath) && !fs.existsSync(paths.pageAbsolutePath)) {
    return false;
  }
  if (metadata.webpPublicPath && !fs.existsSync(paths.webpAbsolutePath)) {
    return false;
  }
  if (metadata.socialPublicPath && !fs.existsSync(paths.socialAbsolutePath)) {
    return false;
  }
  return true;
}

function shouldSkipGovernedImage(post, options = {}) {
  if (options.force) {
    return false;
  }

  const metadata = normalizeStoredImageMetadata(post.imageMetadata);
  const kind = normalizeWhitespace(metadata.kind || '');
  const hasManualImage = normalizeWhitespace(post.image || '')
    && !String(post.image || '').startsWith('/generated/blog/');

  if (kind === 'sourced' && hasManualImage && imageFilesExist(post, metadata)) {
    return true;
  }

  if (hasManualImage && kind !== 'generated' && kind !== 'sourced') {
    return true;
  }

  return false;
}

async function sourceImageForPost(post, fetchImpl = globalThis.fetch, usageCounts = null) {
  const context = buildArticleImageQueries(post);
  const rankedSelections = [];

  for (const query of context.queries) {
    try {
      const results = await searchOpenverseImages(query, fetchImpl);
      rankedSelections.push(
        ...results
          .map((candidate) => ({
            candidate,
            score: scoreOpenverseCandidate(candidate, context, query, {
              sourceUseCounts: usageCounts && usageCounts.sourceUseCounts,
              familyUseCounts: usageCounts && usageCounts.familyUseCounts,
            }),
            query,
          }))
          .filter((selection) => selection.score.eligible)
      );
    } catch (_error) {
      console.log(`[image-sync] searchOpenverseImages error for query "${query}": ${_error.message}`);
    }
  }

  const dedupedSelections = [];
  const seen = new Set();
  for (const selection of rankedSelections.sort((left, right) => right.score.total - left.score.total)) {
    const key = selection.candidate.id || selection.candidate.url;
    if (!key || seen.has(key)) {
      continue;
    }
    seen.add(key);
    dedupedSelections.push(selection);
  }

  if (dedupedSelections.length === 0) {
    return null;
  }

  let lastError = null;
  for (const selection of dedupedSelections.slice(0, 12)) {
    try {
      const paths = await optimizeAndStoreImage(post, selection.candidate, fetchImpl);
      return {
        imagePath: paths.pagePublicPath,
        imageMetadata: buildStoredImageRecord(post, selection.candidate, context, paths, selection),
      };
    } catch (error) {
      console.log(`[image-sync] download failed for ${selection.candidate.id} (${selection.candidate.source}): ${error.message}`);
      lastError = error;
    }
  }

  if (lastError) {
    throw lastError;
  }

  return null;
}

async function fetchPostsNeedingImageSync(queryClient, options = {}) {
  const params = [];
  const where = [];

  if (Array.isArray(options.postIds) && options.postIds.length > 0) {
    params.push(options.postIds);
    where.push(`id = ANY($${params.length}::int[])`);
  }

  if (!options.force) {
    where.push(`(
      COALESCE(image, '') = ''
      OR image LIKE '/generated/blog/%'
      OR COALESCE(image_metadata->>'kind', '') IN ('', 'generated')
    )`);
  }

  params.push(Math.max(1, Number(options.limit || 500)));

  const { rows } = await queryClient.query(
    `SELECT id,
            title,
            seo_title,
            excerpt,
            category,
            published_date,
            author,
            image,
            image_metadata,
            content,
            slug,
            created_at,
            updated_at
     FROM blog_posts
     ${where.length ? `WHERE ${where.join(' AND ')}` : ''}
     ORDER BY published_date DESC, id DESC
     LIMIT $${params.length}`,
    params
  );

  return rows.map((row) => ({
    id: row.id,
    title: row.title,
    seoTitle: row.seo_title || '',
    excerpt: row.excerpt,
    category: row.category,
    date: row.published_date,
    author: row.author,
    image: row.image || '',
    imageMetadata: normalizeStoredImageMetadata(row.image_metadata),
    content: row.content,
    slug: row.slug,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  }));
}

async function fetchExistingImageUseCounts(queryClient) {
  const { rows } = await queryClient.query(
    `SELECT COALESCE(image_metadata->>'sourceUrl', '') AS source_url,
            COALESCE(image_metadata->>'providerId', '') AS provider_id,
            COALESCE(image_metadata->>'provider', '') AS provider,
            COALESCE(image_metadata->>'sourceTitle', '') AS source_title,
            COUNT(*)::int AS use_count
     FROM blog_posts
     WHERE COALESCE(image_metadata->>'kind', '') = 'sourced'
     GROUP BY 1, 2, 3, 4`
  );

  const sourceUseCounts = new Map();
  const familyUseCounts = new Map();

  for (const row of rows) {
    const candidate = {
      provider: row.provider,
      providerId: row.provider_id,
      sourceUrl: row.source_url,
      sourceTitle: row.source_title,
      title: row.source_title,
    };
    const sourceKey = buildCandidateDiversityKey(candidate);
    const familyKey = buildCandidateFamilyKey(candidate);
    if (sourceKey) {
      sourceUseCounts.set(sourceKey, Number(row.use_count || 0));
    }
    if (familyKey) {
      familyUseCounts.set(familyKey, (familyUseCounts.get(familyKey) || 0) + Number(row.use_count || 0));
    }
  }

  return { sourceUseCounts, familyUseCounts };
}

function adjustImageUseCounts(counts, metadata, delta) {
  if (!counts || !metadata || typeof metadata !== 'object') {
    return;
  }

  const candidate = {
    provider: metadata.provider,
    providerId: metadata.providerId,
    sourceUrl: metadata.sourceUrl,
    sourceTitle: metadata.sourceTitle,
    title: metadata.sourceTitle,
  };
  const sourceKey = buildCandidateDiversityKey(candidate);
  const familyKey = buildCandidateFamilyKey(candidate);
  if (sourceKey) {
    counts.sourceUseCounts.set(sourceKey, Math.max(0, (counts.sourceUseCounts.get(sourceKey) || 0) + delta));
  }
  if (familyKey) {
    counts.familyUseCounts.set(familyKey, Math.max(0, (counts.familyUseCounts.get(familyKey) || 0) + delta));
  }
}

async function syncGovernedArticleImages(queryClient, options = {}) {
  if (!IMAGE_SYNC_ENABLED) {
    return {
      ok: true,
      attempted: 0,
      updated: 0,
      skipped: 0,
      failed: 0,
      failures: [],
      storageRoot: IMAGE_STORAGE_ROOT,
      publicBase: IMAGE_PUBLIC_BASE,
      disabled: true,
    };
  }

  const posts = await fetchPostsNeedingImageSync(queryClient, options);
  const imageUseCounts = await fetchExistingImageUseCounts(queryClient);
  const summary = {
    ok: true,
    attempted: posts.length,
    updated: 0,
    skipped: 0,
    failed: 0,
    failures: [],
    storageRoot: IMAGE_STORAGE_ROOT,
    publicBase: IMAGE_PUBLIC_BASE,
    insideToolkitFolder: !path.relative(TOOLKIT_ROOT, IMAGE_STORAGE_ROOT).startsWith('..'),
  };

  for (const post of posts) {
    if (shouldSkipGovernedImage(post, options)) {
      summary.skipped += 1;
      continue;
    }

    try {
      adjustImageUseCounts(imageUseCounts, normalizeStoredImageMetadata(post.imageMetadata), -1);
      const sourced = await sourceImageForPost(post, options.fetchImpl || globalThis.fetch, imageUseCounts);
      if (!sourced) {
        adjustImageUseCounts(imageUseCounts, normalizeStoredImageMetadata(post.imageMetadata), 1);
        summary.skipped += 1;
        continue;
      }

      await queryClient.query(
        `UPDATE blog_posts
         SET image = $2,
             image_metadata = $3::jsonb,
             updated_at = NOW()
         WHERE id = $1`,
        [post.id, sourced.imagePath, JSON.stringify(sourced.imageMetadata)]
      );

      adjustImageUseCounts(imageUseCounts, sourced.imageMetadata, 1);
      summary.updated += 1;
    } catch (error) {
      adjustImageUseCounts(imageUseCounts, normalizeStoredImageMetadata(post.imageMetadata), 1);
      summary.failed += 1;
      summary.ok = false;
      summary.failures.push({
        postId: post.id,
        slug: post.slug,
        message: error.message,
      });
    }
  }

  return summary;
}

module.exports = {
  ARTICLE_IMAGE_MIN_HEIGHT,
  ARTICLE_IMAGE_MIN_WIDTH,
  ARTICLE_IMAGE_TARGET_HEIGHT,
  ARTICLE_IMAGE_TARGET_WIDTH,
  ARTICLE_SOCIAL_HEIGHT,
  ARTICLE_SOCIAL_WIDTH,
  IMAGE_PUBLIC_BASE,
  IMAGE_STORAGE_ROOT,
  IMAGE_SYNC_ENABLED,
  buildArticleImageQueries,
  buildCandidateDiversityKey,
  buildGovernedImageAlt,
  buildStoredImageRecord,
  fetchPostsNeedingImageSync,
  normalizeStoredImageMetadata,
  pickBestOpenverseCandidate,
  scoreOpenverseCandidate,
  sourceImageForPost,
  syncGovernedArticleImages,
};
