import { useCallback, useEffect, useRef, useState } from 'react'
import Navbar from '../components/Navbar'
import MapaParqueaderos from '../components/MapaParqueaderos'
import DetalleParqueadero from '../components/DetalleParqueadero'
import FormularioReserva from '../components/FormularioReserva'
import MisReservas from '../components/MisReservas'
import { obtenerSesion } from '../services/api'
import { obtenerParqueaderos, obtenerMisReservas, cancelarReserva, iniciarPago } from '../services/parqueaderos'

const REFRESCO_MS = 30000 // los cupos se actualizan cada 30 segundos

export default function ClienteDashboard() {
  const usuario = obtenerSesion()?.usuario
  const idUsuario = usuario?.id_usuario

  const [parqueaderos, setParqueaderos] = useState([])
  const [reservas, setReservas] = useState([])
  const [seleccionadoId, setSeleccionadoId] = useState(null)
  const [reservando, setReservando] = useState(false)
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

  const reservaCreada = (reserva) => {
    setReservando(false)
    setAviso(
      `Reserva creada en ${reserva.parqueadero}. Falta pagarla para confirmarla: usa el botón "Pagar" en Mis reservas.`,
    )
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

  const pagar = async (id) => {
    try {
      await iniciarPago(id)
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
          </div>
        )}

        <MisReservas reservas={reservas} limite={3} onCancelar={cancelar} onPagar={pagar} />
      </main>
    </div>
  )
}