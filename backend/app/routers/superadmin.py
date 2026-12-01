from datetime import timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from psycopg2 import errors as pg_errors
from pydantic import BaseModel, EmailStr, Field

from app.routers.admin import _dias, _serie
from app.routers.parqueaderos import _a_local, _conectar
from app.utils.config import (
    DIAS_SUSCRIPCION, IVA_PORCENTAJE, VALOR_SUSCRIPCION, desglose_iva, sql_iva, sql_iva_suscripcion,
)
from app.utils.reportes import cop, generar_pdf, grafica_barras, grafica_linea
from app.utils.seguridad import requiere_rol
from app.utils.suscripciones import ahora_utc, aplicar_mora, registrar_pago_suscripcion
from app.utils.usuarios import crear_usuario

router_superadmin = APIRouter(prefix="/superadmin", tags=["Superadmin"])
solo_superadmin = requiere_rol("superadmin")


class DatosAdmin(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    correo: EmailStr
    clave: str
    rol: Literal["administrador", "superadmin"] = "administrador"


class CambioEstado(BaseModel):
    activo: bool


class CambioSuscripcion(BaseModel):
    valor_mensual: int = Field(gt=0, le=100_000_000)


def _iso(valor):
    return _a_local(valor).isoformat(timespec="minutes") if valor else None


def _usuario_gestionable(cursor, id_usuario, yo):
    """Devuelve el rol del usuario; no se puede tocar a un superadmin ni a uno mismo."""
    if id_usuario == yo["id_usuario"]:
        raise HTTPException(status_code=400, detail="No puedes hacer esto con tu propia cuenta")
    cursor.execute("SELECT lower(rol) FROM public.usuarios WHERE id_usuario = %s FOR UPDATE", (id_usuario,))
    fila = cursor.fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="El usuario no existe")
    if fila[0] == "superadmin":
        raise HTTPException(status_code=403, detail="No se pueden modificar cuentas de superadmin")
    return fila[0]


@router_superadmin.get("/usuarios")
def listar_usuarios(rol: Optional[str] = None, yo=Depends(solo_superadmin)):
    consulta = """
        SELECT u.id_usuario, u.nombre, u.correo, lower(u.rol), u.activo, u.fecha_registro, p.nombre
        FROM public.usuarios u
        LEFT JOIN public.parqueaderos p ON p.id_parqueadero = u.id_parqueadero
    """
    params = []
    if rol:
        consulta += " WHERE lower(u.rol) = %s"
        params.append(rol.lower())
    consulta += " ORDER BY u.id_usuario DESC LIMIT 500"

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(consulta, params)
        filas = cursor.fetchall()
    except Exception as error:
        print("Error al listar usuarios:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar los usuarios")
    finally:
        cursor.close()
        conexion.close()
    return [
        {"id": f[0], "nombre": f[1], "correo": f[2], "rol": f[3], "activo": f[4],
        "registro": _iso(f[5]), "parqueadero": f[6]}
        for f in filas
    ]


