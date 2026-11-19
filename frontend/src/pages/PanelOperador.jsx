import { useCallback, useEffect, useState } from 'react'
import Navbar from '../components/Navbar'
import Avisos from '../components/Avisos'
import { buscarReservas, registrarIngreso, registrarSalida } from '../services/operador'
import { formatoCOP, formatoFecha, hoyISO } from '../utils/reservas'

const REFRESCO_MS = 30000

const ESTADOS = {
  pendiente: { texto: 'Por ingresar', clase: 'bg-yellow-100 text-yellow-800' },
  dentro: { texto: 'Dentro del parqueadero', clase: 'bg-blue-100 text-blue-700' },
  finalizada: { texto: 'Salió', clase: 'bg-gray-100 text-gray-600' },
}

export default function PanelOperador() {
  const [texto, setTexto] = useState('')
  const [busqueda, setBusqueda] = useState('') // texto con espera, para no llamar al servidor en cada tecla
  const [reservas, setReservas] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [enAccion, setEnAccion] = useState(null)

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

  const accion = async (reserva, tipo) => {
    setEnAccion(reserva.id)
    setAviso('')
    setError('')
    try {
      const r = tipo === 'ingreso' ? await registrarIngreso(reserva.id) : await registrarSalida(reserva.id)
      setAviso(r.mensaje)
      await cargar()
    } catch (err) {
      setError(err.message)
    } finally {
      setEnAccion(null)
    }
  }

  const cuenta = (estado) => reservas.filter((r) => r.estado_operativo === estado).length

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-4xl mx-auto p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Control de ingreso y salida</h1>
          <p className="text-gray-500">Busca por placa o código de reserva, o trabaja con la lista de hoy.</p>
        </div>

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
            <div className="bg-white p-3 rounded-xl shadow"><p className="text-2xl font-bold text-gray-600">{cuenta('finalizada')}</p><p className="text-sm text-gray-500">Salieron</p></div>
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
              const estado = ESTADOS[r.estado_operativo]
              const ocupado = enAccion === r.id
              return (
                <li key={r.id} className="bg-white p-5 rounded-xl shadow space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-3xl font-bold tracking-wider text-gray-900">{r.placa}</p>
                      <p className="text-gray-500">
                        Reserva #{r.id} · {r.cliente} · {r.tipo_vehiculo === 'carro' ? '🚗 Carro' : '🏍️ Moto'} · Espacio {r.espacio}
                      </p>
                      <p className="text-gray-500">
                        {formatoFecha(r.fecha)} · {r.hora_inicio} a {r.hora_fin} · {formatoCOP(r.costo)}
                      </p>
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
                      onClick={() => accion(r, 'ingreso')}
                      disabled={ocupado || r.estado_operativo !== 'pendiente'}
                      className="py-5 text-lg font-bold rounded-xl bg-green-600 text-white hover:bg-green-700 disabled:opacity-30 disabled:cursor-not-allowed"
                    >
                      Registrar ingreso
                    </button>
                    <button
                      onClick={() => accion(r, 'salida')}
                      disabled={ocupado || r.estado_operativo !== 'dentro'}
                      className="py-5 text-lg font-bold rounded-xl bg-red-600 text-white hover:bg-red-700 disabled:opacity-30 disabled:cursor-not-allowed"
                    >
                      Registrar salida
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </main>
    </div>
  )
}