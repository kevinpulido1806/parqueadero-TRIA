from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field

from app.routers.parqueaderos import (
    ZONA, DESFASE, ESTADOS_ACTIVOS, HORA, _ahora_utc, _conectar, _hhmm,
)
from app.utils.seguridad import requiere_rol
from app.utils.usuarios import crear_usuario

router_admin = APIRouter(prefix="/admin", tags=["Administrador"])
solo_admin = requiere_rol("administrador")


class DatosParqueadero(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    direccion: Optional[str] = None
    sector: Optional[str] = None
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    apertura: str
    cierre: str
    tarifa_carro: int = Field(ge=0, le=1_000_000)
    tarifa_moto: int = Field(ge=0, le=1_000_000)
    cupos_carro: int = Field(ge=0, le=500)
    cupos_moto: int = Field(ge=0, le=500)


class DatosOperador(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    correo: EmailStr
    clave: str
    id_parqueadero: int


class CambiosOperador(BaseModel):
    activo: Optional[bool] = None
    id_parqueadero: Optional[int] = None


# ---------------------------------------------------------------- utilidades

def _validar_horario(datos):
    if not HORA.match(datos.apertura) or not HORA.match(datos.cierre):
        raise HTTPException(status_code=400, detail="Las horas deben tener el formato HH:MM (24 horas)")
    if datos.cierre <= datos.apertura:
        raise HTTPException(status_code=400, detail="El cierre debe ser posterior a la apertura")


def _parqueadero_propio(cursor, id_parqueadero, id_admin, bloquear=False):
    cursor.execute(
        f"SELECT 1 FROM public.parqueaderos WHERE id_parqueadero = %s AND id_usuario = %s"
        f"{' FOR UPDATE' if bloquear else ''}",
        (id_parqueadero, id_admin),
    )
    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="Ese parqueadero no existe o no es tuyo")


def _ajustar_cupos(cursor, id_parqueadero, tipo, deseado, ahora):
    """Deja `deseado` espacios activos de ese tipo.
    Subir: reactiva los que estaban en mantenimiento y crea los que falten.
    Bajar: pone en mantenimiento los de numero mas alto que no tengan reservas vigentes."""
    prefijo = "C" if tipo == "carro" else "M"
    cursor.execute(
        """
        SELECT id_espacio, numero_espacio, estado FROM public.espacio
        WHERE id_parqueadero = %s AND tipo_vehiculo = %s ORDER BY id_espacio
        """,
        (id_parqueadero, tipo),
    )
    filas = cursor.fetchall()
    activos = [f for f in filas if f[2] != "mantenimiento"]
    inactivos = [f for f in filas if f[2] == "mantenimiento"]

    if deseado > len(activos):
        faltan = deseado - len(activos)
        for f in inactivos[:faltan]:
            cursor.execute("UPDATE public.espacio SET estado = 'disponible' WHERE id_espacio = %s", (f[0],))
        faltan -= min(faltan, len(inactivos))
        usados = {f[1] for f in filas}
        n = len(filas)
        while faltan > 0:
            n += 1
            numero = f"{prefijo}-{n:02d}"
            if numero in usados:
                continue
            cursor.execute(
                "INSERT INTO public.espacio (id_parqueadero, numero_espacio, tipo_vehiculo) VALUES (%s, %s, %s)",
                (id_parqueadero, numero, tipo),
            )
            faltan -= 1

    elif deseado < len(activos):
        quitar = len(activos) - deseado
        elegidos = []
        for f in reversed(activos):
            cursor.execute(
                """
                SELECT 1 FROM public.reservas
                WHERE id_espacio = %s AND estado IN %s AND fecha_salida > %s LIMIT 1
                """,
                (f[0], ESTADOS_ACTIVOS, ahora),
            )
            if not cursor.fetchone():
                elegidos.append(f[0])
            if len(elegidos) == quitar:
                break
        if len(elegidos) < quitar:
            raise HTTPException(
                status_code=409,
                detail=f"No se pueden quitar {quitar} cupos de {tipo}: hay reservas vigentes en esos espacios",
            )
        for id_espacio in elegidos:
            cursor.execute("UPDATE public.espacio SET estado = 'mantenimiento' WHERE id_espacio = %s", (id_espacio,))


def _dias(n):
    """Lista de fechas locales de los ultimos n dias y el instante UTC en que empieza el primero."""
    hoy = datetime.now(ZONA).date()
    fechas = [hoy - timedelta(days=i) for i in range(n - 1, -1, -1)]
    inicio_utc = datetime(fechas[0].year, fechas[0].month, fechas[0].day) + DESFASE
    return fechas, inicio_utc


def _serie(fechas, filas, campo=1):
    por_dia = {f[0]: f[campo] for f in filas}
    return [{"fecha": d.isoformat(), "valor": float(por_dia.get(d, 0) or 0)} for d in fechas]


# ------------------------------------------------------------- parqueaderos

@router_admin.get("/parqueaderos")
def mis_parqueaderos(admin=Depends(solo_admin)):
    ahora = _ahora_utc()
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT p.id_parqueadero, p.nombre, p.direccion, p.sector, p.latitud, p.longitud,
                   p.apertura, p.cierre, p.tarifa_carro, p.tarifa_moto,
                   e.tipo_vehiculo,
                   COUNT(e.id_espacio) AS total,
                   COUNT(e.id_espacio) FILTER (WHERE o.id_espacio IS NOT NULL) AS ocupados
            FROM public.parqueaderos p
            LEFT JOIN public.espacio e ON e.id_parqueadero = p.id_parqueadero
                                      AND e.estado <> 'mantenimiento'
            LEFT JOIN (
                SELECT DISTINCT id_espacio FROM public.reservas
                WHERE estado IN ('sin_confirmar', 'confirmada')
                  AND fecha_entrada <= %s AND fecha_salida > %s
            ) o ON o.id_espacio = e.id_espacio
            WHERE p.id_usuario = %s
            GROUP BY p.id_parqueadero, e.tipo_vehiculo
            ORDER BY p.id_parqueadero
            """,
            (ahora, ahora, admin["id_usuario"]),
        )
        filas = cursor.fetchall()
    except Exception as error:
        print("Error al listar parqueaderos del admin:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar tus parqueaderos")
    finally:
        cursor.close()
        conexion.close()

    resultado = {}
    for f in filas:
        p = resultado.setdefault(f[0], {
            "id": f[0], "nombre": f[1], "direccion": f[2], "sector": f[3],
            "latitud": float(f[4]) if f[4] is not None else None,
            "longitud": float(f[5]) if f[5] is not None else None,
            "apertura": _hhmm(f[6]), "cierre": _hhmm(f[7]),
            "tarifa_carro": f[8], "tarifa_moto": f[9],
            "cupos": {"carro": {"total": 0, "ocupados": 0}, "moto": {"total": 0, "ocupados": 0}},
        })
        if f[10] in ("carro", "moto"):
            p["cupos"][f[10]] = {"total": f[11], "ocupados": f[12]}
    return list(resultado.values())


@router_admin.post("/parqueaderos")
def crear_parqueadero(datos: DatosParqueadero, admin=Depends(solo_admin)):
    _validar_horario(datos)
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO public.parqueaderos
            (id_usuario, nombre, direccion, sector, latitud, longitud, apertura, cierre,
             tarifa_carro, tarifa_moto, capacidad_total)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id_parqueadero
            """,
            (admin["id_usuario"], datos.nombre.strip(), datos.direccion, datos.sector,
             datos.latitud, datos.longitud, datos.apertura, datos.cierre,
             datos.tarifa_carro, datos.tarifa_moto, datos.cupos_carro + datos.cupos_moto),
        )
        id_nuevo = cursor.fetchone()[0]
        ahora = _ahora_utc()
        _ajustar_cupos(cursor, id_nuevo, "carro", datos.cupos_carro, ahora)
        _ajustar_cupos(cursor, id_nuevo, "moto", datos.cupos_moto, ahora)
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al crear parqueadero:", error)
        raise HTTPException(status_code=500, detail="No se pudo crear el parqueadero")
    finally:
        cursor.close()
        conexion.close()
    return {"id": id_nuevo, "mensaje": "Parqueadero creado"}


