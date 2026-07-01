const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const canonicalSource = fs.readFileSync(
  'static/js/ecomom-api.js',
  'utf8'
);
const loaderSource = fs.readFileSync(
  'static/js/alpine-api.js',
  'utf8'
);

function makeStorage(initial = {}) {
  const values = new Map(Object.entries(initial));
  return {
    getItem: (key) => values.has(key) ? values.get(key) : null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: (key) => values.delete(key),
    value: (key) => values.get(key)
  };
}

function canonicalContext(initial = {}) {
  const localStorage = makeStorage(initial);
  const listeners = [];
  const window = {
    location: { origin: 'https://staging.invalid', pathname: '/', hash: '' },
    addEventListener() {},
    dispatchEvent() {}
  };
  const document = {
    readyState: 'loading',
    addEventListener: (name, handler) => listeners.push([name, handler])
  };
  const context = {
    window,
    document,
    localStorage,
    console,
    module: { exports: {} },
    CustomEvent: class CustomEvent {},
    URL,
    URLSearchParams
  };
  vm.runInNewContext(canonicalSource, context);
  return { context, localStorage, listeners };
}

test('legacy authentication state migrates without deletion', () => {
  const { context, localStorage } = canonicalContext({
    alpine_auth_token: 'legacy-token',
    alpine_user: '{"id":1}'
  });

  context.window.EcomomStorage.migrate();

  assert.equal(localStorage.value('ecomom_auth_token'), 'legacy-token');
  assert.equal(localStorage.value('ecomom_user'), '{"id":1}');
  assert.equal(localStorage.value('alpine_auth_token'), 'legacy-token');
});

test('canonical values win over conflicting legacy values', () => {
  const { context } = canonicalContext({
    ecomom_auth_token: 'canonical-token',
    alpine_auth_token: 'legacy-token'
  });

  assert.equal(
    context.window.EcomomStorage.read('authToken'),
    'canonical-token'
  );
});

test('transitional writes protect both old and new cached pages', () => {
  const { context, localStorage } = canonicalContext();

  context.window.EcomomStorage.write('returnUrl', '/cart.html');

  assert.equal(localStorage.value('ecomom_return_url'), '/cart.html');
  assert.equal(localStorage.value('alpine_return_url'), '/cart.html');
});

test('logout cleanup removes both generations', () => {
  const { context, localStorage } = canonicalContext({
    ecomom_auth_token: 'new',
    alpine_auth_token: 'old'
  });

  context.window.EcomomStorage.remove('authToken');

  assert.equal(localStorage.value('ecomom_auth_token'), undefined);
  assert.equal(localStorage.value('alpine_auth_token'), undefined);
});

test('storage denial does not prevent API construction', () => {
  const { context } = canonicalContext();
  context.window.EcomomStorage = {
    read: () => null,
    write: () => false,
    remove: () => {},
    migrate: () => {}
  };

  assert.ok(context.window.ecomomAPI);
  assert.equal(context.window.alpineAPI, context.window.ecomomAPI);
});

test('legacy loader synchronously requests canonical asset while parsing', () => {
  let written = '';
  const context = {
    window: {},
    console,
    document: {
      readyState: 'loading',
      currentScript: { src: 'https://example.invalid/static/js/alpine-api.js?v=2' },
      write: (value) => { written += value; }
    }
  };

  vm.runInNewContext(loaderSource, context);

  assert.match(written, /ecomom-api\.js\?v=2/);
});
