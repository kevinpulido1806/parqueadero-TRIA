import { useCallback, useEffect, useRef, useState } from 'react'
import Navbar from '../components/Navbar'
import MapaParqueaderos from '../components/MapaParqueaderos'
import DetalleParqueadero from '../components/DetalleParqueadero'
import FormularioReserva from '../components/FormularioReserva'
import MisReservas from '../components/MisReservas'
import Recomendaciones from '../components/Recomendaciones'
import EsperaPago from '../components/EsperaPago'
import { obtenerSesion } from '../services/api'
import {
  obtenerParqueaderos, obtenerMisReservas, cancelarReserva, iniciarPago, verificarPago, obtenerPerfil,
  abrirVentanaPago,
} from '../services/parqueaderos'

const REFRESCO_MS = 30000 // los cupos se actualizan cada 30 segundos

export default function ClienteDashboard() {
  const usuario = obtenerSesion()?.usuario
  const idUsuario = usuario?.id_usuario

  const [parqueaderos, setParqueaderos] = useState([])
  const [reservas, setReservas] = useState([])
  const [puntos, setPuntos] = useState(usuario?.puntos_fidelidad ?? null)
  const [seleccionadoId, setSeleccionadoId] = useState(null)
  const [reservando, setReservando] = useState(false)
  const [preparandoPago, setPreparandoPago] = useState(false)
  const [pagoEnCurso, setPagoEnCurso] = useState(null) // { id, initPoint } mientras paga en la otra pestaña
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [vuelta, setVuelta] = useState(0) // refresca las recomendaciones después de reservar o cancelar
  const panelRef = useRef(null)

  const cargar = useCallback(async () => {
    try {
      const [p, r] = await Promise.all([obtenerParqueaderos(), obtenerMisReservas(idUsuario)])
      setParqueaderos(p)
      setReservas(r)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
    // Los puntos son un extra: si falla, el resto de la pantalla sigue funcionando
    obtenerPerfil().then((perfil) => setPuntos(perfil.puntos_fidelidad ?? null)).catch(() => {})
  }, [idUsuario])

  useEffect(() => {
    cargar()
    const temporizador = setInterval(cargar, REFRESCO_MS)
    return () => clearInterval(temporizador)
  }, [cargar])

  const seleccionado = parqueaderos.find((p) => p.id === seleccionadoId)

  const elegir = (id) => {
    setSeleccionadoId(id)
    setReservando(false)
    setAviso('')
    panelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const empezarReserva = () => {
    setReservando(true)
    setAviso('')
    // En el celular el formulario queda debajo del mapa: lo mostramos
    panelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  // Abre Mercado Pago en una PESTAÑA NUEVA. TRIA se queda aquí esperando la confirmación.
  // `ventanaPrevia` viene del formulario (se abrió en el clic para que el navegador no la bloquee).
  const pagar = async (id, ventanaPrevia = null) => {
    setError('')
    const ventana = ventanaPrevia ?? abrirVentanaPago()
    setPreparandoPago(true)
    try {
      const { init_point: initPoint } = await iniciarPago(id, ventana)
      setPagoEnCurso({ id, initPoint })
      return true
    } catch (err) {
      ventana?.close()
      setError(err.message)
      cargar() // si se venció, la lista la muestra como "Reserva vencida"
      return false
    } finally {
      setPreparandoPago(false)
    }
  }

  const reservaCreada = async (reserva, ventana) => {
    setReservando(false)
    cargar()
    const abierto = await pagar(reserva.id, ventana)
    if (!abierto) {
      setAviso(`Reserva creada en ${reserva.parqueadero}. Falta pagarla: usa el botón "Pagar" en Mis reservas.`)
    }
  }

  const consultarPago = useCallback(async () => {
    if (!pagoEnCurso) return false
    const r = await verificarPago(pagoEnCurso.id)
    return Boolean(r.pagada)
  }, [pagoEnCurso])

  const cerrarEspera = (pagado) => {
    setPagoEnCurso(null)
    if (pagado) setAviso('¡Pago confirmado! Tu cupo quedó asegurado y la factura llegó a tu correo.')
    setVuelta((v) => v + 1)
    cargar()
  }

  const cancelar = async (id) => {
    if (!window.confirm('¿Seguro que quieres cancelar esta reserva?')) return
    try {
      const r = await cancelarReserva(id)
      setAviso(r.mensaje || 'Reserva cancelada.')
      setVuelta((v) => v + 1)
      cargar()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-6xl mx-auto p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Hola, {usuario?.nombre}</h1>
          <p className="text-gray-500">Elige un parqueadero en el mapa (o una recomendación) y reserva tu cupo.</p>
        </div>

        {aviso && (
          <div className="bg-green-50 text-green-700 p-4 rounded-lg flex justify-between gap-3">
            <span>{aviso}</span>
            <button onClick={() => setAviso('')} className="font-bold" aria-label="Cerrar aviso">×</button>
          </div>
        )}

        {error && (
          <div className="bg-red-50 text-red-700 p-4 rounded-lg flex justify-between gap-3">
            <span>{error}</span>
            <button onClick={cargar} className="font-medium underline">Reintentar</button>
          </div>
        )}

        {cargando ? (
          <p className="text-gray-500">Cargando parqueaderos...</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2 space-y-6">
              <MapaParqueaderos
                parqueaderos={parqueaderos}
                seleccionadoId={seleccionadoId}
                onSeleccionar={elegir}
              />
              <Recomendaciones onSeleccionar={elegir} refrescar={vuelta} />
            </div>
            <div className="space-y-6">
              <div ref={panelRef}>
                {reservando && seleccionado ? (
                  <FormularioReserva
                    parqueadero={seleccionado}
                    usuario={usuario}
                    onCancelar={() => setReservando(false)}
                    onReservado={reservaCreada}
                  />
                ) : (
                  <DetalleParqueadero parqueadero={seleccionado} onReservar={empezarReserva} />
                )}
              </div>
              <MisReservas reservas={reservas} limite={3} puntos={puntos} onCancelar={cancelar} onPagar={(id) => pagar(id)} />
            </div>
          </div>
        )}
      </main>

      {preparandoPago && !pagoEnCurso && (
        <div className="fixed inset-0 z-[2000] bg-black/50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
          <div className="bg-white rounded-2xl p-8 max-w-sm w-full text-center space-y-4 shadow-xl">
            <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-blue-200 border-t-blue-700" aria-hidden="true" />
            <h2 className="text-lg font-bold text-gray-900">Preparando el pago…</h2>
            <p className="text-sm text-gray-600">Mercado Pago se abrirá en una pestaña nueva.</p>
          </div>
        </div>
      )}

      {pagoEnCurso && <EsperaPago pago={pagoEnCurso} consultar={consultarPago} onCerrar={cerrarEspera} />}
    </div>
  )
}