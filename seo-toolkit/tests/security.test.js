const test = require('node:test');
const assert = require('node:assert/strict');
const { sanitizeRichHtml, sanitizeText } = require('../security');

test('sanitizeRichHtml strips scripts and unsafe image sources', () => {
  const sanitized = sanitizeRichHtml('<p>Hello</p><script>alert(1)</script><img src="data:image/png;base64,abc" alt="bad"><img src="https://example.com/x.png" alt="ok">');
  assert.match(sanitized, /<p>Hello<\/p>/i);
  assert.doesNotMatch(sanitized, /<script/i);
  assert.doesNotMatch(sanitized, /data:image/i);
  assert.match(sanitized, /https:\/\/example\.com\/x\.png/i);
});

test('sanitizeText collapses markup to safe plain text', () => {
  assert.equal(sanitizeText('  <b>Hello</b>   <i>World</i>  '), 'Hello World');
});
