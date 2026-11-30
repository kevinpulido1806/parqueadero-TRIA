import { useCallback, useEffect, useMemo, useState } from 'react'
import Navbar from '../components/Navbar'
import Tabs from '../components/Tabs'
import Avisos from '../components/Avisos'
import ModalConfirmar from '../components/Modal'
import { campo, boton } from '../components/estilos'
import {
  buscarReservas, registrarIngreso, marcarNoLlego, registrarIngresoOcasional,
  obtenerVehiculosDentro, obtenerLiquidacion, registrarSalida, descargarReciboSalida,
} from '../services/operador'
import {
  formatoCOP, formatoFecha, hoyISO, normalizarPlaca, tipoPorPlaca, liquidar, formatoTiempo, TOTAL_RESERVA,
  IVA_PORCENTAJE,
} from '../utils/reservas'

const REFRESCO_MS = 30000

const TABS = [
  { id: 'dia', titulo: 'Reservas del día' },
  { id: 'ocasional', titulo: 'Ingreso ocasional' },
  { id: 'dentro', titulo: 'Vehículos en parqueadero' },
]

const ESTADOS = {
  pendiente: { texto: 'Por ingresar', clase: 'bg-yellow-100 text-yellow-800' },
  dentro: { texto: 'Dentro del parqueadero', clase: 'bg-blue-100 text-blue-700' },
  finalizada: { texto: 'Salió', clase: 'bg-gray-100 text-gray-600' },
  no_llego: { texto: 'No llegó', clase: 'bg-red-100 text-red-700' },
}

