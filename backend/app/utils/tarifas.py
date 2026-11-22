"""Tarifas y liquidacion del parqueo. UNA sola funcion de calculo para la
liquidacion que ve el operador y para el cobro real de la salida."""
import math

from fastapi import HTTPException

COLUMNAS_TARIFA = """
    tarifa_minuto_carro, tarifa_plena_carro, tarifa_minuto_moto, tarifa_plena_moto
"""


def tarifa_de(fila, tipo):
    """fila = (min_carro, plena_carro, min_moto, plena_moto) -> (minuto, plena) del tipo."""
    if tipo == "carro":
        return fila[0], fila[1]
    return fila[2], fila[3]


def tarifas_json(fila):
    """Formato que espera el front: {"carro": {"minuto": 100, "plena": 12000}, "moto": {...}}"""
    return {
        "carro": {"minuto": fila[0], "plena": fila[1]},
        "moto": {"minuto": fila[2], "plena": fila[3]},
    }


def obtener_tarifa(cursor, id_parqueadero, tipo):
    cursor.execute(
        f"SELECT {COLUMNAS_TARIFA} FROM public.parqueaderos WHERE id_parqueadero = %s",
        (id_parqueadero,),
    )
    fila = cursor.fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="El parqueadero no existe")
    return tarifa_de(fila, tipo)


def minutos_cobrados(entrada, salida):
    """Minutos transcurridos, redondeo hacia arriba, minimo 1."""
    segundos = (salida - entrada).total_seconds()
    return max(1, math.ceil(segundos / 60))


def liquidar(minutos, tarifa_minuto, tarifa_plena, abono=0):
    """total = min(minutos * tarifa_minuto, tarifa_plena) - abono (sin bajar de 0)."""
    por_minutos = minutos * tarifa_minuto
    aplica_tope = por_minutos > tarifa_plena
    base = min(por_minutos, tarifa_plena)
    return {
        "minutos": minutos,
        "tarifa_minuto": tarifa_minuto,
        "tarifa_plena": tarifa_plena,
        "valor_por_minutos": por_minutos,
        "aplica_tope": aplica_tope,
        "abono_reserva": abono,
        "total": max(0, base - abono),
    }