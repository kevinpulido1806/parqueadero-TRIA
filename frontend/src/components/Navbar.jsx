import { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { obtenerSesion } from '../services/api'
import { cerrarSesionCompleta } from '../services/http'
import { normalizarRol, nombreDelRol } from '../services/roles'

const ENLACES = {
  cliente: [
    { a: '/app/mapa', t: 'Mapa' },
    { a: '/app/historial', t: 'Historial' },
    { a: '/app/perfil', t: 'Mi perfil' },
  ],
}

export default function Navbar() {
  const navigate = useNavigate()
  const sesion = obtenerSesion()
  const usuario = sesion?.usuario
  const rol = normalizarRol(usuario?.rol)
  const enlaces = ENLACES[rol] || []

  // CU-04: primero se invalida el JWT en el servidor (POST /auth/logout), luego se borra del navegador
  // y se reemplaza la ruta para que "Atrás" no vuelva al panel
  const [saliendo, setSaliendo] = useState(false)
  const salir = async () => {
    setSaliendo(true)
    const revocada = await cerrarSesionCompleta()
    navigate('/login', {
      replace: true,
      state: revocada
        ? { mensaje: 'Cerraste sesión correctamente.' }
        : { aviso: 'Cerraste sesión en este navegador, pero el servidor no confirmó el cierre. Por seguridad, vuelve a entrar y sal de nuevo cuando tengas conexión.' },
    })
  }

  return (
    <nav className="bg-blue-700 text-white px-6 py-3 flex flex-wrap justify-between items-center gap-3">
      <div className="flex items-center gap-6">
        <span className="font-bold text-xl">TRIA</span>
        {enlaces.map((e) => (
          <NavLink
            key={e.a}
            to={e.a}
            className={({ isActive }) =>
              `text-sm ${isActive ? 'font-bold underline underline-offset-4' : 'opacity-80 hover:opacity-100'}`
            }
          >
            {e.t}
          </NavLink>
        ))}
      </div>
      <div className="flex items-center gap-4">
        <span>{usuario?.nombre} ({nombreDelRol(rol)})</span>
        <button onClick={salir} disabled={saliendo} className="bg-white text-blue-700 px-3 py-1 rounded disabled:opacity-60">
          {saliendo ? 'Saliendo...' : 'Salir'}
        </button>
      </div>
    </nav>
  )
}