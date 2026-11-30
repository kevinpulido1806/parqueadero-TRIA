import { useCallback, useEffect, useMemo, useState } from 'react'
import Navbar from '../components/Navbar'
import Tabs from '../components/Tabs'
import Avisos from '../components/Avisos'
import ModalConfirmar from '../components/Modal'
import { Tarjeta, Dato, LineaPorDia, Ranking, Torta } from '../components/Graficos'
import { campo, boton } from '../components/estilos'
import { obtenerSesion } from '../services/api'
import {
  obtenerUsuarios, crearAdmin, cambiarEstadoUsuario, eliminarUsuario,
  obtenerAdministradores, cambiarValorSuscripcion, registrarPagoAdmin,
  obtenerClientes, obtenerPagos, obtenerMetricasGlobales, descargarReporteGlobal,
} from '../services/superadmin'
import { formatoCOP } from '../utils/reservas'

const TABS = [
  { id: 'usuarios', titulo: 'Usuarios' },
  { id: 'administradores', titulo: 'Administradores y suscripciones' },
  { id: 'clientes', titulo: 'Clientes y pagos' },
  { id: 'metricas', titulo: 'Métricas globales' },
]

const fechaHora = (iso) => (iso ? iso.replace('T', ' ') : '-')
const Estado = ({ activo, texto }) => (
  <span className={`text-xs px-2 py-1 rounded-full ${activo ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
    {texto || (activo ? 'Activa' : 'Desactivada')}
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
  const [paraEliminar, setParaEliminar] = useState(null)
  const [eliminando, setEliminando] = useState(false)
  const [f, setF] = useState({ nombre: '', correo: '', clave: '', rol: 'administrador' })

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
      setF({ nombre: '', correo: '', clave: '', rol: 'administrador' })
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

  const eliminar = async () => {
    setEliminando(true)
    setError(''); setAviso('')
    try {
      const r = await eliminarUsuario(paraEliminar.id)
      setAviso(r.mensaje || 'Cuenta eliminada')
      setParaEliminar(null)
      await cargar()
    } catch (err) {
      setError(err.message)
      setParaEliminar(null)
    } finally {
      setEliminando(false)
    }
  }

  const visibles = usuarios.filter((u) => filtroRol === 'todos' || u.rol === filtroRol)

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />

      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-4">Crear administrador o superadmin</h2>
        <form onSubmit={crear} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <input className={campo} placeholder="Nombre completo" value={f.nombre} onChange={(e) => setF({ ...f, nombre: e.target.value })} required />
          <input className={campo} type="email" placeholder="Correo" value={f.correo} onChange={(e) => setF({ ...f, correo: e.target.value })} required />
          <input className={campo} placeholder="Clave (mín. 8)" minLength={8} autoComplete="off"
            value={f.clave} onChange={(e) => setF({ ...f, clave: e.target.value })} required />
          <select className={campo} value={f.rol} onChange={(e) => setF({ ...f, rol: e.target.value })} aria-label="Rol de la cuenta nueva">
            <option value="administrador">Administrador de parqueadero</option>
            <option value="superadmin">Superadmin</option>
          </select>
          {f.rol === 'superadmin' && (
            <p className="sm:col-span-2 lg:col-span-4 text-sm text-amber-800 bg-amber-50 p-3 rounded-lg">
              Un superadmin tiene acceso total al sistema (cuentas, pagos y métricas). Por seguridad, su cuenta no se
              puede desactivar ni eliminar desde este panel.
            </p>
          )}
          <div className="sm:col-span-2 lg:col-span-4">
            <button className={`${boton} sm:w-auto sm:px-8`} disabled={guardando}>
              {guardando ? 'Creando...' : f.rol === 'superadmin' ? 'Crear superadmin' : 'Crear administrador'}
            </button>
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
                      <td className="text-right">
                        {!protegida && (
                          <div className="flex flex-col items-end gap-1">
                            <button onClick={() => alternar(u)} className="text-blue-700 hover:underline">
                              {u.activo ? 'Desactivar' : 'Activar'}
                            </button>
                            <button onClick={() => setParaEliminar(u)} className="text-red-600 hover:underline text-xs">
                              Eliminar cuenta definitivamente
                            </button>
                          </div>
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

      {paraEliminar && (
        <ModalConfirmar
          titulo="Eliminar cuenta definitivamente"
          textoConfirmar="Eliminar cuenta definitivamente"
          peligro
          exigirTexto="ELIMINAR"
          cargando={eliminando}
          onConfirmar={eliminar}
          onCancelar={() => setParaEliminar(null)}
        >
          <p>Vas a eliminar la cuenta de <b>{paraEliminar.nombre}</b> ({paraEliminar.correo}).</p>
          <p>
            Se borrarán también, <b>en cascada</b>, todos sus registros asociados (reservas, pagos, vehículos
            {paraEliminar.rol === 'administrador' ? ', parqueaderos y operadores' : ''}). <b>No se puede deshacer.</b>
          </p>
          <p>Si solo quieres bloquear el acceso, usa «Desactivar».</p>
        </ModalConfirmar>
      )}
    </div>
  )
}

// ------------------------------------------------- Administradores y suscripciones
const SUSCRIPCION = {
  al_dia: { texto: 'Al día', clase: 'bg-green-100 text-green-700' },
  en_mora: { texto: 'En mora', clase: 'bg-red-100 text-red-700' },
  sin_pago: { texto: 'Sin pagos', clase: 'bg-yellow-100 text-yellow-800' },
}

function TabAdministradores() {
  const [admins, setAdmins] = useState([])
  const [valores, setValores] = useState({}) // valor mensual que se está escribiendo, por administrador
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  const [guardando, setGuardando] = useState(null)

  const cargar = useCallback(async () => {
    try {
      const lista = await obtenerAdministradores()
      setAdmins(lista)
      setValores({})
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }, [])

  useEffect(() => { cargar() }, [cargar])

  const guardarValor = async (a) => {
    const valor = Number(valores[a.id])
    if (!(valor > 0)) return setError('Escribe un valor mensual mayor a cero')
    setError(''); setAviso(''); setGuardando(a.id)
    try {
      const r = await cambiarValorSuscripcion(a.id, valor)
      setAviso(r.mensaje || `Valor mensual de ${a.nombre} actualizado`)
      await cargar()
    } catch (err) {
      setError(err.message)
    } finally {
      setGuardando(null)
    }
  }

  const alternar = async (a) => {
    setError(''); setAviso('')
    try {
      await cambiarEstadoUsuario(a.id, !a.activo)
      await cargar()
    } catch (err) {
      setError(err.message)
    }
  }

  const pagoManual = async (a) => {
    if (!window.confirm(`¿Registrar el pago manual de ${a.nombre} por ${formatoCOP(a.total_con_iva ?? a.valor_mensual)} (IVA incluido)?`)) return
    setError(''); setAviso(''); setGuardando(`pago-${a.id}`)
    try {
      const r = await registrarPagoAdmin(a.id)
      setAviso(r.mensaje || 'Pago registrado')
      await cargar()
    } catch (err) {
      setError(err.message)
    } finally {
      setGuardando(null)
    }
  }

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />
      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-1">Administradores y suscripciones</h2>
        <p className="text-sm text-gray-500 mb-4">
          El valor mensual es SIN IVA: el administrador paga base + IVA 19% por Mercado Pago. Si entra en mora, su
          cuenta y sus parqueaderos se desactivan automáticamente.
        </p>
        {cargando ? <p className="text-gray-500">Cargando...</p> : admins.length === 0 ? (
          <p className="text-gray-500">Aún no hay administradores.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-gray-500 border-b">
                <tr>
                  <th className="py-2 pr-4">Administrador</th><th className="pr-4">Parqueaderos</th>
                  <th className="pr-4">Valor mensual</th><th className="pr-4">Último pago</th>
                  <th className="pr-4">Vence</th><th className="pr-4">Suscripción</th><th className="pr-4">Cuenta</th><th></th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {admins.map((a) => {
                  const sus = SUSCRIPCION[a.estado_suscripcion] || SUSCRIPCION.sin_pago
                  const escrito = valores[a.id]
                  const cambio = escrito !== undefined && Number(escrito) !== Number(a.valor_mensual)
                  return (
                    <tr key={a.id}>
                      <td className="py-3 pr-4"><p className="font-medium">{a.nombre}</p><p className="text-gray-500">{a.correo}</p></td>
                      <td className="pr-4">{a.parqueaderos ?? 0}</td>
                      <td className="pr-4">
                        <div className="flex items-center gap-2">
                          <input
                            type="number" min="1" step="1000"
                            className="w-28 border border-gray-300 p-1 rounded"
                            value={escrito ?? a.valor_mensual ?? ''}
                            onChange={(e) => setValores({ ...valores, [a.id]: e.target.value })}
                            aria-label={`Valor mensual de ${a.nombre}`}
                          />
                          {cambio && (
                            <button onClick={() => guardarValor(a)} disabled={guardando === a.id}
                              className="text-xs bg-blue-700 text-white px-2 py-1 rounded hover:bg-blue-800 disabled:opacity-50">
                              {guardando === a.id ? '...' : 'Guardar'}
                            </button>
                          )}
                        </div>
                        <p className="text-xs text-gray-400">
                          {a.valor_mensual != null ? `${formatoCOP(a.valor_mensual)} + IVA = ${formatoCOP(a.total_con_iva ?? a.valor_mensual)}` : ''}
                        </p>
                      </td>
                      <td className="pr-4 whitespace-nowrap">{fechaHora(a.ultimo_pago)}</td>
                      <td className="pr-4 whitespace-nowrap">{fechaHora(a.vence)}</td>
                      <td className="pr-4"><span className={`text-xs px-2 py-1 rounded-full ${sus.clase}`}>{sus.texto}</span></td>
                      <td className="pr-4">
                        <Estado activo={a.activo} texto={a.activo ? 'Activa' : a.desactivado_por_mora ? 'Desactivada por mora' : 'Desactivada'} />
                      </td>
                      <td className="text-right">
                        <div className="flex flex-col items-end gap-1">
                          <button onClick={() => alternar(a)} className="text-blue-700 hover:underline">
                            {a.activo ? 'Desactivar' : 'Reactivar'}
                          </button>
                          <button onClick={() => pagoManual(a)} disabled={guardando === `pago-${a.id}`}
                            className="text-xs text-green-700 hover:underline disabled:opacity-50">
                            {guardando === `pago-${a.id}` ? 'Registrando...' : 'Registrar pago manual'}
                          </button>
                        </div>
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
  const [descargando, setDescargando] = useState(false)

  useEffect(() => {
    let vigente = true
    setError('')
    obtenerMetricasGlobales(dias)
      .then((d) => vigente && setDatos(d))
      .catch((err) => vigente && setError(err.message))
    return () => { vigente = false }
  }, [dias])

  const bajarReporte = async () => {
    setDescargando(true)
    setError('')
    try {
      await descargarReporteGlobal(dias)
    } catch (err) {
      setError(err.message)
    } finally {
      setDescargando(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-3">
        <select className="border border-gray-300 p-3 rounded-lg bg-white" value={dias}
          onChange={(e) => setDias(Number(e.target.value))} aria-label="Periodo">
          <option value={7}>Últimos 7 días</option>
          <option value={30}>Últimos 30 días</option>
          <option value={90}>Últimos 90 días</option>
        </select>
        <button onClick={bajarReporte} disabled={descargando}
          className="bg-blue-700 text-white px-4 py-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50">
          {descargando ? 'Generando PDF...' : 'Descargar PDF Global'}
        </button>
      </div>

      <Avisos error={error} onCerrar={() => setError('')} />

      {!datos ? (
        !error && <p className="text-gray-500">Cargando métricas...</p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Dato titulo="Ingresos del periodo (con IVA)" valor={formatoCOP(datos.totales.ingresos_periodo)} />
            <Dato titulo={`IVA del periodo (${datos.totales.iva_porcentaje ?? 19}%)`} valor={formatoCOP(datos.totales.iva_periodo ?? 0)} />
            <Dato titulo="Ingresos netos del periodo" valor={formatoCOP(datos.totales.netos_periodo ?? datos.totales.ingresos_periodo)} />
            <Dato titulo="Ingresos históricos" valor={formatoCOP(datos.totales.ingresos_historicos)} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Dato titulo="Usuarios" valor={datos.totales.usuarios} />
            <Dato titulo="Parqueaderos" valor={datos.totales.parqueaderos} />
          </div>
          {datos.ingresos_por_fuente && (
            <section className="bg-white p-5 rounded-xl shadow overflow-x-auto">
              <h3 className="font-bold text-gray-900 mb-3">Clientes vs. Administradores (IVA discriminado)</h3>
              <table className="w-full text-left text-sm">
                <thead className="text-gray-500 border-b">
                  <tr><th className="py-2 pr-4">Fuente</th><th className="pr-4 text-right">Neto (sin IVA)</th><th className="pr-4 text-right">IVA</th><th className="text-right">Total</th></tr>
                </thead>
                <tbody className="divide-y">
                  {datos.ingresos_por_fuente.map((f) => (
                    <tr key={f.nombre}>
                      <td className="py-3 pr-4 font-medium">{f.nombre}</td>
                      <td className="pr-4 text-right">{formatoCOP(f.neto ?? f.valor)}</td>
                      <td className="pr-4 text-right">{formatoCOP(f.iva ?? 0)}</td>
                      <td className="text-right font-bold text-blue-700">{formatoCOP(f.valor)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
          <div className="grid gap-6 lg:grid-cols-2">
            <Tarjeta titulo="Ganancias por clientes (top 10)"><Ranking datos={datos.ingresos_por_cliente} moneda nombre="Ganancias" /></Tarjeta>
            <Tarjeta titulo="Ganancias por parqueaderos (top 10)"><Ranking datos={datos.ingresos_por_parqueadero} moneda nombre="Ganancias" /></Tarjeta>
            {datos.ingresos_por_fuente && (
              <Tarjeta titulo="Reservas de clientes vs. suscripciones de administradores">
                <Ranking datos={datos.ingresos_por_fuente} moneda nombre="Ingresos" />
              </Tarjeta>
            )}
            <Tarjeta titulo="Ingresos por día"><LineaPorDia datos={datos.ingresos_por_dia} moneda nombre="Ingresos" /></Tarjeta>
            <Tarjeta titulo="Registros de usuarios por día"><LineaPorDia datos={datos.registros_por_dia} nombre="Registros" /></Tarjeta>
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
        {tab === 'administradores' && <TabAdministradores />}
        {tab === 'clientes' && <TabClientes />}
        {tab === 'metricas' && <TabMetricas />}
      </main>
    </div>
  )
}