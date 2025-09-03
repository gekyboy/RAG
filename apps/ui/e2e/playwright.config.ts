import { defineConfig, devices } from '@playwright/test';
import path from 'path';

const ROOT = path.resolve(__dirname, '..', '..', '..');
const E2E_RESULTS = path.join(ROOT, 'tests', 'results', 'e2e');

export default defineConfig({
  testDir: path.resolve(__dirname),
  outputDir: path.join(E2E_RESULTS, 'artifacts'),
  timeout: 30_000,
  expect: {
    timeout: 5_000,
  },
  use: {
    baseURL: process.env.BASE_URL || 'http://localhost:3000',
    trace: 'on-first-retry',
    video: 'off',
    screenshot: 'only-on-failure',
  },
  // Start Next.js dev server for the UI during E2E
  webServer: [
    {
      command: 'npm run dev',
      cwd: path.resolve(__dirname, '..'),
      port: 3000,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  reporter: [
    ['list'],
    ['junit', { outputFile: path.join(E2E_RESULTS, 'junit.xml') }],
    ['html', { outputFolder: path.join(E2E_RESULTS, 'html'), open: 'never' }],
  ],
});
