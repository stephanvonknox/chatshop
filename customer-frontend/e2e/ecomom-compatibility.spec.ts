import { expect, test } from 'playwright/test';

let runtimeFailures: string[] = [];

test.beforeEach(async ({ page }) => {
  runtimeFailures = [];
  page.on('pageerror', (error) => runtimeFailures.push(error.message));
  page.on('response', (response) => {
    if (response.status() >= 500) {
      runtimeFailures.push(`${response.status()} ${response.url()}`);
    }
  });
});

test.afterEach(async () => {
  await test.info().attach('runtime-failures', {
    body: Buffer.from(JSON.stringify(runtimeFailures)),
    contentType: 'application/json',
  });
  expect(runtimeFailures).toEqual([]);
});

test('legacy script URL loads one canonical Ecomom API instance', async ({ page }) => {
  const canonicalRequests: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/static/js/ecomom-api.js')) {
      canonicalRequests.push(request.url());
    }
  });

  await page.goto('/login.html');
  await expect
    .poll(() => page.evaluate(() => Boolean(window.ecomomAPI)))
    .toBe(true);

  const aliasesMatch = await page.evaluate(
    () => window.ecomomAPI === window.alpineAPI
  );
  expect(aliasesMatch).toBe(true);
  expect(canonicalRequests).toHaveLength(1);
});

test('legacy return URL migrates without deleting the legacy value', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('alpine_return_url', '/cart.html');
  });

  await page.goto('/login.html');

  await expect
    .poll(() => page.evaluate(() => localStorage.getItem('ecomom_return_url')))
    .toBe('/cart.html');
  expect(
    await page.evaluate(() => localStorage.getItem('alpine_return_url'))
  ).toBe('/cart.html');
});

test('public critical pages load without 5xx responses', async ({ page }) => {
  for (const path of [
    '/',
    '/Product_Listing_Page.html',
    '/Product_Detail_Page.html',
    '/cart.html',
    '/login.html',
    '/blog/',
  ]) {
    const response = await page.goto(path);
    expect(response?.status(), path).toBeLessThan(500);
  }
});

declare global {
  interface Window {
    ecomomAPI?: unknown;
    alpineAPI?: unknown;
  }
}
