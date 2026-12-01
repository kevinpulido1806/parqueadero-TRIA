import { useCallback, useEffect, useState } from 'react'
import Navbar from '../components/Navbar'
import Avisos from '../components/Avisos'
import { campo } from '../components/estilos'
import { guardarSesion, obtenerSesion } from '../services/api'
import { actualizarPerfil, agregarVehiculo, eliminarVehiculo, obtenerPerfil } from '../services/parqueaderos'
import { normalizarPlaca, tipoPorPlaca } from '../utils/reservas'

// CU-05: perfil del cliente, sus placas y sus puntos de fidelidad
export default function Perfil() {
  const [perfil, setPerfil] = useState(null)
  const [nombre, setNombre] = useState('')
  const [placa, setPlaca] = useState('')
  const [guardando, setGuardando] = useState('')
  const [aviso, setAviso] = useState('')
  const [error, setError] = useState('')

  const cargar = useCallback(async () => {
    try {
      const p = await obtenerPerfil()
      setPerfil(p)
      setNombre(p.nombre)
    } catch (err) {
      setError(err.message)
    }
  }, [])

  useEffect(() => { cargar() }, [cargar])

  const ejecutar = async (clave, accion, mensaje) => {
    setGuardando(clave)
    setError('')
    setAviso('')
    try {
      const r = await accion()
      setAviso(r?.mensaje || mensaje)
      await cargar()
      return true
    } catch (err) {
      setError(err.message)
      return false
    } finally {
      setGuardando('')
    }
  }

  const guardarNombre = async (e) => {
    e.preventDefault()
    const ok = await ejecutar('nombre', () => actualizarPerfil(nombre.trim()), 'Perfil actualizado')
    if (ok) {
      // El nombre también se ve en la barra superior
      const sesion = obtenerSesion()
      if (sesion?.usuario) guardarSesion({ ...sesion, usuario: { ...sesion.usuario, nombre: nombre.trim() } })
    }
  }

  const tipo = tipoPorPlaca(placa)
  const agregar = async (e) => {
    e.preventDefault()
    if (!tipo) return setError('Placa no válida: carro ABC123 · moto ABC12D')
    const ok = await ejecutar('placa', () => agregarVehiculo(placa, tipo), 'Vehículo agregado')
    if (ok) setPlaca('')
  }

  const quitar = (p) => {
    if (!window.confirm(`¿Quitar la placa ${p} de tu cuenta?`)) return
    ejecutar(`borrar-${p}`, () => eliminarVehiculo(p), 'Vehículo eliminado')
  }

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-4xl mx-auto p-6 space-y-6">
        <h1 className="text-2xl font-bold text-gray-900">Mi perfil</h1>
        <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />

        {!perfil ? (
          !error && <p className="text-gray-500">Cargando perfil...</p>
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-3">
              <div className="bg-white p-5 rounded-xl shadow">
                <p className="text-sm text-gray-500">Puntos de fidelidad</p>
                <p className="text-3xl font-bold text-amber-600">⭐ {perfil.puntos_fidelidad}</p>
              </div>
              <div className="bg-white p-5 rounded-xl shadow">
                <p className="text-sm text-gray-500">Reservas cumplidas</p>
                <p className="text-3xl font-bold text-green-700">{perfil.fidelidad?.reservas_cumplidas ?? 0}</p>
              </div>
              <div className="bg-white p-5 rounded-xl shadow">
                <p className="text-sm text-gray-500">Inasistencias (No-Show)</p>
                <p className="text-3xl font-bold text-red-600">{perfil.fidelidad?.inasistencias ?? 0}</p>
              </div>
            </section>
            {perfil.fidelidad && (
              <p className="text-sm text-gray-600">
                Ganas <b>{perfil.fidelidad.puntos_por_reserva} puntos</b> cada vez que usas tu reserva y pierdes{' '}
                <b>{perfil.fidelidad.puntos_por_inasistencia}</b> si no llegas.
              </p>
            )}

            <section className="bg-white p-6 rounded-xl shadow space-y-4">
              <h2 className="text-xl font-bold">Datos personales</h2>
              <form onSubmit={guardarNombre} className="grid gap-4 sm:grid-cols-3 items-end">
                <label className="text-sm text-gray-600 sm:col-span-2">
                  Nombre
                  <input className={`${campo} mt-1`} value={nombre} minLength={2} maxLength={100}
                    onChange={(e) => setNombre(e.target.value)} required />
                </label>
                <button className="bg-blue-700 text-white p-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50"
                  disabled={guardando === 'nombre' || nombre.trim() === perfil.nombre || nombre.trim().length < 2}>
                  {guardando === 'nombre' ? 'Guardando...' : 'Guardar'}
                </button>
              </form>
              <p className="text-sm text-gray-500">Correo: {perfil.correo}</p>
            </section>

            <section className="bg-white p-6 rounded-xl shadow space-y-4">
              <h2 className="text-xl font-bold">Mis vehículos</h2>
              <form onSubmit={agregar} className="grid gap-3 sm:grid-cols-3 items-end">
                <label className="text-sm text-gray-600 sm:col-span-2">
                  Nueva placa
                  <input className={`${campo} mt-1 uppercase tracking-widest`} placeholder="ABC123 o ABC12D"
                    maxLength={6} value={placa} onChange={(e) => setPlaca(normalizarPlaca(e.target.value))} />
                  <span className="text-xs text-gray-500">
                    {tipo ? (tipo === 'carro' ? '🚗 Carro' : '🏍️ Moto') : 'Carro: ABC123 · Moto: ABC12D'}
                  </span>
                </label>
                <button className="bg-blue-700 text-white p-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50"
                  disabled={!tipo || guardando === 'placa'}>
                  {guardando === 'placa' ? 'Agregando...' : 'Agregar vehículo'}
                </button>
              </form>

              {perfil.vehiculos.length === 0 ? (
                <p className="text-gray-500">Aún no tienes vehículos. También se agregan solos al hacer tu primera reserva.</p>
              ) : (
                <ul className="divide-y divide-gray-100">
                  {perfil.vehiculos.map((v) => (
                    <li key={v.placa} className="py-3 flex items-center justify-between gap-3">
                      <div>
                        <p className="font-bold tracking-wider">{v.tipo_vehiculo === 'carro' ? '🚗' : '🏍️'} {v.placa}</p>
                        <p className="text-xs text-gray-500">{v.reservas} reserva(s)</p>
                      </div>
                      <button onClick={() => quitar(v.placa)} disabled={guardando === `borrar-${v.placa}`}
                        className="text-sm text-red-600 hover:underline disabled:opacity-50">
                        Quitar
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  )
}