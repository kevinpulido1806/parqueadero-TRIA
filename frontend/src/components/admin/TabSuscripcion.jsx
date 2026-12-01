import { useCallback, useEffect, useRef, useState } from 'react'
import Avisos from '../Avisos'
import EsperaPago from '../EsperaPago'
import { crearPagoSuscripcion, verificarPagoSuscripcion } from '../../services/admin'
import { abrirVentanaPago, avisarPagoConfirmado } from '../../services/parqueaderos'
import { formatoCOP } from '../../utils/reservas'

const ESTADOS = {
  al_dia: { texto: 'Al día', clase: 'bg-green-100 text-green-700' },
  en_mora: { texto: 'En mora: cuenta y parqueaderos desactivados', clase: 'bg-red-100 text-red-700' },
  sin_pago: { texto: 'Sin pagos registrados', clase: 'bg-yellow-100 text-yellow-800' },
}

const fecha = (iso) => (iso ? iso.replace('T', ' ') : '-')

// CU-20: el administrador paga su mensualidad (base + IVA 19%) con Checkout Pro en una pestaña nueva.
// `volviendoDePago` = esta pestaña es la que abrió Mercado Pago al terminar (?suscripcion=resultado).
export default function TabSuscripcion({ suscripcion, onActualizada, volviendoDePago = false, idPago = null }) {
  const [pagoEnCurso, setPagoEnCurso] = useState(null)
  const [preparando, setPreparando] = useState(false)
  const [verificando, setVerificando] = useState(false)
  const [aviso, setAviso] = useState('')
  const [error, setError] = useState('')
  const yaVerifico = useRef(false)

  const verificar = useCallback(async () => {
    const r = await verificarPagoSuscripcion(idPago)
    if (r.suscripcion) onActualizada(r.suscripcion)
    if (r.pagada) avisarPagoConfirmado('suscripcion')
    return r
  }, [idPago, onActualizada])

  // Pestaña de retorno de Mercado Pago: se verifica sola
  useEffect(() => {
    if (!volviendoDePago || yaVerifico.current) return
    yaVerifico.current = true
    setVerificando(true)
    verificar()
      .then((r) => (r.pagada
        ? setAviso('¡Pago confirmado! Tu suscripción quedó al día. Ya puedes cerrar esta pestaña.')
        : setError(r.motivo || 'Todavía no vemos el pago. Si ya pagaste, espera un momento y verifica de nuevo.')))
      .catch((err) => setError(err.message))
      .finally(() => setVerificando(false))
  }, [volviendoDePago, verificar])

  const pagar = async () => {
    setError('')
    setAviso('')
    const ventana = abrirVentanaPago() // en el clic, para que el navegador no la bloquee
    setPreparando(true)
    try {
      const { init_point: initPoint } = await crearPagoSuscripcion()
      if (ventana && !ventana.closed) ventana.location.href = initPoint
      else window.open(initPoint, '_blank', 'noopener')
      setPagoEnCurso({
        id: 'suscripcion',
        initPoint,
        textoPagado: 'Tu suscripción quedó al día y tu cuenta está activa.',
      })
    } catch (err) {
      ventana?.close()
      setError(err.message)
    } finally {
      setPreparando(false)
    }
  }

  const consultar = useCallback(async () => Boolean((await verificar()).pagada), [verificar])

  const cerrarEspera = (pagado) => {
    setPagoEnCurso(null)
    if (pagado) setAviso('¡Pago confirmado! Tu suscripción quedó al día.')
  }

  const verificarAhora = async () => {
    setVerificando(true)
    setError('')
    try {
      const r = await verificar()
      if (r.pagada) setAviso('¡Pago confirmado! Tu suscripción quedó al día.')
      else setError(r.motivo || 'Todavía no vemos el pago')
    } catch (err) {
      setError(err.message)
    } finally {
      setVerificando(false)
    }
  }

  if (!suscripcion) return <p className="text-gray-500">Cargando suscripción...</p>
  const estado = ESTADOS[suscripcion.estado] || ESTADOS.sin_pago

  return (
    <div className="space-y-6">
      <Avisos aviso={aviso} error={error} onCerrar={() => { setAviso(''); setError('') }} />

      <section className="bg-white p-6 rounded-xl shadow space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold">Mi suscripción mensual</h2>
          <span className={`text-sm px-3 py-1 rounded-full ${estado.clase}`}>{estado.texto}</span>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div className="bg-gray-50 p-4 rounded-lg">
            <p className="text-sm text-gray-500">Vence</p>
            <p className="text-lg font-bold">{fecha(suscripcion.vence)}</p>
            {!suscripcion.en_mora && suscripcion.vence && (
              <p className="text-xs text-gray-500">Quedan {suscripcion.dias_restantes} día(s)</p>
            )}
          </div>
          <div className="bg-gray-50 p-4 rounded-lg">
            <p className="text-sm text-gray-500">Último pago</p>
            <p className="text-lg font-bold">{fecha(suscripcion.ultimo_pago)}</p>
          </div>
          <div className="bg-blue-50 p-4 rounded-lg">
            <p className="text-sm text-blue-800">Valor del mes ({suscripcion.dias_por_pago} días)</p>
            <p className="text-xs text-blue-800">
              {formatoCOP(suscripcion.valor_mensual)} + IVA {suscripcion.iva_porcentaje}% {formatoCOP(suscripcion.iva)}
            </p>
            <p className="text-2xl font-bold text-blue-700">{formatoCOP(suscripcion.total)}</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-3">
          <button onClick={pagar} disabled={preparando}
            className="bg-blue-700 text-white px-6 py-3 rounded-lg font-medium hover:bg-blue-800 disabled:opacity-50">
            {preparando ? 'Preparando pago...' : `Pagar mensualidad ${formatoCOP(suscripcion.total)}`}
          </button>
          <button onClick={verificarAhora} disabled={verificando}
            className="border border-blue-700 text-blue-700 px-6 py-3 rounded-lg font-medium hover:bg-blue-50 disabled:opacity-50">
            {verificando ? 'Verificando...' : 'Ya pagué, verificar'}
          </button>
          {volviendoDePago && (
            <button onClick={() => window.close()}
              className="border border-gray-300 text-gray-700 px-6 py-3 rounded-lg font-medium hover:bg-gray-50">
              Cerrar esta pestaña
            </button>
          )}
        </div>
        <p className="text-xs text-gray-500">
          Mercado Pago se abre en una pestaña nueva. Si pagas estando al día, el mes se suma a tu fecha de vencimiento.
        </p>
      </section>

      <section className="bg-white p-6 rounded-xl shadow">
        <h2 className="text-xl font-bold mb-4">Historial de pagos</h2>
        {suscripcion.historial.length === 0 ? (
          <p className="text-gray-500">Aún no hay pagos.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-gray-500 border-b">
                <tr><th className="py-2 pr-4">Fecha</th><th className="pr-4">Subtotal</th><th className="pr-4">IVA</th><th className="pr-4">Total</th><th>Método</th></tr>
              </thead>
              <tbody className="divide-y">
                {suscripcion.historial.map((p, i) => (
                  <tr key={`${p.fecha}-${i}`}>
                    <td className="py-3 pr-4 whitespace-nowrap">{fecha(p.fecha)}</td>
                    <td className="pr-4">{formatoCOP(p.subtotal)}</td>
                    <td className="pr-4">{formatoCOP(p.iva)}</td>
                    <td className="pr-4 font-medium">{formatoCOP(p.total)}</td>
                    <td className="capitalize">{p.metodo || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {pagoEnCurso && <EsperaPago pago={pagoEnCurso} consultar={consultar} onCerrar={cerrarEspera} />}
    </div>
  )
}