@router_admin.put("/parqueaderos/{id_parqueadero}")
def actualizar_parqueadero(id_parqueadero: int, datos: DatosParqueadero, admin=Depends(solo_admin)):
    _validar_horario(datos)
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        _parqueadero_propio(cursor, id_parqueadero, admin["id_usuario"], bloquear=True)
        cursor.execute(
            """
            UPDATE public.parqueaderos
            SET nombre=%s, direccion=%s, sector=%s, latitud=%s, longitud=%s, apertura=%s, cierre=%s,
                tarifa_carro=%s, tarifa_moto=%s, capacidad_total=%s
            WHERE id_parqueadero = %s
            """,
            (datos.nombre.strip(), datos.direccion, datos.sector, datos.latitud, datos.longitud,
             datos.apertura, datos.cierre, datos.tarifa_carro, datos.tarifa_moto,
             datos.cupos_carro + datos.cupos_moto, id_parqueadero),
        )
        ahora = _ahora_utc()
        _ajustar_cupos(cursor, id_parqueadero, "carro", datos.cupos_carro, ahora)
        _ajustar_cupos(cursor, id_parqueadero, "moto", datos.cupos_moto, ahora)
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al actualizar parqueadero:", error)
        raise HTTPException(status_code=500, detail="No se pudo guardar el parqueadero")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": "Parqueadero actualizado"}