// ------------------------------------------------------------ 1. Reservas del día
function TabReservasDia() {
  const [texto, setTexto] = useState('')
  const [busqueda, setBusqueda] = useState('') // con espera, para no llamar al servidor en cada tecla
  const [reservas, setReservas] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [enAccion, setEnAccion] = useState(null)
  const [paraNoLlego, setParaNoLlego] = useState(null)

  useEffect(() => {
    const t = setTimeout(() => setBusqueda(texto.trim()), 350)
    return () => clearTimeout(t)
  }, [texto])

  const cargar = useCallback(async () => {
    try {
      setReservas(await buscarReservas(busqueda))
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [busqueda])

  useEffect(() => {
    setCargando(true)
    cargar()
    const temporizador = setInterval(cargar, REFRESCO_MS)
    return () => clearInterval(temporizador)
  }, [cargar])

  const ejecutar = async (reserva, accion) => {
    setEnAccion(reserva.id)
    setAviso('')
    setError('')
    try {
      const r = await accion(reserva.id)
      setAviso(r.mensaje)
      await cargar()
    } catch (err) {
      setError(err.message)
    } finally {
      setEnAccion(null)
      setParaNoLlego(null)
    }
  }

  const cuenta = (estado) => reservas.filter((r) => r.estado_operativo === estado).length

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />

      <input
        className="w-full border-2 border-gray-300 p-4 text-xl rounded-xl uppercase focus:outline-none focus:border-blue-600"
        placeholder="Placa o código de reserva (ej. ABC123 o 45)"
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        autoFocus
        aria-label="Buscar por placa o código de reserva"
      />

      {!busqueda && (
        <div className="grid grid-cols-3 gap-3 text-center">
          <div className="bg-white p-3 rounded-xl shadow"><p className="text-2xl font-bold text-yellow-600">{cuenta('pendiente')}</p><p className="text-sm text-gray-500">Por ingresar</p></div>
          <div className="bg-white p-3 rounded-xl shadow"><p className="text-2xl font-bold text-blue-700">{cuenta('dentro')}</p><p className="text-sm text-gray-500">Dentro</p></div>
          <div className="bg-white p-3 rounded-xl shadow"><p className="text-2xl font-bold text-gray-600">{cuenta('no_llego')}</p><p className="text-sm text-gray-500">No llegaron</p></div>
        </div>
      )}

      <h2 className="font-bold text-gray-700">
        {busqueda ? `Resultados para "${busqueda}"` : `Reservas pagadas de hoy (${formatoFecha(hoyISO())})`}
      </h2>

      {cargando ? (
        <p className="text-gray-500">Cargando...</p>
      ) : reservas.length === 0 ? (
        <p className="bg-white p-6 rounded-xl shadow text-gray-500">
          {busqueda ? 'No hay ninguna reserva pagada con esa placa o código.' : 'No hay reservas pagadas para hoy.'}
        </p>
      ) : (
        <ul className="space-y-4">
          {reservas.map((r) => {
            const estado = ESTADOS[r.estado_operativo] || ESTADOS.pendiente
            const ocupado = enAccion === r.id
            const pendiente = r.estado_operativo === 'pendiente'
            return (
              <li key={r.id} className="bg-white p-5 rounded-xl shadow space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-3xl font-bold tracking-wider text-gray-900">{r.placa}</p>
                    <p className="text-gray-500">
                      Reserva #{r.id} · {r.cliente} · {r.tipo_vehiculo === 'carro' ? '🚗 Carro' : '🏍️ Moto'}
                    </p>
                    <p className="text-gray-500">{formatoFecha(r.fecha)} · llegada estimada {r.hora_inicio}</p>
                    {r.ingreso_real && (
                      <p className="text-sm text-gray-500">
                        Ingresó {r.ingreso_real}{r.salida_real ? ` · Salió ${r.salida_real}` : ''}
                      </p>
                    )}
                  </div>
                  <span className={`text-sm px-3 py-1 rounded-full ${estado.clase}`}>{estado.texto}</span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <button
                    onClick={() => ejecutar(r, registrarIngreso)}
                    disabled={ocupado || !pendiente}
                    className="py-5 text-lg font-bold rounded-xl bg-green-600 text-white hover:bg-green-700 disabled:opacity-30 disabled:cursor-not-allowed"
                  >
                    Registrar ingreso
                  </button>
                  <button
                    onClick={() => setParaNoLlego(r)}
                    disabled={ocupado || !pendiente}
                    className="py-5 text-lg font-bold rounded-xl bg-amber-500 text-white hover:bg-amber-600 disabled:opacity-30 disabled:cursor-not-allowed"
                  >
                    No llegó
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      )}

      {paraNoLlego && (
        <ModalConfirmar
          titulo={`¿${paraNoLlego.placa} no llegó?`}
          textoConfirmar="Sí, no llegó"
          peligro
          cargando={enAccion === paraNoLlego.id}
          onConfirmar={() => ejecutar(paraNoLlego, marcarNoLlego)}
          onCancelar={() => setParaNoLlego(null)}
        >
          <p>Al marcar la inasistencia de <b>{paraNoLlego.cliente}</b>:</p>
          <ul className="list-disc pl-5 space-y-1">
            <li>Se le <b>descuentan puntos de fidelidad</b>.</li>
            <li>La plataforma retiene el cargo de reserva de {formatoCOP(TOTAL_RESERVA)} (IVA incluido).</li>
            <li>El cupo queda libre.</li>
          </ul>
          <p>Esta acción no se puede deshacer.</p>
        </ModalConfirmar>
      )}
    </div>
  )
}

// ------------------------------------------------------------ 2. Ingreso ocasional
function TabOcasional() {
  const [placa, setPlaca] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [aviso, setAviso] = useState('')
  const [error, setError] = useState('')
  const tipo = tipoPorPlaca(placa)

  const enviar = async (e) => {
    e.preventDefault()
    setAviso('')
    if (!tipo) return setError('Placa no válida: carro ABC123 · moto ABC12D')
    setError('')
    setGuardando(true)
    try {
      const r = await registrarIngresoOcasional(placa, tipo)
      setAviso(r.mensaje || `Ingreso registrado: ${placa}`)
      setPlaca('')
    } catch (err) {
      setError(err.message)
    } finally {
      setGuardando(false)
    }
  }

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />
      <form onSubmit={enviar} className="bg-white p-6 rounded-xl shadow space-y-4">
        <div>
          <h2 className="text-xl font-bold text-gray-900">Ingreso sin reserva (día a día)</h2>
          <p className="text-sm text-gray-500">Escribe solo la placa. El cobro se calcula al registrar la salida.</p>
        </div>
        <input
          className={`${campo} text-center text-3xl tracking-widest uppercase`}
          placeholder="ABC123"
          maxLength={6}
          value={placa}
          onChange={(e) => setPlaca(normalizarPlaca(e.target.value))}
          autoFocus
          aria-label="Placa del vehículo"
        />
        <p className="text-center text-sm text-gray-500">
          {tipo ? (tipo === 'carro' ? '🚗 Carro' : '🏍️ Moto') : 'Carro: ABC123 · Moto: ABC12D'}
        </p>
        <button className={`${boton} py-5 text-lg`} disabled={guardando || !tipo}>
          {guardando ? 'Registrando...' : 'Registrar ingreso'}
        </button>
      </form>
    </div>
  )
}

// ------------------------------------------------------------ 3. Vehículos dentro
function TabDentro() {
  const [vehiculos, setVehiculos] = useState([])
  const [recibidoEn, setRecibidoEn] = useState(Date.now())
  const [ahora, setAhora] = useState(Date.now())
  const [filtro, setFiltro] = useState('')
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [calculando, setCalculando] = useState(null)
  const [salida, setSalida] = useState(null) // { vehiculo, liquidacion }
  const [confirmando, setConfirmando] = useState(false)
  const [recibo, setRecibo] = useState(null) // respuesta de la salida ya cobrada (CU-16)
  const [descargando, setDescargando] = useState(false)

  const cargar = useCallback(async () => {
    try {
      setVehiculos(await obtenerVehiculosDentro())
      setRecibidoEn(Date.now())
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [])

  useEffect(() => {
    cargar()
    const recarga = setInterval(cargar, REFRESCO_MS)
    const reloj = setInterval(() => setAhora(Date.now()), 30000)
    return () => { clearInterval(recarga); clearInterval(reloj) }
  }, [cargar])

  // Minutos que lleva dentro: los que mandó el servidor + lo transcurrido desde que llegaron
  const minutosDe = (v) => v.minutos + Math.floor((ahora - recibidoEn) / 60000)

  const visibles = useMemo(
    () => vehiculos.filter((v) => !filtro || v.placa.includes(filtro)),
    [vehiculos, filtro],
  )

  // El monto se pide al servidor (cuenta los minutos exactos de este momento) y se muestra ANTES de confirmar
  const pedirSalida = async (v) => {
    setCalculando(v.id)
    setError('')
    setAviso('')
    try {
      setSalida({ vehiculo: v, liquidacion: await obtenerLiquidacion(v.id) })
    } catch (err) {
      setError(err.message)
    } finally {
      setCalculando(null)
    }
  }

  const confirmarSalida = async () => {
    setConfirmando(true)
    try {
      const r = await registrarSalida(salida.vehiculo.id)
      setAviso(r.mensaje || `Salida registrada: ${salida.vehiculo.placa}`)
      setRecibo({ ...r, id_registro: r.id_registro ?? salida.vehiculo.id, placa: r.placa ?? salida.vehiculo.placa })
      setSalida(null)
      await cargar()
    } catch (err) {
      setError(err.message)
      setSalida(null)
    } finally {
      setConfirmando(false)
    }
  }

  const bajarRecibo = async () => {
    setDescargando(true)
    setError('')
    try {
      await descargarReciboSalida(recibo.id_registro, recibo.placa)
    } catch (err) {
      setError(err.message)
    } finally {
      setDescargando(false)
    }
  }

  const liq = salida?.liquidacion
  const porMinutos = liq ? (liq.valor_por_minutos ?? liq.minutos * liq.tarifa_minuto) : 0

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />

      <input
        className="w-full border-2 border-gray-300 p-4 text-xl rounded-xl uppercase focus:outline-none focus:border-blue-600"
        placeholder="Filtrar por placa"
        value={filtro}
        onChange={(e) => setFiltro(normalizarPlaca(e.target.value))}
        aria-label="Filtrar por placa"
      />

      <h2 className="font-bold text-gray-700">Vehículos dentro del parqueadero ({visibles.length})</h2>

      {cargando ? (
        <p className="text-gray-500">Cargando...</p>
      ) : visibles.length === 0 ? (
        <p className="bg-white p-6 rounded-xl shadow text-gray-500">No hay vehículos dentro en este momento.</p>
      ) : (
        <ul className="space-y-4">
          {visibles.map((v) => {
            const minutos = minutosDe(v)
            const aprox = v.tarifa_minuto != null ? liquidar(minutos, v.tarifa_minuto, v.tarifa_plena) : null
            return (
              <li key={v.id} className="bg-white p-5 rounded-xl shadow space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-3xl font-bold tracking-wider text-gray-900">{v.placa}</p>
                    <p className="text-gray-500">
                      {v.tipo_vehiculo === 'carro' ? '🚗 Carro' : '🏍️ Moto'} · Ingresó {v.hora_ingreso} · lleva {formatoTiempo(minutos)}
                    </p>
                    {aprox && (
                      <p className="text-sm text-gray-500">
                        Va en aprox. <b>{formatoCOP(aprox.total)}</b> con IVA{aprox.aplicaTope ? ' (tarifa plena)' : ''}
                      </p>
                    )}
                  </div>
                  <span className={`text-sm px-3 py-1 rounded-full ${v.origen === 'reserva' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'}`}>
                    {v.origen === 'reserva' ? `Reserva #${v.id_reserva}` : 'Ocasional'}
                  </span>
                </div>
                <button
                  onClick={() => pedirSalida(v)}
                  disabled={calculando === v.id}
                  className="w-full py-5 text-lg font-bold rounded-xl bg-red-600 text-white hover:bg-red-700 disabled:opacity-40"
                >
                  {calculando === v.id ? 'Calculando cobro...' : 'Registrar salida'}
                </button>
              </li>
            )
          })}
        </ul>
      )}

      {salida && (
        <ModalConfirmar
          titulo={`Salida de ${salida.vehiculo.placa}`}
          textoConfirmar="Confirmar salida y cobro"
          cargando={confirmando}
          onConfirmar={confirmarSalida}
          onCancelar={() => setSalida(null)}
        >
          <div className="bg-gray-50 rounded-lg p-4 space-y-1">
            <div className="flex justify-between"><span>Tiempo en el parqueadero</span><b>{formatoTiempo(liq.minutos)}</b></div>
            <div className="flex justify-between"><span>{liq.minutos} min × {formatoCOP(liq.tarifa_minuto)}</span><b>{formatoCOP(porMinutos)}</b></div>
            <div className="flex justify-between"><span>Tarifa plena (tope)</span><b>{formatoCOP(liq.tarifa_plena)}</b></div>
            {liq.abono_reserva > 0 && (
              <div className="flex justify-between"><span>Abono de la reserva</span><b>− {formatoCOP(liq.abono_reserva)}</b></div>
            )}
            <div className="flex justify-between border-t border-gray-200 pt-1">
              <span>Subtotal {liq.aplica_tope ? '(tarifa plena)' : '(por minuto)'}</span>
              <b>{formatoCOP(liq.subtotal ?? liq.total)}</b>
            </div>
            <div className="flex justify-between">
              <span>IVA ({liq.iva_porcentaje ?? IVA_PORCENTAJE}%)</span>
              <b>{formatoCOP(liq.iva ?? 0)}</b>
            </div>
          </div>
          <p className="text-center text-gray-500">
            {liq.aplica_tope ? 'Se aplicó la tarifa plena (tope)' : 'Se cobra por minuto'} · Total con IVA
          </p>
          <p className="text-center text-3xl font-bold text-blue-700">{formatoCOP(liq.total)}</p>
          <p className="text-center">Cobra este valor al cliente antes de dejarlo salir.</p>
        </ModalConfirmar>
      )}

      {recibo && (
        <div className="fixed inset-0 z-[2000] bg-black/50 flex items-center justify-center p-4" role="dialog"
          aria-modal="true" aria-label="Salida registrada">
          <div className="bg-white rounded-2xl p-6 max-w-md w-full space-y-4 shadow-xl text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-green-100 text-3xl" aria-hidden="true">✓</div>
            <h2 className="text-xl font-bold text-gray-900">Salida registrada: {recibo.placa}</h2>
            <div className="bg-gray-50 rounded-lg p-4 space-y-1 text-sm text-gray-600 text-left">
              <div className="flex justify-between"><span>Tiempo cobrado</span><b>{formatoTiempo(recibo.minutos)}</b></div>
              <div className="flex justify-between"><span>Subtotal</span><b>{formatoCOP(recibo.subtotal)}</b></div>
              <div className="flex justify-between"><span>IVA ({IVA_PORCENTAJE}%)</span><b>{formatoCOP(recibo.iva)}</b></div>
              <div className="flex justify-between border-t border-gray-200 pt-1 text-base">
                <span>Total cobrado</span><b className="text-blue-700">{formatoCOP(recibo.total)}</b>
              </div>
            </div>
            {recibo.recibo_correo_en_envio && (
              <p className="text-xs text-gray-500">
                El recibo se está enviando al correo del cliente. Si no le llega, descárgalo aquí y entrégaselo.
              </p>
            )}
            <button onClick={bajarRecibo} disabled={descargando}
              className="w-full bg-blue-700 text-white p-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50">
              {descargando ? 'Descargando...' : '📄 Descargar recibo PDF'}
            </button>
            <button onClick={() => setRecibo(null)} className="w-full text-gray-600 hover:underline text-sm">
              Cerrar
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export default function PanelOperador() {
  const [tab, setTab] = useState('dia')

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-4xl mx-auto p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Control de ingreso y salida</h1>
          <p className="text-gray-500">Reservas del día, ingresos sin reserva y salida de vehículos.</p>
        </div>
        <Tabs tabs={TABS} activa={tab} onCambiar={setTab} />
        {tab === 'dia' && <TabReservasDia />}
        {tab === 'ocasional' && <TabOcasional />}
        {tab === 'dentro' && <TabDentro />}
      </main>
    </div>
  )
}