#recomendaciones.py: Endpoint del Motor de IA (CU-08). Sugiere parqueaderos segun los habitos del conductor.
import re
from datetime import date, datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.routers.parqueaderos import (
    ZONA, _a_local, _ahora_utc, _conectar, consultar_parqueaderos, expirar_sin_pago,
)
from app.utils.config import ESTADOS_PAGADAS
from app.utils.recomendador import recomendar
from app.utils.seguridad import solo_cliente
from app.utils.tarifas import minutos_cobrados

router_recomendaciones = APIRouter(prefix="/recomendaciones", tags=["Motor IA"])

HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
DIAS_HISTORIAL = 365
DIAS_POPULARIDAD = 90


@router_recomendaciones.get("")
def obtener_recomendaciones(
    hora: Optional[str] = Query(default=None, description="HH:MM de llegada (por defecto, ahora)"),
    fecha: Optional[str] = Query(default=None, description="AAAA-MM-DD (por defecto, hoy)"),
    tipo_vehiculo: Optional[Literal["carro", "moto"]] = None,
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lng: Optional[float] = Query(default=None, ge=-180, le=180),
    limite: int = Query(default=3, ge=1, le=10),
    usuario=Depends(solo_cliente),
):
    if hora is not None and not HORA.match(hora):
        raise HTTPException(status_code=400, detail="La hora debe tener el formato HH:MM (24 horas)")
    try:
        dia = date.fromisoformat(fecha) if fecha else datetime.now(ZONA).date()
    except ValueError:
        raise HTTPException(status_code=400, detail="La fecha debe tener el formato AAAA-MM-DD")

    hora_min = int(hora[:2]) * 60 + int(hora[3:5]) if hora else None
    ahora_utc = _ahora_utc()
    ahora_local = _a_local(ahora_utc)

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        expirar_sin_pago(cursor)
        conexion.commit()

        parqueaderos = consultar_parqueaderos(cursor, ahora_utc)

        # Historial del conductor: reservas pagadas con su hora de llegada y su permanencia real
        cursor.execute(
            """
            SELECT e.id_parqueadero, r.fecha_entrada, r.estado, e.tipo_vehiculo,
                es.fecha_hora_entrada, es.fecha_hora_salida
            FROM public.reservas r
            JOIN public.espacio e ON e.id_espacio = r.id_espacio
            LEFT JOIN public.entradas_salidas es ON es.id_reserva = r.id_reserva
            WHERE r.id_usuario = %s AND r.estado IN %s AND r.fecha_entrada >= %s
            ORDER BY r.fecha_entrada DESC
            LIMIT 500
            """,
            (usuario["id_usuario"], ESTADOS_PAGADAS, ahora_utc - timedelta(days=DIAS_HISTORIAL)),
        )
        historial = [
            {
                "id_parqueadero": f[0],
                "llegada": _a_local(f[1]),
                "estado": f[2],
                "tipo_vehiculo": f[3],
                "minutos_estadia": minutos_cobrados(f[4], f[5]) if f[4] and f[5] else None,
            }
            for f in cursor.fetchall()
        ]

        # Popularidad global (para el usuario nuevo)
        cursor.execute(
            """
            SELECT e.id_parqueadero, COUNT(*)
            FROM public.reservas r JOIN public.espacio e ON e.id_espacio = r.id_espacio
            WHERE r.estado IN %s AND r.fecha_entrada >= %s
            GROUP BY e.id_parqueadero
            """,
            (ESTADOS_PAGADAS, ahora_utc - timedelta(days=DIAS_POPULARIDAD)),
        )
        popularidad = {f[0]: f[1] for f in cursor.fetchall()}

        # Si no dice el tipo, se usa el de sus vehiculos registrados
        if not tipo_vehiculo:
            cursor.execute(
                "SELECT tipo_vehiculo, COUNT(*) FROM public.vehiculos WHERE id_usuario = %s "
                "GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
                (usuario["id_usuario"],),
            )
            fila = cursor.fetchone()
            if fila and not historial:
                tipo_vehiculo = fila[0]
    except HTTPException:
        raise
    except Exception as error:
        conexion.rollback()
        print("Error en el motor de recomendaciones:", repr(error))
        raise HTTPException(status_code=500, detail="No se pudieron calcular las recomendaciones")
    finally:
        cursor.close()
        conexion.close()

    # Las fechas de llegada del historial estan en hora local SIN zona (como _a_local las deja)
    ahora_naive = ahora_local.replace(tzinfo=None)
    try:
        return recomendar(
            historial, parqueaderos, popularidad, ahora_naive,
            hora_min=hora_min, es_finde=dia.weekday() >= 5,
            tipo_vehiculo=tipo_vehiculo, lat=lat, lng=lng, limite=limite,
        )
    except Exception as error:
        print("Error al puntuar las recomendaciones:", repr(error))
        raise HTTPException(status_code=500, detail="No se pudieron calcular las recomendaciones")