from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from psycopg2 import errors as pg_errors

from app.routers.parqueaderos import (
    ZONA, DESFASE, _a_local, _ahora_utc, _conectar, _hhmm,
)
from app.utils.seguridad import requiere_rol

router_operador = APIRouter(prefix="/operador", tags=["Operador"])

# El operador puede registrar el ingreso desde 30 minutos antes de la hora reservada
ANTICIPO_INGRESO = timedelta(minutes=30)

COLUMNAS = """
    r.id_reserva, r.placa, e.tipo_vehiculo, e.numero_espacio,
    r.fecha_entrada, r.fecha_salida, r.costo_estimado, u.nombre,
    es.fecha_hora_entrada, es.fecha_hora_salida
"""
UNIONES = """
    FROM public.reservas r
    JOIN public.espacio e ON e.id_espacio = r.id_espacio
    JOIN public.usuarios u ON u.id_usuario = r.id_usuario
    LEFT JOIN public.entradas_salidas es ON es.id_reserva = r.id_reserva
"""


def _parqueadero_del_operador(operador):
    if not operador["id_parqueadero"]:
        raise HTTPException(
            status_code=403,
            detail="Aun no tienes un parqueadero asignado. Habla con tu administrador"
        )
    return operador["id_parqueadero"]


def _fila_json(f):
    entrada = _a_local(f[4])
    salida = _a_local(f[5])
    if f[9]:
        estado = "finalizada"
    elif f[8]:
        estado = "dentro"
    else:
        estado = "pendiente"
    return {
        "id": f[0],
        "placa": f[1],
        "tipo_vehiculo": f[2],
        "espacio": f[3],
        "fecha": entrada.date().isoformat(),
        "hora_inicio": _hhmm(entrada),
        "hora_fin": _hhmm(salida),
        "costo": f[6] or 0,
        "cliente": f[7],
        "ingreso_real": _hhmm(_a_local(f[8])) if f[8] else None,
        "salida_real": _hhmm(_a_local(f[9])) if f[9] else None,
        "estado_operativo": estado,
    }


@router_operador.get("/reservas")
def listar_reservas(q: Optional[str] = None, operador=Depends(requiere_rol("operador"))):
    """Reservas PAGADAS de su parqueadero. Sin `q`: las de hoy. Con `q`: busca por placa o codigo."""
    id_parqueadero = _parqueadero_del_operador(operador)

    consulta = f"""
        SELECT {COLUMNAS} {UNIONES}
        WHERE e.id_parqueadero = %s AND r.estado = 'confirmada'
    """
    params = [id_parqueadero]

    texto = (q or "").strip().upper().lstrip("#")
    if texto.startswith("R-"):
        texto = texto[2:]

    if texto:
        codigo = int(texto) if texto.isdigit() else -1
        consulta += " AND (r.placa ILIKE %s OR r.id_reserva = %s)"
        params += [f"%{texto}%", codigo]
    else:
        hoy = datetime.now(ZONA)
        inicio = datetime(hoy.year, hoy.month, hoy.day) + DESFASE
        consulta += " AND r.fecha_entrada < %s AND r.fecha_salida > %s"
        params += [inicio + timedelta(days=1), inicio]

    consulta += " ORDER BY r.fecha_entrada, r.id_reserva LIMIT 100"

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(consulta, params)
        filas = cursor.fetchall()
    except Exception as error:
        print("Error al listar reservas del operador:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar las reservas")
    finally:
        cursor.close()
        conexion.close()

    return [_fila_json(f) for f in filas]


def _reserva_para_registrar(cursor, id_reserva, id_parqueadero):
    cursor.execute(
        """
        SELECT r.id_usuario, r.placa, r.id_espacio, r.estado,
               r.fecha_entrada, r.fecha_salida, e.id_parqueadero
        FROM public.reservas r
        JOIN public.espacio e ON e.id_espacio = r.id_espacio
        WHERE r.id_reserva = %s
        FOR UPDATE OF r
        """,
        (id_reserva,),
    )
    reserva = cursor.fetchone()
    if not reserva or reserva[6] != id_parqueadero:
        raise HTTPException(status_code=404, detail="La reserva no existe en tu parqueadero")
    if reserva[3] != "confirmada":
        raise HTTPException(status_code=400, detail="La reserva no esta pagada")
    return reserva


@router_operador.post("/reservas/{id_reserva}/ingreso")
def registrar_ingreso(id_reserva: int, operador=Depends(requiere_rol("operador"))):
    id_parqueadero = _parqueadero_del_operador(operador)
    ahora = _ahora_utc()

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        reserva = _reserva_para_registrar(cursor, id_reserva, id_parqueadero)

        if ahora < reserva[4] - ANTICIPO_INGRESO:
            raise HTTPException(
                status_code=400,
                detail="Todavia es muy temprano: el ingreso se habilita 30 minutos antes de la reserva"
            )
        if ahora >= reserva[5]:
            raise HTTPException(status_code=400, detail="La hora de la reserva ya termino")

        cursor.execute(
            "SELECT 1 FROM public.entradas_salidas WHERE id_reserva = %s",
            (id_reserva,),
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Esta reserva ya registro su ingreso")

        cursor.execute(
            """
            INSERT INTO public.entradas_salidas
            (placa, id_espacio, id_usuario, id_reserva, fecha_hora_entrada)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (reserva[1], reserva[2], reserva[0], id_reserva, ahora),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except pg_errors.UniqueViolation:
        conexion.rollback()
        raise HTTPException(status_code=409, detail="Esta reserva ya registro su ingreso")
    except Exception as error:
        conexion.rollback()
        print("Error al registrar ingreso:", error)
        raise HTTPException(status_code=500, detail="No se pudo registrar el ingreso")
    finally:
        cursor.close()
        conexion.close()

    return {"mensaje": f"Ingreso registrado: {reserva[1]}"}


@router_operador.post("/reservas/{id_reserva}/salida")
def registrar_salida(id_reserva: int, operador=Depends(requiere_rol("operador"))):
    id_parqueadero = _parqueadero_del_operador(operador)
    ahora = _ahora_utc()

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        reserva = _reserva_para_registrar(cursor, id_reserva, id_parqueadero)

        cursor.execute(
            "SELECT id_registro, fecha_hora_salida FROM public.entradas_salidas WHERE id_reserva = %s FOR UPDATE",
            (id_reserva,),
        )
        registro = cursor.fetchone()
        if not registro:
            raise HTTPException(status_code=400, detail="Esta reserva todavia no registro su ingreso")
        if registro[1]:
            raise HTTPException(status_code=409, detail="Esta reserva ya registro su salida")

        cursor.execute(
            "UPDATE public.entradas_salidas SET fecha_hora_salida = %s WHERE id_registro = %s",
            (ahora, registro[0]),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al registrar salida:", error)
        raise HTTPException(status_code=500, detail="No se pudo registrar la salida")
    finally:
        cursor.close()
        conexion.close()

    return {"mensaje": f"Salida registrada: {reserva[1]}"}