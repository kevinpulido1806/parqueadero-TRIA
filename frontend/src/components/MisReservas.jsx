import { Link } from 'react-router-dom'
import { formatoCOP, formatoFecha, estadoVisible } from '../utils/reservas'

// Tarjeta compacta: solo las reservas más recientes. El resto está en /app/historial
export default function MisReservas({ reservas, onCancelar, onPagar, limite = 3 }) {
  const recientes = [...reservas]
    .sort((a, b) => (b.fecha + b.hora_inicio).localeCompare(a.fecha + a.hora_inicio))
    .slice(0, limite)

  return (
    <section className="bg-white p-6 rounded-xl shadow">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold text-gray-900">Mis reservas recientes</h2>
        <Link to="/app/historial" className="text-sm text-blue-700 font-medium hover:underline">
          Ver historial completo →
        </Link>
      </div>

      {recientes.length === 0 ? (
        <p className="text-gray-500">Aún no tienes reservas. Elige un parqueadero en el mapa para crear la primera.</p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {recientes.map((r) => {
            const estado = estadoVisible(r)
            return (
              <li key={r.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-medium text-gray-900">
                    {r.parqueadero}
                    <span className={`ml-2 text-xs px-2 py-1 rounded-full ${estado.clase}`}>{estado.texto}</span>
                  </p>
                  <p className="text-sm text-gray-500">
                    {formatoFecha(r.fecha)} · {r.hora_inicio} a {r.hora_fin} · {r.tipo_vehiculo === 'carro' ? '🚗' : '🏍️'} {r.placa}
                  </p>
                </div>
                <div className="text-right">
                  <p className="font-bold text-blue-700">{formatoCOP(r.costo_estimado)}</p>
                  {r.pagada && r.estado !== 'cancelada' && (
                    <span className="text-xs px-2 py-1 rounded-full bg-green-100 text-green-700">Pagada</span>
                  )}
                  {!r.pagada && r.estado !== 'cancelada' && estado.id !== 'finalizada' && (
                    <button onClick={() => onPagar(r.id)} className="mt-1 mr-3 text-sm text-blue-700 font-medium hover:underline">
                      Pagar
                    </button>
                  )}
                  {estado.id === 'proxima' && (
                    <button onClick={() => onCancelar(r.id)} className="mt-1 text-sm text-red-600 hover:underline">
                      Cancelar
                    </button>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}