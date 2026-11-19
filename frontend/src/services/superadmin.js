import { llamar, enviar } from './http'

export const obtenerUsuarios = () => llamar('/superadmin/usuarios', {}, 'No se pudieron cargar los usuarios')
export const crearAdmin = (d) => enviar('/superadmin/usuarios', 'POST', d, 'No se pudo crear el administrador')
export const cambiarEstadoUsuario = (id, activo) => enviar(`/superadmin/usuarios/${id}`, 'PATCH', { activo }, 'No se pudo actualizar la cuenta')
export const eliminarUsuario = (id) => enviar(`/superadmin/usuarios/${id}`, 'DELETE', undefined, 'No se pudo eliminar la cuenta')
export const obtenerClientes = () => llamar('/superadmin/clientes', {}, 'No se pudieron cargar los clientes')
export const obtenerPagos = () => llamar('/superadmin/pagos', {}, 'No se pudieron cargar los pagos')
export const obtenerMetricasGlobales = (dias) => llamar(`/superadmin/metricas?dias=${dias}`, {}, 'No se pudieron cargar las métricas')