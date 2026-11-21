import { useCallback, useEffect, useMemo, useState } from 'react'
import Navbar from '../components/Navbar'
import Tabs from '../components/Tabs'
import Avisos from '../components/Avisos'
import { Tarjeta, Dato, LineaPorDia, Barras, Torta } from '../components/Graficos'
import { campo, boton } from '../components/estilos'
import { obtenerSesion } from '../services/api'
import {
  obtenerUsuarios, crearAdmin, cambiarEstadoUsuario, eliminarUsuario,
  obtenerClientes, obtenerPagos, obtenerMetricasGlobales,
} from '../services/superadmin'
import { formatoCOP } from '../utils/reservas'

const TABS = [
  { id: 'usuarios', titulo: 'Usuarios' },
  { id: 'clientes', titulo: 'Clientes y pagos' },
  { id: 'metricas', titulo: 'Métricas globales' },
]

const fechaHora = (iso) => (iso ? iso.replace('T', ' ') : '-')
const Estado = ({ activo }) => (
  <span className={`text-xs px-2 py-1 rounded-full ${activo ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'}`}>
    {activo ? 'Activa' : 'Desactivada'}
  </span>
)

// ------------------------------------------------------------------ Usuarios
function TabUsuarios({ miId }) {
  const [usuarios, setUsuarios] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [filtroRol, setFiltroRol] = useState('todos')
  const [guardando, setGuardando] = useState(false)
  const [f, setF] = useState({ nombre: '', correo: '', clave: '' })

  const cargar = useCallback(async () => {
    try {
      setUsuarios(await obtenerUsuarios())
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [])

  useEffect(() => { cargar() }, [cargar])

  const crear = async (e) => {
    e.preventDefault()
    setError(''); setAviso(''); setGuardando(true)
    try {
      const r = await crearAdmin(f)
      setAviso(`${r.mensaje}. Entrégale la clave temporal por un canal seguro.`)
      setF({ nombre: '', correo: '', clave: '' })
      await cargar()
    } catch (err) {
      setError(err.message)
    } finally {
      setGuardando(false)
    }
  }

  const alternar = async (u) => {
    setError(''); setAviso('')
    try {
      await cambiarEstadoUsuario(u.id, !u.activo)
      await cargar()
    } catch (err) {
      setError(err.message)
    }
  }

  const eliminar = async (u) => {
    if (!window.confirm(`¿Eliminar definitivamente la cuenta de ${u.nombre}? Esta acción no se puede deshacer.`)) return
    setError(''); setAviso('')
    try {
      const r = await eliminarUsuario(u.id)
      setAviso(r.mensaje)
      await cargar()
    } catch (err) {
      setError(err.message)
    }
  }

  const visibles = usuarios.filter((u) => filtroRol === 'todos' || u.rol === filtroRol)

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />

      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-4">Crear administrador de parqueadero</h2>
        <form onSubmit={crear} className="grid gap-4 sm:grid-cols-3">
          <input className={campo} placeholder="Nombre completo" value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} required />
          <input className={campo} type="email" placeholder="Correo" value={f.correo} onChange={(e) => setF({ ...f, correo: e.target.value })} required />
          <input className={campo} placeholder="Clave temporal (mín. 8)" minLength={8} autoComplete="off"
            value={f.clave} onChange={(e) => setF({ ...f, clave: e.target.value })} required />
          <div className="sm:col-span-3">
            <button className={`${boton} sm:w-auto sm:px-8`} disabled={guardando}>{guardando ? 'Creando...' : 'Crear administrador'}</button>
          </div>
        </form>
      </section>

      <section className="bg-white p-6 rounded-xl shadow">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-xl font-bold">Todas las cuentas ({visibles.length})</h2>
          <select className="border border-gray-300 p-2 rounded-lg" value={filtroRol} onChange={(e) => setFiltroRol(e.target.value)} aria-label="Filtrar por rol">
            <option value="todos">Todos los roles</option>
            <option value="cliente">Clientes</option>
            <option value="operador">Operadores</option>
            <option value="administrador">Administradores</option>
            <option value="superadmin">Superadmin</option>
          </select>
        </div>
        {cargando ? <p className="text-gray-500">Cargando...</p> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-gray-500 border-b">
                <tr><th className="py-2 pr-4">Nombre</th><th className="pr-4">Correo</th><th className="pr-4">Rol</th><th className="pr-4">Parqueadero</th><th className="pr-4">Estado</th><th></th></tr>
              </thead>
              <tbody className="divide-y">
                {visibles.map((u) => {
                  const protegida = u.rol === 'superadmin' || String(u.id) === String(miId)
                  return (
                    <tr key={u.id}>
                      <td className="py-3 pr-4 font-medium">{u.nombre}</td>
                      <td className="pr-4">{u.correo}</td>
                      <td className="pr-4 capitalize">{u.rol}</td>
                      <td className="pr-4">{u.parqueadero || '-'}</td>
                      <td className="pr-4"><Estado activo={u.activo} /></td>
                      <td className="text-right whitespace-nowrap">
                        {!protegida && (
                          <>
                            <button onClick={() => alternar(u)} className="text-blue-700 hover:underline mr-4">
                              {u.activo ? 'Desactivar' : 'Activar'}
                            </button>
                            <button onClick={() => eliminar(u)} className="text-red-600 hover:underline">Eliminar</button>
                          </>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}

// ----------------------------------------------------------- Clientes y pagos
function TabClientes() {
  const [clientes, setClientes] = useState([])
  const [pagos, setPagos] = useState([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [buscar, setBuscar] = useState('')

  useEffect(() => {
    Promise.all([obtenerClientes(), obtenerPagos()])
      .then(([c, p]) => { setClientes(c); setPagos(p) })
      .catch((err) => setError(err.message))
      .finally(() => setCargando(false))
  }, [])

  const q = buscar.trim().toLowerCase()
  const coincide = (...campos) => !q || campos.some((c) => String(c || '').toLowerCase().includes(q))
  const clientesVis = useMemo(() => clientes.filter((c) => coincide(c.nombre, c.correo)), [clientes, q]) // eslint-disable-line react-hooks/exhaustive-deps
  const pagosVis = useMemo(() => pagos.filter((p) => coincide(p.cliente, p.correo, p.parqueadero, p.id_reserva)), [pagos, q]) // eslint-disable-line react-hooks/exhaustive-deps

  if (cargando) return <p className="text-gray-500">Cargando...</p>

  return (
    <div className="space-y-6">
      <Avisos error={error} onCerrar={() => setError('')} />
      <input className={campo} placeholder="Buscar por nombre, correo, parqueadero o código de reserva..."
        value={buscar} onChange={(e) => setBuscar(e.target.value)} />

      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-4">Clientes ({clientesVis.length})</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-gray-500 border-b">
              <tr><th className="py-2 pr-4">Cliente</th><th className="pr-4">Correo</th><th className="pr-4">Reservas</th><th className="pr-4">Compras</th><th className="pr-4">Total pagado</th><th className="pr-4">Último pago</th><th>Estado</th></tr>
            </thead>
            <tbody className="divide-y">
              {clientesVis.map((c) => (
                <tr key={c.id}>
                  <td className="py-3 pr-4 font-medium">{c.nombre}</td>
                  <td className="pr-4">{c.correo}</td>
                  <td className="pr-4">{c.reservas}</td>
                  <td className="pr-4">{c.compras}</td>
                  <td className="pr-4 font-medium text-blue-700">{formatoCOP(c.total_pagado)}</td>
                  <td className="pr-4">{fechaHora(c.ultimo_pago)}</td>
                  <td><Estado activo={c.activo} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-4">Compras y pagos ({pagosVis.length})</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-gray-500 border-b">
              <tr><th className="py-2 pr-4">Fecha</th><th className="pr-4">Cliente</th><th className="pr-4">Parqueadero</th><th className="pr-4">Reserva</th><th className="pr-4">Valor</th><th className="pr-4">Método</th><th>Estado</th></tr>
            </thead>
            <tbody className="divide-y">
              {pagosVis.map((p) => (
                <tr key={p.id}>
                  <td className="py-3 pr-4 whitespace-nowrap">{fechaHora(p.fecha)}</td>
                  <td className="pr-4">{p.cliente}</td>
                  <td className="pr-4">{p.parqueadero || '-'}</td>
                  <td className="pr-4">{p.id_reserva ? `#${p.id_reserva}` : '-'}</td>
                  <td className="pr-4 font-medium">{formatoCOP(p.valor)}</td>
                  <td className="pr-4">{p.metodo || '-'}</td>
                  <td className="capitalize">{p.estado}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {pagos.length >= 200 && <p className="text-xs text-gray-500 mt-3">Se muestran los 200 pagos más recientes.</p>}
      </section>
    </div>
  )
}

// ------------------------------------------------------------------ Métricas
function TabMetricas() {
  const [dias, setDias] = useState(30)
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let vigente = true
    setError('')
    obtenerMetricasGlobales(dias)
      .then((d) => vigente && setDatos(d))
      .catch((err) => vigente && setError(err.message))
    return () => { vigente = false }
  }, [dias])

  return (
    <div className="space-y-6">
      <select className="border border-gray-300 p-3 rounded-lg bg-white" value={dias}
        onChange={(e) => setDias(Number(e.target.value))} aria-label="Periodo">
        <option value={7}>Últimos 7 días</option>
        <option value={30}>Últimos 30 días</option>
        <option value={90}>Últimos 90 días</option>
      </select>

      <Avisos error={error} onCerrar={() => setError('')} />

      {!datos ? (
        !error && <p className="text-gray-500">Cargando métricas...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Dato titulo="Ingresos del periodo" valor={formatoCOP(datos.totales.ingresos_periodo)} />
            <Dato titulo="Ingresos históricos" valor={formatoCOP(datos.totales.ingresos_historicos)} />
            <Dato titulo="Usuarios" valor={datos.totales.usuarios} />
            <Dato titulo="Parqueaderos" valor={datos.totales.parqueaderos} />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Tarjeta titulo="Ingresos por día"><LineaPorDia datos={datos.ingresos_por_dia} moneda nombre="Ingresos" /></Tarjeta>
            <Tarjeta titulo="Registros de usuarios por día"><LineaPorDia datos={datos.registros_por_dia} nombre="Registros" /></Tarjeta>
            <Tarjeta titulo="Ingresos por parqueadero"><Barras datos={datos.ingresos_por_parqueadero} moneda nombre="Ingresos" /></Tarjeta>
            <Tarjeta titulo="Usuarios por rol"><Torta datos={datos.usuarios_por_rol} /></Tarjeta>
            <Tarjeta titulo="Reservas por estado"><Torta datos={datos.reservas_por_estado} /></Tarjeta>
          </div>
        </>
      )}
    </div>
  )
}

export default function PanelSuperadmin() {
  const usuario = obtenerSesion()?.usuario
  const [tab, setTab] = useState('usuarios')

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-6xl mx-auto p-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Panel global</h1>
          <p className="text-gray-500">Hola, {usuario?.nombre}. Gestión de toda la plataforma TRIA.</p>
        </div>
        <Tabs tabs={TABS} activa={tab} onCambiar={setTab} />
        {tab === 'usuarios' && <TabUsuarios miId={usuario?.id_usuario} />}
        {tab === 'clientes' && <TabClientes />}
        {tab === 'metricas' && <TabMetricas />}
      </main>
    </div>
  )
}