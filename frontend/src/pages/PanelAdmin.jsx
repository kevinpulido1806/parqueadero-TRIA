import { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import Navbar from '../components/Navbar'
import Tabs from '../components/Tabs'
import Avisos from '../components/Avisos'
import TabParqueaderos from '../components/admin/TabParqueaderos'
import TabOperadores from '../components/admin/TabOperadores'
import TabMetricas from '../components/admin/TabMetricas'
import TabSuscripcion from '../components/admin/TabSuscripcion'
import { obtenerMisParqueaderos, obtenerSuscripcion } from '../services/admin'
import { guardarSesion, obtenerSesion } from '../services/api'

const TABS = [
  { id: 'parqueaderos', titulo: 'Mis Parqueaderos y Espacios' },
  { id: 'operadores', titulo: 'Mis Operadores' },
  { id: 'metricas', titulo: 'Gráficos y Métricas' },
  { id: 'suscripcion', titulo: 'Mi suscripción' },
]
const TABS_MORA = [{ id: 'suscripcion', titulo: 'Mi suscripción' }]

export default function PanelAdmin() {
  const nombre = obtenerSesion()?.usuario?.nombre
  const [params] = useSearchParams()
  const volviendoDePago = params.get('suscripcion') === 'resultado'
  const idPago = params.get('payment_id') || params.get('collection_id')

  const [tab, setTab] = useState(volviendoDePago ? 'suscripcion' : 'parqueaderos')
  const [parqueaderos, setParqueaderos] = useState([])
  const [suscripcion, setSuscripcion] = useState(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  const enMora = Boolean(suscripcion?.en_mora)

  const recargar = useCallback(async () => {
    try {
      setParqueaderos(await obtenerMisParqueaderos())
      setError('')
    } catch (err) {
      // 403 por mora: la pantalla muestra solo la suscripción
      if (err.status !== 403) setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [])

  // Al pagar, el backend reactiva la cuenta: se desbloquean las demás pestañas
  const actualizarSuscripcion = useCallback((s) => {
    setSuscripcion(s)
    const sesion = obtenerSesion()
    if (sesion?.usuario && sesion.usuario.en_mora !== s.en_mora) {
      guardarSesion({ ...sesion, usuario: { ...sesion.usuario, en_mora: s.en_mora } })
    }
  }, [])

  useEffect(() => {
    obtenerSuscripcion()
      .then((s) => {
        actualizarSuscripcion(s)
        if (s.en_mora) {
          setTab('suscripcion')
          setCargando(false)
        } else {
          recargar()
        }
      })
      .catch((err) => {
        setError(err.message)
        recargar()
      })
  }, [recargar, actualizarSuscripcion])

  // Cuando sale de mora (acaba de pagar) se cargan sus parqueaderos
  const estabaEnMora = useRef(false)
  useEffect(() => {
    if (!suscripcion) return
    if (estabaEnMora.current && !suscripcion.en_mora) recargar()
    estabaEnMora.current = suscripcion.en_mora
  }, [suscripcion, recargar])

  const pestanaActiva = enMora ? 'suscripcion' : tab

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-6xl mx-auto p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Panel de administración</h1>
          <p className="text-gray-500">Hola, {nombre}. Aquí gestionas tus parqueaderos, operadores y resultados.</p>
        </div>

        {enMora && (
          <div className="bg-red-50 border border-red-200 text-red-800 p-4 rounded-lg">
            <p className="font-bold">Tu suscripción está vencida</p>
            <p className="text-sm">
              Tu cuenta y tus parqueaderos están desactivados hasta que pagues la mensualidad. Al confirmarse el
              pago se reactivan automáticamente.
            </p>
          </div>
        )}

        <Avisos error={error} onCerrar={() => setError('')} />
        <Tabs tabs={enMora ? TABS_MORA : TABS} activa={pestanaActiva} onCambiar={setTab} />

        {cargando ? (
          <p className="text-gray-500">Cargando...</p>
        ) : (
          <>
            {pestanaActiva === 'parqueaderos' && <TabParqueaderos parqueaderos={parqueaderos} onCambio={recargar} />}
            {pestanaActiva === 'operadores' && <TabOperadores parqueaderos={parqueaderos} />}
            {pestanaActiva === 'metricas' && <TabMetricas parqueaderos={parqueaderos} />}
            {pestanaActiva === 'suscripcion' && (
              <TabSuscripcion
                suscripcion={suscripcion}
                onActualizada={actualizarSuscripcion}
                volviendoDePago={volviendoDePago}
                idPago={idPago}
              />
            )}
          </>
        )}
      </main>
    </div>
  )
}