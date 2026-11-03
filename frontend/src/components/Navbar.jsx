import { useNavigate } from 'react-router-dom'
import { obtenerSesion, cerrarSesion } from '../services/api'

export default function Navbar() {
  const navigate = useNavigate()
  const sesion = obtenerSesion()

  const salir = () => {
    cerrarSesion()
    navigate('/login')
  }

  return (
    <nav className="bg-blue-700 text-white px-6 py-3 flex justify-between items-center">
      <span className="font-bold text-xl">TRIA</span>
      <div className="flex items-center gap-4">
        <span>{sesion?.usuario.nombre} ({sesion?.usuario.rol})</span>
        <button onClick={salir} className="bg-white text-blue-700 px-3 py-1 rounded">
          Salir
        </button>
      </div>
    </nav>
  )
}