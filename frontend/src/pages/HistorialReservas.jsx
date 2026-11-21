import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'
import Avisos from '../components/Avisos'
import { campo } from '../components/estilos'
import { obtenerSesion } from '../services/api'
import { obtenerMisReservas } from '../services/parqueaderos'
import { descargarFactura } from '../services/facturas'
import { formatoCOP, formatoFecha, estadoVisible } from '../utils/reservas'

export default function HistorialReservas() {
  const idUsuario = obtenerSesion()?.usuario?.id_usuario
  const [reservas, setReservas] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [descargando, setDescargando] = useState(null)
  const [desde, setDesde] = useState('')
  const [hasta, setHasta] = useState('')
  const [estado, setEstado] = useState('todas')

  const cargar = useCallback(async () => {
    try {
      setReservas(await obtenerMisReservas(idUsuario))
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [idUsuario])

  useEffect(() => { cargar() }, [cargar])

  // Las fechas vienen como AAAA-MM-DD, así que se pueden comparar como texto
  const filtradas = useMemo(
    () =>
      reservas
        .filter((r) => (!desde || r.fecha >= desde) && (!hasta || r.fecha <= hasta))
        .filter((r) => {
          if (estado === 'todas') return true
          if (estado === 'pagadas') return r.pagada && r.estado !== 'cancelada'
          if (estado === 'pendientes') return !r.pagada && estadoVisible(r).id !== 'cancelada' && estadoVisible(r).id !== 'finalizada'
          return estadoVisible(r).id === estado
        })
        .sort((a, b) => (b.fecha + b.hora_inicio).localeCompare(a.fecha + a.hora_inicio)),
    [reservas, desde, hasta, estado],
  )

  const totalPagado = filtradas.filter((r) => r.pagada && r.estado !== 'cancelada')
    .reduce((suma, r) => suma + (r.costo_estimado || 0), 0)

  const bajarFactura = async (id) => {
    setDescargando(id)
    try {
      await descargarFactura(id)
    } catch (err) {
      setError(err.message)
    } finally {
      setDescargando(null)
    }
  }

  const limpiar = () => { setDesde(''); setHasta(''); setEstado('todas') }

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-6xl mx-auto p-6 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Historial de reservas y pagos</h1>
            <p className="text-gray-500">Consulta tus reservas y descarga la factura de las que ya pagaste.</p>
          </div>
          <Link to="/app/mapa" className="text-blue-700 font-medium hover:underline">← Volver al mapa</Link>
        </div>

        <Avisos error={error} onCerrar={() => setError('')} />

        <section className="bg-white p-5 rounded-xl shadow grid gap-4 sm:grid-cols-2 lg:grid-cols-4 items-end">
          <label className="text-sm text-gray-600">
            Desde
            <input type="date" className={`${campo} mt-1`} value={desde} max={hasta || undefined}
              onChange={(e) => setDesde(e.target.value)} />
          </label>
          <label className="text-sm text-gray-600">
            Hasta
            <input type="date" className={`${campo} mt-1`} value={hasta} min={desde || undefined}
              onChange={(e) => setHasta(e.target.value)} />
          </label>
          <label className="text-sm text-gray-600">
            Estado
            <select className={`${campo} mt-1`} value={estado} onChange={(e) => setEstado(e.target.value)}>
              <option value="todas">Todas</option>
              <option value="pagadas">Pagadas</option>
              <option value="pendientes">Pendientes de pago</option>
              <option value="proxima">Próximas</option>
              <option value="finalizada">Finalizadas</option>
              <option value="cancelada">Canceladas</option>
            </select>
          </label>
          <button onClick={limpiar} className="border border-gray-300 rounded-lg p-3 text-gray-700 hover:bg-gray-50">
            Limpiar filtros
          </button>
        </section>

        <section className="bg-white p-6 rounded-xl shadow">
          <div className="flex flex-wrap justify-between gap-2 mb-4">
            <p className="text-gray-600">{filtradas.length} reserva(s)</p>
            <p className="text-gray-600">Total pagado: <b className="text-blue-700">{formatoCOP(totalPagado)}</b></p>
          </div>

          {cargando ? (
            <p className="text-gray-500">Cargando historial...</p>
          ) : filtradas.length === 0 ? (
            <p className="text-gray-500">No hay reservas con esos filtros.</p>
          ) : (
            <ul className="divide-y divide-gray-100">
              {filtradas.map((r) => {
                const est = estadoVisible(r)
                const pagada = r.pagada && r.estado !== 'cancelada'
                return (
                  <li key={r.id} className="py-4 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-medium text-gray-900">
                        {r.parqueadero} <span className="text-gray-400 font-normal">#{r.id}</span>
                        <span className={`ml-2 text-xs px-2 py-1 rounded-full ${est.clase}`}>{est.texto}</span>
                        {pagada && <span className="ml-1 text-xs px-2 py-1 rounded-full bg-green-100 text-green-700">Pagada</span>}
                      </p>
                      <p className="text-sm text-gray-500">{formatoFecha(r.fecha)} · {r.hora_inicio} a {r.hora_fin}</p>
                      <p className="text-sm text-gray-500">
                        {r.tipo_vehiculo === 'carro' ? '🚗 Carro' : '🏍️ Moto'} · Placa {r.placa} · Espacio {r.espacio}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="font-bold text-blue-700">{formatoCOP(r.costo_estimado)}</p>
                      {pagada && (
                        <button
                          onClick={() => bajarFactura(r.id)}
                          disabled={descargando === r.id}
                          className="mt-1 text-sm bg-blue-700 text-white px-3 py-1 rounded-lg hover:bg-blue-800 disabled:opacity-50"
                        >
                          {descargando === r.id ? 'Descargando...' : 'Factura PDF'}
                        </button>
                      )}
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </section>
      </main>
    </div>
  )
}