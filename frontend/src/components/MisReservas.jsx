import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { campo } from './estilos'
import { descargarFactura, enviarFacturaCorreo } from '../services/facturas'
import { formatoCOP, formatoFecha, estadoVisible, horaLimitePago } from '../utils/reservas'

// Dos usos:
//  - Mapa:      <MisReservas limite={3} ... />          tarjeta compacta con las más recientes
//  - Historial: <MisReservas limite={null} conFiltros />  todas, con filtro por fechas y estado
// Si no pasas onPagar / onCancelar, esos botones no aparecen.
export default function MisReservas({ reservas, onCancelar, onPagar, limite = 3, conFiltros = false, puntos = null }) {
  const [desde, setDesde] = useState('')
  const [hasta, setHasta] = useState('')
  const [estado, setEstado] = useState('todas')
  const [descargando, setDescargando] = useState(null)
  const [errorFactura, setErrorFactura] = useState('')
  const [enviando, setEnviando] = useState(null)
  const [avisoFactura, setAvisoFactura] = useState('')

  const lista = useMemo(() => {
    const filtradas = reservas
      .filter((r) => (!desde || r.fecha >= desde) && (!hasta || r.fecha <= hasta))
      .filter((r) => {
        const e = estadoVisible(r).id
        if (estado === 'todas') return true
        if (estado === 'pagadas') return r.pagada && e !== 'cancelada' && e !== 'no_llego'
        return e === estado
      })
      .sort((a, b) => (b.fecha + b.hora_inicio).localeCompare(a.fecha + a.hora_inicio))
    return limite ? filtradas.slice(0, limite) : filtradas
  }, [reservas, desde, hasta, estado, limite])

  const bajarFactura = async (id) => {
    setDescargando(id)
    setErrorFactura('')
    try {
      await descargarFactura(id)
    } catch (err) {
      setErrorFactura(err.message)
    } finally {
      setDescargando(null)
    }
  }

  const mandarCorreo = async (id) => {
    setEnviando(id)
    setErrorFactura('')
    setAvisoFactura('')
    try {
      const r = await enviarFacturaCorreo(id)
      setAvisoFactura(r.mensaje || 'Te enviamos la factura a tu correo')
    } catch (err) {
      setErrorFactura(err.message)
    } finally {
      setEnviando(null)
    }
  }

  const limpiar = () => { setDesde(''); setHasta(''); setEstado('todas') }
  const totalPagado = lista.filter((r) => r.pagada && r.estado !== 'cancelada' && r.estado !== 'vencida')
    .reduce((suma, r) => suma + (r.costo_estimado || 0), 0)

  return (
    <section className="bg-white p-6 rounded-xl shadow space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-bold text-gray-900">
          {conFiltros ? 'Historial de reservas y pagos' : 'Mis reservas recientes'}
        </h2>
        {puntos !== null && (
          <span className="text-sm font-medium bg-amber-50 text-amber-800 border border-amber-200 px-3 py-1 rounded-full">
            ⭐ {puntos} puntos de fidelidad
          </span>
        )}
      </div>

      {conFiltros && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 items-end">
          <label className="text-sm text-gray-600">
            Desde
            <input type="date" className={`${campo} mt-1`} value={desde} max={hasta || undefined} onChange={(e) => setDesde(e.target.value)} />
          </label>
          <label className="text-sm text-gray-600">
            Hasta
            <input type="date" className={`${campo} mt-1`} value={hasta} min={desde || undefined} onChange={(e) => setHasta(e.target.value)} />
          </label>
          <label className="text-sm text-gray-600">
            Estado
            <select className={`${campo} mt-1`} value={estado} onChange={(e) => setEstado(e.target.value)}>
              <option value="todas">Todas</option>
              <option value="pagadas">Pagadas</option>
              <option value="pendiente_pago">Pendientes de pago</option>
              <option value="finalizada">Finalizadas</option>
              <option value="no_llego">No llegó</option>
              <option value="cancelada">Canceladas</option>
              <option value="vencida">Vencidas (sin pago a tiempo)</option>
            </select>
          </label>
          <button onClick={limpiar} className="border border-gray-300 rounded-lg p-3 text-gray-700 hover:bg-gray-50">
            Limpiar filtros
          </button>
        </div>
      )}

      {errorFactura && <p className="text-red-600 text-sm bg-red-50 p-3 rounded-lg">{errorFactura}</p>}
      {avisoFactura && <p className="text-green-700 text-sm bg-green-50 p-3 rounded-lg">{avisoFactura}</p>}

      {conFiltros && (
        <div className="flex flex-wrap justify-between gap-2 text-gray-600">
          <p>{lista.length} reserva(s)</p>
          <p>Cargos de reserva pagados: <b className="text-blue-700">{formatoCOP(totalPagado)}</b></p>
        </div>
      )}

      {lista.length === 0 ? (
        <p className="text-gray-500">
          {reservas.length === 0
            ? 'Aún no tienes reservas. Elige un parqueadero en el mapa para crear la primera.'
            : 'No hay reservas con esos filtros.'}
        </p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {lista.map((r) => {
            const est = estadoVisible(r)
            return (
              <li key={r.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-medium text-gray-900">
                    {r.parqueadero} <span className="text-gray-400 font-normal">#{r.id}</span>
                    <span className={`ml-2 text-xs px-2 py-1 rounded-full ${est.clase}`}>{est.texto}</span>
                  </p>
                  <p className="text-sm text-gray-500">
                    {formatoFecha(r.fecha)} · llegada {r.hora_inicio} · {r.tipo_vehiculo === 'carro' ? '🚗' : '🏍️'} {r.placa}
                  </p>
                  {est.id === 'pendiente_pago' && horaLimitePago(r) && (
                    <p className="text-xs text-amber-700">Paga antes de las {horaLimitePago(r)} o la reserva se vence</p>
                  )}
                  {est.id === 'vencida' && (
                    <p className="text-xs text-red-600">Su reserva se venció porque no pagó a tiempo. Haga una reserva nueva.</p>
                  )}
                </div>
                <div className="text-right space-y-1">
                  <p className="font-bold text-blue-700">{formatoCOP(r.costo_estimado)}</p>
                  <p className="text-xs text-gray-400">Cargo de reserva</p>
                  {r.monto_liquidado != null && (
                    <p className="text-xs text-gray-600">Parqueo liquidado: <b>{formatoCOP(r.monto_liquidado)}</b></p>
                  )}
                  <div className="flex flex-wrap justify-end gap-3">
                    {onPagar && est.id === 'pendiente_pago' && (
                      <button onClick={() => onPagar(r.id)} className="text-sm text-blue-700 font-medium hover:underline">
                        Pagar
                      </button>
                    )}
                    {onCancelar && (est.id === 'pendiente_pago' || est.id === 'proxima') && (
                      <button onClick={() => onCancelar(r.id)} className="text-sm text-red-600 hover:underline">
                        Cancelar
                      </button>
                    )}
                    {r.pagada && est.id !== 'cancelada' && (
                      <button
                        onClick={() => bajarFactura(r.id)}
                        disabled={descargando === r.id}
                        className="text-sm bg-blue-700 text-white px-3 py-1 rounded-lg hover:bg-blue-800 disabled:opacity-50"
                      >
                        {descargando === r.id ? 'Descargando...' : 'Descargar Factura PDF'}
                      </button>
                    )}
                    {r.pagada && est.id !== 'cancelada' && (
                      <button
                        onClick={() => mandarCorreo(r.id)}
                        disabled={enviando === r.id}
                        className="text-sm border border-blue-700 text-blue-700 px-3 py-1 rounded-lg hover:bg-blue-50 disabled:opacity-50"
                      >
                        {enviando === r.id ? 'Enviando...' : 'Enviar a mi correo'}
                      </button>
                    )}
                  </div>
                </div>
              </li>
            )
          })}
        </ul>
      )}

      {!conFiltros && (
        <Link to="/app/historial" className="block text-sm text-blue-700 font-medium hover:underline">
          Ver historial completo →
        </Link>
      )}
    </section>
  )
}