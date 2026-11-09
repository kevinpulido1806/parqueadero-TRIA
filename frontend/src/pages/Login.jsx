import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import TarjetaAuth from '../components/TarjetaAuth'
import { campo, boton } from '../components/estilos'

// Paso 1 del login: correo y contraseña. El código de Authenticator se pide en /verificar.
export default function Login() {
  const [correo, setCorreo] = useState('')
  const [clave, setClave] = useState('')
  const navigate = useNavigate()
  const { state } = useLocation()

  const enviar = (e) => {
    e.preventDefault()
    navigate('/verificar', { state: { correo, clave } })
  }

  return (
    <TarjetaAuth titulo="Iniciar sesión" subtitulo="Ingresa con tu correo y contraseña">
      {state?.mensaje && (
        <p className="mb-4 bg-green-50 text-green-700 text-sm p-3 rounded-lg">{state.mensaje}</p>
      )}
      <form onSubmit={enviar} className="space-y-4">
        <input className={campo} type="email" placeholder="Correo electrónico"
          value={correo} onChange={(e) => setCorreo(e.target.value)} required />
        <input className={campo} type="password" placeholder="Contraseña"
          value={clave} onChange={(e) => setClave(e.target.value)} required />
        <button className={boton}>Continuar</button>
      </form>
      <p className="text-center text-sm text-gray-500 mt-6">
        ¿No tienes cuenta? <Link to="/registro" className="text-blue-700 font-medium">Regístrate</Link>
      </p>
    </TarjetaAuth>
  )
}