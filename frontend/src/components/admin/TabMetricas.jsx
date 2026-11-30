import { useEffect, useState } from 'react'
import Avisos from '../Avisos'
import { Tarjeta, Dato, LineaPorDia, Barras, BarrasOcupacion } from '../Graficos'
import { obtenerMetricasAdmin, descargarReporteAdmin } from '../../services/admin'
import { formatoCOP } from '../../utils/reservas'

export default function TabMetricas({ parqueaderos }) {
  const [dias, setDias] = useState(30)
  const [idParqueadero, setIdParqueadero] = useState('')
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')
  const [descargando, setDescargando] = useState(false)

  useEffect(() => {
    let vigente = true
    setError('')
    obtenerMetricasAdmin(dias, idParqueadero)
      .then((d) => vigente && setDatos(d))
      .catch((err) => vigente && setError(err.message))
    return () => { vigente = false }
  }, [dias, idParqueadero])

  const bajarReporte = async () => {
    setDescargando(true)
    setError('')
    try {
      await descargarReporteAdmin(dias, idParqueadero)
    } catch (err) {
      setError(err.message)
    } finally {
      setDescargando(false)
    }
  }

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
        <button onClick={bajarReporte} disabled={descargando}
          className="bg-blue-700 text-white px-4 py-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50">
          {descargando ? 'Generando PDF...' : 'Descargar Reporte PDF'}
        </button>
      </div>

      <Avisos error={error} onCerrar={() => setError('')} />

      {!datos ? (
        !error && <p className="text-gray-500">Cargando métricas...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Dato titulo="Ingresos del periodo (con IVA)" valor={formatoCOP(datos.totales.ingresos)} />
            <Dato titulo="Ingresos netos (sin IVA)" valor={formatoCOP(datos.totales.ingresos_netos ?? datos.totales.ingresos)} />
            <Dato titulo={`IVA recaudado (${datos.totales.iva_porcentaje ?? 19}%)`} valor={formatoCOP(datos.totales.iva_recaudado ?? 0)} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Dato titulo="Reservas pagadas" valor={datos.totales.reservas} />
            <Dato titulo="Vehículos que ingresaron" valor={datos.totales.vehiculos} />
          </div>
          {datos.totales.ingresos_reservas != null && (
            <div className="grid gap-4 sm:grid-cols-2">
              <Dato titulo="Por cargos de reserva" valor={formatoCOP(datos.totales.ingresos_reservas)} />
              <Dato titulo="Por cobro de parqueo (salidas)" valor={formatoCOP(datos.totales.ingresos_parqueo ?? 0)} />
            </div>
          )}
          <div className="grid gap-6 lg:grid-cols-2">
            <Tarjeta titulo="Ocupación actual"><BarrasOcupacion datos={datos.ocupacion} /></Tarjeta>
            <Tarjeta titulo="Ingresos por día (con IVA)"><LineaPorDia datos={datos.ingresos_por_dia} moneda nombre="Ingresos" /></Tarjeta>
            {datos.iva_por_dia && (
              <Tarjeta titulo="IVA recaudado por día"><LineaPorDia datos={datos.iva_por_dia} moneda nombre="IVA" /></Tarjeta>
            )}
            <Tarjeta titulo="Reservas pagadas por día"><LineaPorDia datos={datos.reservas_por_dia} nombre="Reservas" /></Tarjeta>
            <Tarjeta titulo="Vehículos que ingresaron por día"><LineaPorDia datos={datos.vehiculos_por_dia} nombre="Vehículos" /></Tarjeta>
            <div className="lg:col-span-2">
              <Tarjeta titulo="Horas con más reservas (hora de llegada)"><Barras datos={datos.por_hora} claveX="hora" nombre="Reservas" /></Tarjeta>
            </div>
          </div>
        </>
      )}
    </div>
  )
}