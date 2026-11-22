import { calcularCosto } from '../utils/reservas'
import { llamar } from './http'

// true = datos de mentira (el backend todavía no tiene estas rutas)
// false = usa las rutas reales que debe hacer Kevin
const USAR_MOCK = false

const pausa = (ms) => new Promise((r) => setTimeout(r, ms))

// ---------------------------------------------------------------
// DATOS DE MENTIRA (solo para practicar mientras Kevin hace las rutas)
// Las reservas se guardan en el navegador (localStorage).
// ---------------------------------------------------------------
const BASE = [
  {
    id: 1, nombre: 'TRIA Centro', sector: 'Centro histórico',
    lat: 4.5981, lng: -74.076, apertura: '06:00', cierre: '22:00',
    tarifas: { carro: 5000, moto: 2500 },
    cupos: { carro: { total: 40, disponibles: 12 }, moto: { total: 25, disponibles: 9 } },
  },
  {
    id: 2, nombre: 'TRIA Chapinero', sector: 'Chapinero',
    lat: 4.6486, lng: -74.0628, apertura: '06:00', cierre: '23:00',
    tarifas: { carro: 6000, moto: 3000 },
    cupos: { carro: { total: 30, disponibles: 3 }, moto: { total: 20, disponibles: 4 } },
  },
  {
    id: 3, nombre: 'TRIA Usaquén', sector: 'Usaquén',
    lat: 4.6951, lng: -74.0306, apertura: '07:00', cierre: '21:00',
    tarifas: { carro: 4500, moto: 2000 },
    cupos: { carro: { total: 25, disponibles: 0 }, moto: { total: 15, disponibles: 0 } },
  },
  {
    id: 4, nombre: 'TRIA Parque 93', sector: 'Parque de la 93',
    lat: 4.6762, lng: -74.0485, apertura: '06:00', cierre: '23:59',
    tarifas: { carro: 7000, moto: 3500 },
    cupos: { carro: { total: 50, disponibles: 31 }, moto: { total: 30, disponibles: 22 } },
  },
  {
    id: 5, nombre: 'TRIA Aeropuerto', sector: 'El Dorado',
    lat: 4.7016, lng: -74.1469, apertura: '00:00', cierre: '23:59',
    tarifas: { carro: 8000, moto: 4000 },
    cupos: { carro: { total: 120, disponibles: 80 }, moto: { total: 40, disponibles: 33 } },
  },
]

const CLAVE_MOCK = 'tria_reservas_mock'

function leerMock() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE_MOCK) || '[]')
  } catch {
    return []
  }
}

function guardarMock(lista) {
  try {
    localStorage.setItem(CLAVE_MOCK, JSON.stringify(lista))
  } catch {
    /* sin almacenamiento disponible: la demo sigue funcionando sin guardar */
  }
}

// Una reserva "vigente" es activa y todavía no terminó. En la demo, cada una descuenta un cupo.
const vigente = (r) =>
  r.estado === 'activa' && new Date(`${r.fecha}T${r.hora_fin}`) > new Date()

function conCuposActuales() {
  const vigentes = leerMock().filter(vigente)
  const descontar = (p, tipo) => {
    const usados = vigentes.filter((r) => r.id_parqueadero === p.id && r.tipo_vehiculo === tipo).length
    return {
      total: p.cupos[tipo].total,
      disponibles: Math.max(0, p.cupos[tipo].disponibles - usados),
    }
  }
  return BASE.map((p) => ({ ...p, cupos: { carro: descontar(p, 'carro'), moto: descontar(p, 'moto') } }))
}

// ---------------------------------------------------------------
// FUNCIONES QUE USA LA PÁGINA
// ---------------------------------------------------------------

export async function obtenerParqueaderos() {
  if (USAR_MOCK) {
    await pausa(300)
    return conCuposActuales()
  }
  return llamar('/parqueaderos', {}, 'No se pudieron cargar los parqueaderos')
}

