import { llamar, enviar } from './http'

export const buscarReservas = (q = '') =>
  llamar(`/operador/reservas${q ? `?q=${encodeURIComponent(q)}` : ''}`, {}, 'No se pudieron cargar las reservas')

export const registrarIngreso = (id) => enviar(`/operador/reservas/${id}/ingreso`, 'POST', undefined, 'No se pudo registrar el ingreso')
export const registrarSalida = (id) => enviar(`/operador/reservas/${id}/salida`, 'POST', undefined, 'No se pudo registrar la salida')