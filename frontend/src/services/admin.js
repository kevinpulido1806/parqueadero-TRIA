import { llamar, enviar, descargar } from './http'

export const obtenerMisParqueaderos = () => llamar('/admin/parqueaderos', {}, 'No se pudieron cargar tus parqueaderos')
export const crearParqueadero = (d) => enviar('/admin/parqueaderos', 'POST', d, 'No se pudo crear el parqueadero')
export const actualizarParqueadero = (id, d) => enviar(`/admin/parqueaderos/${id}`, 'PUT', d, 'No se pudo guardar el parqueadero')

export const obtenerOperadores = () => llamar('/admin/operadores', {}, 'No se pudieron cargar los operadores')
export const crearOperador = (d) => enviar('/admin/operadores', 'POST', d, 'No se pudo crear el operador')
export const cambiarOperador = (id, d) => enviar(`/admin/operadores/${id}`, 'PATCH', d, 'No se pudo actualizar el operador')

export const obtenerMetricasAdmin = (dias, idParqueadero) =>
  llamar(
    `/admin/metricas?dias=${dias}${idParqueadero ? `&id_parqueadero=${idParqueadero}` : ''}`,
    {},
    'No se pudieron cargar las métricas',
  )
  
export const descargarReporteAdmin = (dias, idParqueadero) =>
  descargar(
    `/admin/reporte-pdf?dias=${dias}${idParqueadero ? `&id_parqueadero=${idParqueadero}` : ''}`,
    `reporte-tria-${dias}-dias.pdf`,
    'No se pudo generar el reporte',
  )