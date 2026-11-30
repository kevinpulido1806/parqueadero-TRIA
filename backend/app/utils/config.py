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


def _booleano(nombre, defecto=False):
    valor = os.getenv(nombre)
    if valor is None:
        return defecto
    return valor.strip().lower() in ("1", "true", "si", "yes")


# El cargo inicial por reserva 2.000 COP (subtotal, sin IVA)
CARGO_RESERVA = _entero("CARGO_RESERVA", 2000)
# IVA en Colombia: 19%. Se suma a la reserva, al cobro de salida y a la suscripcion
IVA_PORCENTAJE = _entero("IVA_PORCENTAJE", 19)


def calcular_iva(subtotal):
    """IVA en pesos enteros de un subtotal."""
    return int(round(int(subtotal) * IVA_PORCENTAJE / 100))


def desglose_iva(subtotal=None):
    """Devuelve (subtotal, iva, total) en pesos enteros. Sin argumento usa el cargo de reserva.
    Ej: desglose_iva() -> (2000, 380, 2380)"""
    base = CARGO_RESERVA if subtotal is None else int(subtotal)
    iva = calcular_iva(base)
    return base, iva, base + iva


def subtotal_desde_total(total):
    """Inverso de desglose_iva: dado el total con IVA devuelve (subtotal, iva, total)."""
    total = int(round(float(total)))
    base = int(round(total / (1 + IVA_PORCENTAJE / 100)))
    return base, total - base, total


# ---------------------------------------------------------------- ventana protegida
# El cupo de una reserva queda bloqueado desde 15 min ANTES de la hora de llegada
MINUTOS_ANTES_INGRESO = _entero("MINUTOS_ANTES_INGRESO", 15)
# ...y hasta 20 min DESPUES de la hora de llegada (tolerancia). Pasado ese tiempo es No-Show
MINUTOS_RETENCION = _entero("MINUTOS_RETENCION", 20)
# Puntos de fidelidad restados por no llegar
PUNTOS_NO_SHOW = _entero("PUNTOS_NO_SHOW", 20)
# Puntos de fidelidad que gana el cliente cada vez que usa su reserva (ingresa y sale)
PUNTOS_POR_RESERVA = _entero("PUNTOS_POR_RESERVA", 10)
# Si la reserva vence sin ingreso, el sistema la marca No-Show automaticamente
NO_SHOW_AUTOMATICO = _booleano("NO_SHOW_AUTOMATICO", True)
# Tiempo que tiene cliente para pagar la reserva si no paga el sistema libera el espacio
MINUTOS_PAGO = _entero("MINUTOS_PAGO", 15)
# Si al pagar la reserva los 2.000 se restan del cobro final (NO)
ABONAR_RESERVA = _booleano("ABONAR_RESERVA", False)
# Cuantos minutos un vehiculo en el parqueadero se considera ocupando futuras reservas (evitamos reservar un espacio ocupado)
VENTANA_OCUPACION_MIN = _entero("VENTANA_OCUPACION_MIN", 240)
# Suscripcion mensual de los administradores (subtotal, sin IVA) y dias de suscripcion
VALOR_SUSCRIPCION = _entero("VALOR_SUSCRIPCION", 50000)
DIAS_SUSCRIPCION = _entero("DIAS_SUSCRIPCION", 30)

# Estados de las reservas
ESTADOS_PAGADAS = ("confirmada", "en_parqueadero", "finalizada", "no_llego")
# Estados que retienen un cupo dentro de su ventana protegida
ESTADOS_ACTIVOS = ("sin_confirmar", "confirmada")

# Estado de una reserva que no se pago a tiempo (si la base no lo acepta se usa 'cancelada')
ESTADO_VENCIDA = "vencida"
ESTADOS_TERMINADAS_SIN_PAGO = ("cancelada", ESTADO_VENCIDA)

# ---------------------------------------------------------------- IVA en reportes
# Pagos viejos (antes de guardar subtotal/iva): la reserva ya traia IVA incluido; los cobros de
# salida y las suscripciones manuales no lo traian. Con esto los reportes no se rompen.
# Si la base todavia no tiene las columnas subtotal/iva, el IVA se calcula desde el total.
def sql_iva(alias="pg"):
    from app.utils.esquema import COLUMNAS
    calculado = (
        f"CASE WHEN COALESCE({alias}.origen, 'reserva') IN ('reserva', 'salida') "
        f"THEN {alias}.valor - ROUND({alias}.valor / (1 + {IVA_PORCENTAJE} / 100.0)) ELSE 0 END"
    )
    if not COLUMNAS["pagos_iva"]:
        return f"({calculado})"
    return (
        f"COALESCE({alias}.iva, CASE WHEN COALESCE({alias}.origen, 'reserva') = 'reserva' "
        f"THEN {alias}.valor - ROUND({alias}.valor / (1 + {IVA_PORCENTAJE} / 100.0)) ELSE 0 END)"
    )


def sql_iva_suscripcion(alias="ps"):
    from app.utils.esquema import COLUMNAS
    if not COLUMNAS["suscripcion_iva"]:
        return "0"
    return f"COALESCE({alias}.iva, 0)"