import Navbar from '../components/Navbar'
import { obtenerSesion } from '../services/api'

export default function PanelGestion() {
  const rol = obtenerSesion()?.usuario.rol

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="p-6 grid gap-4 md:grid-cols-3">
        <div className="bg-white p-6 rounded-xl shadow">
          <h2 className="font-bold mb-2">Entradas y salidas</h2>
          <p className="text-gray-500">Registro de vehículos y cobros.</p>
        </div>
        <div className="bg-white p-6 rounded-xl shadow">
          <h2 className="font-bold mb-2">Espacios</h2>
          <p className="text-gray-500">Estado de los cupos.</p>
        </div>
        {rol === 'administrador' && (
          <div className="bg-white p-6 rounded-xl shadow">
            <h2 className="font-bold mb-2">Tarifas y métricas</h2>
            <p className="text-gray-500">Solo visible para el administrador.</p>
          </div>
        )}
      </main>
    </div>
  )
}