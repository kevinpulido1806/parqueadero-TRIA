from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg2 import errors as pg_errors
from pydantic import BaseModel, EmailStr, Field

from app.routers.admin import _dias, _serie
from app.routers.parqueaderos import _a_local, _conectar
from app.utils.seguridad import requiere_rol
from app.utils.usuarios import crear_usuario

router_superadmin = APIRouter(prefix="/superadmin", tags=["Superadmin"])
solo_superadmin = requiere_rol("superadmin")


class DatosAdmin(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    correo: EmailStr
    clave: str


class CambioEstado(BaseModel):
    activo: bool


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
        id_nuevo = crear_usuario(cursor, datos.nombre, datos.correo, datos.clave, "administrador")
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al crear admin:", error)
        raise HTTPException(status_code=500, detail="No se pudo crear el administrador")
    finally:
        cursor.close()
        conexion.close()
    return {"id": id_nuevo, "mensaje": "Administrador creado. En su primer ingreso vinculara Microsoft Authenticator"}


@router_superadmin.patch("/usuarios/{id_usuario}")
def activar_usuario(id_usuario: int, cambio: CambioEstado, yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        _usuario_gestionable(cursor, id_usuario, yo)
        cursor.execute("UPDATE public.usuarios SET activo = %s WHERE id_usuario = %s",
                       (cambio.activo, id_usuario))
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


@router_superadmin.delete("/usuarios/{id_usuario}")
def eliminar_usuario(id_usuario: int, yo=Depends(solo_superadmin)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        _usuario_gestionable(cursor, id_usuario, yo)
        cursor.execute("DELETE FROM public.usuarios WHERE id_usuario = %s", (id_usuario,))
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except pg_errors.ForeignKeyViolation:
        conexion.rollback()
        raise HTTPException(
            status_code=409,
            detail="Esta cuenta tiene reservas, pagos o parqueaderos asociados y no se puede eliminar. Desactivala en su lugar",
        )
    except Exception as error:
        conexion.rollback()
        print("Error al eliminar usuario:", error)
        raise HTTPException(status_code=500, detail="No se pudo eliminar la cuenta")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": "Cuenta eliminada"}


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
            SELECT pg.id_pago, pg.fecha_pago, u.nombre, u.correo, pq.nombre,
                   pg.id_reserva, pg.valor, pg.metodo_pago, pg.estado_pago
            FROM public.pagos pg
            JOIN public.usuarios u ON u.id_usuario = pg.id_usuario
            LEFT JOIN public.reservas r ON r.id_reserva = pg.id_reserva
            LEFT JOIN public.espacio e ON e.id_espacio = r.id_espacio
            LEFT JOIN public.parqueaderos pq ON pq.id_parqueadero = e.id_parqueadero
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


@router_superadmin.get("/metricas")
def metricas(dias: int = Query(30, ge=7, le=90), yo=Depends(solo_superadmin)):
    fechas, inicio = _dias(dias)
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT (fecha_pago - interval '5 hours')::date, SUM(valor)
            FROM public.pagos WHERE estado_pago = 'aprobado' AND fecha_pago >= %s GROUP BY 1
            """,
            (inicio,),
        )
        ingresos = _serie(fechas, cursor.fetchall())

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
            JOIN public.reservas r ON r.id_reserva = pg.id_reserva
            JOIN public.espacio e ON e.id_espacio = r.id_espacio
            JOIN public.parqueaderos pq ON pq.id_parqueadero = e.id_parqueadero
            WHERE pg.estado_pago = 'aprobado' AND pg.fecha_pago >= %s
            GROUP BY pq.nombre ORDER BY 2 DESC LIMIT 10
            """,
            (inicio,),
        )
        por_parqueadero = [{"nombre": f[0], "valor": float(f[1])} for f in cursor.fetchall()]

        cursor.execute("SELECT lower(rol), COUNT(*) FROM public.usuarios GROUP BY 1 ORDER BY 2 DESC")
        por_rol = [{"nombre": f[0], "valor": f[1]} for f in cursor.fetchall()]

        cursor.execute("SELECT estado, COUNT(*) FROM public.reservas GROUP BY 1 ORDER BY 2 DESC")
        por_estado = [{"nombre": f[0], "valor": f[1]} for f in cursor.fetchall()]

        cursor.execute("SELECT COUNT(*) FROM public.parqueaderos")
        parqueaderos = cursor.fetchone()[0]
        cursor.execute("SELECT COALESCE(SUM(valor), 0) FROM public.pagos WHERE estado_pago = 'aprobado'")
        ingresos_historicos = float(cursor.fetchone()[0])
    except Exception as error:
        print("Error en metricas globales:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar las metricas")
    finally:
        cursor.close()
        conexion.close()

    return {
        "ingresos_por_dia": ingresos,
        "registros_por_dia": registros,
        "ingresos_por_parqueadero": por_parqueadero,
        "usuarios_por_rol": por_rol,
        "reservas_por_estado": por_estado,
        "totales": {
            "ingresos_periodo": sum(d["valor"] for d in ingresos),
            "ingresos_historicos": ingresos_historicos,
            "parqueaderos": parqueaderos,
            "usuarios": sum(r["valor"] for r in por_rol),
        },
    }   