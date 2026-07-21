require('./env');

const fs = require('fs');
const path = require('path');

const { CONTACT, PRIMARY_CITY } = require('./tenant-config');
const { createPool, applySchema } = require('./preflight');
const { getIndexablePages } = require('./programmatic-seo');
const {
  createSeoAlert,
  recordAeoAudit,
  resolveAlerts,
} = require('./seo-observability');
const { SITE_ROOT } = require('./toolkit-paths');

const QUESTION_HEADING_PATTERN = /\b(what|why|how|when|who|can|should|does|is|are)\b/i;
const PAGE_SCHEMA_TYPES = new Set([
  'WebPage',
  'Service',
  'LocalBusiness',
  'CollectionPage',
  'AboutPage',
  'Article',
  'FAQPage',
]);
const ENTITY_SCHEMA_TYPES = new Set([
  'AccountingService',
  'LocalBusiness',
  'Organization',
  'ProfessionalService',
  'Service',
]);

function normalizeWhitespace(value = '') {
  return String(value || '').replace(/\s+/g, ' ').trim();
}

function decodeHtml(value = '') {
  return String(value || '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

function resolveHtmlPath(siteRoot, canonicalPath) {
  if (canonicalPath === '/') {
    return path.join(siteRoot, 'index.html');
  }

  return path.join(siteRoot, canonicalPath.replace(/^\/+/, ''), 'index.html');
}

function readHtmlForPath(siteRoot, canonicalPath) {
  const filePath = resolveHtmlPath(siteRoot, canonicalPath);
  if (!fs.existsSync(filePath)) {
    return '';
  }

  return fs.readFileSync(filePath, 'utf8');
}

function extractJsonLdBlocks(html = '') {
  const blocks = [];

  for (const match of String(html || '').matchAll(/<script[^>]+type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi)) {
    blocks.push(match[1]);
  }

  return blocks;
}

function flattenJsonLdNode(node) {
  if (!node) {
    return [];
  }

  if (Array.isArray(node)) {
    return node.flatMap((entry) => flattenJsonLdNode(entry));
  }

  if (typeof node !== 'object') {
    return [];
  }

  const flattened = [node];
  if (Array.isArray(node['@graph'])) {
    flattened.push(...node['@graph'].flatMap((entry) => flattenJsonLdNode(entry)));
  }

  return flattened;
}

function parseJsonLdBlocks(blocks = []) {
  const nodes = [];

  for (const block of blocks) {
    try {
      const parsed = JSON.parse(block);
      nodes.push(...flattenJsonLdNode(parsed));
    } catch (_error) {
      // Ignore malformed JSON-LD blocks in the audit summary.
    }
  }

  return nodes;
}

function collectSchemaTypes(nodes = []) {
  const types = new Set();

  for (const node of nodes) {
    const nodeTypes = Array.isArray(node['@type']) ? node['@type'] : [node['@type']];
    for (const value of nodeTypes) {
      if (value) {
        types.add(String(value));
      }
    }
  }

  return types;
}

function countQuestionHeadings(html = '') {
  let count = 0;

  for (const match of String(html || '').matchAll(/<h[23]\b[^>]*>([\s\S]*?)<\/h[23]>/gi)) {
    const heading = normalizeWhitespace(decodeHtml(match[1]).replace(/<[^>]+>/g, ' '));
    if (!heading) {
      continue;
    }

    if (heading.includes('?') || QUESTION_HEADING_PATTERN.test(heading)) {
      count += 1;
    }
  }

  return count;
}

function countCitationLinks(html = '') {
  const citationBlock = String(html || '').match(/<ol\b[^>]*class=["'][^"']*citation-list[^"']*["'][^>]*>([\s\S]*?)<\/ol>/i);
  if (!citationBlock) {
    return 0;
  }

  const links = citationBlock[1].match(/<a\b[^>]+href=["'][^"']+["']/gi);
  return links ? links.length : 0;
}

function hasContactSignals(html = '') {
  const text = String(html || '');
  const phonePattern = CONTACT.phone
    ? new RegExp(CONTACT.phone.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s*'), 'i')
    : null;
  const emailPattern = CONTACT.email
    ? new RegExp(CONTACT.email.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i')
    : null;
  const cityPattern = PRIMARY_CITY
    ? new RegExp(PRIMARY_CITY.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i')
    : null;

  return Boolean(phonePattern && phonePattern.test(text))
    && Boolean(emailPattern && emailPattern.test(text))
    && Boolean(cityPattern && cityPattern.test(text));
}

function hasFaqSchema(nodes = []) {
  return nodes.some((node) => {
    const nodeTypes = Array.isArray(node['@type']) ? node['@type'] : [node['@type']];
    if (!nodeTypes.map(String).includes('FAQPage')) {
      return false;
    }

    return Array.isArray(node.mainEntity) && node.mainEntity.length >= 2;
  });
}

function hasEntitySchema(nodes = []) {
  return nodes.some((node) => {
    const nodeTypes = Array.isArray(node['@type']) ? node['@type'] : [node['@type']];
    return nodeTypes.some((type) => ENTITY_SCHEMA_TYPES.has(String(type)));
  });
}

function hasPageSchema(nodes = []) {
  return nodes.some((node) => {
    const nodeTypes = Array.isArray(node['@type']) ? node['@type'] : [node['@type']];
    return nodeTypes.some((type) => PAGE_SCHEMA_TYPES.has(String(type)));
  });
}

function hasFreshnessSignals(html = '', nodes = []) {
  if (/<meta[^>]+name=["']last-modified["'][^>]+content=["'][^"']+["']/i.test(html)) {
    return true;
  }

  return nodes.some((node) => Boolean(node.datePublished || node.dateModified));
}

function buildPageAeoResult({ canonicalPath, html }) {
  const exists = Boolean(html);
  const jsonLdBlocks = extractJsonLdBlocks(html);
  const jsonLdNodes = parseJsonLdBlocks(jsonLdBlocks);
  const schemaTypes = Array.from(collectSchemaTypes(jsonLdNodes)).sort();
  const citationLinkCount = countCitationLinks(html);
  const questionHeadingCount = countQuestionHeadings(html);
  const pageSchemaReady = hasPageSchema(jsonLdNodes);
  const entityReady = hasEntitySchema(jsonLdNodes) || hasContactSignals(html);
  const faqSchemaReady = hasFaqSchema(jsonLdNodes);
  const freshnessReady = hasFreshnessSignals(html, jsonLdNodes);
  const citationReady = citationLinkCount > 0;
  const structuredDataReady = jsonLdBlocks.length > 0 && pageSchemaReady && entityReady;
  const answerFormatReady = faqSchemaReady || questionHeadingCount >= 2;
  const answerReady = structuredDataReady && answerFormatReady && citationReady && freshnessReady;
  const score = [structuredDataReady, answerFormatReady, citationReady, entityReady, freshnessReady]
    .filter(Boolean)
    .length;

  return {
    canonicalPath,
    exists,
    jsonLdBlockCount: jsonLdBlocks.length,
    schemaTypes,
    citationLinkCount,
    questionHeadingCount,
    structuredDataReady,
    faqSchemaReady,
    citationReady,
    entityReady,
    freshnessReady,
    answerReady,
    score,
  };
}

function evaluateLlmsFiles(siteRoot) {
  const llmsPath = path.join(siteRoot, 'llms.txt');
  const llmsFullPath = path.join(siteRoot, 'llms-full.txt');
  const llmsBody = fs.existsSync(llmsPath) ? fs.readFileSync(llmsPath, 'utf8') : '';
  const llmsFullBody = fs.existsSync(llmsFullPath) ? fs.readFileSync(llmsFullPath, 'utf8') : '';

  return {
    llmsTxtPresent: Boolean(llmsBody),
    llmsFullTxtPresent: Boolean(llmsFullBody),
    llmsTxtLines: llmsBody ? llmsBody.trim().split('\n').length : 0,
    llmsFullTxtLines: llmsFullBody ? llmsFullBody.trim().split('\n').length : 0,
    llmsTxtMentionsEditorialPolicy: /editorial-policy/i.test(llmsBody),
    llmsTxtMentionsServices: /\/services/i.test(llmsBody),
  };
}

function summarizeAeoResults(pageResults = [], llmsState = {}) {
  const auditedPages = pageResults.length;
  const structuredDataPages = pageResults.filter((page) => page.structuredDataReady).length;
  const faqSchemaPages = pageResults.filter((page) => page.faqSchemaReady).length;
  const citationPages = pageResults.filter((page) => page.citationReady).length;
  const entityPages = pageResults.filter((page) => page.entityReady).length;
  const freshnessPages = pageResults.filter((page) => page.freshnessReady).length;
  const answerReadyPages = pageResults.filter((page) => page.answerReady).length;

  return {
    auditScope: 'answer_surfaces',
    eligiblePages: auditedPages,
    auditedPages,
    structuredDataPages,
    faqSchemaPages,
    citationPages,
    entityPages,
    freshnessPages,
    answerReadyPages,
    llmsTxtPresent: Boolean(llmsState.llmsTxtPresent),
    llmsFullTxtPresent: Boolean(llmsState.llmsFullTxtPresent),
    answerReadyCoverage: auditedPages ? Number((answerReadyPages / auditedPages).toFixed(3)) : 0,
    structuredDataCoverage: auditedPages ? Number((structuredDataPages / auditedPages).toFixed(3)) : 0,
  };
}

async function runAeoAudit(options = {}) {
  const queryClient = options.queryClient || createPool();
  const ownsPool = !options.queryClient;
  const siteRoot = path.resolve(options.siteRoot || SITE_ROOT);
  const answerPages = Array.isArray(options.answerPages) && options.answerPages.length
    ? options.answerPages
    : getIndexablePages();

  try {
    await applySchema(queryClient);

    const pageResults = answerPages.map((page) => buildPageAeoResult({
      canonicalPath: page.canonicalPath,
      html: readHtmlForPath(siteRoot, page.canonicalPath),
    }));
    const llmsState = evaluateLlmsFiles(siteRoot);
    const summary = summarizeAeoResults(pageResults, llmsState);

    await recordAeoAudit(queryClient, {
      auditScope: summary.auditScope,
      eligiblePages: summary.eligiblePages,
      auditedPages: summary.auditedPages,
      structuredDataPages: summary.structuredDataPages,
      faqSchemaPages: summary.faqSchemaPages,
      citationPages: summary.citationPages,
      entityPages: summary.entityPages,
      freshnessPages: summary.freshnessPages,
      answerReadyPages: summary.answerReadyPages,
      llmsTxtPresent: summary.llmsTxtPresent,
      llmsFullTxtPresent: summary.llmsFullTxtPresent,
      payload: {
        answerReadyCoverage: summary.answerReadyCoverage,
        structuredDataCoverage: summary.structuredDataCoverage,
        llmsState,
        pageResults,
      },
    });

    const isHealthy = summary.auditedPages > 0
      && summary.answerReadyPages === summary.auditedPages
      && summary.structuredDataPages === summary.auditedPages
      && summary.citationPages === summary.auditedPages
      && summary.entityPages === summary.auditedPages
      && summary.freshnessPages === summary.auditedPages
      && summary.llmsTxtPresent
      && summary.llmsFullTxtPresent;

    if (isHealthy) {
      await resolveAlerts(queryClient, 'aeo_coverage_regression');
    } else {
      await createSeoAlert(queryClient, {
        severity: 'warning',
        alertType: 'aeo_coverage_regression',
        message: `AEO audit found ${summary.answerReadyPages} of ${summary.auditedPages} answer surfaces fully ready.`,
        metadata: {
          llmsState,
          answerReadyCoverage: summary.answerReadyCoverage,
        },
      });
    }

    return {
      ...summary,
      llmsState,
      pageResults,
    };
  } finally {
    if (ownsPool) {
      await queryClient.end();
    }
  }
}

async function main() {
  const result = await runAeoAudit();
  console.log(
    `Autonomous AEO audit complete for ${result.answerReadyPages} of ${result.auditedPages} answer surfaces. llms.txt: ${result.llmsTxtPresent ? 'yes' : 'no'}. llms-full.txt: ${result.llmsFullTxtPresent ? 'yes' : 'no'}.`
  );
}

if (require.main === module) {
  main().catch((error) => {
    console.error(`AEO audit failed: ${error.message}`);
    process.exit(1);
  });
}

module.exports = {
  buildPageAeoResult,
  evaluateLlmsFiles,
  extractJsonLdBlocks,
  parseJsonLdBlocks,
  readHtmlForPath,
  runAeoAudit,
  summarizeAeoResults,
};
