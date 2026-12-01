import { descargar, llamar, enviar } from './http'

// Pestaña 1: reservas pagadas del día
export const buscarReservas = (q = '') =>
  llamar(`/operador/reservas${q ? `?q=${encodeURIComponent(q)}` : ''}`, {}, 'No se pudieron cargar las reservas')
export const registrarIngreso = (id) =>
  enviar(`/operador/reservas/${id}/ingreso`, 'POST', undefined, 'No se pudo registrar el ingreso')
export const marcarNoLlego = (id) =>
  enviar(`/operador/reservas/${id}/no-llego`, 'POST', undefined, 'No se pudo marcar la inasistencia')

// Pestaña 2: carro o moto sin reserva (día a día)
export const registrarIngresoOcasional = (placa, tipoVehiculo) =>
  enviar('/operador/ingresos-ocasionales', 'POST', { placa, tipo_vehiculo: tipoVehiculo }, 'No se pudo registrar el ingreso')

// Pestaña 3: vehículos que están dentro y salida con liquidación
export const obtenerVehiculosDentro = () =>
  llamar('/operador/vehiculos-dentro', {}, 'No se pudieron cargar los vehículos')
export const obtenerLiquidacion = (idRegistro) =>
  llamar(`/operador/vehiculos-dentro/${idRegistro}/liquidacion`, {}, 'No se pudo calcular el cobro')
export const registrarSalida = (idRegistro) =>
  enviar(`/operador/vehiculos-dentro/${idRegistro}/salida`, 'POST', undefined, 'No se pudo registrar la salida')

// CU-16: comprobante PDF de la salida (Subtotal + IVA 19% + Total, minutos y placa)
export const descargarReciboSalida = (idRegistro, placa = '') =>
  descargar(
    `/operador/salidas/${idRegistro}/recibo`,
    `recibo-salida-${placa || idRegistro}.pdf`,
    'No se pudo descargar el recibo',
  )