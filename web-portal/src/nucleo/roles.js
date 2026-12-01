// Navegación por rol. La API protege los datos; el menú solo evita ofrecer lo que no le toca a cada quien.

// Pantalla de inicio de cada rol (logo, «Inicio» y destino al iniciar sesión).
export const INICIO_POR_ROL = {
  visitante: '/',
  cliente: '/',
  prestador: '/prestador',
  administrador: '/administracion',
}

/**
 * Adónde ir después de iniciar sesión. Vuelve a la página que se pidió solo si la cuenta que entra
 * puede verla: al cerrar sesión en una pantalla de otro rol (p. ej. un prestador en /solicitudes) y
 * entrar con una cuenta de cliente, iría a «sin acceso». `estado` es el state que deja RutaPrivada
 * ({ desde, roles }) o un enlace público ({ desde, volverCon }, sin roles: lo ve cualquiera).
 */
export function destinoTrasIngresar(estado, rol) {
  const inicio = INICIO_POR_ROL[rol] || '/'
  if (!estado?.desde) return { ruta: inicio }
  if (Array.isArray(estado.roles) && !estado.roles.includes(rol)) return { ruta: inicio }
  return { ruta: estado.desde, state: estado.volverCon }
}

// Rutas de la sección «Verificación» del prestador: comparten un submenú propio.
export const SUBMENU_VERIFICACION = [
  ['/prestador/verificacion', 'Resumen'],
  ['/consentimiento', 'Consentimiento'],
  ['/verificar-dni', 'Verificar mi DNI'],
  ['/verificar-rostro', 'Verificar mi rostro'],
  ['/certificaciones', 'Certificados'],
  ['/eliminar-datos', 'Eliminar datos'],
]
export const RUTAS_VERIFICACION = SUBMENU_VERIFICACION.map(([ruta]) => ruta)

// [ruta, texto, rutas que también marcan el enlace como activo]
export const MENU_POR_ROL = {
  visitante: [
    ['/', 'Inicio'],
    ['/resultados', 'Buscar servicios'],
    ['/registro-prestador', 'Ofrecer mis servicios'],
  ],
  cliente: [
    ['/', 'Inicio'],
    ['/resultados', 'Buscar servicios'],
    ['/mis-servicios', 'Mis servicios'],
    ['/perfil', 'Mi perfil'],
  ],
  prestador: [
    ['/prestador', 'Mi panel'],
    ['/solicitudes', 'Solicitudes'],
    ['/disponibilidad', 'Mi disponibilidad'],
    ['/prestador/verificacion', 'Verificación', RUTAS_VERIFICACION],
    ['/perfil', 'Mi perfil'],
  ],
  administrador: [
    ['/administracion', 'Panel'],
    ['/administracion/revisiones', 'Revisión de documentos'],
    ['/administracion/cuentas', 'Cuentas'],
  ],
}

export const NOMBRE_SECCION = {
  cliente: 'clientes',
  prestador: 'prestadores',
  administrador: 'administración',
}
