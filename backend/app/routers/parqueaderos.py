import math
import re
from datetime import datetime, date, timedelta, timezone
from typing import Optional, Union

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from psycopg2 import errors as pg_errors

from app.database import obtener_conexion
from app.utils.seguridad import usuario_actual

router_parqueaderos = APIRouter(prefix="/parqueaderos", tags=["Parqueaderos"])
router_reservas = APIRouter(prefix="/reservas", tags=["Reservas"])

# Colombia es UTC-5 todo el año (no usa horario de verano).
# El servidor (Render) corre en UTC, por eso no se usa la hora local de la maquina.
ZONA = timezone(timedelta(hours=-5))

# Estados de tu base. La API le muestra "activa" al frontend en los dos primeros.
ESTADOS_ACTIVOS = ("sin_confirmar", "confirmada")
DESFASE = timedelta(hours=5)   # Colombia = UTC-5. La base guarda las horas en UTC.

DURACION_MIN = 30        # minutos
DURACION_MAX = 12 * 60   # minutos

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
    # id_usuario se acepta por compatibilidad con el frontend, pero el usuario real sale del token
    id_usuario: Optional[Union[str, int]] = None
    id_parqueadero: int
    tipo_vehiculo: str
    placa: str
    fecha: str
    hora_inicio: str
    hora_fin: str


def _ahora():
    return datetime.now(ZONA)


def _ahora_utc():
    # Hora actual en UTC sin zona, como la guarda la base (sus defaults usan UTC)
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
    Devuelve (placa, fecha, inicio_min, fin_min) o lanza HTTPException."""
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

    for texto in (datos.hora_inicio, datos.hora_fin):
        if not HORA.match(texto):
            raise HTTPException(status_code=400, detail="Las horas deben tener el formato HH:MM (24 horas)")

    inicio = _minutos(datos.hora_inicio)
    fin = _minutos(datos.hora_fin)

    # Misma fecha para inicio y fin: como solo hay una fecha, la hora de fin debe ser posterior
    if fin <= inicio:
        raise HTTPException(
            status_code=400,
            detail="La hora de fin debe ser posterior a la de inicio y en el mismo dia"
        )

    duracion = fin - inicio
    if duracion < DURACION_MIN:
        raise HTTPException(status_code=400, detail="La reserva debe durar minimo 30 minutos")
    if duracion > DURACION_MAX:
        raise HTTPException(status_code=400, detail="La reserva puede durar maximo 12 horas")

    # No puede empezar en el pasado (se compara por minuto para no fallar por unos segundos)
    inicio_dt = datetime(fecha.year, fecha.month, fecha.day, inicio // 60, inicio % 60, tzinfo=ZONA)
    if inicio_dt < ahora.replace(second=0, microsecond=0):
        raise HTTPException(status_code=400, detail="La reserva no puede empezar en el pasado")

    return placa, fecha, inicio, fin


def calcular_costo(tarifa_hora, inicio_min, fin_min):
    # Se cobra por hora; una fraccion de hora cuenta como hora completa
    return math.ceil((fin_min - inicio_min) / 60) * tarifa_hora


def _reserva_json(fila):
    entrada = _a_local(fila[5])
    salida = _a_local(fila[6])
    return {
        "id": fila[0],
        "id_parqueadero": fila[1],
        "parqueadero": fila[2],
        "tipo_vehiculo": fila[3],
        "placa": fila[4],
        "fecha": entrada.date().isoformat(),
        "hora_inicio": _hhmm(entrada),
        "hora_fin": _hhmm(salida),
        "espacio": fila[7],
        "costo_estimado": fila[8] or 0,
        "estado": "activa" if fila[9] in ESTADOS_ACTIVOS else "cancelada",
        "pagada": fila[9] == "confirmada",
    }


COLUMNAS_RESERVA = """
    r.id_reserva, p.id_parqueadero, p.nombre, e.tipo_vehiculo, r.placa,
    r.fecha_entrada, r.fecha_salida, e.numero_espacio, r.costo_estimado, r.estado
"""
UNIONES_RESERVA = """
    FROM public.reservas r
    JOIN public.espacio e ON e.id_espacio = r.id_espacio
    JOIN public.parqueaderos p ON p.id_parqueadero = e.id_parqueadero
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


# ---------------------------------------------------------------
# 1. GET /parqueaderos
# ---------------------------------------------------------------
@router_parqueaderos.get("")
def listar_parqueaderos():
    ahora = _ahora_utc()
    conexion = _conectar()
    cursor = conexion.cursor()

    try:
        # Un espacio esta ocupado "ahora" si tiene una reserva activa que cubre este momento
        cursor.execute(
            """
            SELECT p.id_parqueadero, p.nombre, COALESCE(p.sector, p.direccion),
                p.latitud, p.longitud, p.apertura, p.cierre,
                p.tarifa_carro, p.tarifa_moto,
                e.tipo_vehiculo,
                COUNT(e.id_espacio) AS total,
                COUNT(e.id_espacio) FILTER (WHERE o.id_espacio IS NULL) AS disponibles
            FROM public.parqueaderos p
            LEFT JOIN public.espacio e ON e.id_parqueadero = p.id_parqueadero
                                    AND e.estado <> 'mantenimiento'
            LEFT JOIN (
                SELECT DISTINCT id_espacio
                FROM public.reservas
                WHERE estado IN ('sin_confirmar', 'confirmada')
                AND fecha_entrada <= %s
                AND fecha_salida > %s
            ) o ON o.id_espacio = e.id_espacio
            GROUP BY p.id_parqueadero, e.tipo_vehiculo
            ORDER BY p.id_parqueadero
            """,
            (ahora, ahora)
        )
        filas = cursor.fetchall()

    except Exception as error:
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
            "tarifas": {"carro": f[7], "moto": f[8]},
            "cupos": {
                "carro": {"total": 0, "disponibles": 0},
                "moto": {"total": 0, "disponibles": 0},
            },
        })
        if f[9] in ("carro", "moto"):
            p["cupos"][f[9]] = {"total": f[10], "disponibles": f[11]}

    return list(resultado.values())


