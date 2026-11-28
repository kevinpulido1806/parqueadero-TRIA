import re
from datetime import datetime, date, timedelta, timezone
from typing import Optional, Union

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from psycopg2 import errors as pg_errors

from app.database import obtener_conexion
from app.utils.config import (
    CARGO_RESERVA, MINUTOS_RETENCION, MINUTOS_PAGO, VENTANA_OCUPACION_MIN,
)
from app.utils.seguridad import usuario_actual
from app.utils.tarifas import tarifas_json

router_parqueaderos = APIRouter(prefix="/parqueaderos", tags=["Parqueaderos"])
router_reservas = APIRouter(prefix="/reservas", tags=["Reservas"])

ZONA = timezone(timedelta(hours=-5))

# Estados que retienen un cupo en su ventana de tiempo
ESTADOS_ACTIVOS = ("sin_confirmar", "confirmada")
# Estados en los que la placa ya tiene una reserva viva
ESTADOS_PLACA_OCUPADA = ("sin_confirmar", "confirmada", "en_parqueadero")
DESFASE = timedelta(hours=5)

PLACAS = {
    "carro": re.compile(r"^[A-Z]{3}\d{3}$"),
    "moto": re.compile(r"^[A-Z]{3}\d{2}[A-Z]$"),
}
AYUDA_PLACA = {
    "carro": "Una placa de carro tiene 3 letras y 3 numeros (ej. ABC123)",
    "moto": "Una placa de moto tiene 3 letras, 2 numeros y 1 letra (ej. ABC12D)",
}
HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class DatosReserva(BaseModel):
    # Ya no se manda hora_fin (si el front viejo la manda, se ignora)
    id_usuario: Optional[Union[str, int]] = None
    id_parqueadero: int
    tipo_vehiculo: str
    placa: str
    fecha: str
    hora_inicio: str


def _ahora():
    return datetime.now(ZONA)


def _ahora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None, second=0, microsecond=0)


def _a_utc(local):
    return local + DESFASE


def _a_local(utc):
    return utc - DESFASE


