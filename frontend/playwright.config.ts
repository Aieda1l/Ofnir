import { defineConfig } from '@playwright/test';
import path from 'node:path';

const backendDir = path.resolve(process.cwd(), '../backend');
const e2eDbPath = path.resolve(process.cwd(), `test-results/ofnir-e2e-${Date.now()}.db`);
const port = process.env.PLAYWRIGHT_PORT || '18765';
const baseURL = process.env.PLAYWRIGHT_BASE_URL || `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: './e2e',
  timeout: 90_000,
  retries: 0,
  use: {
    baseURL,
    trace: 'retain-on-failure',
  },
  webServer: {
    command: `uv run uvicorn ofnir.api.app:app --host 127.0.0.1 --port ${port}`,
    cwd: backendDir,
    url: `${baseURL}/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      ...process.env,
      OFNIR_OFFLINE_FIXTURE_MODE: 'true',
      OFNIR_DB_PATH: e2eDbPath,
    },
  },
  projects: [
    { name: 'chromium', use: { browserName: 'chromium' } },
  ],
});