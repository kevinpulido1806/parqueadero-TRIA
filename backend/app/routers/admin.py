from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, EmailStr, Field

from app.routers.parqueaderos import (
    ZONA, DESFASE, HORA, SQL_OCUPADOS_AHORA, _a_local, _ahora_utc, _conectar, _hhmm, params_ocupados,
)
from app.utils.config import (
    DIAS_SUSCRIPCION, ESTADOS_PAGADAS, IVA_PORCENTAJE, VALOR_SUSCRIPCION, desglose_iva, sql_iva,
)
from app.utils import esquema
from app.utils.reportes import (
    cop, generar_pdf, grafica_barras, grafica_linea, grafica_ocupacion,
)
from app.utils.seguridad import requiere_rol
from app.utils.suscripciones import ahora_utc
from app.utils.tarifas import tarifas_json
from app.utils.usuarios import crear_usuario

router_admin = APIRouter(prefix="/admin", tags=["Administrador"])
solo_admin = requiere_rol("administrador")
admin_incluso_en_mora = requiere_rol("administrador", permitir_mora=True)


class TarifaTipo(BaseModel):
    minuto: int = Field(gt=0, le=1_000_000)
    plena: int = Field(gt=0, le=10_000_000)


class Tarifas(BaseModel):
    carro: TarifaTipo
    moto: TarifaTipo


