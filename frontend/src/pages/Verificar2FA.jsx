import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import TarjetaAuth from '../components/TarjetaAuth'
import { campo, boton } from '../components/estilos'
import { confirmar2fa, iniciarSesion, guardarSesion } from '../services/api'

// Segunda pantalla con código de 6 dígitos.
// modo="registro": código que llegó al correo (verifica el correo).
// modo="login": código de Microsoft Authenticator; si es el primer ingreso muestra el QR.
export default function Verificar2FA({ modo }) {
  const { state } = useLocation()
  const navigate = useNavigate()
  const [codigo, setCodigo] = useState('')
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)

  const esRegistro = modo === 'registro'

  // Si recargan la página se pierden los datos: volvemos al paso anterior
  if (!state?.correo || !state?.clave) {
    return <Navigate to={esRegistro ? '/registro' : '/login'} replace />
  }

  const srcQr = state.qr
    ? state.qr.startsWith('data:') ? state.qr : `data:image/png;base64,${state.qr}`
    : null

  const enviar = async (e) => {
    e.preventDefault()
    setError('')
    setCargando(true)
    try {
      const { correo, clave } = state
      if (esRegistro) {
        await confirmar2fa({ correo, clave, codigo })
        navigate('/login', { state: { mensaje: 'Correo verificado. Inicia sesión para vincular Microsoft Authenticator.' } })
      } else {
        const sesion = await iniciarSesion({ correo, clave, codigo })
        guardarSesion(sesion)
        navigate(sesion.usuario.rol === 'cliente' ? '/cliente' : '/gestion')
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }

  return (
    <TarjetaAuth
      titulo={esRegistro ? 'Verifica tu correo' : srcQr ? 'Vincula Microsoft Authenticator' : 'Verificación en dos pasos'}
      subtitulo={
        esRegistro
          ? 'Escribe el código de 6 dígitos que enviamos a tu correo.'
          : srcQr
            ? 'Escanea el QR con la app y escribe el código de 6 dígitos que te muestre.'
            : 'Escribe el código de 6 dígitos de Microsoft Authenticator.'
      }
    >
      {srcQr && (
        <div className="mb-6 text-center">
          <img src={srcQr} alt="Código QR" className="mx-auto w-48 h-48" />
        </div>
      )}

      <form onSubmit={enviar} className="space-y-4">
        <input
          className={`${campo} text-center text-2xl tracking-widest`}
          inputMode="numeric"
          maxLength={6}
          placeholder="000000"
          value={codigo}
          onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))}
          autoFocus
        />
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button className={boton} disabled={cargando || codigo.length !== 6}>
          {cargando ? 'Verificando...' : esRegistro ? 'Verificar correo' : 'Verificar e ingresar'}
        </button>
      </form>

      <p className="text-center text-sm text-gray-500 mt-6">
        <Link to={esRegistro ? '/registro' : '/login'} className="text-blue-700 font-medium">Volver</Link>
      </p>
    </TarjetaAuth>
  )
}