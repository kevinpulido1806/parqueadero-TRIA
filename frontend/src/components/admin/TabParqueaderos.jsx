import { useEffect, useState } from 'react'
import Avisos from '../Avisos'
import { campo, boton } from '../estilos'
import { crearParqueadero, actualizarParqueadero } from '../../services/admin'

const VACIO = {
  nombre: '', direccion: '', sector: '', latitud: '4.6486', longitud: '-74.0628',
  apertura: '06:00', cierre: '22:00', tarifa_carro: '5000', tarifa_moto: '2500',
  cupos_carro: '20', cupos_moto: '10',
}

const desdeParqueadero = (p) => ({
  nombre: p.nombre, direccion: p.direccion || '', sector: p.sector || '',
  latitud: String(p.latitud ?? ''), longitud: String(p.longitud ?? ''),
  apertura: p.apertura, cierre: p.cierre,
  tarifa_carro: String(p.tarifa_carro ?? 0), tarifa_moto: String(p.tarifa_moto ?? 0),
  cupos_carro: String(p.cupos.carro.total), cupos_moto: String(p.cupos.moto.total),
})

function Campo({ etiqueta, children }) {
  return (
    <label className="text-sm text-gray-600 block">
      {etiqueta}
      <div className="mt-1">{children}</div>
    </label>
  )
}

function Formulario({ inicial, textoBoton, onGuardar }) {
  const [f, setF] = useState(inicial)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const cambiar = (clave) => (e) => setF({ ...f, [clave]: e.target.value })

  const enviar = async (e) => {
    e.preventDefault()
    setError('')
    const datos = {
      nombre: f.nombre.trim(),
      direccion: f.direccion.trim() || null,
      sector: f.sector.trim() || null,
      latitud: Number(f.latitud), longitud: Number(f.longitud),
      apertura: f.apertura, cierre: f.cierre,
      tarifa_carro: Number(f.tarifa_carro), tarifa_moto: Number(f.tarifa_moto),
      cupos_carro: Number(f.cupos_carro), cupos_moto: Number(f.cupos_moto),
    }
    if (!datos.nombre) return setError('Escribe el nombre del parqueadero')
    if (f.latitud === '' || f.longitud === '' || Number.isNaN(datos.latitud) || Number.isNaN(datos.longitud)) {
      return setError('La latitud y la longitud deben ser números (ej. 4.6486 y -74.0628)')
    }
    if (datos.cierre <= datos.apertura) return setError('El cierre debe ser posterior a la apertura')
    setGuardando(true)
    try {
      await onGuardar(datos)
    } catch (err) {
      setError(err.message)
    } finally {
      setGuardando(false)
    }
  }

  return (
    <form onSubmit={enviar} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo etiqueta="Nombre"><input className={campo} value={f.nombre} onChange={cambiar('nombre')} required /></Campo>
        <Campo etiqueta="Dirección"><input className={campo} value={f.direccion} onChange={cambiar('direccion')} /></Campo>
        <Campo etiqueta="Sector"><input className={campo} value={f.sector} onChange={cambiar('sector')} /></Campo>
        <div className="grid grid-cols-2 gap-4">
          <Campo etiqueta="Latitud"><input className={campo} inputMode="decimal" value={f.latitud} onChange={cambiar('latitud')} required /></Campo>
          <Campo etiqueta="Longitud"><input className={campo} inputMode="decimal" value={f.longitud} onChange={cambiar('longitud')} required /></Campo>
        </div>
        <Campo etiqueta="Apertura"><input type="time" className={campo} value={f.apertura} onChange={cambiar('apertura')} required /></Campo>
        <Campo etiqueta="Cierre"><input type="time" className={campo} value={f.cierre} onChange={cambiar('cierre')} required /></Campo>
      </div>

      <h4 className="font-bold text-gray-800 pt-2">Tarifas por hora (COP)</h4>
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo etiqueta="Carro"><input type="number" min="0" step="100" className={campo} value={f.tarifa_carro} onChange={cambiar('tarifa_carro')} required /></Campo>
        <Campo etiqueta="Moto"><input type="number" min="0" step="100" className={campo} value={f.tarifa_moto} onChange={cambiar('tarifa_moto')} required /></Campo>
      </div>

      <h4 className="font-bold text-gray-800 pt-2">Cupos</h4>
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo etiqueta="Cupos de carro"><input type="number" min="0" max="500" className={campo} value={f.cupos_carro} onChange={cambiar('cupos_carro')} required /></Campo>
        <Campo etiqueta="Cupos de moto"><input type="number" min="0" max="500" className={campo} value={f.cupos_moto} onChange={cambiar('cupos_moto')} required /></Campo>
      </div>

      {error && <p className="text-red-600 text-sm">{error}</p>}
      <button className={`${boton} sm:w-auto sm:px-8`} disabled={guardando}>
        {guardando ? 'Guardando...' : textoBoton}
      </button>
    </form>
  )
}

