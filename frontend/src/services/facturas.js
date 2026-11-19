import { descargar } from './http'

export const descargarFactura = (idReserva) =>
  descargar(`/reservas/${idReserva}/factura`, `factura-reserva-${idReserva}.pdf`, 'No se pudo descargar la factura')