export async function crearReserva(datos) {
  if (USAR_MOCK) {
    await pausa(500)
    const parqueadero = conCuposActuales().find((p) => p.id === datos.id_parqueadero)
    if (!parqueadero) throw new Error('El parqueadero no existe')
    if (parqueadero.cupos[datos.tipo_vehiculo].disponibles === 0) {
      throw new Error('Ya no quedan cupos para ese tipo de vehículo')
    }
    const lista = leerMock()
    const solapada = lista.some(
      (r) =>
        r.estado === 'activa' &&
        r.placa === datos.placa &&
        r.fecha === datos.fecha &&
        datos.hora_inicio < r.hora_fin &&
        datos.hora_fin > r.hora_inicio,
    )
    if (solapada) throw new Error('Esa placa ya tiene una reserva en ese horario')

    const reserva = {
      id: Date.now(),
      id_usuario: datos.id_usuario,
      id_parqueadero: parqueadero.id,
      parqueadero: parqueadero.nombre,
      tipo_vehiculo: datos.tipo_vehiculo,
      placa: datos.placa,
      fecha: datos.fecha,
      hora_inicio: datos.hora_inicio,
      hora_fin: datos.hora_fin,
      espacio: `${datos.tipo_vehiculo === 'carro' ? 'C' : 'M'}-${Math.floor(Math.random() * 90) + 10}`,
      costo_estimado: calcularCosto(parqueadero.tarifas[datos.tipo_vehiculo], datos.hora_inicio, datos.hora_fin),
      estado: 'activa',
    }
    guardarMock([...lista, reserva])
    return reserva
  }
  return llamar('/reservas', { method: 'POST', body: JSON.stringify(datos) }, 'No se pudo crear la reserva')
}

export async function obtenerMisReservas(idUsuario) {
  if (USAR_MOCK) {
    await pausa(200)
    return leerMock().filter((r) => r.id_usuario === idUsuario)
  }
  return llamar(`/reservas?id_usuario=${encodeURIComponent(idUsuario)}`, {}, 'No se pudieron cargar tus reservas')
}

export async function cancelarReserva(id) {
  if (USAR_MOCK) {
    await pausa(300)
    guardarMock(leerMock().map((r) => (r.id === id ? { ...r, estado: 'cancelada' } : r)))
    return { mensaje: 'Reserva cancelada' }
  }
  return llamar(`/reservas/${id}/cancelar`, { method: 'POST' }, 'No se pudo cancelar la reserva')
}

// Abre YA una pestaña en blanco. Hay que llamarla dentro del clic del usuario: si se abre
// después de esperar al servidor, el navegador la bloquea como ventana emergente.
export function abrirVentanaPago() {
  const ventana = window.open('', '_blank')
  if (ventana) {
    ventana.opener = null
    ventana.document.title = 'Mercado Pago'
    ventana.document.body.innerHTML = '<p style="font-family:sans-serif;padding:24px">Preparando tu pago…</p>'
  }
  return ventana
}

// Pide el link de pago y lo abre en la pestaña nueva (sin sacar al usuario de TRIA).
export async function iniciarPago(idReserva, ventana = null) {
  try {
    const { init_point } = await llamar(
      `/pagos/reservas/${idReserva}/crear`,
      { method: 'POST' },
      'No se pudo iniciar el pago',
    )
    if (ventana && !ventana.closed) ventana.location.href = init_point
    else window.open(init_point, '_blank')
    return { init_point }
  } catch (err) {
    if (ventana && !ventana.closed) ventana.close()
    throw err
  }
}

// Le pide al servidor que confirme el pago directo con Mercado Pago (no depende del webhook).
export const verificarPago = (idReserva, idPago = null) =>
  llamar(
    `/pagos/reservas/${idReserva}/verificar${idPago ? `?payment_id=${encodeURIComponent(idPago)}` : ''}`,
    { method: 'POST' },
    'No se pudo verificar el pago',
  )

// Datos del cliente, incluidos los puntos de fidelidad
export const obtenerPerfil = () => llamar('/usuarios/me', {}, 'No se pudo cargar tu perfil')