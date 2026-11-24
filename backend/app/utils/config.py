#config.py: Configuracion de variables, valores predeterminados
import os

from dotenv import load_dotenv

load_dotenv()

#Recibir variable de entorno y devolverla en entero
def _entero(nombre, defecto):
    try:
        return int(os.getenv(nombre, defecto)) #Si encuentra la variable la devuelve
    except (TypeError, ValueError):
        return defecto #Si no se converte a entero devolvemos valor determinado


# El cargo inicial por reserva 2.000 COP
CARGO_RESERVA = _entero("CARGO_RESERVA", 2000)
# Minutos que se mantiene reservado el espacio
MINUTOS_RETENCION = _entero("MINUTOS_RETENCION", 60)
# Cuantos minutos antes de la reserva el cliente puede entrar
MINUTOS_ANTES_INGRESO = _entero("MINUTOS_ANTES_INGRESO", 15)
# Puntos de fidelidad restados por no llegar
PUNTOS_NO_SHOW = _entero("PUNTOS_NO_SHOW", 20)
# Tiempo que tiene cliente para pagar la reserva si no paga el sistema libera el espacio
MINUTOS_PAGO = _entero("MINUTOS_PAGO", 15)
# Si al pagar la reserva los 2.000 se restan del cobro final (NO)
ABONAR_RESERVA = os.getenv("ABONAR_RESERVA", "false").strip().lower() in ("true")
# Cuantos minutos un vehiculo en el parqueadero se considera ocupando futuras reservas (evitamos reservar un espacio ocupado)
VENTANA_OCUPACION_MIN = _entero("VENTANA_OCUPACION_MIN", 240)
# Suscripcion mensual de los administradores y dias de suscripcion
VALOR_SUSCRIPCION = _entero("VALOR_SUSCRIPCION", 50000)
DIAS_SUSCRIPCION = _entero("DIAS_SUSCRIPCION", 30)

# Estados de las reservas
ESTADOS_PAGADAS = ("confirmada", "en_parqueadero", "finalizada", "no_llego")