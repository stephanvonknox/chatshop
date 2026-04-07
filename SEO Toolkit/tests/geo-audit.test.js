const test = require('node:test');
const assert = require('node:assert/strict');

const { summarizeGeoAudit } = require('../geo-audit');

test('summarizeGeoAudit returns a 10/10 GEO score for a fully ready toolkit state', () => {
  const summary = summarizeGeoAudit({
    now: new Date('2026-03-16T00:00:00.000Z'),
    latestAeoAudit: {
      audited_pages: 22,
      answer_ready_pages: 22,
      structured_data_pages: 22,
      faq_schema_pages: 22,
      citation_pages: 22,
      entity_pages: 22,
      freshness_pages: 22,
      llms_txt_present: true,
      llms_full_txt_present: true,
      payload: {
        llmsState: {
          llmsTxtLines: 14,
          llmsFullTxtLines: 72,
          llmsTxtMentionsEditorialPolicy: true,
          llmsTxtMentionsServices: true,
        },
      },
      created_at: '2026-03-15T22:17:59.375Z',
    },
    requestRows: [
      {
        request_path: '/services/gst-registration',
        referrer: 'https://chatgpt.com/share/example',
        user_agent: 'Mozilla/5.0',
        metadata: {},
        created_at: '2026-03-15T12:00:00.000Z',
      },
      {
        request_path: '/services/gst-registration',
        referrer: '',
        user_agent: 'PerplexityBot/1.0',
        metadata: {},
        created_at: '2026-03-15T13:00:00.000Z',
      },
      {
        request_path: '/blog/gst-filing-checklist',
        referrer: '',
        user_agent: 'GPTBot/1.0',
        metadata: {},
        created_at: '2026-03-15T15:00:00.000Z',
      },
    ],
  });

  assert.equal(summary.score, 10);
  assert.equal(summary.maxScore, 10);
  assert.equal(summary.trackedAiSources, 7);
  assert.equal(summary.aiReferralEvents30d, 1);
  assert.equal(summary.aiCrawlerEvents30d, 2);
  assert.equal(summary.requestEvents7d, 3);
  assert.deepEqual(summary.payload.observedAiSources, ['OpenAI', 'Perplexity']);
  assert.equal(summary.payload.userAgentCaptureRate, 1);
  assert.equal(summary.payload.topAiPaths[0].requestPath, '/services/gst-registration');
});
