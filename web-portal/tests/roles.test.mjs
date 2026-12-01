// Adónde va cada cuenta al iniciar sesión (destinoTrasIngresar).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { destinoTrasIngresar } from '../src/nucleo/roles.js'

test('sin página pedida, cada rol va a su inicio', () => {
  assert.deepEqual(destinoTrasIngresar(null, 'cliente'), { ruta: '/' })
  assert.deepEqual(destinoTrasIngresar(undefined, 'prestador'), { ruta: '/prestador' })
  assert.deepEqual(destinoTrasIngresar({}, 'administrador'), { ruta: '/administracion' })
  assert.deepEqual(destinoTrasIngresar(null, 'rol-desconocido'), { ruta: '/' })
})

test('vuelve a la página pedida si su rol puede verla', () => {
  assert.deepEqual(destinoTrasIngresar({ desde: '/mis-servicios', roles: ['cliente'] }, 'cliente'),
    { ruta: '/mis-servicios', state: undefined })
  assert.deepEqual(destinoTrasIngresar({ desde: '/perfil', roles: ['cliente', 'prestador'] }, 'prestador'),
    { ruta: '/perfil', state: undefined })
})

test('no vuelve a una página de otro rol: va a su inicio en vez de «sin acceso»', () => {
  // El prestador cerró sesión en /solicitudes y entra un cliente en el mismo navegador.
  assert.deepEqual(destinoTrasIngresar({ desde: '/solicitudes', roles: ['prestador'] }, 'cliente'), { ruta: '/' })
  // El cliente cerró sesión en /mis-servicios y entra un prestador.
  assert.deepEqual(destinoTrasIngresar({ desde: '/mis-servicios', roles: ['cliente'] }, 'prestador'), { ruta: '/prestador' })
  assert.deepEqual(destinoTrasIngresar({ desde: '/administracion', roles: ['administrador'] }, 'cliente'), { ruta: '/' })
})

test('un enlace público (sin roles) vuelve siempre y conserva lo que trae', () => {
  // «Inicia sesión para solicitar» desde los resultados (SolicitudServicio.jsx).
  assert.deepEqual(destinoTrasIngresar({ desde: '/resultados', volverCon: { rubro: 3 } }, 'cliente'),
    { ruta: '/resultados', state: { rubro: 3 } })
})
