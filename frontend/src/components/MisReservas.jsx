import { formatoCOP, formatoFecha } from '../utils/reservas'

// Estado que ve el usuario, según la hora actual
function estadoVisible(r) {
  if (r.estado === 'cancelada') return { texto: 'Cancelada', clase: 'bg-gray-100 text-gray-600' }
  const ahora = new Date()
  if (new Date(`${r.fecha}T${r.hora_fin}`) <= ahora) return { texto: 'Finalizada', clase: 'bg-gray-100 text-gray-600' }
  if (new Date(`${r.fecha}T${r.hora_inicio}`) <= ahora) return { texto: 'En curso', clase: 'bg-blue-100 text-blue-700' }
  return { texto: 'Próxima', clase: 'bg-green-100 text-green-700' }
}

export default function MisReservas({ reservas, onCancelar, onPagar }) {
  const ordenadas = [...reservas].sort((a, b) =>
    (b.fecha + b.hora_inicio).localeCompare(a.fecha + a.hora_inicio),
  )

  return (
    <section className="bg-white p-6 rounded-xl shadow">
      <h2 className="text-xl font-bold text-gray-900 mb-4">Mis reservas</h2>

      {ordenadas.length === 0 ? (
        <p className="text-gray-500">Aún no tienes reservas. Elige un parqueadero en el mapa para crear la primera.</p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {ordenadas.map((r) => {
            const estado = estadoVisible(r)
            return (
              <li key={r.id} className="py-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-medium text-gray-900">
                    {r.parqueadero}
                    <span className={`ml-2 text-xs px-2 py-1 rounded-full ${estado.clase}`}>{estado.texto}</span>
                  </p>
                  <p className="text-sm text-gray-500">
                    {formatoFecha(r.fecha)} · {r.hora_inicio} a {r.hora_fin}
                  </p>
                  <p className="text-sm text-gray-500">
                    {r.tipo_vehiculo === 'carro' ? '🚗 Carro' : '🏍️ Moto'} · Placa {r.placa} · Espacio {r.espacio}
                  </p>
                </div>
                <div className="text-right">
                  <p className="font-bold text-blue-700">{formatoCOP(r.costo_estimado)}</p>
                  {r.pagada && r.estado !== 'cancelada' && (
                    <span className="text-xs px-2 py-1 rounded-full bg-green-100 text-green-700">Pagada</span>
                  )}
                  {!r.pagada && r.estado !== 'cancelada' && estado.texto !== 'Finalizada' && (
                    <button
                      onClick={() => onPagar(r.id)}
                      className="mt-1 mr-3 text-sm text-blue-700 font-medium hover:underline"
                    >
                      Pagar
                    </button>
                  )}
                  {estado.texto === 'Próxima' && (
                    <button
                      onClick={() => onCancelar(r.id)}
                      className="mt-1 text-sm text-red-600 hover:underline"
                    >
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