class DatosParqueadero(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    direccion: Optional[str] = None
    sector: Optional[str] = None
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    apertura: str
    cierre: str
    tarifas: Tarifas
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


#utilidades

def _validar_horario(datos):
    _validar_tarifas(datos)
    if not HORA.match(datos.apertura) or not HORA.match(datos.cierre):
        raise HTTPException(status_code=400, detail="Las horas deben tener el formato HH:MM (24 horas)")
    if datos.cierre <= datos.apertura:
        raise HTTPException(status_code=400, detail="El cierre debe ser posterior a la apertura")


def _validar_tarifas(datos):
    for tipo in ("carro", "moto"):
        t = getattr(datos.tarifas, tipo)
        if t.plena < t.minuto:
            raise HTTPException(
                status_code=400,
                detail=f"La tarifa plena de {tipo} debe ser mayor o igual a la tarifa por minuto",
            )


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
                "INSERT INTO public.espacio (id_parqueadero, numero_espacio, tipo_vehiculo, estado) "
                "VALUES (%s, %s, %s, 'disponible')",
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
                WHERE id_espacio = %s AND estado IN ('sin_confirmar', 'confirmada')
                AND fecha_salida > %s
                UNION ALL
                SELECT 1 FROM public.entradas_salidas
                WHERE id_espacio = %s AND fecha_hora_salida IS NULL
                LIMIT 1
                """,
                (f[0], ahora, f[0]),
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
            f"""
            SELECT p.id_parqueadero, p.nombre, p.direccion, p.sector, p.latitud, p.longitud,
                p.apertura, p.cierre,
                p.tarifa_minuto_carro, p.tarifa_plena_carro, p.tarifa_minuto_moto, p.tarifa_plena_moto,
                e.tipo_vehiculo,
                COUNT(e.id_espacio) AS total,
                COUNT(e.id_espacio) FILTER (WHERE o.id_espacio IS NOT NULL) AS ocupados
            FROM public.parqueaderos p
            LEFT JOIN public.espacio e ON e.id_parqueadero = p.id_parqueadero
                                    AND e.estado <> 'mantenimiento'
            LEFT JOIN ({SQL_OCUPADOS_AHORA}) o ON o.id_espacio = e.id_espacio
            WHERE p.id_usuario = %s
            GROUP BY p.id_parqueadero, e.tipo_vehiculo
            ORDER BY p.id_parqueadero
            """,
            (*params_ocupados(ahora), admin["id_usuario"]),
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
            "tarifas": tarifas_json(f[8:12]),
            "cupos": {"carro": {"total": 0, "ocupados": 0}, "moto": {"total": 0, "ocupados": 0}},
        })
        if f[12] in ("carro", "moto"):
            p["cupos"][f[12]] = {"total": f[13], "ocupados": f[14]}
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
            tarifa_minuto_carro, tarifa_plena_carro, tarifa_minuto_moto, tarifa_plena_moto,
            capacidad_total, activo)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
            RETURNING id_parqueadero
            """,
            (admin["id_usuario"], datos.nombre.strip(), datos.direccion, datos.sector,
            datos.latitud, datos.longitud, datos.apertura, datos.cierre,
            datos.tarifas.carro.minuto, datos.tarifas.carro.plena,
            datos.tarifas.moto.minuto, datos.tarifas.moto.plena,
            datos.cupos_carro + datos.cupos_moto),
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
                tarifa_minuto_carro=%s, tarifa_plena_carro=%s,
                tarifa_minuto_moto=%s, tarifa_plena_moto=%s, capacidad_total=%s
            WHERE id_parqueadero = %s
            """,
            (datos.nombre.strip(), datos.direccion, datos.sector, datos.latitud, datos.longitud,
            datos.apertura, datos.cierre,
            datos.tarifas.carro.minuto, datos.tarifas.carro.plena,
            datos.tarifas.moto.minuto, datos.tarifas.moto.plena,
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

def datos_metricas(cursor, ids, dias):
    """Todo lo que muestran las metricas y el PDF del admin. Ingresos = cargos de reserva
    ($2.000 + IVA) + cobros de salida (incluye ocasionales). Se separa el IVA recaudado."""
    fechas, inicio = _dias(dias)
    ahora = _ahora_utc()

    cursor.execute(
        f"""
        SELECT p.nombre, e.tipo_vehiculo, COUNT(e.id_espacio),
            COUNT(e.id_espacio) FILTER (WHERE o.id_espacio IS NOT NULL)
        FROM public.parqueaderos p
        JOIN public.espacio e ON e.id_parqueadero = p.id_parqueadero AND e.estado <> 'mantenimiento'
        LEFT JOIN ({SQL_OCUPADOS_AHORA}) o ON o.id_espacio = e.id_espacio
        WHERE p.id_parqueadero = ANY(%s)
        GROUP BY p.nombre, e.tipo_vehiculo ORDER BY p.nombre
        """,
        (*params_ocupados(ahora), ids),
    )
    ocupacion = {}
    for f in cursor.fetchall():
        o = ocupacion.setdefault(f[0], {"parqueadero": f[0], "total": 0, "ocupados": 0})
        o["total"] += f[2]
        o["ocupados"] += f[3]

    cursor.execute(
        f"""
        SELECT (pg.fecha_pago - interval '5 hours')::date,
            SUM(pg.valor),
            SUM(pg.valor) FILTER (WHERE COALESCE(pg.origen, 'reserva') = 'reserva'),
            SUM(pg.valor) FILTER (WHERE pg.origen = 'salida'),
            SUM({sql_iva('pg')})
        FROM public.pagos pg
        WHERE pg.id_parqueadero = ANY(%s) AND pg.estado_pago = 'aprobado' AND pg.fecha_pago >= %s
        GROUP BY 1
        """,
        (ids, inicio),
    )
    filas_ingresos = cursor.fetchall()
    ingresos = _serie(fechas, filas_ingresos, 1)
    iva_por_dia = _serie(fechas, filas_ingresos, 4)
    ingresos_reservas = sum(float(f[2] or 0) for f in filas_ingresos)
    ingresos_parqueo = sum(float(f[3] or 0) for f in filas_ingresos)
    iva_recaudado = sum(float(f[4] or 0) for f in filas_ingresos)

    cursor.execute(
        """
        SELECT (r.fecha_entrada - interval '5 hours')::date, COUNT(*)
        FROM public.reservas r JOIN public.espacio e ON e.id_espacio = r.id_espacio
        WHERE e.id_parqueadero = ANY(%s) AND r.estado IN %s AND r.fecha_entrada >= %s
        GROUP BY 1
        """,
        (ids, ESTADOS_PAGADAS, inicio),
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
        WHERE e.id_parqueadero = ANY(%s) AND r.estado IN %s AND r.fecha_entrada >= %s
        GROUP BY 1
        """,
        (ids, ESTADOS_PAGADAS, inicio),
    )
    horas = {f[0]: f[1] for f in cursor.fetchall()}
    por_hora = [{"hora": f"{h:02d}:00", "valor": horas.get(h, 0)} for h in range(24)]

    total_ingresos = sum(d["valor"] for d in ingresos)
    return {
        "ocupacion": list(ocupacion.values()),
        "ingresos_por_dia": ingresos,
        "iva_por_dia": iva_por_dia,
        "reservas_por_dia": reservas,
        "vehiculos_por_dia": vehiculos,
        "por_hora": por_hora,
        "totales": {
            "ingresos": total_ingresos,
            "ingresos_netos": total_ingresos - iva_recaudado,
            "iva_recaudado": iva_recaudado,
            "iva_porcentaje": IVA_PORCENTAJE,
            "ingresos_reservas": ingresos_reservas,
            "ingresos_parqueo": ingresos_parqueo,
            "reservas": sum(d["valor"] for d in reservas),
            "vehiculos": sum(d["valor"] for d in vehiculos),
        },
    }


METRICAS_VACIAS = {
    "ocupacion": [], "ingresos_por_dia": [], "iva_por_dia": [], "reservas_por_dia": [],
    "vehiculos_por_dia": [], "por_hora": [],
    "totales": {"ingresos": 0, "ingresos_netos": 0, "iva_recaudado": 0, "iva_porcentaje": IVA_PORCENTAJE,
                "ingresos_reservas": 0, "ingresos_parqueo": 0, "reservas": 0, "vehiculos": 0},
}


