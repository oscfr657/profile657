import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './specs',
  fullyParallel: true,
  workers: 4,
  forbidOnly: !!process.env.CI,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:8000',
    // Django's LocaleMiddleware translates the form, so the language is pinned.
    locale: 'en-US',
    screenshot: 'only-on-failure',
  },
  projects: [
    // Uses the Google Chrome that is already installed on the computer.
    { name: 'chrome', use: { ...devices['Desktop Chrome'], channel: 'chrome' } },
  ],
});
