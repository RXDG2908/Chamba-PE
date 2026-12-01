import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { enviarJson } from '../../nucleo/api.js'
import './RegistroPrestador.css'
import '../../estilos/Cuenta.css'
import { destinoTrasIngresar } from '../../nucleo/roles.js'
import { LogIn } from 'lucide-react'

// Pantalla a la que va cada rol después de iniciar sesión.

function IniciarSesion({ usuario, alIniciar }) {
  const { state } = useLocation()
  const [datos, setDatos] = useState({ username: '', password: '' })
  const [errores, setErrores] = useState({})
  const [estado, setEstado] = useState('inicial') // inicial | enviando | fallo

  const cambiar = (e) => setDatos({ ...datos, [e.target.name]: e.target.value })

  const enviar = async (evento) => {
    evento.preventDefault()
    const e = {}
    if (!datos.username.trim()) e.username = 'Ingresa tu usuario o correo.'
    if (!datos.password) e.password = 'Ingresa tu contraseña.'
    setErrores(e)
    if (Object.keys(e).length) return

    setEstado('enviando')
    try {
      const respuesta = await enviarJson('/api/usuarios/login/', 'POST', datos)
      const cuerpo = await respuesta.json()
      if (respuesta.ok) {
        alIniciar(cuerpo)
        return
      }
      // ¿Cuenta creada en la app? Con el mismo correo y contraseña entra también aquí.
      if (respuesta.status === 400 && datos.username.includes('@')) {
        const { entrarConCuentaDeLaApp } = await import('../../nucleo/cuentaApp.js')
        const desdeApp = await entrarConCuentaDeLaApp(datos.username, datos.password)
        if (desdeApp) {
          const cuerpoApp = await desdeApp.json().catch(() => ({}))
          if (desdeApp.ok) {
            alIniciar(cuerpoApp)
            return
          }
          if (cuerpoApp.codigo === 'cuenta_sancionada') {
            setErrores({ general: cuerpoApp.detail })
            setEstado('inicial')
            return
          }
        }
      }
      setErrores({ general: cuerpo.detail || 'No se pudo iniciar sesión.' })
      setEstado('inicial')
    } catch {
      setEstado('fallo')
    }
  }

  // Con la sesión iniciada vuelve a la página que pidió (si su rol puede verla) o a la de su rol.
  if (usuario) {
    const destino = destinoTrasIngresar(state, usuario.rol)
    return <Navigate to={destino.ruta} state={destino.state} replace />
  }

  return (
    <form className="registro cuenta" onSubmit={enviar} noValidate>
      <h2><span className="icono-titulo" aria-hidden="true"><LogIn size={22} /></span>Iniciar sesión</h2>
      <p className="ayuda">Ingresa con tu usuario o tu correo. Si te registraste en la app, usa el mismo correo y contraseña.</p>

      {estado === 'fallo' && (
        <p className="error caja" role="alert">No pudimos comunicarnos con el servidor. Inténtalo de nuevo.</p>
      )}
      {errores.general && <p className="error caja" role="alert">{errores.general}</p>}

      <div className="rejilla una-columna">
        <label className="campo">
          <span>Usuario o correo</span>
          <input name="username" value={datos.username} onChange={cambiar} autoComplete="username" aria-invalid={!!errores.username} />
          {errores.username && <small className="error">{errores.username}</small>}
        </label>
        <label className="campo">
          <span>Contraseña</span>
          <input name="password" type="password" value={datos.password} onChange={cambiar} autoComplete="current-password" aria-invalid={!!errores.password} />
          {errores.password && <small className="error">{errores.password}</small>}
        </label>
      </div>

      <button type="submit" className="boton" disabled={estado === 'enviando'}>
        <LogIn className="icono" size={18} aria-hidden="true" />
        {estado === 'enviando' ? 'Ingresando…' : 'Ingresar'}
      </button>
      <p className="pie-cuenta">
        ¿No tienes cuenta? <Link to="/crear-cuenta">Crear cuenta de cliente</Link> o <Link to="/registro-prestador">regístrate como prestador</Link>.
      </p>
    </form>
  )
}

export default IniciarSesion
