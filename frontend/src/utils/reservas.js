// Funciones de apoyo para parqueaderos y reservas (sin dependencias de React)

const dos = (n) => String(n).padStart(2, '0')

// Fecha de hoy en hora local, formato AAAA-MM-DD.
// (toISOString usa UTC y por la noche en Colombia daría "mañana")
export const hoyISO = () => {
  const d = new Date()
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`
}

export const horaActual = () => {
  const d = new Date()
  return `${dos(d.getHours())}:${dos(d.getMinutes())}`
}

export const aMinutos = (hhmm) => {
  const [h, m] = hhmm.split(':').map(Number)
  return h * 60 + m
}

export const minutosEntre = (inicio, fin) => aMinutos(fin) - aMinutos(inicio)

export const formatoDuracion = (minutos) => {
  const h = Math.floor(minutos / 60)
  const m = minutos % 60
  if (h === 0) return `${m} min`
  return m === 0 ? `${h} h` : `${h} h ${m} min`
}

export const formatoCOP = (valor) =>
  new Intl.NumberFormat('es-CO', {
    style: 'currency',
    currency: 'COP',
    maximumFractionDigits: 0,
  }).format(valor || 0)

export const formatoFecha = (iso) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString('es-CO', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  })

// ---------- Placas (Colombia) ----------
// Se escribe en mayúsculas, sin espacios ni guiones, máximo 6 caracteres.
export const normalizarPlaca = (texto) =>
  texto.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6)

const PATRONES = {
  carro: {
    regex: /^[A-Z]{3}\d{3}$/,
    ayuda: 'Una placa de carro tiene 3 letras y 3 números (ej. ABC123)',
  },
  moto: {
    regex: /^[A-Z]{3}\d{2}[A-Z]$/,
    ayuda: 'Una placa de moto tiene 3 letras, 2 números y 1 letra (ej. ABC12D)',
  },
}

// Devuelve '' si la placa es válida, o el mensaje de ayuda si no
export function validarPlaca(placa, tipo) {
  const patron = PATRONES[tipo]
  return patron.regex.test(placa) ? '' : patron.ayuda
}

// ---------- Estado de un parqueadero según sus cupos ----------
export function estadoCupos(parqueadero) {
  const total = parqueadero.cupos.carro.total + parqueadero.cupos.moto.total
  const libres = parqueadero.cupos.carro.disponibles + parqueadero.cupos.moto.disponibles
  if (total === 0 || libres === 0) return { texto: 'Lleno', color: '#dc2626' }
  if (libres / total <= 0.25) return { texto: 'Pocos cupos', color: '#d97706' }
  return { texto: 'Disponible', color: '#16a34a' }
}

// ---------- Tipo de vehículo según la placa ----------
// ABC123 = carro, ABC12D = moto. Devuelve null si la placa está incompleta o no es válida.
export function tipoPorPlaca(placa) {
  if (PATRONES.carro.regex.test(placa)) return 'carro'
  if (PATRONES.moto.regex.test(placa)) return 'moto'
  return null
}

// ---------- IVA y cobros ----------
export const IVA_PORCENTAJE = 19
export const calcularIva = (subtotal) => Math.round((Math.max(0, subtotal) * IVA_PORCENTAJE) / 100)
export const conIva = (subtotal) => subtotal + calcularIva(subtotal)

export const CARGO_RESERVA = 2000 // subtotal
export const IVA_RESERVA = calcularIva(CARGO_RESERVA) // 380
export const TOTAL_RESERVA = CARGO_RESERVA + IVA_RESERVA // 2.380 COP, lo que cobra Mercado Pago

// Al sacar el vehículo:
//   Subtotal = min(minutos × tarifa por minuto, tarifa plena)
//   IVA      = Subtotal × 19%
//   Total    = Subtotal + IVA
// (El valor real lo calcula el servidor; esto es solo para mostrar un aproximado)
export function liquidar(minutos, tarifaMinuto, tarifaPlena) {
  const porMinutos = Math.max(0, minutos) * tarifaMinuto
  const aplicaTope = tarifaPlena > 0 && porMinutos > tarifaPlena
  const subtotal = aplicaTope ? tarifaPlena : porMinutos
  const iva = calcularIva(subtotal)
  return { porMinutos, aplicaTope, subtotal, iva, total: subtotal + iva }
}

// Tarifa de un parqueadero para un tipo de vehículo.
// Formato nuevo: tarifas.carro = { minuto, plena, minuto_con_iva, plena_con_iva }.
// Formato anterior: tarifas.carro = 5000 (por hora).
export function tarifaDe(parqueadero, tipo) {
  const t = parqueadero?.tarifas?.[tipo]
  if (t && typeof t === 'object') {
    return {
      minuto: t.minuto,
      plena: t.plena,
      minutoConIva: t.minuto_con_iva ?? conIva(t.minuto || 0),
      plenaConIva: t.plena_con_iva ?? conIva(t.plena || 0),
    }
  }
  return { hora: t }
}

export function textoTarifa(t) {
  if (t?.minuto != null) {
    return `${formatoCOP(t.minuto)}/min + IVA (${formatoCOP(t.minutoConIva)}) · tarifa plena ${formatoCOP(t.plena)} + IVA (${formatoCOP(t.plenaConIva)})`
  }
  if (t?.hora != null) return `${formatoCOP(t.hora)} por hora`
  return 'Tarifa no disponible'
}

export const formatoTiempo = (minutos) => formatoDuracion(Math.max(0, Math.round(minutos)))

// ---------- Estado que ve el cliente en sus reservas ----------
// El backend manda `estado`: sin_confirmar | confirmada | en_parqueadero | finalizada | no_llego | cancelada | vencida
// y `pagada` (true/false). `vencida` = no se pagó a tiempo.
const ESTADOS = {
  pendiente_pago: { texto: 'Pendiente de pago', clase: 'bg-yellow-100 text-yellow-800' },
  proxima: { texto: 'Pagada · esperando llegada', clase: 'bg-green-100 text-green-700' },
  en_parqueadero: { texto: 'En el parqueadero', clase: 'bg-blue-100 text-blue-700' },
  finalizada: { texto: 'Finalizada', clase: 'bg-gray-100 text-gray-600' },
  no_llego: { texto: 'No llegó', clase: 'bg-red-100 text-red-700' },
  cancelada: { texto: 'Cancelada', clase: 'bg-gray-100 text-gray-600' },
  vencida: { texto: 'Reserva vencida', clase: 'bg-red-100 text-red-700' },
}

// ¿Ya pasó el tiempo para pagar? (el backend manda `vence_pago` en hora de Colombia)
const pagoVencido = (r) => Boolean(r.vence_pago) && new Date(r.vence_pago) <= new Date()

function idEstado(r) {
  if (r.vencida || r.estado === 'vencida') return 'vencida'
  if (['cancelada', 'no_llego', 'finalizada', 'en_parqueadero'].includes(r.estado)) return r.estado
  if (!r.pagada && pagoVencido(r)) return 'vencida'
  if (!r.pagada) return 'pendiente_pago'
  // Reservas antiguas (tenían hora de salida): se deduce por la hora
  if (r.hora_fin && new Date(`${r.fecha}T${r.hora_fin}`) <= new Date()) return 'finalizada'
  return 'proxima'
}

export function estadoVisible(r) {
  const id = idEstado(r)
  return { id, ...ESTADOS[id] }
}

// Hora límite para pagar una reserva pendiente, ej. "17:39"
export function horaLimitePago(r) {
  if (!r.vence_pago || r.pagada) return null
  const d = new Date(r.vence_pago)
  return Number.isNaN(d.getTime()) ? null : `${dos(d.getHours())}:${dos(d.getMinutes())}`
}