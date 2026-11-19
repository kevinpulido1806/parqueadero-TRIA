import { useEffect, useState } from 'react'
import Avisos from '../Avisos'
import { Tarjeta, Dato, LineaPorDia, Barras, BarrasOcupacion } from '../Graficos'
import { obtenerMetricasAdmin } from '../../services/admin'
import { formatoCOP } from '../../utils/reservas'

export default function TabMetricas({ parqueaderos }) {
  const [dias, setDias] = useState(30)
  const [idParqueadero, setIdParqueadero] = useState('')
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let vigente = true
    setError('')
    obtenerMetricasAdmin(dias, idParqueadero)
      .then((d) => vigente && setDatos(d))
      .catch((err) => vigente && setError(err.message))
    return () => { vigente = false }
  }, [dias, idParqueadero])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-3">
        <select className="border border-gray-300 p-3 rounded-lg bg-white" value={idParqueadero}
          onChange={(e) => setIdParqueadero(e.target.value)} aria-label="Parqueadero">
          <option value="">Todos mis parqueaderos</option>
          {parqueaderos.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
        </select>
        <select className="border border-gray-300 p-3 rounded-lg bg-white" value={dias}
          onChange={(e) => setDias(Number(e.target.value))} aria-label="Periodo">
          <option value={7}>Últimos 7 días</option>
          <option value={30}>Últimos 30 días</option>
          <option value={90}>Últimos 90 días</option>
        </select>
      </div>

      <Avisos error={error} onCerrar={() => setError('')} />

      {!datos ? (
        !error && <p className="text-gray-500">Cargando métricas...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Dato titulo="Ingresos del periodo" valor={formatoCOP(datos.totales.ingresos)} />
            <Dato titulo="Reservas pagadas" valor={datos.totales.reservas} />
            <Dato titulo="Vehículos que ingresaron" valor={datos.totales.vehiculos} />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Tarjeta titulo="Ocupación actual"><BarrasOcupacion datos={datos.ocupacion} /></Tarjeta>
            <Tarjeta titulo="Ingresos por día"><LineaPorDia datos={datos.ingresos_por_dia} moneda nombre="Ingresos" /></Tarjeta>
            <Tarjeta titulo="Reservas pagadas por día"><LineaPorDia datos={datos.reservas_por_dia} nombre="Reservas" /></Tarjeta>
            <Tarjeta titulo="Vehículos que ingresaron por día"><LineaPorDia datos={datos.vehiculos_por_dia} nombre="Vehículos" /></Tarjeta>
            <div className="lg:col-span-2">
              <Tarjeta titulo="Horas con más reservas (hora de inicio)"><Barras datos={datos.por_hora} claveX="hora" nombre="Reservas" /></Tarjeta>
            </div>
          </div>
        </>
      )}
    </div>
  )
}