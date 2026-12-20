import { defineConfig } from '@playwright/test'
const baseURL = process.env.ATLAS_URL || 'http://127.0.0.1:8136/'
export default defineConfig({
  use: {
    baseURL,
    viewport: { width: 1366, height: 840 },
    reducedMotion: 'reduce',
    actionTimeout: 15000,
    trace: 'retain-on-failure',
  },
  webServer: process.env.ATLAS_URL
    ? undefined
    : {
        command: 'python3 -m http.server 8136 --bind 127.0.0.1 --directory ../../_site',
        url: baseURL + 'atlas.json',
        reuseExistingServer: false,
      },
  workers: process.env.CI ? 2 : 3,
  timeout: 60000,
  reporter: 'line',
  projects: ['chromium', 'firefox', 'webkit'].map((browserName) => ({
    name: browserName,
    use: { browserName },
  })),
})
