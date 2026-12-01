import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'
import Avisos from '../components/Avisos'
import MisReservas from '../components/MisReservas'
import { obtenerSesion } from '../services/api'
import { obtenerMisReservas, obtenerPerfil } from '../services/parqueaderos'

export default function HistorialReservas() {
  const usuario = obtenerSesion()?.usuario
  const [reservas, setReservas] = useState([])
  const [puntos, setPuntos] = useState(usuario?.puntos_fidelidad ?? null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    obtenerMisReservas(usuario?.id_usuario)
      .then(setReservas)
      .catch((err) => setError(err.message))
      .finally(() => setCargando(false))
    obtenerPerfil()
      .then((p) => setPuntos(p.puntos_fidelidad ?? null))
      .catch(() => {})
  }, [usuario?.id_usuario])

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-6xl mx-auto p-6 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <p className="text-gray-500">Consulta tus reservas y descarga la factura de las que ya pagaste.</p>
          <Link to="/app/mapa" className="text-blue-700 font-medium hover:underline">← Volver al mapa</Link>
        </div>
        <Avisos error={error} onCerrar={() => setError('')} />
        {cargando
          ? <p className="text-gray-500">Cargando historial...</p>
          : <MisReservas reservas={reservas} limite={null} conFiltros puntos={puntos} />}
      </main>
    </div>
  )
}