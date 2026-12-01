import { useCallback, useEffect, useRef, useState } from 'react'
import { escucharPagoConfirmado } from '../services/parqueaderos'

const CADA_MS = 4000
const MAX_INTENTOS = 150 // ~10 minutos

// Ventana de espera mientras el cliente paga en la pestaña de Mercado Pago.
// pago = { id, initPoint, titulo? } · consultar() -> Promise<boolean> (true = ya está pagada)
// Sirve para la reserva del cliente (id = id de la reserva) y la suscripción del admin (id = 'suscripcion').
// onCerrar(pagado) se llama al terminar o cuando el cliente cierra la ventana.
export default function EsperaPago({ pago, consultar, onCerrar }) {
  const [estado, setEstado] = useState('esperando') // 'esperando' | 'pagado' | 'tiempo'
  const [verificando, setVerificando] = useState(false)
  const [detalle, setDetalle] = useState('')
  const intentos = useRef(0)
  const activo = useRef(true)

  const verificar = useCallback(async () => {
    setVerificando(true)
    try {
      if (await consultar()) {
        if (activo.current) { setEstado('pagado'); setDetalle('') }
        return true
      }
      if (activo.current) setDetalle('')
    } catch (err) {
      // Se muestra el motivo real (antes se ocultaba y el cliente no sabía por qué no se confirmaba)
      if (activo.current) setDetalle(err.message || 'No se pudo consultar el pago')
    } finally {
      if (activo.current) setVerificando(false)
    }
    return false
  }, [consultar])

  useEffect(() => {
    activo.current = true
    const temporizador = setInterval(async () => {
      intentos.current += 1
      if (intentos.current > MAX_INTENTOS) {
        clearInterval(temporizador)
        if (activo.current) setEstado('tiempo')
        return
      }
      if (await verificar()) clearInterval(temporizador)
    }, CADA_MS)
    // Al volver de la pestaña de pago se verifica de inmediato
    const alVolver = () => verificar()
    window.addEventListener('focus', alVolver)
    // La pestaña de Mercado Pago avisa apenas confirma el pago
    const dejarDeEscuchar = escucharPagoConfirmado((m) => {
      if (!pago?.id || String(m?.idReserva) === String(pago.id)) verificar()
    })
    return () => {
      activo.current = false
      clearInterval(temporizador)
      window.removeEventListener('focus', alVolver)
      dejarDeEscuchar()
    }
  }, [verificar, pago])

  return (
    <div className="fixed inset-0 z-[2000] bg-black/50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
      <div className="bg-white rounded-2xl p-8 max-w-md w-full text-center space-y-4 shadow-xl">
        {estado === 'pagado' ? (
          <>
            <p className="text-5xl">✅</p>
            <h2 className="text-xl font-bold text-green-700">¡Pago confirmado!</h2>
            <p className="text-gray-600">
              {pago.textoPagado || 'Tu reserva quedó asegurada. Te enviamos la factura al correo.'}
            </p>
            <button onClick={() => onCerrar(true)} className="w-full bg-blue-700 text-white p-3 rounded-lg font-medium hover:bg-blue-800">
              Continuar
            </button>
          </>
        ) : (
          <>
            {estado === 'esperando' && (
              <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-blue-200 border-t-blue-700" aria-hidden="true" />
            )}
            <h2 className="text-xl font-bold text-gray-900">
              {estado === 'esperando' ? 'Esperando tu pago…' : 'Aún no vemos tu pago'}
            </h2>
            <p className="text-gray-600 text-sm">
              {estado === 'esperando'
                ? 'Completa el pago en la pestaña de Mercado Pago. Esta pantalla se actualiza sola cuando lo confirmemos.'
                : 'Si ya pagaste, puede tardar unos minutos. Tu reserva se confirmará sola; también puedes pagarla desde «Mis reservas».'}
            </p>
            {detalle && <p className="text-amber-800 text-sm bg-amber-50 p-3 rounded-lg">{detalle}</p>}
            <a
              href={pago.initPoint}
              target="_blank"
              rel="noopener noreferrer"
              className="block w-full border border-blue-700 text-blue-700 p-3 rounded-lg font-medium hover:bg-blue-50"
            >
              Abrir la pestaña de pago otra vez
            </a>
            <button
              onClick={verificar}
              disabled={verificando}
              className="w-full bg-blue-700 text-white p-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50"
            >
              {verificando ? 'Verificando…' : 'Ya pagué, verificar ahora'}
            </button>
            <button onClick={() => onCerrar(false)} className="text-sm text-gray-500 hover:underline">
              Cerrar y seguir en TRIA
            </button>
          </>
        )}
      </div>
    </div>
  )
}