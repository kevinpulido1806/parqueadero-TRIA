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

// Se cobra por hora; una fracción de hora cuenta como hora completa
export const calcularCosto = (tarifaHora, inicio, fin) =>
  Math.ceil(minutosEntre(inicio, fin) / 60) * tarifaHora

export const formatoCOP = (valor) =>
  new Intl.NumberFormat('es-CO', {
    style: 'currency',
    currency: 'COP',
    maximumFractionDigits: 0,
  }).format(valor)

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
  if (libres === 0) return { texto: 'Lleno', color: '#dc2626' }
  if (libres / total <= 0.25) return { texto: 'Pocos cupos', color: '#d97706' }
  return { texto: 'Disponible', color: '#16a34a' }
}

// ---------- Estado que ve el cliente en sus reservas, según la hora actual ----------
export function estadoVisible(r) {
  if (r.estado === 'cancelada') return { id: 'cancelada', texto: 'Cancelada', clase: 'bg-gray-100 text-gray-600' }
  const ahora = new Date()
  if (new Date(`${r.fecha}T${r.hora_fin}`) <= ahora) return { id: 'finalizada', texto: 'Finalizada', clase: 'bg-gray-100 text-gray-600' }
  if (new Date(`${r.fecha}T${r.hora_inicio}`) <= ahora) return { id: 'en_curso', texto: 'En curso', clase: 'bg-blue-100 text-blue-700' }
  return { id: 'proxima', texto: 'Próxima', clase: 'bg-green-100 text-green-700' }
}