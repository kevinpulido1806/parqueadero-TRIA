import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import Navbar from '../components/Navbar'
import { avisarPagoConfirmado, verificarPago } from '../services/parqueaderos'
import { descargarFactura, enviarFacturaCorreo } from '../services/facturas'

const REINTENTOS = 12   // ~1 minuto: a veces Mercado Pago tarda unos segundos en reflejar el pago
const ESPERA_MS = 5000

// Mercado Pago abre en una PESTAÑA NUEVA y al terminar la devuelve a esta pantalla.
// Cuando se confirma el pago, se le avisa a la pestaña original de TRIA (que sigue abierta esperando).
export default function PagoResultado() {
  const [params] = useSearchParams()
  const estado = params.get('status') || params.get('collection_status')
  const idReserva = params.get('external_reference')
  const idPago = params.get('payment_id') || params.get('collection_id')

  const [confirmado, setConfirmado] = useState(false)
  const [verificando, setVerificando] = useState(false)
  const [errorVerificar, setErrorVerificar] = useState('')
  const [motivo, setMotivo] = useState('')
  const [accion, setAccion] = useState('')      // 'descargar' | 'correo' mientras trabaja
  const [mensaje, setMensaje] = useState('')    // resultado de descargar / enviar
  const [errorAccion, setErrorAccion] = useState('')
  const confirmadoRef = useRef(false)

  // Devuelve true si la reserva ya quedó pagada
  const verificar = useCallback(async () => {
    if (!idReserva) return false
    setVerificando(true)
    setErrorVerificar('')
    try {
      const r = await verificarPago(idReserva, idPago)
      const pagada = Boolean(r.pagada)
      confirmadoRef.current = pagada
      setConfirmado(pagada)
      if (pagada) avisarPagoConfirmado(idReserva)
      setMotivo(pagada ? '' : r.motivo || '')
      return pagada
    } catch (err) {
      setErrorVerificar(err.message)
      return false
    } finally {
      setVerificando(false)
    }
  }, [idReserva, idPago])

  // Al volver de Mercado Pago se verifica solo, y se reintenta unos segundos si todavía no aparece
  useEffect(() => {
    if (!idReserva || !['approved', 'pending', 'in_process'].includes(estado)) return undefined
    let activo = true
    let temporizador
    let intentos = 0
    const ciclo = async () => {
      const pagada = await verificar()
      if (!activo || pagada || confirmadoRef.current) return
      intentos += 1
      if (intentos < REINTENTOS) temporizador = setTimeout(ciclo, ESPERA_MS)
    }
    ciclo()
    return () => { activo = false; clearTimeout(temporizador) }
  }, [estado, idReserva, verificar])

  const descargar = async () => {
    setAccion('descargar'); setMensaje(''); setErrorAccion('')
    try {
      await descargarFactura(idReserva)
    } catch (err) {
      setErrorAccion(err.message)
    } finally {
      setAccion('')
    }
  }

  const mandarCorreo = async () => {
    setAccion('correo'); setMensaje(''); setErrorAccion('')
    try {
      const r = await enviarFacturaCorreo(idReserva)
      setMensaje(r.mensaje || 'Te enviamos la factura a tu correo')
    } catch (err) {
      setErrorAccion(err.message)
    } finally {
      setAccion('')
    }
  }

  let titulo = 'No pudimos confirmar tu pago'
  let detalle = 'Puedes intentarlo de nuevo desde "Mis reservas".'
  let color = 'text-red-700'

  if (!idReserva) {
    detalle = 'No recibimos el código de tu reserva desde Mercado Pago. Revisa "Mis reservas": si el pago se hizo, aparecerá confirmado.'
  } else if (confirmado) {
    titulo = '¡Pago confirmado!'
    detalle = 'Tu reserva quedó asegurada. Te enviamos la factura a tu correo; también puedes descargarla o reenviarla aquí.'
    color = 'text-green-700'
  } else if (estado === 'approved') {
    titulo = '¡Pago recibido!'
    detalle = verificando
      ? 'Estamos confirmando tu reserva...'
      : 'Estamos confirmando tu reserva. Si no aparece como pagada en unos segundos, pulsa «Verificar de nuevo».'
    color = 'text-green-700'
  } else if (estado === 'pending' || estado === 'in_process') {
    titulo = 'Tu pago está pendiente'
    detalle = 'Cuando Mercado Pago lo apruebe, tu reserva quedará confirmada automáticamente.'
    color = 'text-yellow-700'
  }

  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <main className="max-w-xl mx-auto p-6">
        <div className="bg-white p-8 rounded-xl shadow text-center space-y-4">
          <h1 className={`text-2xl font-bold ${color}`}>{titulo}</h1>
          <p className="text-gray-600">{detalle}</p>
          {motivo && !confirmado && (
            <p className="text-amber-800 text-sm bg-amber-50 p-3 rounded-lg">{motivo}</p>
          )}
          {errorVerificar && <p className="text-red-600 text-sm bg-red-50 p-3 rounded-lg">{errorVerificar}</p>}

          {!confirmado && idReserva && estado !== 'failure' && estado !== 'rejected' && (
            <button
              onClick={verificar}
              disabled={verificando}
              className="w-full border border-blue-700 text-blue-700 px-6 py-3 rounded-lg font-medium hover:bg-blue-50 disabled:opacity-50"
            >
              {verificando ? 'Verificando…' : 'Verificar de nuevo'}
            </button>
          )}

          {confirmado && (
            <div className="space-y-3">
              <button
                onClick={descargar}
                disabled={accion !== ''}
                className="w-full bg-blue-700 text-white px-6 py-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50"
              >
                {accion === 'descargar' ? 'Descargando...' : 'Descargar factura PDF'}
              </button>
              <button
                onClick={mandarCorreo}
                disabled={accion !== ''}
                className="w-full border border-blue-700 text-blue-700 px-6 py-3 rounded-lg font-medium hover:bg-blue-50 disabled:opacity-50"
              >
                {accion === 'correo' ? 'Enviando...' : 'Enviar factura a mi correo'}
              </button>
              {mensaje && <p className="text-green-700 text-sm bg-green-50 p-3 rounded-lg">{mensaje}</p>}
              {errorAccion && <p className="text-red-600 text-sm bg-red-50 p-3 rounded-lg">{errorAccion}</p>}
            </div>
          )}

          {confirmado && (
            <button
              onClick={() => window.close()}
              className="w-full border border-gray-300 text-gray-700 px-6 py-3 rounded-lg font-medium hover:bg-gray-50"
            >
              Cerrar esta pestaña y volver a TRIA
            </button>
          )}

          <Link
            to={confirmado ? '/app/historial' : '/app/mapa'}
            className="inline-block bg-blue-700 text-white px-6 py-3 rounded-lg font-medium hover:bg-blue-800"
          >
            {confirmado ? 'Ver mis reservas y facturas' : 'Volver al mapa y a mis reservas'}
          </Link>
        </div>
      </main>
    </div>
  )
}