@router_superadmin.post("/usuarios")
def crear_admin(datos: DatosAdmin, yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        id_nuevo = crear_usuario(cursor, datos.nombre, datos.correo, datos.clave, datos.rol)
        # Solo los administradores de parqueadero pagan suscripcion; el superadmin no
        if datos.rol == "administrador":
            cursor.execute(
                """
                INSERT INTO public.suscripciones (id_usuario, valor_mensual, vence)
                VALUES (%s, %s, %s)
                """,
                (id_nuevo, VALOR_SUSCRIPCION, ahora_utc() + timedelta(days=DIAS_SUSCRIPCION)),
            )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al crear cuenta de administrador/superadmin:", error)
        raise HTTPException(status_code=500, detail="No se pudo crear la cuenta")
    finally:
        cursor.close()
        conexion.close()
    nombre_rol = "Superadmin" if datos.rol == "superadmin" else "Administrador"
    return {"id": id_nuevo, "mensaje": f"{nombre_rol} creado. En su primer ingreso vinculara Microsoft Authenticator"}


@router_superadmin.patch("/usuarios/{id_usuario}")
def activar_usuario(id_usuario: int, cambio: CambioEstado, yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        _usuario_gestionable(cursor, id_usuario, yo)
        cursor.execute(
            """
            UPDATE public.usuarios
            SET activo = %s, desactivado_por_mora = CASE WHEN %s THEN FALSE ELSE desactivado_por_mora END
            WHERE id_usuario = %s
            """,
            (cambio.activo, cambio.activo, id_usuario),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al activar usuario:", error)
        raise HTTPException(status_code=500, detail="No se pudo actualizar la cuenta")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": "Cuenta activada" if cambio.activo else "Cuenta desactivada"}


def _borrar_opcional(cursor, sql, params):
    """Borra de una tabla que puede no existir o tener otro esquema, sin romper la transaccion."""
    cursor.execute("SAVEPOINT opcional")
    try:
        cursor.execute(sql, params)
        cursor.execute("RELEASE SAVEPOINT opcional")
    except (pg_errors.UndefinedTable, pg_errors.UndefinedColumn):
        cursor.execute("ROLLBACK TO SAVEPOINT opcional")


@router_superadmin.delete("/usuarios/{id_usuario}")
def eliminar_usuario(id_usuario: int, yo=Depends(solo_superadmin)):
    """Eliminacion DEFINITIVA en cascada, todo en una transaccion."""
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        rol = _usuario_gestionable(cursor, id_usuario, yo)

        # Si es administrador: sus parqueaderos, espacios y todo lo que paso en ellos
        if rol == "administrador":
            cursor.execute("SELECT id_parqueadero FROM public.parqueaderos WHERE id_usuario = %s",
                        (id_usuario,))
            parqueaderos = [f[0] for f in cursor.fetchall()]
            if parqueaderos:
                cursor.execute("SELECT id_espacio FROM public.espacio WHERE id_parqueadero = ANY(%s)",
                            (parqueaderos,))
                espacios = [f[0] for f in cursor.fetchall()]
                cursor.execute("SELECT id_reserva FROM public.reservas WHERE id_espacio = ANY(%s)",
                            (espacios,))
                reservas = [f[0] for f in cursor.fetchall()]

                # Primero los pagos (pueden apuntar a reservas y a registros de entrada/salida)
                cursor.execute(
                    """
                    DELETE FROM public.pagos
                    WHERE id_parqueadero = ANY(%s) OR id_reserva = ANY(%s)
                    OR id_registro IN (SELECT id_registro FROM public.entradas_salidas WHERE id_espacio = ANY(%s))
                    """,
                    (parqueaderos, reservas, espacios),
                )
                cursor.execute("DELETE FROM public.entradas_salidas WHERE id_espacio = ANY(%s)", (espacios,))
                cursor.execute("DELETE FROM public.reservas WHERE id_espacio = ANY(%s)", (espacios,))
                cursor.execute("DELETE FROM public.espacio WHERE id_parqueadero = ANY(%s)", (parqueaderos,))
                _borrar_opcional(cursor, "DELETE FROM public.tarifas WHERE id_parqueadero = ANY(%s)",
                                (parqueaderos,))
                # Operadores de esos parqueaderos
                cursor.execute(
                    "DELETE FROM public.usuarios WHERE id_parqueadero = ANY(%s) AND lower(rol) = 'operador'",
                    (parqueaderos,),
                )
                cursor.execute("DELETE FROM public.parqueaderos WHERE id_parqueadero = ANY(%s)", (parqueaderos,))
            cursor.execute("DELETE FROM public.pagos_suscripcion WHERE id_usuario = %s", (id_usuario,))
            cursor.execute("DELETE FROM public.suscripciones WHERE id_usuario = %s", (id_usuario,))

        # Lo propio de la cuenta (cliente o cualquier rol): pagos, ingresos, reservas, vehiculos.
        # Orden: pagos -> entradas_salidas -> reservas -> vehiculos -> usuario (por las llaves foraneas)
        registros = """
            SELECT id_registro FROM public.entradas_salidas
            WHERE id_usuario = %s
            OR id_reserva IN (SELECT id_reserva FROM public.reservas WHERE id_usuario = %s)
            OR placa IN (SELECT placa FROM public.vehiculos WHERE id_usuario = %s)
        """
        cursor.execute(
            f"""
            DELETE FROM public.pagos
            WHERE id_usuario = %s
            OR id_reserva IN (SELECT id_reserva FROM public.reservas WHERE id_usuario = %s)
            OR id_registro IN ({registros})
            """,
            (id_usuario, id_usuario, id_usuario, id_usuario, id_usuario),
        )
        cursor.execute(
            f"DELETE FROM public.entradas_salidas WHERE id_registro IN ({registros})",
            (id_usuario, id_usuario, id_usuario),
        )
        cursor.execute("DELETE FROM public.reservas WHERE id_usuario = %s", (id_usuario,))
        cursor.execute("DELETE FROM public.vehiculos WHERE id_usuario = %s", (id_usuario,))
        cursor.execute("DELETE FROM public.usuarios WHERE id_usuario = %s", (id_usuario,))
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except pg_errors.ForeignKeyViolation as error:
        conexion.rollback()
        print("Eliminar usuario: llave foranea pendiente:", error)
        raise HTTPException(
            status_code=409,
            detail="No se pudo eliminar: la cuenta todavia tiene datos asociados. Avisa al equipo de desarrollo",
        )
    except Exception as error:
        conexion.rollback()
        print("Error al eliminar usuario:", error)
        raise HTTPException(status_code=500, detail="No se pudo eliminar la cuenta")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": "Cuenta eliminada"}


# ----------------------------------------------------------- suscripciones de admins

def _estado_suscripcion(fecha_pago, vence, ahora):
    if vence and vence < ahora:
        return "en_mora"
    if not fecha_pago:
        return "sin_pago"
    return "al_dia"


@router_superadmin.get("/administradores")
def listar_administradores(yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        aplicar_mora(cursor)   # primero se aplica la mora de los vencidos
        conexion.commit()
        cursor.execute(
            """
            SELECT u.id_usuario, u.nombre, u.correo, u.activo, COALESCE(u.desactivado_por_mora, FALSE),
                (SELECT COUNT(*) FROM public.parqueaderos p WHERE p.id_usuario = u.id_usuario),
                s.valor_mensual, s.fecha_pago, s.vence
            FROM public.usuarios u
            LEFT JOIN public.suscripciones s ON s.id_usuario = u.id_usuario
            WHERE lower(u.rol) = 'administrador'
            ORDER BY u.nombre
            """
        )
        filas = cursor.fetchall()
    except Exception as error:
        conexion.rollback()
        print("Error al listar administradores:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar los administradores")
    finally:
        cursor.close()
        conexion.close()

    ahora = ahora_utc()
    return [
        {
            "id": f[0], "nombre": f[1], "correo": f[2], "activo": f[3],
            "desactivado_por_mora": f[4], "parqueaderos": f[5],
            "valor_mensual": f[6] if f[6] is not None else VALOR_SUSCRIPCION,
            "total_con_iva": desglose_iva(f[6] if f[6] is not None else VALOR_SUSCRIPCION)[2],
            "iva_porcentaje": IVA_PORCENTAJE,
            "estado_suscripcion": _estado_suscripcion(f[7], f[8], ahora),
            "ultimo_pago": _iso(f[7]),
            "vence": _iso(f[8]),
        }
        for f in filas
    ]


def _admin_existente(cursor, id_admin):
    cursor.execute(
        "SELECT 1 FROM public.usuarios WHERE id_usuario = %s AND lower(rol) = 'administrador' FOR UPDATE",
        (id_admin,),
    )
    if not cursor.fetchone():
        raise HTTPException(status_code=404, detail="Ese administrador no existe")


@router_superadmin.patch("/administradores/{id_admin}/suscripcion")
def cambiar_suscripcion(id_admin: int, cambio: CambioSuscripcion, yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        _admin_existente(cursor, id_admin)
        cursor.execute(
            """
            INSERT INTO public.suscripciones (id_usuario, valor_mensual, vence)
            VALUES (%s, %s, %s)
            ON CONFLICT (id_usuario) DO UPDATE SET valor_mensual = EXCLUDED.valor_mensual
            """,
            (id_admin, cambio.valor_mensual, ahora_utc() + timedelta(days=DIAS_SUSCRIPCION)),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al cambiar la suscripcion:", error)
        raise HTTPException(status_code=500, detail="No se pudo actualizar la suscripcion")
    finally:
        cursor.close()
        conexion.close()
    valor = f"{cambio.valor_mensual:,}".replace(",", ".")
    return {"mensaje": f"Suscripcion actualizada: ${valor} al mes"}


@router_superadmin.post("/administradores/{id_admin}/registrar-pago")
def registrar_pago_admin(id_admin: int, yo=Depends(solo_superadmin)):
    """Registra a mano el pago del mes de un administrador (base + IVA), corre el vencimiento y lo
    reactiva si estaba en mora. Para pagos por transferencia; lo normal es que el admin pague por Mercado Pago."""
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        _admin_existente(cursor, id_admin)
        cursor.execute("SELECT valor_mensual FROM public.suscripciones WHERE id_usuario = %s", (id_admin,))
        fila = cursor.fetchone()
        valor = fila[0] if fila else VALOR_SUSCRIPCION
        vence, total = registrar_pago_suscripcion(cursor, id_admin, valor)
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al registrar el pago de suscripcion:", error)
        raise HTTPException(status_code=500, detail="No se pudo registrar el pago")
    finally:
        cursor.close()
        conexion.close()
    cobro = f"{total:,}".replace(",", ".")
    return {"mensaje": f"Pago registrado por ${cobro} (IVA incluido)", "vence": _iso(vence), "total": total}


@router_superadmin.get("/clientes")
def listar_clientes(yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT u.id_usuario, u.nombre, u.correo, u.activo, u.fecha_registro,
                COALESCE(r.total, 0), COALESCE(p.pagado, 0), COALESCE(p.compras, 0), p.ultimo
            FROM public.usuarios u
            LEFT JOIN (SELECT id_usuario, COUNT(*) AS total FROM public.reservas GROUP BY id_usuario) r
                ON r.id_usuario = u.id_usuario
            LEFT JOIN (SELECT id_usuario, SUM(valor) AS pagado, COUNT(*) AS compras, MAX(fecha_pago) AS ultimo
                    FROM public.pagos WHERE estado_pago = 'aprobado' GROUP BY id_usuario) p
                ON p.id_usuario = u.id_usuario
            WHERE lower(u.rol) = 'cliente'
            ORDER BY COALESCE(p.pagado, 0) DESC, u.id_usuario DESC
            LIMIT 500
            """
        )
        filas = cursor.fetchall()
    except Exception as error:
        print("Error al listar clientes:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar los clientes")
    finally:
        cursor.close()
        conexion.close()
    return [
        {"id": f[0], "nombre": f[1], "correo": f[2], "activo": f[3], "registro": _iso(f[4]),
        "reservas": f[5], "total_pagado": float(f[6]), "compras": f[7], "ultimo_pago": _iso(f[8])}
        for f in filas
    ]


@router_superadmin.get("/pagos")
def listar_pagos(limite: int = Query(200, ge=1, le=1000), yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT pg.id_pago, pg.fecha_pago, COALESCE(u.nombre, 'Cliente ocasional'), u.correo, pq.nombre,
                pg.id_reserva, pg.valor, pg.metodo_pago, pg.estado_pago
            FROM public.pagos pg
            LEFT JOIN public.usuarios u ON u.id_usuario = pg.id_usuario
            LEFT JOIN public.parqueaderos pq ON pq.id_parqueadero = pg.id_parqueadero
            ORDER BY pg.fecha_pago DESC NULLS LAST, pg.id_pago DESC
            LIMIT %s
            """,
            (limite,),
        )
        filas = cursor.fetchall()
    except Exception as error:
        print("Error al listar pagos:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar los pagos")
    finally:
        cursor.close()
        conexion.close()
    return [
        {"id": f[0], "fecha": _iso(f[1]), "cliente": f[2], "correo": f[3], "parqueadero": f[4],
        "id_reserva": f[5], "valor": float(f[6]), "metodo": f[7], "estado": f[8]}
        for f in filas
    ]


def datos_metricas_globales(cursor, dias):
    """Ingresos de DOS fuentes: pagos de clientes (cargo de reserva + cobros de salida) y
    suscripciones de administradores. Cada fuente con su IVA discriminado."""
    fechas, inicio = _dias(dias)

    cursor.execute(
        f"""
        SELECT (pg.fecha_pago - interval '5 hours')::date, SUM(pg.valor), SUM({sql_iva('pg')})
        FROM public.pagos pg WHERE pg.estado_pago = 'aprobado' AND pg.fecha_pago >= %s GROUP BY 1
        """,
        (inicio,),
    )
    filas = cursor.fetchall()
    ingresos_clientes = _serie(fechas, filas)
    iva_clientes = sum(float(f[2] or 0) for f in filas)

    cursor.execute(
        f"""
        SELECT (ps.fecha_pago - interval '5 hours')::date, SUM(ps.valor), SUM({sql_iva_suscripcion('ps')})
        FROM public.pagos_suscripcion ps WHERE ps.fecha_pago >= %s GROUP BY 1
        """,
        (inicio,),
    )
    filas = cursor.fetchall()
    ingresos_susc = _serie(fechas, filas)
    iva_susc = sum(float(f[2] or 0) for f in filas)

    ingresos = [
        {"fecha": a["fecha"], "valor": a["valor"] + b["valor"]}
        for a, b in zip(ingresos_clientes, ingresos_susc)
    ]

    cursor.execute(
        """
        SELECT (fecha_registro - interval '5 hours')::date, COUNT(*)
        FROM public.usuarios WHERE fecha_registro >= %s GROUP BY 1
        """,
        (inicio,),
    )
    registros = _serie(fechas, cursor.fetchall())

    cursor.execute(
        """
        SELECT pq.nombre, SUM(pg.valor)
        FROM public.pagos pg
        JOIN public.parqueaderos pq ON pq.id_parqueadero = pg.id_parqueadero
        WHERE pg.estado_pago = 'aprobado' AND pg.fecha_pago >= %s
        GROUP BY pq.nombre ORDER BY 2 DESC LIMIT 10
        """,
        (inicio,),
    )
    por_parqueadero = [{"nombre": f[0], "valor": float(f[1])} for f in cursor.fetchall()]

    cursor.execute(
        """
        SELECT u.nombre, SUM(pg.valor)
        FROM public.pagos pg
        JOIN public.usuarios u ON u.id_usuario = pg.id_usuario
        WHERE pg.estado_pago = 'aprobado' AND pg.fecha_pago >= %s
        GROUP BY u.id_usuario, u.nombre ORDER BY 2 DESC LIMIT 10
        """,
        (inicio,),
    )
    por_cliente = [{"nombre": f[0], "valor": float(f[1])} for f in cursor.fetchall()]

    cursor.execute("SELECT lower(rol), COUNT(*) FROM public.usuarios GROUP BY 1 ORDER BY 2 DESC")
    por_rol = [{"nombre": f[0], "valor": f[1]} for f in cursor.fetchall()]

    cursor.execute("SELECT estado, COUNT(*) FROM public.reservas GROUP BY 1 ORDER BY 2 DESC")
    por_estado = [{"nombre": f[0], "valor": f[1]} for f in cursor.fetchall()]

    cursor.execute("SELECT COUNT(*) FROM public.parqueaderos")
    parqueaderos = cursor.fetchone()[0]

    cursor.execute("SELECT COALESCE(SUM(valor), 0) FROM public.pagos WHERE estado_pago = 'aprobado'")
    hist_clientes = float(cursor.fetchone()[0])
    cursor.execute("SELECT COALESCE(SUM(valor), 0) FROM public.pagos_suscripcion")
    hist_susc = float(cursor.fetchone()[0])

    periodo_clientes = sum(d["valor"] for d in ingresos_clientes)
    periodo_susc = sum(d["valor"] for d in ingresos_susc)

    return {
        "ingresos_por_dia": ingresos,
        "registros_por_dia": registros,
        "ingresos_por_parqueadero": por_parqueadero,
        "ingresos_por_cliente": por_cliente,
        "ingresos_por_fuente": [
            {"nombre": "Reservas de clientes", "valor": periodo_clientes,
             "iva": iva_clientes, "neto": periodo_clientes - iva_clientes},
            {"nombre": "Suscripciones de administradores", "valor": periodo_susc,
             "iva": iva_susc, "neto": periodo_susc - iva_susc},
        ],
        "ingresos_por_dia_fuente": [
            {"fecha": a["fecha"], "clientes": a["valor"], "admins": b["valor"]}
            for a, b in zip(ingresos_clientes, ingresos_susc)
        ],
        "usuarios_por_rol": por_rol,
        "reservas_por_estado": por_estado,
        "totales": {
            "ingresos_periodo": periodo_clientes + periodo_susc,
            "iva_periodo": iva_clientes + iva_susc,
            "netos_periodo": periodo_clientes + periodo_susc - iva_clientes - iva_susc,
            "iva_porcentaje": IVA_PORCENTAJE,
            "ingresos_historicos": hist_clientes + hist_susc,
            "parqueaderos": parqueaderos,
            "usuarios": sum(r["valor"] for r in por_rol),
        },
    }


@router_superadmin.get("/metricas")
def metricas(dias: int = Query(30, ge=7, le=90), yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        return datos_metricas_globales(cursor, dias)
    except Exception as error:
        print("Error en metricas globales:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar las metricas")
    finally:
        cursor.close()
        conexion.close()


@router_superadmin.get("/reporte-pdf")
def reporte_pdf(dias: int = Query(30, ge=7, le=90), yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        d = datos_metricas_globales(cursor, dias)
    except Exception as error:
        print("Error al preparar el reporte global:", error)
        raise HTTPException(status_code=500, detail="No se pudo generar el reporte")
    finally:
        cursor.close()
        conexion.close()

    try:
        t = d["totales"]
        fuente = {f["nombre"]: f for f in d["ingresos_por_fuente"]}
        clientes = fuente.get("Reservas de clientes", {"valor": 0, "iva": 0, "neto": 0})
        admins = fuente.get("Suscripciones de administradores", {"valor": 0, "iva": 0, "neto": 0})
        fechas = [x["fecha"] for x in d["ingresos_por_dia"]]
        graficas = [
            grafica_barras("Ganancias por cliente (top 10)", [c["nombre"] for c in d["ingresos_por_cliente"]],
                        [c["valor"] for c in d["ingresos_por_cliente"]], moneda=True, horizontal=True),
            grafica_barras("Ingresos por parqueadero (top 10)", [p["nombre"] for p in d["ingresos_por_parqueadero"]],
                        [p["valor"] for p in d["ingresos_por_parqueadero"]], moneda=True, horizontal=True,
                        color="#16a34a"),
            grafica_barras("Clientes vs. Admins (ingresos netos sin IVA)",
                        ["Clientes", "Admins"], [clientes["neto"], admins["neto"]], moneda=True,
                        color="#7c3aed"),
            grafica_linea("Ingresos por dia (IVA incluido)", fechas,
                        [x["valor"] for x in d["ingresos_por_dia"]], moneda=True),
        ]
        pdf = generar_pdf(
            "Reporte global - Superadmin",
            f"Ultimos {dias} dias",
            [
                ("Ingresos del periodo (con IVA)", cop(t["ingresos_periodo"])),
                (f"IVA del periodo ({IVA_PORCENTAJE}%)", cop(t["iva_periodo"])),
                ("Clientes: total / IVA", f"{cop(clientes['valor'])} / {cop(clientes['iva'])}"),
                ("Admins: total / IVA", f"{cop(admins['valor'])} / {cop(admins['iva'])}"),
                ("Ingresos netos del periodo", cop(t["netos_periodo"])),
                ("Ingresos historicos", cop(t["ingresos_historicos"])),
                ("Parqueaderos", str(t["parqueaderos"])),
                ("Usuarios", str(t["usuarios"])),
            ],
            graficas,
        )
    except Exception as error:
        print("Error al generar el PDF global:", error)
        raise HTTPException(status_code=500, detail="No se pudo generar el reporte")

    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="reporte-global-tria-{dias}-dias.pdf"'},
    )