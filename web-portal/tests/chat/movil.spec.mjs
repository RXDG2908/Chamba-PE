import { test, expect } from '@playwright/test'

// Web en el celular: cabecera del visitante y paso a «Mis servicios» cuando el prestador acepta.
const CLIENTE = { id: 7, username: 'carlos', nombres: 'Carlos', rol: 'cliente' }
const centro = { latitud: -12.046374, longitud: -77.042793 }

async function api(page, usuario, datos = {}) {
  await page.context().addCookies([{ name: 'csrftoken', value: 'token-ficticio', url: 'http://127.0.0.1:5195' }])
  await page.context().route('https://tile.openstreetmap.org/**', (r) => r.fulfill({ status: 404, body: '' }))
  await page.context().route('https://nominatim.openstreetmap.org/**', (r) => r.abort())
  await page.context().route('**/api/**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const json = (body, status = 200) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
    if (path === '/api/usuarios/csrf/') return json({})
    if (path === '/api/usuarios/yo/') return usuario ? json(usuario) : json({ detail: 'Sin sesión' }, 403)
    if (path === '/api/prestadores/rubros/') return json([{ id: 1, nombre: 'Gasfitería' }])
    if (path === '/api/prestadores/buscar/') {
      return json([{ id: 3, nombres: 'Ana', apellidos: 'Pérez', rubros: [{ id: 1, nombre: 'Gasfitería' }], distancia_km: 0.4, ...centro }])
    }
    if (path === '/api/servicios/solicitudes/' && request.method() === 'POST') {
      return json({ id: 41, estado: 'pendiente', estado_display: 'Pendiente', historial: [] }, 201)
    }
    if (path === '/api/servicios/solicitudes/41/') {
      return json({ id: 41, estado: datos.estado, estado_display: datos.estado, historial: [] })
    }
    if (path === '/api/calificaciones/mis-servicios/') {
      return json([{ id: 41, prestador: { id: 3, nombre: 'Ana Pérez' }, rubro: 'Gasfitería', descripcion: 'Fuga ficticia',
        estado: datos.estado, estado_display: 'Confirmado', creada: '2026-12-01T14:00:00Z', historial: [],
        calificacion: null, puede_calificar: false, no_leidos: 0 }])
    }
    return json({}, 404)
  })
}

for (const ancho of [360, 412]) {
  test(`visitante en un celular de ${ancho} px: Ingresar y Crear cuenta van junto a la marca`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 })
    await api(page, null)
    await page.goto('/')
    const marca = await page.getByRole('link', { name: 'ChambaPE, ir a mi inicio' }).boundingBox()
    for (const nombre of ['Iniciar sesión', 'Crear cuenta']) {
      const boton = page.getByRole('link', { name: nombre, exact: true }).first()
      await expect(boton).toBeVisible()
      const caja = await boton.boundingBox()
      // En la misma fila que la marca (antes bajaban a una segunda fila) y dentro de la pantalla.
      expect(Math.abs((caja.y + caja.height / 2) - (marca.y + marca.height / 2))).toBeLessThan(6)
      expect(caja.x + caja.width).toBeLessThanOrEqual(ancho)
    }
    await expect(page.locator('.cabecera').getByText('Ingresar', { exact: true })).toBeVisible()
    await page.screenshot({ path: `../.chat-local/visitante-${ancho}.png` })
  })
}

test('cuando el prestador acepta, el cliente pasa solo a «Mis servicios»', async ({ page }) => {
  const datos = { estado: 'pendiente' }
  await api(page, CLIENTE, datos)
  await page.goto('/resultados')
  await expect(page.getByRole('combobox', { name: /Rubro/ })).toBeEnabled()
  await page.getByRole('combobox', { name: /Rubro/ }).selectOption('1')
  await page.locator('details.coordenadas-avanzado').evaluate((d) => { d.open = true })
  await page.getByLabel('Latitud', { exact: true }).fill(String(centro.latitud))
  await page.getByLabel('Longitud', { exact: true }).fill(String(centro.longitud))
  await page.getByRole('button', { name: 'Usar coordenadas', exact: true }).click()
  await page.getByRole('button', { name: 'Buscar', exact: true }).click()
  const tarjeta = page.locator('.lista-prestadores > li').filter({ hasText: 'Ana' })
  await tarjeta.getByLabel('Tu nombre').fill('Carlos Cliente')
  await tarjeta.getByLabel('Teléfono: 9 dígitos sin +51').fill('900000000')
  await tarjeta.getByLabel('Describe el trabajo').fill('Fuga ficticia')
  await tarjeta.getByRole('button', { name: 'Enviar solicitud' }).click()
  await expect(tarjeta.locator('.estado-solicitud')).toHaveText('Pendiente de respuesta')
  // Mientras está pendiente se queda en la búsqueda.
  await page.waitForTimeout(5500)
  await expect(page).toHaveURL(/\/resultados$/)
  datos.estado = 'aceptada'
  await expect(tarjeta.locator('.aviso-redireccion')).toBeVisible({ timeout: 7000 })
  await expect(page).toHaveURL(/\/mis-servicios$/, { timeout: 5000 })
  await expect(page.getByRole('status').filter({ hasText: 'aceptó tu solicitud #41' })).toBeVisible()
  await expect(page.locator('#servicio-41')).toHaveClass(/recien-aceptada/)
})

test('si el prestador rechaza, el cliente se queda en la búsqueda', async ({ page }) => {
  const datos = { estado: 'pendiente' }
  await api(page, CLIENTE, datos)
  await page.goto('/resultados')
  await page.getByRole('combobox', { name: /Rubro/ }).selectOption('1')
  await page.locator('details.coordenadas-avanzado').evaluate((d) => { d.open = true })
  await page.getByLabel('Latitud', { exact: true }).fill(String(centro.latitud))
  await page.getByLabel('Longitud', { exact: true }).fill(String(centro.longitud))
  await page.getByRole('button', { name: 'Usar coordenadas', exact: true }).click()
  await page.getByRole('button', { name: 'Buscar', exact: true }).click()
  const tarjeta = page.locator('.lista-prestadores > li').filter({ hasText: 'Ana' })
  await tarjeta.getByLabel('Tu nombre').fill('Carlos Cliente')
  await tarjeta.getByLabel('Teléfono: 9 dígitos sin +51').fill('900000000')
  await tarjeta.getByLabel('Describe el trabajo').fill('Fuga ficticia')
  datos.estado = 'rechazada'
  await tarjeta.getByRole('button', { name: 'Enviar solicitud' }).click()
  await expect(tarjeta.locator('.estado-solicitud')).toContainText('rechazó', { timeout: 8000 })
  await page.waitForTimeout(3000)
  await expect(page).toHaveURL(/\/resultados$/)
})
