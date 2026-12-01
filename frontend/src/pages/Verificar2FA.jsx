import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import TarjetaAuth from '../components/TarjetaAuth'
import { campo, boton } from '../components/estilos'
import { confirmar2fa, confirmarAutenticador, iniciarSesion, guardarSesion, rutaPorRol } from '../services/api'

// Segunda pantalla con código de 6 dígitos.
// modo="registro":
//   fase 1 -> código que llegó al correo (el backend responde con el QR)
//   fase 2 -> código de Microsoft Authenticator (aquí recién se crea el usuario)
// modo="login": código de Microsoft Authenticator + `desafio` que entregó el paso 1 (CAPTCHA + clave).
//              Si es una cuenta antigua sin vincular muestra el QR.
export default function Verificar2FA({ modo }) {
  const { state } = useLocation()
  const navigate = useNavigate()
  const [codigo, setCodigo] = useState('')
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)
  // Solo registro: QR recibido tras verificar el correo
  const [qrRegistro, setQrRegistro] = useState(null)

  const esRegistro = modo === 'registro'
  const faseAutenticador = esRegistro && !!qrRegistro

  // Si recargan la página se pierden los datos (y el desafío del CAPTCHA): volvemos al paso anterior
  if (!state?.correo || !state?.clave || (!esRegistro && !state?.desafio)) {
    return <Navigate to={esRegistro ? '/registro' : '/login'} replace />
  }

  const qr = esRegistro ? qrRegistro : state.qr
  const srcQr = qr
    ? qr.startsWith('data:') ? qr : `data:image/png;base64,${qr}`
    : null

  const enviar = async (e) => {
    e.preventDefault()
    setError('')
    setCargando(true)
    try {
      const { correo, clave } = state
      if (esRegistro && !faseAutenticador) {
        // Fase 1: verificar el correo. El backend devuelve el QR y todavía no guarda el usuario.
        const r = await confirmar2fa({ correo, clave, codigo })
        setQrRegistro(r.qr)
        setCodigo('')
      } else if (esRegistro) {
        // Fase 2: código de Microsoft Authenticator. Aquí se crea el usuario.
        await confirmarAutenticador({ correo, clave, codigo })
        navigate('/login', { state: { mensaje: 'Cuenta creada. Ya puedes iniciar sesión.' } })
      } else {
        const sesion = await iniciarSesion({ correo, clave, codigo, desafio: state.desafio })
        guardarSesion(sesion)
        navigate(rutaPorRol(sesion.usuario.rol), { replace: true })
      }
    } catch (err) {
      // El desafío vence a los 5 minutos: hay que volver a resolver el CAPTCHA
      if (!esRegistro && /verificacion vencio/i.test(err.message)) {
        navigate('/login', { replace: true, state: { mensaje: 'Tu verificación venció. Vuelve a iniciar sesión.' } })
        return
      }
      setError(err.message)
      setCodigo('')
    } finally {
      setCargando(false)
    }
  }

  const titulo = esRegistro
    ? faseAutenticador ? 'Vincula Microsoft Authenticator' : 'Verifica tu correo'
    : srcQr ? 'Vincula Microsoft Authenticator' : 'Verificación en dos pasos'

  const subtitulo = esRegistro
    ? faseAutenticador
      ? 'Escanea el QR con la app y escribe el código de 6 dígitos que te muestre para terminar el registro.'
      : 'Escribe el código de 6 dígitos que enviamos a tu correo.'
    : srcQr
      ? 'Escanea el QR con la app y escribe el código de 6 dígitos que te muestre.'
      : 'Escribe el código de 6 dígitos de Microsoft Authenticator.'

  const textoBoton = cargando
    ? 'Verificando...'
    : esRegistro
      ? faseAutenticador ? 'Crear cuenta' : 'Verificar correo'
      : 'Verificar e ingresar'

  return (
    <TarjetaAuth titulo={titulo} subtitulo={subtitulo}>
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
          {textoBoton}
        </button>
      </form>

      <p className="text-center text-sm text-gray-500 mt-6">
        <Link to={esRegistro ? '/registro' : '/login'} className="text-blue-700 font-medium">Volver</Link>
      </p>
      {!esRegistro && (
        <Link
          to="/revincular-2fa"
          state={{ correo: state.correo }}
          className="block w-full text-center border border-blue-700 text-blue-700 rounded-lg p-3 mt-4 hover:bg-blue-50"
        >
          ¿Perdiste acceso a tu Authenticator? Revincular 2FA
        </Link>
      )}
    </TarjetaAuth>
  )
}