# --------------------------------------------------------------- operadores

@router_admin.get("/operadores")
def mis_operadores(admin=Depends(solo_admin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT u.id_usuario, u.nombre, u.correo, u.activo, p.id_parqueadero, p.nombre
            FROM public.usuarios u
            JOIN public.parqueaderos p ON p.id_parqueadero = u.id_parqueadero
            WHERE p.id_usuario = %s AND lower(u.rol) = 'operador'
            ORDER BY u.nombre
            """,
            (admin["id_usuario"],),
        )
        filas = cursor.fetchall()
    except Exception as error:
        print("Error al listar operadores:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar los operadores")
    finally:
        cursor.close()
        conexion.close()
    return [
        {"id": f[0], "nombre": f[1], "correo": f[2], "activo": f[3],
         "id_parqueadero": f[4], "parqueadero": f[5]}
        for f in filas
    ]


@router_admin.post("/operadores")
def crear_operador(datos: DatosOperador, admin=Depends(solo_admin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        _parqueadero_propio(cursor, datos.id_parqueadero, admin["id_usuario"])
        id_nuevo = crear_usuario(cursor, datos.nombre, datos.correo, datos.clave,
                                 "operador", datos.id_parqueadero)
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al crear operador:", error)
        raise HTTPException(status_code=500, detail="No se pudo crear el operador")
    finally:
        cursor.close()
        conexion.close()
    return {"id": id_nuevo, "mensaje": "Operador creado. En su primer ingreso vinculara Microsoft Authenticator"}


@router_admin.patch("/operadores/{id_operador}")
def cambiar_operador(id_operador: int, cambios: CambiosOperador, admin=Depends(solo_admin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT 1 FROM public.usuarios u
            JOIN public.parqueaderos p ON p.id_parqueadero = u.id_parqueadero
            WHERE u.id_usuario = %s AND lower(u.rol) = 'operador' AND p.id_usuario = %s
            FOR UPDATE OF u
            """,
            (id_operador, admin["id_usuario"]),
        )
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Ese operador no existe o no es tuyo")
        if cambios.id_parqueadero is not None:
            _parqueadero_propio(cursor, cambios.id_parqueadero, admin["id_usuario"])
            cursor.execute("UPDATE public.usuarios SET id_parqueadero = %s WHERE id_usuario = %s",
                           (cambios.id_parqueadero, id_operador))
        if cambios.activo is not None:
            cursor.execute("UPDATE public.usuarios SET activo = %s WHERE id_usuario = %s",
                           (cambios.activo, id_operador))
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al cambiar operador:", error)
        raise HTTPException(status_code=500, detail="No se pudo actualizar el operador")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": "Operador actualizado"}


# ----------------------------------------------------------------- metricas

@router_admin.get("/metricas")
def metricas(dias: int = Query(30, ge=7, le=90), id_parqueadero: Optional[int] = None,
             admin=Depends(solo_admin)):
    fechas, inicio = _dias(dias)
    ahora = _ahora_utc()
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT id_parqueadero FROM public.parqueaderos WHERE id_usuario = %s",
                       (admin["id_usuario"],))
        ids = [f[0] for f in cursor.fetchall()]
        if id_parqueadero is not None:
            if id_parqueadero not in ids:
                raise HTTPException(status_code=404, detail="Ese parqueadero no existe o no es tuyo")
            ids = [id_parqueadero]
        if not ids:
            return {"ocupacion": [], "ingresos_por_dia": [], "reservas_por_dia": [],
                    "vehiculos_por_dia": [], "por_hora": [], "totales": {"ingresos": 0, "reservas": 0, "vehiculos": 0}}

        cursor.execute(
            """
            SELECT p.nombre, e.tipo_vehiculo, COUNT(e.id_espacio),
                   COUNT(e.id_espacio) FILTER (WHERE o.id_espacio IS NOT NULL)
            FROM public.parqueaderos p
            JOIN public.espacio e ON e.id_parqueadero = p.id_parqueadero AND e.estado <> 'mantenimiento'
            LEFT JOIN (
                SELECT DISTINCT id_espacio FROM public.reservas
                WHERE estado IN ('sin_confirmar', 'confirmada')
                  AND fecha_entrada <= %s AND fecha_salida > %s
            ) o ON o.id_espacio = e.id_espacio
            WHERE p.id_parqueadero = ANY(%s)
            GROUP BY p.nombre, e.tipo_vehiculo ORDER BY p.nombre
            """,
            (ahora, ahora, ids),
        )
        ocupacion = {}
        for f in cursor.fetchall():
            o = ocupacion.setdefault(f[0], {"parqueadero": f[0], "total": 0, "ocupados": 0})
            o["total"] += f[2]
            o["ocupados"] += f[3]

        cursor.execute(
            """
            SELECT (pg.fecha_pago - interval '5 hours')::date, SUM(pg.valor)
            FROM public.pagos pg
            JOIN public.reservas r ON r.id_reserva = pg.id_reserva
            JOIN public.espacio e ON e.id_espacio = r.id_espacio
            WHERE e.id_parqueadero = ANY(%s) AND pg.estado_pago = 'aprobado' AND pg.fecha_pago >= %s
            GROUP BY 1
            """,
            (ids, inicio),
        )
        ingresos = _serie(fechas, cursor.fetchall())

        cursor.execute(
            """
            SELECT (r.fecha_entrada - interval '5 hours')::date, COUNT(*)
            FROM public.reservas r JOIN public.espacio e ON e.id_espacio = r.id_espacio
            WHERE e.id_parqueadero = ANY(%s) AND r.estado = 'confirmada' AND r.fecha_entrada >= %s
            GROUP BY 1
            """,
            (ids, inicio),
        )
        reservas = _serie(fechas, cursor.fetchall())

        cursor.execute(
            """
            SELECT (es.fecha_hora_entrada - interval '5 hours')::date, COUNT(*)
            FROM public.entradas_salidas es JOIN public.espacio e ON e.id_espacio = es.id_espacio
            WHERE e.id_parqueadero = ANY(%s) AND es.fecha_hora_entrada >= %s
            GROUP BY 1
            """,
            (ids, inicio),
        )
        vehiculos = _serie(fechas, cursor.fetchall())

        cursor.execute(
            """
            SELECT EXTRACT(hour FROM r.fecha_entrada - interval '5 hours')::int, COUNT(*)
            FROM public.reservas r JOIN public.espacio e ON e.id_espacio = r.id_espacio
            WHERE e.id_parqueadero = ANY(%s) AND r.estado = 'confirmada' AND r.fecha_entrada >= %s
            GROUP BY 1
            """,
            (ids, inicio),
        )
        horas = {f[0]: f[1] for f in cursor.fetchall()}
        por_hora = [{"hora": f"{h:02d}:00", "valor": horas.get(h, 0)} for h in range(24)]
    except HTTPException:
        raise
    except Exception as error:
        print("Error en metricas del admin:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar las metricas")
    finally:
        cursor.close()
        conexion.close()

    return {
        "ocupacion": list(ocupacion.values()),
        "ingresos_por_dia": ingresos,
        "reservas_por_dia": reservas,
        "vehiculos_por_dia": vehiculos,
        "por_hora": por_hora,
        "totales": {
            "ingresos": sum(d["valor"] for d in ingresos),
            "reservas": sum(d["valor"] for d in reservas),
            "vehiculos": sum(d["valor"] for d in vehiculos),
        },
    }