import { llamar, enviar, descargar } from './http'

export const obtenerUsuarios = () => llamar('/superadmin/usuarios', {}, 'No se pudieron cargar los usuarios')
export const crearAdmin = (d) => enviar('/superadmin/usuarios', 'POST', d, 'No se pudo crear el administrador')
export const cambiarEstadoUsuario = (id, activo) => enviar(`/superadmin/usuarios/${id}`, 'PATCH', { activo }, 'No se pudo actualizar la cuenta')
export const eliminarUsuario = (id) => enviar(`/superadmin/usuarios/${id}`, 'DELETE', undefined, 'No se pudo eliminar la cuenta')
export const obtenerClientes = () => llamar('/superadmin/clientes', {}, 'No se pudieron cargar los clientes')
export const obtenerPagos = () => llamar('/superadmin/pagos', {}, 'No se pudieron cargar los pagos')

// Administradores y suscripción mensual
export const obtenerAdministradores = () => llamar('/superadmin/administradores', {}, 'No se pudieron cargar los administradores')
export const cambiarValorSuscripcion = (id, valorMensual) =>
  enviar(`/superadmin/administradores/${id}/suscripcion`, 'PATCH', { valor_mensual: valorMensual }, 'No se pudo cambiar el valor mensual')

export const obtenerMetricasGlobales = (dias) => llamar(`/superadmin/metricas?dias=${dias}`, {}, 'No se pudieron cargar las métricas')
export const descargarReporteGlobal = (dias) =>
  descargar(`/superadmin/reporte-pdf?dias=${dias}`, `reporte-global-tria-${dias}-dias.pdf`, 'No se pudo generar el reporte')
// Pago manual de la mensualidad (transferencia): registra base + IVA y reactiva si estaba en mora
export const registrarPagoAdmin = (id) =>
  enviar(`/superadmin/administradores/${id}/registrar-pago`, 'POST', undefined, 'No se pudo registrar el pago')