def _minutos(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def _hhmm(valor):
    return valor.strftime("%H:%M")


def validar_reserva(datos, ahora):
    """Validaciones que no necesitan la base de datos.
    Devuelve (placa, fecha, inicio_min) o lanza HTTPException."""
    tipo = datos.tipo_vehiculo
    if tipo not in PLACAS:
        raise HTTPException(status_code=400, detail="El tipo de vehiculo debe ser carro o moto")

    placa = datos.placa.strip().upper()
    if not PLACAS[tipo].match(placa):
        raise HTTPException(status_code=400, detail=AYUDA_PLACA[tipo])

    try:
        fecha = date.fromisoformat(datos.fecha)
    except ValueError:
        raise HTTPException(status_code=400, detail="La fecha debe tener el formato AAAA-MM-DD")

    if not HORA.match(datos.hora_inicio):
        raise HTTPException(status_code=400, detail="La hora debe tener el formato HH:MM (24 horas)")

    inicio = _minutos(datos.hora_inicio)

    # No puede ser en el pasado (se compara por minuto para no fallar por unos segundos)
    inicio_dt = datetime(fecha.year, fecha.month, fecha.day, inicio // 60, inicio % 60, tzinfo=ZONA)
    if inicio_dt < ahora.replace(second=0, microsecond=0):
        raise HTTPException(status_code=400, detail="La hora de llegada no puede ser en el pasado")

    return placa, fecha, inicio


def expirar_sin_pago(cursor):
    """Las reservas que no se pagaron a tiempo se cancelan y liberan el cupo. No hace commit."""
    limite = _ahora_utc() - timedelta(minutes=MINUTOS_PAGO)
    cursor.execute(
        """
        UPDATE public.reservas SET estado = 'cancelada'
        WHERE estado = 'sin_confirmar' AND fecha_creacion < %s
        """,
        (limite,),
    )


# Espacios ocupados en este instante: reserva vigente (en su ventana de retencion) o
# vehiculo adentro. Recibe (ahora, ahora).
SQL_OCUPADOS_AHORA = """
    SELECT id_espacio FROM public.reservas
    WHERE estado IN ('sin_confirmar', 'confirmada')
      AND fecha_entrada <= %s AND fecha_salida > %s
    UNION
    SELECT id_espacio FROM public.entradas_salidas WHERE fecha_hora_salida IS NULL
"""


def _reserva_json(fila):
    entrada = _a_local(fila[5])
    salida_real = fila[10]
    return {
        "id": fila[0],
        "id_parqueadero": fila[1],
        "parqueadero": fila[2],
        "tipo_vehiculo": fila[3],
        "placa": fila[4],
        "fecha": entrada.date().isoformat(),
        "hora_inicio": _hhmm(entrada),
        "hora_fin": _hhmm(_a_local(salida_real)) if salida_real else None,
        "espacio": fila[7],
        "costo_estimado": fila[8] or 0,
        "estado": fila[9],
        "pagada": bool(fila[12]),
        "monto_liquidado": fila[11],
    }


COLUMNAS_RESERVA = """
    r.id_reserva, p.id_parqueadero, p.nombre, e.tipo_vehiculo, r.placa,
    r.fecha_entrada, r.fecha_salida, e.numero_espacio, r.costo_estimado, r.estado,
    es.fecha_hora_salida, r.monto_liquidado,
    EXISTS (
        SELECT 1 FROM public.pagos pg
        WHERE pg.id_reserva = r.id_reserva AND pg.estado_pago = 'aprobado'
          AND COALESCE(pg.origen, 'reserva') = 'reserva'
    )
"""
UNIONES_RESERVA = """
    FROM public.reservas r
    JOIN public.espacio e ON e.id_espacio = r.id_espacio
    JOIN public.parqueaderos p ON p.id_parqueadero = e.id_parqueadero
    LEFT JOIN public.entradas_salidas es ON es.id_reserva = r.id_reserva
"""


def _conectar():
    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
    return conexion


def _id_usuario_valido(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Sesion no valida, inicia sesion de nuevo")


@router_parqueaderos.get("")
def listar_parqueaderos():
    ahora = _ahora_utc()
    conexion = _conectar()
    cursor = conexion.cursor()

    try:
        expirar_sin_pago(cursor)
        conexion.commit()

        cursor.execute(
            f"""
            SELECT p.id_parqueadero, p.nombre, COALESCE(p.sector, p.direccion),
                p.latitud, p.longitud, p.apertura, p.cierre,
                p.tarifa_minuto_carro, p.tarifa_plena_carro,
                p.tarifa_minuto_moto, p.tarifa_plena_moto,
                e.tipo_vehiculo,
                COUNT(e.id_espacio) AS total,
                COUNT(e.id_espacio) FILTER (WHERE o.id_espacio IS NULL) AS disponibles
            FROM public.parqueaderos p
            LEFT JOIN public.espacio e ON e.id_parqueadero = p.id_parqueadero
                                    AND e.estado <> 'mantenimiento'
            LEFT JOIN ({SQL_OCUPADOS_AHORA}) o ON o.id_espacio = e.id_espacio
            WHERE p.activo = TRUE AND p.latitud IS NOT NULL AND p.longitud IS NOT NULL
            GROUP BY p.id_parqueadero, e.tipo_vehiculo
            ORDER BY p.id_parqueadero
            """,
            (ahora, ahora)
        )
        filas = cursor.fetchall()

    except Exception as error:
        conexion.rollback()
        print("Error al listar parqueaderos:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar los parqueaderos")

    finally:
        cursor.close()
        conexion.close()

    resultado = {}
    for f in filas:
        p = resultado.setdefault(f[0], {
            "id": f[0],
            "nombre": f[1],
            "sector": f[2],
            "lat": float(f[3]) if f[3] is not None else 0.0,
            "lng": float(f[4]) if f[4] is not None else 0.0,
            "apertura": _hhmm(f[5]),
            "cierre": _hhmm(f[6]),
            "tarifas": tarifas_json(f[7:11]),
            "cupos": {
                "carro": {"total": 0, "disponibles": 0},
                "moto": {"total": 0, "disponibles": 0},
            },
        })
        if f[11] in ("carro", "moto"):
            p["cupos"][f[11]] = {"total": f[12], "disponibles": f[13]}

    return list(resultado.values())


@router_reservas.post("")
def crear_reserva(datos: DatosReserva, usuario=Depends(usuario_actual)):

    id_usuario = _id_usuario_valido(usuario["id_usuario"])

    if datos.id_usuario not in (None, "") and str(datos.id_usuario) != str(id_usuario):
        raise HTTPException(
            status_code=403,
            detail="No puedes crear reservas a nombre de otra persona"
        )

    placa, fecha, inicio = validar_reserva(datos, _ahora())
    hora_inicio = datos.hora_inicio

    # El cupo se retiene desde la hora de llegada hasta MINUTOS_RETENCION despues
    entrada = _a_utc(datetime(fecha.year, fecha.month, fecha.day, inicio // 60, inicio % 60))
    salida = entrada + timedelta(minutes=MINUTOS_RETENCION)
    ahora = _ahora_utc()

    conexion = _conectar()
    cursor = conexion.cursor()

    try:
        expirar_sin_pago(cursor)

        cursor.execute(
            """
            SELECT nombre, apertura, cierre, activo
            FROM public.parqueaderos
            WHERE id_parqueadero = %s
            FOR UPDATE
            """,
            (datos.id_parqueadero,)
        )
        parqueadero = cursor.fetchone()

        if not parqueadero:
            raise HTTPException(status_code=404, detail="El parqueadero no existe")

        nombre, apertura, cierre, activo = parqueadero

        if not activo:
            raise HTTPException(status_code=400, detail="Este parqueadero no esta disponible por ahora")

        if hora_inicio < _hhmm(apertura) or hora_inicio >= _hhmm(cierre):
            raise HTTPException(
                status_code=400,
                detail=f"El parqueadero abre de {_hhmm(apertura)} a {_hhmm(cierre)}"
            )

        # Una placa solo puede tener UNA reserva activa -> 409 (el front lo detecta por el status)
        cursor.execute(
            """
            SELECT 1 FROM public.reservas
            WHERE placa = %s AND estado IN %s
            LIMIT 1
            """,
            (placa, ESTADOS_PLACA_OCUPADA)
        )
        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail="Esa placa ya tiene una reserva activa. Cancelala o espera a que termine"
            )

        cursor.execute(
            "SELECT 1 FROM public.entradas_salidas WHERE placa = %s AND fecha_hora_salida IS NULL",
            (placa,)
        )
        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail="Ese vehiculo ya esta dentro de un parqueadero"
            )

        cursor.execute(
            "SELECT id_usuario, tipo_vehiculo FROM public.vehiculos WHERE placa = %s FOR UPDATE",
            (placa,)
        )
        vehiculo = cursor.fetchone()

        if vehiculo and vehiculo[0] != id_usuario:
            raise HTTPException(
                status_code=400,
                detail="Esa placa ya esta registrada en otra cuenta"
            )
        if vehiculo and vehiculo[1] != datos.tipo_vehiculo:
            raise HTTPException(
                status_code=400,
                detail=f"Esa placa esta registrada como {vehiculo[1]}"
            )

        # Espacio libre del tipo: sin reserva que se cruce con la ventana y, si la llegada
        # es pronto, sin un vehiculo adentro.
        hay_adentro_relevante = entrada <= ahora + timedelta(minutes=VENTANA_OCUPACION_MIN)
        cursor.execute(
            """
            SELECT e.id_espacio, e.numero_espacio
            FROM public.espacio e
            WHERE e.id_parqueadero = %s AND e.tipo_vehiculo = %s
            AND e.estado <> 'mantenimiento'
            AND NOT EXISTS (
                SELECT 1 FROM public.reservas r
                WHERE r.id_espacio = e.id_espacio
                    AND r.estado IN ('sin_confirmar', 'confirmada')
                    AND r.fecha_entrada < %s AND r.fecha_salida > %s
            )
            AND (%s = FALSE OR NOT EXISTS (
                SELECT 1 FROM public.entradas_salidas s
                WHERE s.id_espacio = e.id_espacio AND s.fecha_hora_salida IS NULL
            ))
            ORDER BY e.id_espacio
            LIMIT 1
            FOR UPDATE OF e
            """,
            (datos.id_parqueadero, datos.tipo_vehiculo, salida, entrada, hay_adentro_relevante)
        )
        espacio = cursor.fetchone()

        if not espacio:
            raise HTTPException(
                status_code=400,
                detail="Ya no quedan cupos para ese tipo de vehiculo a esa hora"
            )

        if not vehiculo:
            cursor.execute(
                "INSERT INTO public.vehiculos (placa, id_usuario, tipo_vehiculo) VALUES (%s, %s, %s)",
                (placa, id_usuario, datos.tipo_vehiculo)
            )

        cursor.execute(
            """
            INSERT INTO public.reservas
            (id_usuario, id_espacio, placa, fecha_entrada, fecha_salida,
            estado, costo_estimado, fecha_creacion)
            VALUES (%s, %s, %s, %s, %s, 'sin_confirmar', %s, %s)
            RETURNING id_reserva
            """,
            (id_usuario, espacio[0], placa, entrada, salida, CARGO_RESERVA, ahora)
        )
        id_reserva = cursor.fetchone()[0]

        conexion.commit()

    except HTTPException:
        conexion.rollback()
        raise

    except pg_errors.ExclusionViolation:
        conexion.rollback()
        raise HTTPException(
            status_code=400,
            detail="Ese espacio acaba de ser reservado, intenta de nuevo"
        )

    except Exception as error:
        conexion.rollback()
        print("Error al crear la reserva:", error)
        raise HTTPException(status_code=500, detail="No se pudo crear la reserva")

    finally:
        cursor.close()
        conexion.close()

    return {
        "id": id_reserva,
        "id_parqueadero": datos.id_parqueadero,
        "parqueadero": nombre,
        "tipo_vehiculo": datos.tipo_vehiculo,
        "placa": placa,
        "fecha": fecha.isoformat(),
        "hora_inicio": hora_inicio,
        "hora_fin": None,
        "espacio": espacio[1],
        "costo_estimado": CARGO_RESERVA,
        "estado": "sin_confirmar",
        "pagada": False,
        "monto_liquidado": None,
    }

@router_reservas.get("")
def listar_reservas(id_usuario: Optional[str] = None, usuario=Depends(usuario_actual)):

    id_token = _id_usuario_valido(usuario["id_usuario"])

    # Solo se pueden ver las reservas propias
    if id_usuario and str(id_usuario) != str(id_token):
        raise HTTPException(
            status_code=403,
            detail="No puedes ver las reservas de otra persona"
        )

    conexion = _conectar()
    cursor = conexion.cursor()

    try:
        expirar_sin_pago(cursor)
        conexion.commit()

        cursor.execute(
            f"""
            SELECT {COLUMNAS_RESERVA}
            {UNIONES_RESERVA}
            WHERE r.id_usuario = %s
            ORDER BY r.fecha_entrada DESC, r.id_reserva DESC
            """,
            (id_token,)
        )
        filas = cursor.fetchall()

    except Exception as error:
        conexion.rollback()
        print("Error al listar reservas:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar tus reservas")

    finally:
        cursor.close()
        conexion.close()

    return [_reserva_json(f) for f in filas]

@router_reservas.post("/{id_reserva}/cancelar")
def cancelar_reserva(id_reserva: int, usuario=Depends(usuario_actual)):

    id_token = _id_usuario_valido(usuario["id_usuario"])

    conexion = _conectar()
    cursor = conexion.cursor()

    try:
        cursor.execute(
            """
            SELECT id_usuario, estado, fecha_entrada
            FROM public.reservas
            WHERE id_reserva = %s
            FOR UPDATE
            """,
            (id_reserva,)
        )
        reserva = cursor.fetchone()

        if not reserva:
            raise HTTPException(status_code=404, detail="La reserva no existe")

        if reserva[0] != id_token:
            raise HTTPException(status_code=403, detail="Esta reserva no es tuya")

        if reserva[1] == "cancelada":
            raise HTTPException(status_code=400, detail="La reserva ya estaba cancelada")

        if reserva[1] not in ESTADOS_ACTIVOS:
            raise HTTPException(status_code=400, detail="Esta reserva no se puede cancelar")

        if reserva[2] <= _ahora_utc():
            raise HTTPException(
                status_code=400,
                detail="La reserva ya empezo y no se puede cancelar"
            )

        cursor.execute(
            "UPDATE public.reservas SET estado = 'cancelada' WHERE id_reserva = %s",
            (id_reserva,)
        )
        cursor.execute(
            """
            UPDATE public.usuarios
            SET contador_cancelaciones = COALESCE(contador_cancelaciones, 0) + 1
            WHERE id_usuario = %s
            """,
            (id_token,)
        )

        conexion.commit()

    except HTTPException:
        conexion.rollback()
        raise

    except Exception as error:
        conexion.rollback()
        print("Error al cancelar la reserva:", error)
        raise HTTPException(status_code=500, detail="No se pudo cancelar la reserva")

    finally:
        cursor.close()
        conexion.close()

    if reserva[1] == "confirmada":
        return {"mensaje": "Reserva cancelada. El pago previo no se devuelve"}
    return {"mensaje": "Reserva cancelada"}