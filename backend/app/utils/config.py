import os

from dotenv import load_dotenv

load_dotenv()


def _entero(nombre, defecto):
    try:
        return int(os.getenv(nombre, defecto))
    except (TypeError, ValueError):
        return defecto


# Pago previo para asegurar el cupo (COP)
CARGO_RESERVA = _entero("CARGO_RESERVA", 2000)
# Minutos que la reserva retiene el cupo desde la hora de llegada
MINUTOS_RETENCION = _entero("MINUTOS_RETENCION", 60)
# El operador puede registrar el ingreso desde X minutos antes de la hora de llegada
MINUTOS_ANTES_INGRESO = _entero("MINUTOS_ANTES_INGRESO", 15)
# Puntos de fidelidad que se descuentan por no llegar
PUNTOS_NO_SHOW = _entero("PUNTOS_NO_SHOW", 20)
# Minutos que tiene el cliente para pagar antes de que la reserva sin pagar se libere
MINUTOS_PAGO = _entero("MINUTOS_PAGO", 15)
# Al liquidar la salida: descontar los $2.000 pagados al reservar (por defecto NO)
ABONAR_RESERVA = os.getenv("ABONAR_RESERVA", "false").strip().lower() in ("1", "true", "si", "sí")
# Un vehiculo que ya esta dentro se considera ocupando el espacio para reservas que
# empiezan dentro de las proximas X horas
VENTANA_OCUPACION_MIN = _entero("VENTANA_OCUPACION_MIN", 240)
# Suscripcion mensual de los administradores
VALOR_SUSCRIPCION = _entero("VALOR_SUSCRIPCION", 100000)
DIAS_SUSCRIPCION = _entero("DIAS_SUSCRIPCION", 30)

# Reservas que ya se pagaron (con o sin ingreso, o que ya terminaron)
ESTADOS_PAGADAS = ("confirmada", "en_parqueadero", "finalizada", "no_llego")