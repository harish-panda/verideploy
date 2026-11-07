import { chromium, test } from '@playwright/test'
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

/**
 * Renders every Mermaid diagram in the project report to a PNG, so the report can be exported
 * to Word or Google Docs with pictures instead of diagram source.
 *
 *   cd apps/portal && VERIDEPLOY_RENDER_DIAGRAMS=1 npx playwright test e2e/render-diagrams.spec.ts
 *
 * It uses the mermaid bundle in node_modules and the browser Playwright already installed, so
 * nothing is downloaded at run time.
 */
test.skip(!process.env.VERIDEPLOY_RENDER_DIAGRAMS, 'Set VERIDEPLOY_RENDER_DIAGRAMS=1 to render report diagrams')

const REPORT = process.env.VERIDEPLOY_REPORT_FILE ?? '../../docs/report/format-1/PROJECT-REPORT.md'
const OUT = process.env.VERIDEPLOY_DIAGRAM_OUT ?? '../../docs/evidence/diagrams/format-1'
const MERMAID = 'node_modules/mermaid/dist/mermaid.min.js'

test('render report diagrams', async () => {
  test.setTimeout(300_000)
  const md = readFileSync(REPORT, 'utf8')
  const bundle = readFileSync(MERMAID, 'utf8')
  mkdirSync(OUT, { recursive: true })

  const blocks = [...md.matchAll(/```mermaid\n([\s\S]*?)\n```\n\n\*(?:Figure|Fig\.) (\d+\.\d+):/g)]
  test.info().annotations.push({ type: 'diagrams', description: String(blocks.length) })

  // A dedicated context at 4x, so the diagrams stay sharp when printed.
  const browser = await chromium.launch()
  const context = await browser.newContext({ deviceScaleFactor: 4, viewport: { width: 1600, height: 1200 } })
  const page = await context.newPage()
  for (const [, code, number] of blocks) {
    await page.setContent(
      `<!doctype html><html><body style="margin:0;background:#fff">
         <div id="out"></div><script>${bundle}</script>
       </body></html>`,
      { waitUntil: 'load' },
    )
    await page.evaluate(
      async ({ code }) => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const m = (window as any).mermaid
        m.initialize({
          startOnLoad: false,
          theme: 'base',
          themeVariables: {
            fontFamily: 'Helvetica, Arial, sans-serif',
            fontSize: '16px',
            // A restrained palette: one accent for the main shapes, a warmer second for
            // notes and alternatives, and grey lines so the boxes stay dominant.
            primaryColor: '#e8f1fb',
            primaryBorderColor: '#2f6db5',
            primaryTextColor: '#13233a',
            secondaryColor: '#eaf6ef',
            secondaryBorderColor: '#2f8f5b',
            tertiaryColor: '#fdf3e3',
            tertiaryBorderColor: '#c08a2e',
            lineColor: '#5a6572',
            clusterBkg: '#f6f8fa',
            clusterBorder: '#c3cad2',
            noteBkgColor: '#fdf3e3',
            noteBorderColor: '#c08a2e',
            actorBkg: '#e8f1fb',
            actorBorder: '#2f6db5',
            labelBoxBkgColor: '#e8f1fb',
            labelBoxBorderColor: '#2f6db5',
          },
        })
        const { svg } = await m.render('d', code)
        const host = document.getElementById('out')!
        host.innerHTML = svg
        const el = host.querySelector('svg')!
        // Let the SVG take its natural size so the capture is not cropped or stretched.
        el.removeAttribute('height')
        el.setAttribute('width', String(el.getBBox().width + 32))
        el.style.display = 'block'
      },
      { code },
    )
    const svg = page.locator('#out svg')
    await svg.waitFor({ state: 'visible' })
    await svg.screenshot({ path: join(OUT, `fig-${number}.png`), scale: 'device' })
  }

  await context.close()
  await browser.close()

  const written = readdirSync(OUT).filter((f) => f.endsWith('.png'))
  writeFileSync(join(OUT, 'INDEX.txt'), written.sort().join('\n') + '\n')
})
