import { useState } from 'react'
import { campo, boton } from './estilos'
import { abrirVentanaPago, crearReserva } from '../services/parqueaderos'
import {
  hoyISO, horaActual, normalizarPlaca, tipoPorPlaca, tarifaDe, textoTarifa, formatoCOP, CARGO_RESERVA, IVA_RESERVA, IVA_PORCENTAJE, TOTAL_RESERVA,
} from '../utils/reservas'

export default function FormularioReserva({ parqueadero, usuario, onCancelar, onReservado }) {
  const [form, setForm] = useState({ placa: '', fecha: hoyISO(), hora_inicio: '' })
  const [error, setError] = useState('')
  const [placaRepetida, setPlacaRepetida] = useState('') // respuesta 409 del backend
  const [cargando, setCargando] = useState(false)

  const actualizar = (nombre, valor) => {
    setForm((f) => ({ ...f, [nombre]: valor }))
    setPlacaRepetida('')
  }

  // El tipo de vehículo se deduce de la placa: ABC123 = carro, ABC12D = moto
  const tipo = tipoPorPlaca(form.placa)
  const cupos = tipo ? parqueadero.cupos[tipo] : null

  // Devuelve el primer problema que encuentre, o '' si todo está bien
  const validar = () => {
    if (!tipo) return 'Escribe una placa válida: ABC123 (carro) o ABC12D (moto)'
    if (cupos.disponibles === 0) return `No hay cupos de ${tipo} en este parqueadero`
    if (!form.fecha || form.fecha < hoyISO()) return 'Elige una fecha válida (hoy o después)'
    if (!form.hora_inicio) return 'Elige la hora a la que llegarás'
    if (form.fecha === hoyISO() && form.hora_inicio < horaActual()) return 'La hora de llegada ya pasó'
    if (form.hora_inicio < parqueadero.apertura || form.hora_inicio >= parqueadero.cierre) {
      return `Este parqueadero atiende de ${parqueadero.apertura} a ${parqueadero.cierre}`
    }
    return ''
  }

  const enviar = async (e) => {
    e.preventDefault()
    const problema = validar()
    if (problema) return setError(problema)

    setError('')
    setPlacaRepetida('')
    setCargando(true)
    // La pestaña de Mercado Pago se abre YA (en el clic), si no el navegador la bloquea
    const ventana = abrirVentanaPago()
    try {
      const reserva = await crearReserva({
        id_usuario: usuario?.id_usuario,
        id_parqueadero: parqueadero.id,
        tipo_vehiculo: tipo,
        placa: form.placa,
        fecha: form.fecha,
        hora_inicio: form.hora_inicio,
      })
      onReservado(reserva, ventana) // el panel continúa con el pago en la pestaña nueva
    } catch (err) {
      ventana?.close()
      if (err.status === 409) setPlacaRepetida(form.placa)
      else setError(err.message)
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
        <label className="text-sm font-medium text-gray-700" htmlFor="placa">Placa</label>
        <input
          id="placa"
          className={`${campo} mt-1 text-center text-xl tracking-widest uppercase`}
          placeholder="ABC123"
          maxLength={6}
          value={form.placa}
          onChange={(e) => actualizar('placa', normalizarPlaca(e.target.value))}
          required
        />
        <p className="text-xs text-gray-500 mt-2">
          {tipo
            ? `${tipo === 'carro' ? '🚗 Carro' : '🏍️ Moto'} · cupos libres: ${cupos.disponibles} de ${cupos.total}`
            : 'Carro: ABC123 · Moto: ABC12D'}
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3">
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
        <div>
          <label className="text-sm font-medium text-gray-700" htmlFor="llegada">Hora de llegada</label>
          <input
            id="llegada"
            type="time"
            className={`${campo} mt-1`}
            value={form.hora_inicio}
            onChange={(e) => actualizar('hora_inicio', e.target.value)}
            required
          />
        </div>
      </div>

      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 text-sm text-blue-900 space-y-2">
        <p className="font-bold">💳 Pago previo de {formatoCOP(TOTAL_RESERVA)} (IVA incluido) para asegurar tu cupo</p>
        <p className="text-blue-800">
          Subtotal {formatoCOP(CARGO_RESERVA)} + IVA {IVA_PORCENTAJE}% {formatoCOP(IVA_RESERVA)} = <b>{formatoCOP(TOTAL_RESERVA)}</b>
        </p>
        <p>
          Mercado Pago se abre en una pestaña nueva: no sales de TRIA. Tu cupo queda protegido desde 15 minutos
          antes hasta 20 minutos después de tu hora de llegada. Si no llegas, este valor no se devuelve y se
          descuentan puntos de fidelidad.
        </p>
        <p className="text-blue-800">
          El parqueo se cobra al salir: {tipo ? textoTarifa(tarifaDe(parqueadero, tipo)) : 'por minuto, con un tope (tarifa plena), más IVA'}.
        </p>
      </div>

      {placaRepetida && (
        <div className="bg-amber-50 border border-amber-300 text-amber-900 text-sm p-4 rounded-lg space-y-1" role="alert">
          <p className="font-bold">La placa {placaRepetida} ya tiene una reserva</p>
          <p>
            Solo se permite una reserva activa por placa. Revisa «Mis reservas»: si quieres cambiarla,
            cancélala primero y vuelve a reservar.
          </p>
        </div>
      )}

      {error && <p className="text-red-600 text-sm bg-red-50 p-3 rounded-lg">{error}</p>}

      <button className={boton} disabled={cargando}>
        {cargando ? 'Procesando...' : `Reservar y pagar ${formatoCOP(TOTAL_RESERVA)}`}
      </button>
      <button type="button" onClick={onCancelar} className="w-full text-sm text-gray-500">
        Volver al parqueadero
      </button>
    </form>
  )
}