import { useCallback, useEffect, useRef, useState } from 'react'
import Navbar from '../components/Navbar'
import MapaParqueaderos from '../components/MapaParqueaderos'
import DetalleParqueadero from '../components/DetalleParqueadero'
import FormularioReserva from '../components/FormularioReserva'
import MisReservas from '../components/MisReservas'
import EsperaPago from '../components/EsperaPago'
import { obtenerSesion } from '../services/api'
import {
  obtenerParqueaderos, obtenerMisReservas, cancelarReserva, iniciarPago, abrirVentanaPago, obtenerPerfil, verificarPago,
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
  const [esperaPago, setEsperaPago] = useState(null) // { id, initPoint } mientras paga en la otra pestaña
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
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
  }

  const empezarReserva = () => {
    setReservando(true)
    setAviso('')
    // En el celular el formulario queda debajo del mapa: lo mostramos
    panelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  // Abre Mercado Pago en una pestaña nueva y muestra la pantalla de espera.
  // Se llama directo desde un clic, así que la pestaña no la bloquea el navegador.
  const pagar = async (id, ventana = abrirVentanaPago()) => {
    setError('')
    try {
      const { init_point } = await iniciarPago(id, ventana)
      setEsperaPago({ id, initPoint: init_point })
      return true
    } catch (err) {
      setError(err.message)
      return false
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

  // Lo usa la pantalla de espera: true cuando la reserva ya figura como pagada
  const consultarPago = useCallback(async () => {
    if (!esperaPago) return false
    // Primero se confirma con Mercado Pago (por si el webhook no llego) y luego se recarga la lista
    try { await verificarPago(esperaPago.id) } catch { /* se reintenta en el siguiente ciclo */ }
    const lista = await obtenerMisReservas(idUsuario)
    setReservas(lista)
    return lista.some((r) => r.id === esperaPago.id && r.pagada)
  }, [esperaPago, idUsuario])

  const cerrarEspera = (pagado) => {
    setEsperaPago(null)
    if (pagado) setAviso('Pago confirmado. Tu reserva quedó asegurada.')
    cargar()
  }

  const cancelar = async (id) => {
    if (!window.confirm('¿Seguro que quieres cancelar esta reserva?')) return
    try {
      await cancelarReserva(id)
      setAviso('Reserva cancelada.')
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
          <p className="text-gray-500">Elige un parqueadero en el mapa y reserva tu cupo.</p>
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
            <div className="lg:col-span-2">
              <MapaParqueaderos
                parqueaderos={parqueaderos}
                seleccionadoId={seleccionadoId}
                onSeleccionar={elegir}
              />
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
              <MisReservas reservas={reservas} limite={3} puntos={puntos} onCancelar={cancelar} onPagar={pagar} />
            </div>
          </div>
        )}
      </main>

      {esperaPago && <EsperaPago pago={esperaPago} consultar={consultarPago} onCerrar={cerrarEspera} />}
    </div>
  )
}