# ---------------------------------------------------------------
# 2. POST /reservas
# ---------------------------------------------------------------
@router_reservas.post("")
def crear_reserva(datos: DatosReserva, usuario=Depends(usuario_actual)):

    id_usuario = _id_usuario_valido(usuario["id_usuario"])

    # El usuario sale del token; si el cuerpo trae otro id, es un intento de reservar por otra persona
    if datos.id_usuario not in (None, "") and str(datos.id_usuario) != str(id_usuario):
        raise HTTPException(
            status_code=403,
            detail="No puedes crear reservas a nombre de otra persona"
        )

    placa, fecha, inicio, fin = validar_reserva(datos, _ahora())
    hora_inicio, hora_fin = datos.hora_inicio, datos.hora_fin
    # Fechas completas en UTC, tal como se guardan en la base
    entrada = _a_utc(datetime(fecha.year, fecha.month, fecha.day, inicio // 60, inicio % 60))
    salida = _a_utc(datetime(fecha.year, fecha.month, fecha.day, fin // 60, fin % 60))

    conexion = _conectar()
    cursor = conexion.cursor()

    try:
        # Se bloquea la fila del parqueadero: dos reservas al mismo tiempo en el
        # mismo parqueadero se atienden una tras otra y nunca reciben el mismo espacio.
        cursor.execute(
            """
            SELECT nombre, apertura, cierre, tarifa_carro, tarifa_moto
            FROM public.parqueaderos
            WHERE id_parqueadero = %s
            FOR UPDATE
            """,
            (datos.id_parqueadero,)
        )
        parqueadero = cursor.fetchone()

        if not parqueadero:
            raise HTTPException(status_code=404, detail="El parqueadero no existe")

        nombre, apertura, cierre, tarifa_carro, tarifa_moto = parqueadero

        if hora_inicio < _hhmm(apertura) or hora_fin > _hhmm(cierre):
            raise HTTPException(
                status_code=400,
                detail=f"El horario debe estar entre {_hhmm(apertura)} y {_hhmm(cierre)}"
            )

        # La misma placa no puede tener otra reserva activa que se cruce (en cualquier parqueadero)
        cursor.execute(
            """
            SELECT 1 FROM public.reservas
            WHERE placa = %s AND estado IN ('sin_confirmar', 'confirmada')
            AND fecha_entrada < %s AND fecha_salida > %s
            LIMIT 1
            """,
            (placa, salida, entrada)
        )
        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail="Esa placa ya tiene una reserva en ese horario"
            )

        # reservas.placa apunta a vehiculos: la placa debe existir y ser de este usuario
        cursor.execute(
            "SELECT id_usuario, tipo_vehiculo FROM public.vehiculos WHERE placa = %s FOR UPDATE",
            (placa,)
        )
        vehiculo = cursor.fetchone()

        if vehiculo and vehiculo[0] != id_usuario:
            raise HTTPException(
                status_code=409,
                detail="Esa placa ya esta registrada en otra cuenta"
            )
        if vehiculo and vehiculo[1] != datos.tipo_vehiculo:
            raise HTTPException(
                status_code=400,
                detail=f"Esa placa esta registrada como {vehiculo[1]}"
            )

        # Primer espacio libre del tipo de vehiculo en ese horario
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
            ORDER BY e.id_espacio
            LIMIT 1
            """,
            (datos.id_parqueadero, datos.tipo_vehiculo, salida, entrada)
        )
        espacio = cursor.fetchone()

        if not espacio:
            raise HTTPException(
                status_code=409,
                detail="Ya no quedan cupos para ese tipo de vehiculo en ese horario"
            )

        tarifa = tarifa_carro if datos.tipo_vehiculo == "carro" else tarifa_moto
        costo = calcular_costo(tarifa, inicio, fin)

        if not vehiculo:
            cursor.execute(
                "INSERT INTO public.vehiculos (placa, id_usuario, tipo_vehiculo) VALUES (%s, %s, %s)",
                (placa, id_usuario, datos.tipo_vehiculo)
            )

        cursor.execute(
            """
            INSERT INTO public.reservas
            (id_usuario, id_espacio, placa, fecha_entrada, fecha_salida,
            estado, costo_estimado)
            VALUES (%s, %s, %s, %s, %s, 'sin_confirmar', %s)
            RETURNING id_reserva
            """,
            (id_usuario, espacio[0], placa, entrada, salida, costo)
        )
        id_reserva = cursor.fetchone()[0]

        conexion.commit()

    except HTTPException:
        conexion.rollback()
        raise

    except pg_errors.ExclusionViolation:
        # La base tambien protege contra cruces (reservas_sin_traslape)
        conexion.rollback()
        raise HTTPException(
            status_code=409,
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
        "hora_fin": hora_fin,
        "espacio": espacio[1],
        "costo_estimado": costo,
        "estado": "activa",
    }


# ---------------------------------------------------------------
# 3. GET /reservas?id_usuario=...
# ---------------------------------------------------------------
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
        print("Error al listar reservas:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar tus reservas")

    finally:
        cursor.close()
        conexion.close()

    return [_reserva_json(f) for f in filas]


# ---------------------------------------------------------------
# 4. POST /reservas/{id}/cancelar
# ---------------------------------------------------------------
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

    return {"mensaje": "Reserva cancelada"}