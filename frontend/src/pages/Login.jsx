import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { iniciarSesion, registrar, confirmar2fa, guardarSesion } from '../services/api'

const campo = 'w-full border p-2 rounded'

export default function Login() {
  const [modo, setModo] = useState('login')
  const [form, setForm] = useState({ nombre: '', correo: '', clave: '', codigo: '', rol: 'cliente' })
  const [qr, setQr] = useState(undefined) // undefined = aún no se registra
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const cambiar = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const enviar = async (e) => {
    e.preventDefault()
    setError('')
    try {
      if (modo === 'login') {
        const sesion = await iniciarSesion(form)
        guardarSesion(sesion)
        navigate(sesion.usuario.rol === 'cliente' ? '/cliente' : '/gestion')
      } else {
        const r = await registrar(form)
        setForm({ ...form, codigo: '' })
        setQr(r.qr ?? null)
      }
    } catch (err) {
      setError(err.message)
    }
  }

  // Confirma que el usuario escaneó el QR con un primer código
  const confirmar = async () => {
    setError('')
    try {
      await confirmar2fa(form)
      setQr(undefined)
      setModo('login')
      setForm({ ...form, codigo: '' })
    } catch (err) {
      setError(err.message)
    }
  }

  // Pantalla del QR después de registrarse
  if (qr !== undefined) {
    return (
      <div className="min-h-screen bg-gray-100 flex items-center justify-center">
        <div className="bg-white p-8 rounded-xl shadow w-96 text-center space-y-4">
          <h2 className="text-xl font-bold">Vincula Microsoft Authenticator</h2>
          <p className="text-sm text-gray-600">Escanea este QR con la app para generar tus códigos.</p>
          {qr ? (
            <img src={`data:image/png;base64,${qr}`} alt="QR" className="mx-auto" />
          ) : (
            <div className="border-2 border-dashed p-10 text-gray-400">
              Aquí aparecerá el QR que envíe el backend
            </div>
          )}
          <p className="text-sm text-gray-600">Escribe el código de 6 dígitos que muestra la app para confirmar.</p>
          <input className={campo} name="codigo" placeholder="Código de 6 dígitos" maxLength={6} value={form.codigo} onChange={cambiar} />
          {error && <p className="text-red-600 text-sm">{error}</p>}
          <button
            onClick={confirmar}
            className="w-full bg-blue-600 text-white p-2 rounded"
          >
            Confirmar y continuar
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen w-full min-h-screen bg-[url('https://img.magnific.com/vector-gratis/interior-vacio-aparcamiento-subterraneo_107791-25521.jpg?semt=ais_hybrid&w=740&q=80')] bg-cover bg-center bg-no-repeat flex items-center justify-center">
      <form onSubmit={enviar} className="bg-white p-8 rounded-xl shadow w-80 space-y-4">
        <h1 className="text-2xl font-bold text-center">TRIA</h1>

        {modo === 'registro' && (
          <>
            <input className={campo} name="nombre" placeholder="Nombre" value={form.nombre} onChange={cambiar} required />
            {/* <select className={campo} name="rol" value={form.rol} onChange={cambiar}>
              <option value="cliente">Cliente</option>
              <option value="operador">Operador</option>
              <option value="administrador">Administrador</option>
            </select>*/}
          </>
        )}

        <input className={campo} type="email" name="correo" placeholder="Correo" value={form.correo} onChange={cambiar} required />
        <input className={campo} type="password" name="clave" placeholder="Contraseña" value={form.clave} onChange={cambiar} required />

        {modo === 'login' && (
          <input className={campo} name="codigo" placeholder="Código de 6 dígitos" maxLength={6} value={form.codigo} onChange={cambiar} required />
        )}

        {error && <p className="text-red-600 text-sm">{error}</p>}

        <button className="w-full bg-blue-600 text-white p-2 rounded">
          {modo === 'login' ? 'Ingresar' : 'Registrarme'}
        </button>

        <button
          type="button"
          onClick={() => setModo(modo === 'login' ? 'registro' : 'login')}
          className="w-full text-sm text-blue-600"
        >
          {modo === 'login' ? '¿No tienes cuenta? Regístrate' : 'Ya tengo cuenta'}
        </button>
      </form>
    </div>
  )
}