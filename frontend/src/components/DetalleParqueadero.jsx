import { estadoCupos, formatoCOP, tarifaDe, IVA_PORCENTAJE, CARGO_RESERVA, IVA_RESERVA, TOTAL_RESERVA } from '../utils/reservas'

function FilaCupos({ icono, etiqueta, cupos, tarifa }) {
  const porcentaje = cupos.total ? Math.round((cupos.disponibles / cupos.total) * 100) : 0
  const lleno = cupos.total > 0 && cupos.disponibles === 0
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-sm">
        <span className="font-medium text-gray-700">{icono} {etiqueta}</span>
        <span className={lleno ? 'text-red-600 font-medium' : 'text-gray-500'}>
          {cupos.total === 0 ? 'No recibe' : lleno ? 'Lleno' : `${cupos.disponibles} de ${cupos.total} libres`}
        </span>
      </div>
      <div className="h-2 rounded-full bg-gray-200">
        <div className="h-2 rounded-full bg-blue-600" style={{ width: `${porcentaje}%` }} />
      </div>
      {tarifa?.minuto != null ? (
        <table className="w-full text-xs text-gray-600">
          <thead>
            <tr className="text-gray-400">
              <th className="text-left font-normal">Tarifa</th>
              <th className="text-right font-normal">Base</th>
              <th className="text-right font-normal">Con IVA {IVA_PORCENTAJE}%</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Por minuto</td>
              <td className="text-right">{formatoCOP(tarifa.minuto)}</td>
              <td className="text-right font-medium">{formatoCOP(tarifa.minutoConIva)}</td>
            </tr>
            <tr>
              <td>Plena (tope)</td>
              <td className="text-right">{formatoCOP(tarifa.plena)}</td>
              <td className="text-right font-medium">{formatoCOP(tarifa.plenaConIva)}</td>
            </tr>
          </tbody>
        </table>
      ) : (
        <p className="text-xs text-gray-500">Tarifa no disponible</p>
      )}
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
  const cargo = parqueadero.cargo_reserva || { subtotal: CARGO_RESERVA, iva: IVA_RESERVA, total: TOTAL_RESERVA }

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

      <p className="text-xs text-gray-500 bg-gray-50 p-3 rounded-lg">
        Al salir se cobra <b>min(minutos × tarifa, tarifa plena) + IVA {IVA_PORCENTAJE}%</b>.
        Reservar cuesta {formatoCOP(cargo.subtotal)} + IVA {formatoCOP(cargo.iva)} = <b>{formatoCOP(cargo.total)}</b>.
      </p>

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