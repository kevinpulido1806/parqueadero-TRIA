import { useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import TarjetaAuth from '../components/TarjetaAuth'
import Captcha from '../components/Captcha'
import { campo, boton } from '../components/estilos'
import { pedirAcceso } from '../services/api'

// Paso 1 del login: CAPTCHA + correo + contraseña. El código de Authenticator se pide en /verificar.
// El backend devuelve un `desafio` que el paso 2 debe presentar (el CAPTCHA no se puede saltar).
export default function Login() {
  const [correo, setCorreo] = useState('')
  const [clave, setClave] = useState('')
  const [captcha, setCaptcha] = useState('')
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)
  const captchaRef = useRef(null)
  const navigate = useNavigate()
  const { state } = useLocation()

  const enviar = async (e) => {
    e.preventDefault()
    setError('')
    if (!captcha) return setError('Marca la casilla "No soy un robot" para continuar')
    setCargando(true)
    try {
      const r = await pedirAcceso({ correo, clave, captcha })
      navigate('/verificar', { state: { correo, clave, qr: r.qr ?? null, desafio: r.desafio } })
    } catch (err) {
      setError(err.message)
      captchaRef.current?.reiniciar() // el token del CAPTCHA sirve una sola vez
    } finally {
      setCargando(false)
    }
  }

  return (
    <TarjetaAuth titulo="Iniciar sesión" subtitulo="Ingresa con tu correo y contraseña">
      {state?.mensaje && (
        <p className="mb-4 bg-green-50 text-green-700 text-sm p-3 rounded-lg">{state.mensaje}</p>
      )}
      {state?.aviso && (
        <p className="mb-4 bg-amber-50 text-amber-800 text-sm p-3 rounded-lg">{state.aviso}</p>
      )}
      <form onSubmit={enviar} className="space-y-4">
        <input className={campo} type="email" placeholder="Correo electrónico" autoComplete="email"
          value={correo} onChange={(e) => setCorreo(e.target.value)} required />
        <input className={campo} type="password" placeholder="Contraseña" autoComplete="current-password"
          value={clave} onChange={(e) => setClave(e.target.value)} required />
        <Captcha ref={captchaRef} onCambio={setCaptcha} />
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button className={boton} disabled={cargando || !captcha}>
          {cargando ? 'Verificando...' : 'Continuar'}
        </button>
      </form>
      <p className="text-center text-sm text-gray-500 mt-6">
        ¿No tienes cuenta? <Link to="/registro" className="text-blue-700 font-medium">Regístrate</Link>
      </p>
      <Link
        to="/revincular-2fa"
        state={{ correo }}
        className="block w-full text-center border border-blue-700 text-blue-700 rounded-lg p-3 mt-4 hover:bg-blue-50"
      >
        ¿Perdiste acceso a tu Authenticator? Revincular 2FA
      </Link>
    </TarjetaAuth>
  )
}