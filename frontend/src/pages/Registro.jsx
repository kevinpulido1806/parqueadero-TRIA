import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import TarjetaAuth from '../components/TarjetaAuth'
import Captcha from '../components/Captcha'
import { campo, boton } from '../components/estilos'
import { registrar } from '../services/api'

// El registro público solo crea cuentas de cliente (el backend lo fuerza).
// Operadores y administradores los crea el equipo directamente.
export default function Registro() {
  const [form, setForm] = useState({ nombre: '', correo: '', clave: '', confirmar: '' })
  const [captcha, setCaptcha] = useState('')
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)
  const captchaRef = useRef(null)
  const navigate = useNavigate()

  const cambiar = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const enviar = async (e) => {
    e.preventDefault()
    setError('')
    if (form.clave.length < 8) return setError('La contraseña debe tener mínimo 8 caracteres')
    if (form.clave !== form.confirmar) return setError('Las contraseñas no coinciden')
    if (!captcha) return setError('Marca la casilla "No soy un robot" para continuar')

    setCargando(true)
    try {
      const { nombre, correo, clave } = form
      const r = await registrar({ nombre, correo, clave, captcha })
      navigate('/verificar-registro', { state: { correo, clave, qr: r.qr ?? null } })
    } catch (err) {
      setError(err.message)
      captchaRef.current?.reiniciar()
    } finally {
      setCargando(false)
    }
  }

  return (
    <TarjetaAuth titulo="Crear cuenta" subtitulo="Regístrate para usar TRIA">
      <form onSubmit={enviar} className="space-y-4">
        <input className={campo} name="nombre" placeholder="Nombre completo" value={form.nombre} onChange={cambiar} required />
        <input className={campo} type="email" name="correo" placeholder="Correo electrónico" autoComplete="email" value={form.correo} onChange={cambiar} required />
        <input className={campo} type="password" name="clave" placeholder="Contraseña (mínimo 8 caracteres)" autoComplete="new-password" value={form.clave} onChange={cambiar} required />
        <input className={campo} type="password" name="confirmar" placeholder="Repite la contraseña" autoComplete="new-password" value={form.confirmar} onChange={cambiar} required />
        <Captcha ref={captchaRef} onCambio={setCaptcha} />
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button className={boton} disabled={cargando || !captcha}>
          {cargando ? 'Creando cuenta...' : 'Registrarme'}
        </button>
      </form>
      <p className="text-center text-sm text-gray-500 mt-6">
        ¿Ya tienes cuenta? <Link to="/login" className="text-blue-700 font-medium">Inicia sesión</Link>
      </p>
    </TarjetaAuth>
  )
}