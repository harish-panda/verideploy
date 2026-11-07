import { defineConfig } from '@playwright/test'

// VERIDEPLOY_E2E_BASE_URL points the live specs at an already running portal, such as the
// disposable stack from deploy/scripts/e2e-stack.sh; otherwise a dev server is started here.
// The config is type-checked without Node's types (see tsconfig.node.json), so read env this way.
const env = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {}
const externalPortal = env.VERIDEPLOY_E2E_BASE_URL
// Report figures are captured at 2x so they stay sharp in print; ordinary runs stay at 1x
// because a retina capture is four times the pixels and slows the suite down.
const deviceScaleFactor = env.VERIDEPLOY_HIDPI ? 2 : 1

export default defineConfig({
  testDir: './e2e',
  use: {
    baseURL: externalPortal ?? 'http://127.0.0.1:5173',
    trace: 'retain-on-failure',
    deviceScaleFactor,
  },
  webServer: externalPortal
    ? undefined
    : {
        command: 'npm run dev -- --host 127.0.0.1',
        url: 'http://127.0.0.1:5173',
        reuseExistingServer: true,
      },
  projects: [{ name: 'chromium', use: { channel: 'chrome' } }],
})
