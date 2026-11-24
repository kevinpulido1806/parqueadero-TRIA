#tarifas.py: Logica a la hora de consultar tarifas y el valor a pagar
import math

from fastapi import HTTPException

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

#Mandar las tarifas al frontend
def tarifas_json(fila):
    """{"carro": {"minuto": 100, "plena": 12000}, "moto": {...}}"""
    return {
        "carro": {"minuto": fila[0], "plena": fila[1]},
        "moto": {"minuto": fila[2], "plena": fila[3]},
    }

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

#Calcular valor final para pagar
def liquidar(minutos, tarifa_minuto, tarifa_plena, abono=0):
    por_minutos = minutos * tarifa_minuto #Precio segun los minutos
    aplica_tope = por_minutos > tarifa_plena #Comprobar si supera la tarifa plena
    base = min(por_minutos, tarifa_plena) #Nunca cobrar mas que la tarifa plena establecida
    return {
        "minutos": minutos,
        "tarifa_minuto": tarifa_minuto,
        "tarifa_plena": tarifa_plena,
        "valor_por_minutos": por_minutos,
        "aplica_tope": aplica_tope,
        "abono_reserva": abono,
        "total": max(0, base - abono),
    }