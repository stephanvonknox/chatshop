import { defineConfig, devices } from 'playwright/test';

const baseURL = process.env.STAGING_BASE_URL || 'http://127.0.0.1:4173';
const hostname = new URL(baseURL).hostname;

if (hostname === 'ecomom.in' || hostname === 'www.ecomom.in') {
  throw new Error('Playwright staging tests refuse to target production');
}

export default defineConfig({
  testDir: './e2e',
  forbidOnly: true,
  retries: 0,
  workers: 1,
  reporter: [['list'], ['html', { outputFolder: 'playwright-report' }]],
  use: {
    baseURL,
    httpCredentials: process.env.STAGING_BASIC_USER
      ? {
          username: process.env.STAGING_BASIC_USER,
          password: process.env.STAGING_BASIC_PASSWORD || '',
        }
      : undefined,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop-chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile-chromium', use: { ...devices['Pixel 7'] } },
  ],
});
