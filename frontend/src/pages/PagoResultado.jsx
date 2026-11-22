import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import Navbar from '../components/Navbar'
import { verificarPago } from '../services/parqueaderos'

export default function PagoResultado() {
  const [params] = useSearchParams()
  const estado = params.get('status') || params.get('collection_status')
  const idReserva = params.get('external_reference')
  const idPago = params.get('payment_id') || params.get('collection_id')

  const [confirmado, setConfirmado] = useState(false)
  const [verificando, setVerificando] = useState(false)
  const [errorVerificar, setErrorVerificar] = useState('')

  const verificar = useCallback(async () => {
    if (!idReserva) return
    setVerificando(true)
    setErrorVerificar('')
    try {
      const r = await verificarPago(idReserva, idPago)
      setConfirmado(Boolean(r.pagada))
    } catch (err) {
      setErrorVerificar(err.message)
    } finally {
      setVerificando(false)
    }
  }, [idReserva, idPago])

  useEffect(() => {
    if (estado === 'approved' || estado === 'pending' || estado === 'in_process') verificar()
  }, [estado, verificar])

  let titulo = 'No pudimos confirmar tu pago'
  let detalle = 'Puedes intentarlo de nuevo desde "Mis reservas".'
  let color = 'text-red-700'

  if (confirmado) {
    titulo = '¡Pago confirmado!'
    detalle = 'Tu reserva quedó asegurada. Ya puedes descargar tu factura en "Mis reservas".'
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
          <Link
            to={confirmado ? '/app/historial' : '/app/mapa'}
            className="inline-block bg-blue-700 text-white px-6 py-3 rounded-lg font-medium hover:bg-blue-800"
          >
            {confirmado ? 'Ver mis reservas y factura' : 'Ir a mis reservas'}
          </Link>
        </div>
      </main>
    </div>
  )
}