export default function TabParqueaderos({ parqueaderos, onCambio }) {
  const [seleccionadoId, setSeleccionadoId] = useState(parqueaderos[0]?.id ?? null)
  const [creando, setCreando] = useState(parqueaderos.length === 0)
  const [aviso, setAviso] = useState('')

  // Si el seleccionado ya no existe (o aún no había ninguno), elegimos el primero
  useEffect(() => {
    if (!parqueaderos.some((p) => p.id === seleccionadoId)) setSeleccionadoId(parqueaderos[0]?.id ?? null)
  }, [parqueaderos, seleccionadoId])

  const seleccionado = parqueaderos.find((p) => p.id === seleccionadoId)

  const crear = async (datos) => {
    const r = await crearParqueadero(datos)
    await onCambio()
    setSeleccionadoId(r.id)
    setCreando(false)
    setAviso('Parqueadero creado.')
  }

  const guardar = async (datos) => {
    await actualizarParqueadero(seleccionado.id, datos)
    await onCambio()
    setAviso('Cambios guardados.')
  }

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} onCerrar={() => setAviso('')} />

      <div className="flex flex-wrap items-center gap-3">
        {parqueaderos.length > 1 && !creando && (
          <select
            className="border border-gray-300 p-3 rounded-lg bg-white"
            value={seleccionadoId ?? ''}
            onChange={(e) => { setSeleccionadoId(Number(e.target.value)); setAviso('') }}
            aria-label="Elegir parqueadero"
          >
            {parqueaderos.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
          </select>
        )}
        {!(creando && parqueaderos.length === 0) && (
          <button
            onClick={() => { setCreando(!creando); setAviso('') }}
            className="border border-blue-700 text-blue-700 px-4 py-3 rounded-lg font-medium hover:bg-blue-50"
          >
            {creando ? 'Cancelar' : '+ Nuevo parqueadero'}
          </button>
        )}
      </div>

      {creando ? (
        <section className="bg-white p-6 rounded-xl shadow">
          <h2 className="text-xl font-bold mb-4">Nuevo parqueadero</h2>
          <Formulario key="nuevo" inicial={VACIO} textoBoton="Crear parqueadero" onGuardar={crear} />
        </section>
      ) : seleccionado ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            {['carro', 'moto'].map((tipo) => {
              const c = seleccionado.cupos[tipo]
              return (
                <div key={tipo} className="bg-white p-5 rounded-xl shadow">
                  <p className="text-sm text-gray-500">{tipo === 'carro' ? '🚗 Carros' : '🏍️ Motos'} ocupados ahora</p>
                  <p className="text-2xl font-bold text-blue-700">{c.ocupados} / {c.total}</p>
                </div>
              )
            })}
          </div>
          <section className="bg-white p-6 rounded-xl shadow">
            <h2 className="text-xl font-bold mb-4">Configurar {seleccionado.nombre}</h2>
            <Formulario
              key={seleccionado.id + JSON.stringify(seleccionado.cupos) + seleccionado.tarifa_carro + seleccionado.tarifa_moto}
              inicial={desdeParqueadero(seleccionado)}
              textoBoton="Guardar cambios"
              onGuardar={guardar}
            />
            <p className="text-xs text-gray-500 mt-4">
              Al bajar los cupos, los espacios sobrantes pasan a mantenimiento solo si no tienen reservas vigentes.
            </p>
          </section>
        </>
      ) : (
        <p className="text-gray-500">Aún no tienes parqueaderos.</p>
      )}
    </div>
  )
}