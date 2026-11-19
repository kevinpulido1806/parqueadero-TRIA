import { useCallback, useEffect, useState } from 'react'
import Avisos from '../Avisos'
import { campo, boton } from '../estilos'
import { obtenerOperadores, crearOperador, cambiarOperador } from '../../services/admin'

export default function TabOperadores({ parqueaderos }) {
  const [operadores, setOperadores] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [f, setF] = useState({ nombre: '', correo: '', clave: '', id_parqueadero: String(parqueaderos[0]?.id ?? '') })

  const cargar = useCallback(async () => {
    try {
      setOperadores(await obtenerOperadores())
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [])

  useEffect(() => { cargar() }, [cargar])

  const cambiar = (clave) => (e) => setF({ ...f, [clave]: e.target.value })

  const crear = async (e) => {
    e.preventDefault()
    setError('')
    setAviso('')
    setGuardando(true)
    try {
      const r = await crearOperador({ ...f, id_parqueadero: Number(f.id_parqueadero) })
      setAviso(`${r.mensaje}. Entrégale la clave temporal por un canal seguro.`)
      setF({ ...f, nombre: '', correo: '', clave: '' })
      await cargar()
    } catch (err) {
      setError(err.message)
    } finally {
      setGuardando(false)
    }
  }

  const modificar = async (id, cambios) => {
    setError('')
    setAviso('')
    try {
      await cambiarOperador(id, cambios)
      await cargar()
    } catch (err) {
      setError(err.message)
    }
  }

  if (parqueaderos.length === 0) {
    return <p className="bg-white p-6 rounded-xl shadow text-gray-500">Primero crea un parqueadero en la pestaña "Mis Parqueaderos y Espacios" para poder asignarle operadores.</p>
  }

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />

      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-4">Nuevo operador</h2>
        <form onSubmit={crear} className="grid gap-4 sm:grid-cols-2">
          <input className={campo} placeholder="Nombre completo" value={f.nombre} onChange={cambiar('nombre')} required />
          <input className={campo} type="email" placeholder="Correo" value={f.correo} onChange={cambiar('correo')} required />
          <input className={campo} type="text" placeholder="Clave temporal (mín. 8 caracteres)" minLength={8}
            value={f.clave} onChange={cambiar('clave')} required autoComplete="off" />
          <select className={campo} value={f.id_parqueadero} onChange={cambiar('id_parqueadero')} required>
            {parqueaderos.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
          </select>
          <div className="sm:col-span-2">
            <button className={`${boton} sm:w-auto sm:px-8`} disabled={guardando}>
              {guardando ? 'Creando...' : 'Crear operador'}
            </button>
          </div>
        </form>
        <p className="text-xs text-gray-500 mt-3">
          En su primer ingreso, el operador verá un QR para vincular Microsoft Authenticator.
        </p>
      </section>

      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-4">Mis operadores</h2>
        {cargando ? (
          <p className="text-gray-500">Cargando...</p>
        ) : operadores.length === 0 ? (
          <p className="text-gray-500">Aún no tienes operadores.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-gray-500 border-b">
                <tr><th className="py-2 pr-4">Nombre</th><th className="pr-4">Correo</th><th className="pr-4">Parqueadero</th><th className="pr-4">Estado</th><th></th></tr>
              </thead>
              <tbody className="divide-y">
                {operadores.map((o) => (
                  <tr key={o.id}>
                    <td className="py-3 pr-4 font-medium">{o.nombre}</td>
                    <td className="pr-4">{o.correo}</td>
                    <td className="pr-4">
                      <select
                        className="border border-gray-300 p-1 rounded"
                        value={o.id_parqueadero}
                        onChange={(e) => modificar(o.id, { id_parqueadero: Number(e.target.value) })}
                        aria-label={`Parqueadero de ${o.nombre}`}
                      >
                        {parqueaderos.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
                      </select>
                    </td>
                    <td className="pr-4">
                      <span className={`text-xs px-2 py-1 rounded-full ${o.activo ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'}`}>
                        {o.activo ? 'Activo' : 'Desactivado'}
                      </span>
                    </td>
                    <td className="text-right">
                      <button onClick={() => modificar(o.id, { activo: !o.activo })} className="text-blue-700 hover:underline">
                        {o.activo ? 'Desactivar' : 'Activar'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}