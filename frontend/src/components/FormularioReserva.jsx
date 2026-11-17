import { useState } from 'react'
import { campo, boton } from './estilos'
import { crearReserva, iniciarPago } from '../services/parqueaderos'
import {
  hoyISO, horaActual, minutosEntre, formatoDuracion, calcularCosto, formatoCOP,
  normalizarPlaca, validarPlaca,
} from '../utils/reservas'

const MIN_MINUTOS = 30
const MAX_MINUTOS = 12 * 60

export default function FormularioReserva({ parqueadero, usuario, onCancelar, onReservado }) {
  const [form, setForm] = useState({
    tipo_vehiculo: 'carro',
    placa: '',
    fecha: hoyISO(),
    hora_inicio: '',
    hora_fin: '',
  })
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)

  const actualizar = (nombre, valor) => setForm((f) => ({ ...f, [nombre]: valor }))

  const cupos = parqueadero.cupos[form.tipo_vehiculo]
  const tarifa = parqueadero.tarifas[form.tipo_vehiculo]
  const minutos = form.hora_inicio && form.hora_fin ? minutosEntre(form.hora_inicio, form.hora_fin) : 0
  const costo = minutos > 0 ? calcularCosto(tarifa, form.hora_inicio, form.hora_fin) : 0

  // Devuelve el primer problema que encuentre, o '' si todo está bien
  const validar = () => {
    const problemaPlaca = validarPlaca(form.placa, form.tipo_vehiculo)
    if (problemaPlaca) return problemaPlaca
    if (cupos.disponibles === 0) return `No hay cupos de ${form.tipo_vehiculo} en este parqueadero`
    if (!form.fecha || form.fecha < hoyISO()) return 'Elige una fecha válida (hoy o después)'
    if (!form.hora_inicio || !form.hora_fin) return 'Elige la hora de llegada y la de salida'
    if (minutos <= 0) return 'La hora de salida debe ser después de la hora de llegada'
    if (minutos < MIN_MINUTOS) return 'La reserva mínima es de 30 minutos'
    if (minutos > MAX_MINUTOS) return 'La reserva máxima es de 12 horas'
    if (form.fecha === hoyISO() && form.hora_inicio < horaActual()) return 'La hora de llegada ya pasó'
    if (form.hora_inicio < parqueadero.apertura || form.hora_fin > parqueadero.cierre) {
      return `Este parqueadero atiende de ${parqueadero.apertura} a ${parqueadero.cierre}`
    }
    return ''
  }

  const enviar = async (e) => {
    e.preventDefault()
    const problema = validar()
    if (problema) return setError(problema)

    setError('')
    setCargando(true)
    try {
      const reserva = await crearReserva({
        id_usuario: usuario?.id_usuario,
        id_parqueadero: parqueadero.id,
        tipo_vehiculo: form.tipo_vehiculo,
        placa: form.placa,
        fecha: form.fecha,
        hora_inicio: form.hora_inicio,
        hora_fin: form.hora_fin,
      })
      try {
        await iniciarPago(reserva.id) // redirige a Mercado Pago
      } catch {
        onReservado(reserva) // quedó reservada; puede pagar desde "Mis reservas"
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }

  return (
    <form onSubmit={enviar} className="bg-white p-6 rounded-xl shadow space-y-4">
      <div>
        <h2 className="text-xl font-bold text-gray-900">Reservar en {parqueadero.nombre}</h2>
        <p className="text-sm text-gray-500">
          Horario del parqueadero: {parqueadero.apertura} a {parqueadero.cierre}
        </p>
      </div>

      <div>
        <p className="text-sm font-medium text-gray-700 mb-2">Tipo de vehículo</p>
        <div className="grid grid-cols-2 gap-3">
          {['carro', 'moto'].map((t) => (
            <button
              type="button"
              key={t}
              onClick={() => actualizar('tipo_vehiculo', t)}
              className={`p-3 rounded-lg border font-medium ${
                form.tipo_vehiculo === t
                  ? 'border-blue-700 bg-blue-50 text-blue-700'
                  : 'border-gray-300 text-gray-600'
              }`}
            >
              {t === 'carro' ? '🚗 Carro' : '🏍️ Moto'}
            </button>
          ))}
        </div>
        <p className="text-xs text-gray-500 mt-2">
          Cupos libres de {form.tipo_vehiculo}: {cupos.disponibles} de {cupos.total}
        </p>
      </div>

      <div>
        <label className="text-sm font-medium text-gray-700" htmlFor="placa">Placa</label>
        <input
          id="placa"
          className={`${campo} mt-1 text-center text-xl tracking-widest uppercase`}
          placeholder={form.tipo_vehiculo === 'carro' ? 'ABC123' : 'ABC12D'}
          maxLength={6}
          value={form.placa}
          onChange={(e) => actualizar('placa', normalizarPlaca(e.target.value))}
          required
        />
      </div>

      <div>
        <label className="text-sm font-medium text-gray-700" htmlFor="fecha">Fecha</label>
        <input
          id="fecha"
          type="date"
          className={`${campo} mt-1`}
          min={hoyISO()}
          value={form.fecha}
          onChange={(e) => actualizar('fecha', e.target.value)}
          required
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="text-sm font-medium text-gray-700" htmlFor="llegada">Llegada</label>
          <input
            id="llegada"
            type="time"
            step="900"
            className={`${campo} mt-1`}
            value={form.hora_inicio}
            onChange={(e) => actualizar('hora_inicio', e.target.value)}
            required
          />
        </div>
        <div>
          <label className="text-sm font-medium text-gray-700" htmlFor="salida">Salida</label>
          <input
            id="salida"
            type="time"
            step="900"
            className={`${campo} mt-1`}
            value={form.hora_fin}
            onChange={(e) => actualizar('hora_fin', e.target.value)}
            required
          />
        </div>
      </div>

      <div className="bg-gray-50 rounded-lg p-4 text-sm space-y-1">
        <div className="flex justify-between">
          <span className="text-gray-500">Duración</span>
          <span className="font-medium">{minutos > 0 ? formatoDuracion(minutos) : '—'}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-500">Tarifa por hora</span>
          <span className="font-medium">{formatoCOP(tarifa)}</span>
        </div>
        <div className="flex justify-between text-base">
          <span className="text-gray-700">Total estimado</span>
          <span className="font-bold text-blue-700">{minutos > 0 ? formatoCOP(costo) : '—'}</span>
        </div>
        <p className="text-xs text-gray-400 pt-1">
          Es un cálculo estimado: el valor final lo liquida el sistema al salir.
        </p>
      </div>

      {error && <p className="text-red-600 text-sm bg-red-50 p-3 rounded-lg">{error}</p>}

      <button className={boton} disabled={cargando}>
        {cargando ? 'Procesando...' : 'Reservar y pagar'}
      </button>
      <button type="button" onClick={onCancelar} className="w-full text-sm text-gray-500">
        Volver al parqueadero
      </button>
    </form>
  )
}