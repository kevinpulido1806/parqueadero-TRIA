import { useCallback, useEffect, useState } from 'react'
import { obtenerRecomendaciones } from '../services/parqueaderos'
import { formatoCOP, horaActual, hoyISO } from '../utils/reservas'

// Motor de IA (CU-08): sugiere parqueaderos según la frecuencia, horarios y permanencia del conductor.
// Si el usuario es nuevo, el backend usa un modelo de respaldo (popularidad + cupos + cercanía).
export default function Recomendaciones({ onSeleccionar, refrescar }) {
  const [hora, setHora] = useState(horaActual())
  const [tipo, setTipo] = useState('')
  const [ubicacion, setUbicacion] = useState(null)
  const [buscandoUbicacion, setBuscandoUbicacion] = useState(false)
  const [datos, setDatos] = useState(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  const cargar = useCallback(async () => {
    setCargando(true)
    setError('')
    try {
      setDatos(await obtenerRecomendaciones({
        hora,
        fecha: hoyISO(),
        tipoVehiculo: tipo || undefined,
        lat: ubicacion?.lat,
        lng: ubicacion?.lng,
      }))
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [hora, tipo, ubicacion])

  useEffect(() => { cargar() }, [cargar, refrescar])

  const usarUbicacion = () => {
    if (!navigator.geolocation) return setError('Tu navegador no permite compartir la ubicación')
    setBuscandoUbicacion(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setUbicacion({ lat: pos.coords.latitude, lng: pos.coords.longitude })
        setBuscandoUbicacion(false)
      },
      () => {
        setError('No pudimos obtener tu ubicación. Las recomendaciones siguen sin cercanía.')
        setBuscandoUbicacion(false)
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 },
    )
  }

  const perfil = datos?.perfil
  const nuevo = datos?.modelo === 'nuevo_usuario'

  return (
    <section className="bg-white p-6 rounded-xl shadow space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-gray-900">✨ Recomendados para ti</h2>
          <p className="text-sm text-gray-500">
            {nuevo
              ? 'Aún no tienes historial: te mostramos los más usados, con cupos y cerca de ti.'
              : 'Según tus hábitos de frecuencia, horario y tiempo de permanencia.'}
          </p>
        </div>
        <span className="text-xs bg-purple-50 text-purple-700 border border-purple-200 px-2 py-1 rounded-full">
          Motor IA TRIA
        </span>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-sm text-gray-600">
          Llegaría a las
          <input type="time" className="mt-1 w-full border border-gray-300 p-2 rounded-lg" value={hora}
            onChange={(e) => setHora(e.target.value)} />
        </label>
        <label className="text-sm text-gray-600">
          Vehículo
          <select className="mt-1 w-full border border-gray-300 p-2 rounded-lg bg-white" value={tipo}
            onChange={(e) => setTipo(e.target.value)}>
            <option value="">El que más uso</option>
            <option value="carro">🚗 Carro</option>
            <option value="moto">🏍️ Moto</option>
          </select>
        </label>
        <button onClick={usarUbicacion} disabled={buscandoUbicacion}
          className="self-end border border-blue-700 text-blue-700 p-2 rounded-lg text-sm font-medium hover:bg-blue-50 disabled:opacity-50">
          {buscandoUbicacion ? 'Buscando...' : ubicacion ? '📍 Ubicación activa' : '📍 Usar mi ubicación'}
        </button>
      </div>

      {perfil && perfil.reservas_analizadas > 0 && (
        <p className="text-xs text-gray-600 bg-gray-50 p-3 rounded-lg">
          Analizamos {perfil.reservas_analizadas} reserva(s)
          {perfil.parqueadero_favorito && <> · tu favorito: <b>{perfil.parqueadero_favorito}</b></>}
          {perfil.hora_habitual && <> · sueles llegar a las <b>{perfil.hora_habitual}</b></>}
          {perfil.permanencia_promedio_min && <> · te quedas unos <b>{perfil.permanencia_promedio_min} min</b></>}
        </p>
      )}

      {error && <p className="text-red-600 text-sm bg-red-50 p-3 rounded-lg">{error}</p>}

      {cargando && !datos ? (
        <p className="text-gray-500 text-sm">Calculando recomendaciones...</p>
      ) : datos?.recomendaciones?.length ? (
        <ol className="space-y-3">
          {datos.recomendaciones.map((r, i) => (
            <li key={r.id} className="border border-gray-200 rounded-lg p-4 space-y-2">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-bold text-gray-900">{i + 1}. {r.nombre}</p>
                  {r.sector && <p className="text-xs text-gray-500">{r.sector}</p>}
                </div>
                <span className="shrink-0 text-sm font-bold text-purple-700" title="Afinidad calculada por el motor IA">
                  {r.puntaje}% afinidad
                </span>
              </div>
              <ul className="text-xs text-gray-600 list-disc pl-4 space-y-0.5">
                {r.motivos.map((m) => <li key={m}>{m}</li>)}
              </ul>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-gray-500">
                  Estimado: {formatoCOP(r.costo_estimado.subtotal)} + IVA {formatoCOP(r.costo_estimado.iva)} ={' '}
                  <b className="text-blue-700">{formatoCOP(r.costo_estimado.total)}</b>
                </p>
                <button onClick={() => onSeleccionar?.(r.id)}
                  className="text-sm bg-blue-700 text-white px-3 py-1 rounded-lg hover:bg-blue-800">
                  Ver y reservar
                </button>
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className="text-gray-500 text-sm">{datos?.mensaje || 'No encontramos parqueaderos con cupos para esa hora.'}</p>
      )}
    </section>
  )
}