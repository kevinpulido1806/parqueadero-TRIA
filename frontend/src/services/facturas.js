import { descargar, llamar } from './http'

export const descargarFactura = (idReserva) =>
  descargar(`/reservas/${idReserva}/factura`, `factura-reserva-${idReserva}.pdf`, 'No se pudo descargar la factura')

// El cliente se manda el recibo PDF a su propio correo
export const enviarFacturaCorreo = (idReserva) =>
  llamar(`/reservas/${idReserva}/factura/enviar`, { method: 'POST' }, 'No se pudo enviar la factura al correo')