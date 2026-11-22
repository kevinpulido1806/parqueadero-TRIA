import { estadoCupos, tarifaDe, textoTarifa } from '../utils/reservas'

function FilaCupos({ icono, etiqueta, cupos, tarifa }) {
  const porcentaje = cupos.total ? Math.round((cupos.disponibles / cupos.total) * 100) : 0
  return (
    <div>
      <div className="flex justify-between text-sm">
        <span className="font-medium text-gray-700">{icono} {etiqueta}</span>
        <span className="text-gray-500">{cupos.disponibles} de {cupos.total} libres</span>
      </div>
      <div className="mt-1 h-2 rounded-full bg-gray-200">
        <div className="h-2 rounded-full bg-blue-600" style={{ width: `${porcentaje}%` }} />
      </div>
     <p className="mt-1 text-xs text-gray-500">{textoTarifa(tarifa)}</p>
    </div>
  )
}

export default function DetalleParqueadero({ parqueadero, onReservar }) {
  if (!parqueadero) {
    return (
      <div className="bg-white p-6 rounded-xl shadow text-gray-500">
        Elige un parqueadero en el mapa para ver sus cupos y tarifas.
      </div>
    )
  }

  const estado = estadoCupos(parqueadero)
  const lleno = estado.texto === 'Lleno'

  return (
    <div className="bg-white p-6 rounded-xl shadow space-y-4">
      <div>
        <div className="flex items-start justify-between gap-3">
          <h2 className="text-xl font-bold text-gray-900">{parqueadero.nombre}</h2>
          <span
            className="shrink-0 text-xs font-medium text-white px-2 py-1 rounded-full"
            style={{ background: estado.color }}
          >
            {estado.texto}
          </span>
        </div>
        <p className="text-sm text-gray-500">{parqueadero.sector}</p>
        <p className="text-sm text-gray-500">
          Horario: {parqueadero.apertura} a {parqueadero.cierre}
        </p>
      </div>

      <FilaCupos icono="🚗" etiqueta="Carros" cupos={parqueadero.cupos.carro} tarifa={tarifaDe(parqueadero, 'carro')} />
      <FilaCupos icono="🏍️" etiqueta="Motos" cupos={parqueadero.cupos.moto} tarifa={tarifaDe(parqueadero, 'moto')} />

      <button
        onClick={onReservar}
        disabled={lleno}
        className="w-full bg-blue-700 text-white p-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50"
      >
        {lleno ? 'Sin cupos disponibles' : 'Reservar aquí'}
      </button>
    </div>
  )
}