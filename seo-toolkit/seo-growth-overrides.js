const fs = require('fs');
const path = require('path');

const { normalizeWhitespace } = require('./shared/seo-title-policy');
const { GROWTH_OVERRIDES_PATH } = require('./toolkit-paths');
const GROWTH_OVERRIDES_DISABLED = String(process.env.SEO_TOOLKIT_DISABLE_GROWTH_OVERRIDES || '') === '1';

function createEmptySnapshot() {
  return {
    generatedAt: null,
    summary: {},
    overrides: {},
  };
}

function normalizeFaqItem(item) {
  if (!item || typeof item !== 'object') {
    return null;
  }

  const question = normalizeWhitespace(item.question || '');
  const answer = normalizeWhitespace(item.answer || '');
  if (!question || !answer) {
    return null;
  }

  return { question, answer };
}

function dedupeFaqItems(items = []) {
  const seenQuestions = new Set();
  return items.reduce((result, item) => {
    const normalized = normalizeFaqItem(item);
    if (!normalized) {
      return result;
    }

    const key = normalized.question.toLowerCase();
    if (seenQuestions.has(key)) {
      return result;
    }

    seenQuestions.add(key);
    result.push(normalized);
    return result;
  }, []);
}

function dedupePaths(items = []) {
  const seen = new Set();
  return items.reduce((result, item) => {
    const normalized = normalizeWhitespace(item || '');
    if (!normalized || !normalized.startsWith('/')) {
      return result;
    }

    if (seen.has(normalized)) {
      return result;
    }

    seen.add(normalized);
    result.push(normalized);
    return result;
  }, []);
}

function normalizeOverride(entry = {}) {
  const metaTitleBase = normalizeWhitespace(entry.metaTitleBase || '');
  const metaDescription = normalizeWhitespace(entry.metaDescription || '');
  const freshnessNote = normalizeWhitespace(entry.freshnessNote || '');
  const appliedAt = normalizeWhitespace(entry.appliedAt || '');
  const relatedPaths = dedupePaths(entry.relatedPaths || []);
  const faqAdditions = dedupeFaqItems(entry.faqAdditions || []);

  return {
    metaTitleBase,
    metaDescription,
    freshnessNote,
    relatedPaths,
    faqAdditions,
    appliedAt,
    signals: entry.signals && typeof entry.signals === 'object' ? entry.signals : {},
  };
}

function readGrowthOverridesSnapshot() {
  if (GROWTH_OVERRIDES_DISABLED) {
    return createEmptySnapshot();
  }

  if (!fs.existsSync(GROWTH_OVERRIDES_PATH)) {
    return createEmptySnapshot();
  }

  try {
    const payload = JSON.parse(fs.readFileSync(GROWTH_OVERRIDES_PATH, 'utf8'));
    const overrides = payload && payload.overrides && typeof payload.overrides === 'object'
      ? Object.fromEntries(
          Object.entries(payload.overrides)
            .map(([canonicalPath, entry]) => [canonicalPath, normalizeOverride(entry)])
            .filter(([canonicalPath]) => normalizeWhitespace(canonicalPath).startsWith('/'))
        )
      : {};

    return {
      generatedAt: normalizeWhitespace(payload && payload.generatedAt ? payload.generatedAt : '') || null,
      summary: payload && payload.summary && typeof payload.summary === 'object' ? payload.summary : {},
      overrides,
    };
  } catch (_error) {
    return createEmptySnapshot();
  }
}

function writeGrowthOverridesSnapshot(snapshot = {}) {
  if (GROWTH_OVERRIDES_DISABLED) {
    return {
      generatedAt: normalizeWhitespace(snapshot.generatedAt || '') || new Date().toISOString(),
      summary: snapshot.summary && typeof snapshot.summary === 'object' ? snapshot.summary : {},
      overrides: snapshot && snapshot.overrides && typeof snapshot.overrides === 'object'
        ? snapshot.overrides
        : {},
    };
  }

  const overrides = snapshot && snapshot.overrides && typeof snapshot.overrides === 'object'
    ? Object.fromEntries(
        Object.entries(snapshot.overrides)
          .map(([canonicalPath, entry]) => [normalizeWhitespace(canonicalPath), normalizeOverride(entry)])
          .filter(([canonicalPath]) => canonicalPath.startsWith('/'))
      )
    : {};
  const nextSnapshot = {
    generatedAt: normalizeWhitespace(snapshot.generatedAt || '') || new Date().toISOString(),
    summary: snapshot.summary && typeof snapshot.summary === 'object' ? snapshot.summary : {},
    overrides,
  };

  fs.mkdirSync(path.dirname(GROWTH_OVERRIDES_PATH), { recursive: true });
  fs.writeFileSync(GROWTH_OVERRIDES_PATH, `${JSON.stringify(nextSnapshot, null, 2)}\n`, 'utf8');
  return nextSnapshot;
}

function mergeGrowthOverride(page, entry = {}, generatedAt = null) {
  if (!entry || typeof entry !== 'object') {
    return page;
  }

  const faq = dedupeFaqItems([
    ...(Array.isArray(page.faq) ? page.faq : []),
    ...(Array.isArray(entry.faqAdditions) ? entry.faqAdditions : []),
  ]);
  const relatedPaths = dedupePaths([
    ...(Array.isArray(entry.relatedPaths) ? entry.relatedPaths : []),
    ...(Array.isArray(page.relatedPaths) ? page.relatedPaths : []),
  ]);
  const appliedAt = normalizeWhitespace(entry.appliedAt || generatedAt || page.updatedAt || '') || null;

  return {
    ...page,
    metaTitleBase: normalizeWhitespace(entry.metaTitleBase || page.metaTitleBase || page.name) || page.name,
    metaDescriptionOverride: normalizeWhitespace(entry.metaDescription || page.metaDescriptionOverride || ''),
    faq,
    relatedPaths,
    freshnessNote: normalizeWhitespace(entry.freshnessNote || page.freshnessNote || ''),
    growthSignals: entry.signals && typeof entry.signals === 'object' ? entry.signals : page.growthSignals || null,
    updatedAt: appliedAt || page.updatedAt,
    growthOptimizedAt: appliedAt || page.growthOptimizedAt || null,
  };
}

function applyGrowthOverrides(pages = [], snapshot = readGrowthOverridesSnapshot()) {
  const overrides = snapshot && snapshot.overrides && typeof snapshot.overrides === 'object'
    ? snapshot.overrides
    : {};
  const generatedAt = snapshot && snapshot.generatedAt ? snapshot.generatedAt : null;

  return pages.map((page) => {
    const canonicalPath = normalizeWhitespace(page && page.canonicalPath ? page.canonicalPath : '');
    const entry = canonicalPath ? overrides[canonicalPath] : null;
    return entry ? mergeGrowthOverride(page, entry, generatedAt) : page;
  });
}

module.exports = {
  GROWTH_OVERRIDES_PATH,
  applyGrowthOverrides,
  createEmptySnapshot,
  mergeGrowthOverride,
  readGrowthOverridesSnapshot,
  writeGrowthOverridesSnapshot,
};
