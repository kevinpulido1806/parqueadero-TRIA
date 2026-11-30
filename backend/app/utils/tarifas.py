#tarifas.py: Logica a la hora de consultar tarifas y el valor a pagar
import math

from fastapi import HTTPException

from app.utils.config import IVA_PORCENTAJE, calcular_iva

# Variables recibir valores parqueadero
COLUMNAS_TARIFA = """
    tarifa_minuto_carro, tarifa_plena_carro, tarifa_minuto_moto, tarifa_plena_moto
"""

#Funcion para recibir la tarifa de los carros
def tarifa_de(fila, tipo):
    """fila = (min_carro, plena_carro, min_moto, plena_moto) -> (minuto, plena)"""
    if tipo == "carro":
        return fila[0], fila[1]
    #Condiciones moto
    return fila[2], fila[3]


def _con_iva(valor):
    if valor is None:
        return None
    return int(valor) + calcular_iva(valor)


#Mandar las tarifas al frontend (base y con IVA)
def tarifas_json(fila):
    """{"carro": {"minuto": 100, "plena": 12000, "minuto_con_iva": 119, "plena_con_iva": 14280}, ...}"""
    def tipo(minuto, plena):
        return {
            "minuto": minuto,
            "plena": plena,
            "minuto_con_iva": _con_iva(minuto),
            "plena_con_iva": _con_iva(plena),
            "iva_porcentaje": IVA_PORCENTAJE,
        }
    return {"carro": tipo(fila[0], fila[1]), "moto": tipo(fila[2], fila[3])}

#Obtener tarifa parqueadero especifico
def obtener_tarifa(cursor, id_parqueadero, tipo):
    cursor.execute(
        f"SELECT {COLUMNAS_TARIFA} FROM public.parqueaderos WHERE id_parqueadero = %s",
        (id_parqueadero,),
    )
    fila = cursor.fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="El parqueadero no existe")
    return tarifa_de(fila, tipo)

#Minutos pagados del cliente segun hora entrada y salida
def minutos_cobrados(entrada, salida):
    segundos = (salida - entrada).total_seconds()
    return max(1, math.ceil(segundos / 60))

#Calcular valor final para pagar:
#   Subtotal = min(minutos x tarifa_minuto, tarifa_plena) - abono
#   IVA      = Subtotal x 19%
#   Total    = Subtotal + IVA
def liquidar(minutos, tarifa_minuto, tarifa_plena, abono=0):
    tarifa_minuto = int(tarifa_minuto or 0)
    tarifa_plena = int(tarifa_plena or 0)
    por_minutos = minutos * tarifa_minuto #Precio segun los minutos
    aplica_tope = tarifa_plena > 0 and por_minutos > tarifa_plena #Comprobar si supera la tarifa plena
    base = min(por_minutos, tarifa_plena) if tarifa_plena > 0 else por_minutos #Nunca mas que la plena
    subtotal = max(0, base - int(abono or 0))
    iva = calcular_iva(subtotal)
    return {
        "minutos": minutos,
        "tarifa_minuto": tarifa_minuto,
        "tarifa_plena": tarifa_plena,
        "valor_por_minutos": por_minutos,
        "aplica_tope": aplica_tope,
        "abono_reserva": int(abono or 0),
        "subtotal": subtotal,
        "iva_porcentaje": IVA_PORCENTAJE,
        "iva": iva,
        "total": subtotal + iva,
    }