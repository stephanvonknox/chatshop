const AI_SOURCE_RULES = [
  {
    id: 'openai',
    label: 'OpenAI',
    referralPatterns: [/chatgpt\.com/i, /openai\.com/i],
    crawlerPatterns: [/GPTBot/i, /ChatGPT-User/i, /OAI-SearchBot/i],
  },
  {
    id: 'perplexity',
    label: 'Perplexity',
    referralPatterns: [/perplexity/i],
    crawlerPatterns: [/PerplexityBot/i],
  },
  {
    id: 'anthropic',
    label: 'Anthropic',
    referralPatterns: [/claude\.ai/i, /anthropic/i],
    crawlerPatterns: [/ClaudeBot/i, /anthropic-ai/i],
  },
  {
    id: 'google-ai',
    label: 'Google AI',
    referralPatterns: [/gemini/i, /bard/i, /google.*(?:generative|ai)/i],
    crawlerPatterns: [/Google-Extended/i, /GoogleOther/i],
  },
  {
    id: 'microsoft-copilot',
    label: 'Microsoft Copilot',
    referralPatterns: [/copilot/i, /bing\.com\/chat/i],
    crawlerPatterns: [],
  },
  {
    id: 'xai',
    label: 'xAI',
    referralPatterns: [/grok/i, /x\.ai/i],
    crawlerPatterns: [],
  },
  {
    id: 'you-com',
    label: 'You.com',
    referralPatterns: [/you\.com/i, /duckassist/i],
    crawlerPatterns: [/YouBot/i],
  },
];

function normalizeValue(value = '') {
  return String(value || '').trim();
}

function firstMatchedPattern(value, patterns = []) {
  const normalized = normalizeValue(value);
  if (!normalized) {
    return null;
  }

  return patterns.find((pattern) => pattern.test(normalized)) || null;
}

function classifyAiSignal(payload = {}) {
  const referrer = normalizeValue(payload.referrer);
  const userAgent = normalizeValue(payload.userAgent);

  for (const rule of AI_SOURCE_RULES) {
    const referralMatch = firstMatchedPattern(referrer, rule.referralPatterns);
    const crawlerMatch = firstMatchedPattern(userAgent, rule.crawlerPatterns);
    if (!referralMatch && !crawlerMatch) {
      continue;
    }

    return {
      sourceId: rule.id,
      sourceLabel: rule.label,
      signalType: referralMatch && crawlerMatch
        ? 'hybrid'
        : referralMatch
          ? 'referral'
          : 'crawler',
      matchedOn: referralMatch && crawlerMatch
        ? 'referrer,user_agent'
        : referralMatch
          ? 'referrer'
          : 'user_agent',
      isAiReferral: Boolean(referralMatch),
      isAiCrawler: Boolean(crawlerMatch),
      referrerPresent: Boolean(referrer),
      userAgentPresent: Boolean(userAgent),
    };
  }

  return {
    sourceId: null,
    sourceLabel: null,
    signalType: 'none',
    matchedOn: null,
    isAiReferral: false,
    isAiCrawler: false,
    referrerPresent: Boolean(referrer),
    userAgentPresent: Boolean(userAgent),
  };
}

function decorateRequestMetadata(metadata = {}, payload = {}) {
  const baseMetadata = metadata && typeof metadata === 'object' ? { ...metadata } : {};
  const classification = classifyAiSignal(payload);

  return {
    ...baseMetadata,
    aiSource: classification.sourceId,
    aiSourceLabel: classification.sourceLabel,
    aiSignalType: classification.signalType,
    aiMatchedOn: classification.matchedOn,
    referrerPresent: classification.referrerPresent,
    userAgentPresent: classification.userAgentPresent,
  };
}

module.exports = {
  AI_SOURCE_RULES,
  decorateRequestMetadata,
  classifyAiSignal,
};
