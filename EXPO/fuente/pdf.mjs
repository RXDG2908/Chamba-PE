// Imprime EXPO/<nombre>.pdf desde EXPO/<nombre>.html con Playwright (la dependencia de las pruebas de la web).
// Espera a que carguen las fuentes, así el PDF sale con Figtree y JetBrains Mono.
// Uso, desde la raíz del repo:  node EXPO/fuente/pdf.mjs [idea-proyecto | app-android]
import { createRequire } from 'node:module'
import { pathToFileURL, fileURLToPath } from 'node:url'
import path from 'node:path'

const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const require = createRequire(path.join(raiz, 'web-portal', 'package.json'))
const { chromium } = require('@playwright/test')

const nombre = process.argv[2] || 'idea-proyecto'
const html = path.join(raiz, 'EXPO', `${nombre}.html`)
const salida = path.join(raiz, 'EXPO', `${nombre}.pdf`)
// Primero el Chrome instalado; si no está, el Chromium que descarga Playwright.
const navegador = await chromium.launch({ channel: 'chrome' }).catch(() => chromium.launch())
const pagina = await navegador.newPage({ viewport: { width: 1600, height: 900 } })
await pagina.goto(pathToFileURL(html).href + '?pdf', { waitUntil: 'networkidle' })
await pagina.evaluate(() => document.fonts.ready)
await pagina.waitForFunction(() => document.body.dataset.listo === '1')
const fuentes = await pagina.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family))
await pagina.emulateMedia({ media: 'print' })
await pagina.pdf({ path: salida, width: '1600px', height: '900px', printBackground: true, preferCSSPageSize: true })
await navegador.close()
console.log('PDF', salida, '· fuentes:', [...new Set(fuentes)].join(', ') || 'ninguna (sin internet)')