def _ids_permitidos(cursor, admin, id_parqueadero):
    cursor.execute("SELECT id_parqueadero FROM public.parqueaderos WHERE id_usuario = %s",
                (admin["id_usuario"],))
    ids = [f[0] for f in cursor.fetchall()]
    if id_parqueadero is not None:
        if id_parqueadero not in ids:
            raise HTTPException(status_code=404, detail="Ese parqueadero no existe o no es tuyo")
        ids = [id_parqueadero]
    return ids


@router_admin.get("/metricas")
def metricas(dias: int = Query(30, ge=7, le=90), id_parqueadero: Optional[int] = None,
            admin=Depends(solo_admin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        ids = _ids_permitidos(cursor, admin, id_parqueadero)
        if not ids:
            return METRICAS_VACIAS
        return datos_metricas(cursor, ids, dias)
    except HTTPException:
        raise
    except Exception as error:
        print("Error en metricas del admin:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar las metricas")
    finally:
        cursor.close()
        conexion.close()


@router_admin.get("/reporte-pdf")
def reporte_pdf(dias: int = Query(30, ge=7, le=90), id_parqueadero: Optional[int] = None,
                admin=Depends(solo_admin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        ids = _ids_permitidos(cursor, admin, id_parqueadero)
        if not ids:
            raise HTTPException(status_code=404, detail="Todavia no tienes parqueaderos para reportar")
        d = datos_metricas(cursor, ids, dias)
        nombre = None
        if id_parqueadero is not None:
            cursor.execute("SELECT nombre FROM public.parqueaderos WHERE id_parqueadero = %s",
                        (id_parqueadero,))
            nombre = cursor.fetchone()[0]
    except HTTPException:
        raise
    except Exception as error:
        print("Error al preparar el reporte del admin:", error)
        raise HTTPException(status_code=500, detail="No se pudo generar el reporte")
    finally:
        cursor.close()
        conexion.close()

    try:
        t = d["totales"]
        fechas = [x["fecha"] for x in d["ingresos_por_dia"]]
        graficas = [
            grafica_ocupacion("Ocupacion actual por parqueadero", d["ocupacion"]),
            grafica_linea("Ingresos por dia (IVA incluido)", fechas,
                        [x["valor"] for x in d["ingresos_por_dia"]], moneda=True),
            grafica_linea(f"IVA recaudado por dia ({IVA_PORCENTAJE}%)", fechas,
                        [x["valor"] for x in d["iva_por_dia"]], moneda=True, color="#7c3aed"),
            grafica_barras("Reservas por dia", [f[5:] for f in fechas],
                        [x["valor"] for x in d["reservas_por_dia"]], color="#16a34a"),
            grafica_barras("Horas pico (reservas por hora de llegada)",
                        [x["hora"][:2] for x in d["por_hora"]], [x["valor"] for x in d["por_hora"]],
                        color="#f59e0b"),
        ]
        pdf = generar_pdf(
            f"Reporte del administrador - {nombre or 'todos mis parqueaderos'}",
            f"Ultimos {dias} dias",
            [
                ("Ingresos totales (con IVA)", cop(t["ingresos"])),
                ("Ingresos netos (sin IVA)", cop(t["ingresos_netos"])),
                (f"IVA recaudado ({IVA_PORCENTAJE}%)", cop(t["iva_recaudado"])),
                ("Cargos de reserva", cop(t["ingresos_reservas"])),
                ("Cobros de parqueo", cop(t["ingresos_parqueo"])),
                ("Reservas pagadas", str(int(t["reservas"]))),
                ("Vehiculos que ingresaron", str(int(t["vehiculos"]))),
            ],
            graficas,
        )
    except Exception as error:
        print("Error al generar el PDF del admin:", error)
        raise HTTPException(status_code=500, detail="No se pudo generar el reporte")

    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="reporte-tria-{dias}-dias.pdf"'},
    )

# ------------------------------------------------------------- suscripcion (CU-20)

def _iso(valor):
    return _a_local(valor).isoformat(timespec="minutes") if valor else None


def _estado_suscripcion(cursor, id_admin):
    cursor.execute(
        """
        SELECT s.valor_mensual, s.fecha_pago, s.vence, NULL,
            u.activo, COALESCE(u.desactivado_por_mora, FALSE)
        FROM public.usuarios u
        LEFT JOIN public.suscripciones s ON s.id_usuario = u.id_usuario
        WHERE u.id_usuario = %s
        """,
        (id_admin,),
    )
    f = cursor.fetchone()
    valor = int(f[0]) if f and f[0] is not None else VALOR_SUSCRIPCION
    subtotal, iva, total = desglose_iva(valor)
    vence = f[2] if f else None
    ahora = ahora_utc()
    en_mora = bool(f and (f[5] or (vence and vence < ahora)))
    dias_restantes = (vence - ahora).days if vence and vence >= ahora else 0

    columnas = "subtotal, iva" if esquema.COLUMNAS["suscripcion_iva"] else "NULL, NULL"
    cursor.execute(
        f"""
        SELECT fecha_pago, valor, {columnas}, metodo_pago
        FROM public.pagos_suscripcion WHERE id_usuario = %s
        ORDER BY fecha_pago DESC LIMIT 12
        """,
        (id_admin,),
    )
    historial = []
    for p in cursor.fetchall():
        sub = int(p[2]) if p[2] is not None else int(p[1])
        iva_p = int(p[3]) if p[3] is not None else 0
        historial.append({"fecha": _iso(p[0]), "subtotal": sub, "iva": iva_p, "total": int(p[1]), "metodo": p[4]})

    return {
        "estado": "en_mora" if en_mora else ("al_dia" if f and f[1] else "sin_pago"),
        "en_mora": en_mora,
        "cuenta_activa": bool(f and f[4]),
        "valor_mensual": subtotal,
        "iva_porcentaje": IVA_PORCENTAJE,
        "iva": iva,
        "total": total,
        "ultimo_pago": _iso(f[1]) if f else None,
        "vence": _iso(vence),
        "dias_restantes": dias_restantes,
        "dias_por_pago": DIAS_SUSCRIPCION,
        "historial": historial,
    }


@router_admin.get("/suscripcion")
def mi_suscripcion(admin=Depends(admin_incluso_en_mora)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        return _estado_suscripcion(cursor, admin["id_usuario"])
    except Exception as error:
        print("Error al consultar la suscripcion:", error)
        raise HTTPException(status_code=500, detail="No se pudo cargar tu suscripcion")
    finally:
        cursor.close()
        conexion.close()


@router_admin.post("/suscripcion/pagar")
def pagar_suscripcion(admin=Depends(admin_incluso_en_mora)):
    """Crea el Checkout Pro de la mensualidad (base + IVA 19%). Se abre en una pestaña nueva."""
    from app.routers.pagos import crear_preferencia, referencia_suscripcion

    if not esquema.COLUMNAS["ultima_referencia"]:
        raise HTTPException(
            status_code=500,
            detail="Falta actualizar la base de datos (docs/migracion_iva_ia.sql). Avisa al equipo de desarrollo",
        )
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        estado = _estado_suscripcion(cursor, admin["id_usuario"])
        referencia = referencia_suscripcion(admin["id_usuario"], estado["total"])
        enlace = crear_preferencia(
            f"Suscripcion mensual TRIA (incluye IVA {IVA_PORCENTAJE}%)", estado["total"], referencia,
            "/admin?suscripcion=resultado", f"susc-{admin['id_usuario']}",
        )
        cursor.execute(
            """
            INSERT INTO public.suscripciones (id_usuario, valor_mensual, ultima_referencia)
            VALUES (%s, %s, %s)
            ON CONFLICT (id_usuario) DO UPDATE SET ultima_referencia = EXCLUDED.ultima_referencia
            """,
            (admin["id_usuario"], estado["valor_mensual"], referencia),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al iniciar el pago de la suscripcion:", error)
        raise HTTPException(status_code=500, detail="No se pudo iniciar el pago")
    finally:
        cursor.close()
        conexion.close()
    return {"init_point": enlace, "subtotal": estado["valor_mensual"], "iva": estado["iva"], "total": estado["total"]}


@router_admin.post("/suscripcion/verificar")
def verificar_suscripcion(payment_id: Optional[str] = Query(default=None), admin=Depends(admin_incluso_en_mora)):
    """Respaldo del webhook: consulta a Mercado Pago el ultimo pago de la mensualidad."""
    from app.routers.pagos import buscar_pagos_mp, resultado_busqueda

    if not esquema.COLUMNAS["ultima_referencia"]:
        return {"pagada": False, "motivo": "Falta actualizar la base de datos (docs/migracion_iva_ia.sql)"}
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT ultima_referencia FROM public.suscripciones WHERE id_usuario = %s",
                    (admin["id_usuario"],))
        fila = cursor.fetchone()
    finally:
        cursor.close()
        conexion.close()

    if not fila or not fila[0]:
        return {"pagada": False, "motivo": "Todavia no has iniciado un pago de la mensualidad"}
    resultado = resultado_busqueda(buscar_pagos_mp(fila[0], payment_id))

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        resultado["suscripcion"] = _estado_suscripcion(cursor, admin["id_usuario"])
    finally:
        cursor.close()
        conexion.close()
    return resultado