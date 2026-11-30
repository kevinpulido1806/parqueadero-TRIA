import { llamar, enviar } from './http'

// ---------------------------------------------------------------
// Parqueaderos y reservas del cliente
// ---------------------------------------------------------------
export const obtenerParqueaderos = () =>
  llamar('/parqueaderos', {}, 'No se pudieron cargar los parqueaderos')

export const crearReserva = (datos) =>
  llamar('/reservas', { method: 'POST', body: JSON.stringify(datos) }, 'No se pudo crear la reserva')

export const obtenerMisReservas = (idUsuario) =>
  llamar(`/reservas?id_usuario=${encodeURIComponent(idUsuario ?? '')}`, {}, 'No se pudieron cargar tus reservas')

export const cancelarReserva = (id) =>
  llamar(`/reservas/${id}/cancelar`, { method: 'POST' }, 'No se pudo cancelar la reserva')

// ---------------------------------------------------------------
// Pago con Mercado Pago en una PESTAÑA NUEVA (_blank): el usuario no sale de TRIA.
//
// Los navegadores bloquean las ventanas que se abren DESPUÉS de esperar al servidor.
// Por eso la pestaña se abre en blanco en el mismo clic (abrirVentanaPago) y, cuando
// el backend devuelve el link, se le cambia la dirección (iniciarPago).
// ---------------------------------------------------------------
export function abrirVentanaPago() {
  const ventana = window.open('', '_blank')
  if (!ventana) return null // bloqueada: EsperaPago muestra un enlace para abrirla a mano
  try {
    ventana.document.title = 'Mercado Pago · TRIA'
    ventana.document.body.innerHTML =
      '<p style="font-family:Arial,sans-serif;padding:2rem;color:#1e3a8a">Preparando el pago seguro con Mercado Pago…</p>'
    ventana.opener = null // la pestaña de pago no puede controlar a TRIA
  } catch {
    /* algunos navegadores no dejan escribir en la pestaña nueva: no pasa nada */
  }
  return ventana
}

function llevarAPago(ventana, initPoint) {
  if (ventana && !ventana.closed) {
    ventana.location.href = initPoint
    return true
  }
  // Sin pestaña previa: se intenta abrir (puede bloquearse; EsperaPago ofrece el enlace)
  return Boolean(window.open(initPoint, '_blank', 'noopener'))
}

// Pide el link de pago de la reserva y lo abre en la pestaña nueva. Devuelve { init_point, abierta }
export async function iniciarPago(idReserva, ventana = null) {
  const datos = await llamar(`/pagos/reservas/${idReserva}/crear`, { method: 'POST' }, 'No se pudo iniciar el pago')
  return { ...datos, abierta: llevarAPago(ventana, datos.init_point) }
}

// Le pide al servidor que confirme el pago directo con Mercado Pago (no depende del webhook).
export const verificarPago = (idReserva, idPago = null) =>
  llamar(
    `/pagos/reservas/${idReserva}/verificar${idPago ? `?payment_id=${encodeURIComponent(idPago)}` : ''}`,
    { method: 'POST' },
    'No se pudo verificar el pago',
  )

// ---------------------------------------------------------------
// Aviso entre pestañas: la pestaña de resultado le dice a TRIA que el pago quedó confirmado
// ---------------------------------------------------------------
const CANAL = 'tria-pagos'
const CLAVE_AVISO = 'tria_pago_confirmado'

export function avisarPagoConfirmado(idReserva) {
  const mensaje = { idReserva: String(idReserva), en: Date.now() }
  try {
    const canal = new BroadcastChannel(CANAL)
    canal.postMessage(mensaje)
    canal.close()
  } catch {
    /* navegador sin BroadcastChannel: se usa localStorage */
  }
  try {
    localStorage.setItem(CLAVE_AVISO, JSON.stringify(mensaje))
  } catch {
    /* sin almacenamiento */
  }
}

// Devuelve una función para dejar de escuchar
export function escucharPagoConfirmado(alRecibir) {
  let canal = null
  try {
    canal = new BroadcastChannel(CANAL)
    canal.onmessage = (e) => alRecibir(e.data)
  } catch {
    canal = null
  }
  const porStorage = (e) => {
    if (e.key !== CLAVE_AVISO || !e.newValue) return
    try {
      alRecibir(JSON.parse(e.newValue))
    } catch {
      /* mensaje dañado */
    }
  }
  window.addEventListener('storage', porStorage)
  return () => {
    canal?.close()
    window.removeEventListener('storage', porStorage)
  }
}

// ---------------------------------------------------------------
// Motor de IA: recomendaciones según los hábitos del conductor
// ---------------------------------------------------------------
export function obtenerRecomendaciones({ hora, fecha, tipoVehiculo, lat, lng, limite = 3 } = {}) {
  const p = new URLSearchParams()
  if (hora) p.set('hora', hora)
  if (fecha) p.set('fecha', fecha)
  if (tipoVehiculo) p.set('tipo_vehiculo', tipoVehiculo)
  if (lat != null && lng != null) {
    p.set('lat', String(lat))
    p.set('lng', String(lng))
  }
  p.set('limite', String(limite))
  return llamar(`/recomendaciones?${p.toString()}`, {}, 'No se pudieron calcular las recomendaciones')
}

// ---------------------------------------------------------------
// Perfil, vehículos y puntos de fidelidad
// ---------------------------------------------------------------
export const obtenerPerfil = () => llamar('/usuarios/me', {}, 'No se pudo cargar tu perfil')
export const actualizarPerfil = (nombre) => enviar('/usuarios/me', 'PUT', { nombre }, 'No se pudo guardar tu perfil')
export const agregarVehiculo = (placa, tipoVehiculo) =>
  enviar('/usuarios/me/vehiculos', 'POST', { placa, tipo_vehiculo: tipoVehiculo }, 'No se pudo agregar el vehículo')
export const eliminarVehiculo = (placa) =>
  enviar(`/usuarios/me/vehiculos/${encodeURIComponent(placa)}`, 'DELETE', undefined, 'No se pudo eliminar el vehículo')