import { useCallback, useEffect, useState } from 'react'
import Navbar from '../components/Navbar'
import Tabs from '../components/Tabs'
import Avisos from '../components/Avisos'
import TabParqueaderos from '../components/admin/TabParqueaderos'
import TabOperadores from '../components/admin/TabOperadores'
import TabMetricas from '../components/admin/TabMetricas'
import { obtenerMisParqueaderos } from '../services/admin'
import { obtenerSesion } from '../services/api'

const TABS = [
  { id: 'parqueaderos', titulo: 'Mis Parqueaderos y Espacios' },
  { id: 'operadores', titulo: 'Mis Operadores' },
  { id: 'metricas', titulo: 'Gráficos y Métricas' },
]

export default function PanelAdmin() {
  const nombre = obtenerSesion()?.usuario?.nombre
  const [tab, setTab] = useState('parqueaderos')
  const [parqueaderos, setParqueaderos] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')

  const recargar = useCallback(async () => {
    try {
      setParqueaderos(await obtenerMisParqueaderos())
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [])

  useEffect(() => { recargar() }, [recargar])

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-6xl mx-auto p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Panel de administración</h1>
          <p className="text-gray-500">Hola, {nombre}. Aquí gestionas tus parqueaderos, operadores y resultados.</p>
        </div>

        <Avisos error={error} onCerrar={() => setError('')} />
        <Tabs tabs={TABS} activa={tab} onCambiar={setTab} />

        {cargando ? (
          <p className="text-gray-500">Cargando...</p>
        ) : (
          <>
            {tab === 'parqueaderos' && <TabParqueaderos parqueaderos={parqueaderos} onCambio={recargar} />}
            {tab === 'operadores' && <TabOperadores parqueaderos={parqueaderos} />}
            {tab === 'metricas' && <TabMetricas parqueaderos={parqueaderos} />}
          </>
        )}
      </main>
    </div>
  )
}