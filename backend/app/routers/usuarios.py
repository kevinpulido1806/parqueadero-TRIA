#usuarios.py: Perfil del usuario, vehiculos (placas) y puntos de fidelidad
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from psycopg2 import errors as pg_errors
from pydantic import BaseModel, Field

from app.routers.parqueaderos import AYUDA_PLACA, ESTADOS_PLACA_OCUPADA, PLACAS, _conectar, _id_usuario_valido
from app.utils.config import PUNTOS_NO_SHOW, PUNTOS_POR_RESERVA
from app.utils.seguridad import solo_cliente, usuario_actual

router_usuarios = APIRouter(prefix="/usuarios", tags=["Usuarios"])


class CambiosPerfil(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)


class DatosVehiculo(BaseModel):
    placa: str
    tipo_vehiculo: Literal["carro", "moto"]

#Formato en mayusculas de las placas
def _placa_valida(placa, tipo):
    placa = (placa or "").strip().upper().replace(" ", "").replace("-", "")
    if not PLACAS[tipo].match(placa):
        raise HTTPException(status_code=400, detail=AYUDA_PLACA[tipo])
    return placa

#Consultar vehiculo y cantidad de reservas
def _vehiculos(cursor, id_usuario):
    cursor.execute(
        """
        SELECT v.placa, v.tipo_vehiculo,
            (SELECT COUNT(*) FROM public.reservas r WHERE r.placa = v.placa AND r.id_usuario = v.id_usuario)
        FROM public.vehiculos v
        WHERE v.id_usuario = %s
        ORDER BY v.placa
        """,
        (id_usuario,),
    )
    return [{"placa": f[0], "tipo_vehiculo": f[1], "reservas": f[2]} for f in cursor.fetchall()]


#Datos de quien tiene la sesion abierta (cualquier rol activo)
@router_usuarios.get("/me")
def mi_perfil(usuario=Depends(usuario_actual)):
    id_usuario = _id_usuario_valido(usuario["id_usuario"])

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT id_usuario, nombre, correo, lower(rol), COALESCE(puntos_fidelidad, 0),
                COALESCE(contador_cancelaciones, 0), fecha_registro
            FROM public.usuarios
            WHERE id_usuario = %s AND COALESCE(activo, TRUE) = TRUE
            """,
            (id_usuario,),
        )

        #Verificar si la cuenta esta desactivada
        fila = cursor.fetchone()
        if not fila:
            raise HTTPException(status_code=401, detail="Tu cuenta esta desactivada. Habla con el administrador")

        vehiculos = _vehiculos(cursor, id_usuario) if fila[3] == "cliente" else []

        cursor.execute(
            """
            SELECT
                COUNT(*) FILTER (WHERE estado = 'finalizada'),
                COUNT(*) FILTER (WHERE estado = 'no_llego')
            FROM public.reservas WHERE id_usuario = %s
            """,
            (id_usuario,),
        )
        finalizadas, no_show = cursor.fetchone()
    except HTTPException:
        raise
    except Exception as error:
        print("Error al cargar el perfil:", error)
        raise HTTPException(status_code=500, detail="No se pudo cargar tu perfil")
    finally:
        cursor.close()
        conexion.close()

    #Devolver informacion al frontend
    return {
        "id_usuario": fila[0],
        "nombre": fila[1],
        "correo": fila[2],
        "rol": fila[3],
        "puntos_fidelidad": fila[4],
        "contador_cancelaciones": fila[5],
        "fecha_registro": fila[6].isoformat() if fila[6] else None,
        "vehiculos": vehiculos,
        "fidelidad": {
            "reservas_cumplidas": finalizadas,
            "inasistencias": no_show,
            "puntos_por_reserva": PUNTOS_POR_RESERVA,
            "puntos_por_inasistencia": PUNTOS_NO_SHOW,
        },
    }


@router_usuarios.put("/me")
def actualizar_perfil(cambios: CambiosPerfil, usuario=Depends(usuario_actual)):
    id_usuario = _id_usuario_valido(usuario["id_usuario"])
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        #Consultar datos usuarios
        cursor.execute(
            "UPDATE public.usuarios SET nombre = %s WHERE id_usuario = %s AND COALESCE(activo, TRUE) = TRUE",
            (cambios.nombre.strip(), id_usuario),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=401, detail="Tu cuenta esta desactivada. Habla con el administrador")
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al actualizar el perfil:", error)
        raise HTTPException(status_code=500, detail="No se pudo actualizar tu perfil")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": "Perfil actualizado", "nombre": cambios.nombre.strip()}


# ----------------------------------------------------------------- vehiculos (solo clientes)

@router_usuarios.get("/me/vehiculos")
def mis_vehiculos(usuario=Depends(solo_cliente)):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        return _vehiculos(cursor, usuario["id_usuario"])
    except Exception as error:
        print("Error al listar vehiculos:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar tus vehiculos")
    finally:
        cursor.close()
        conexion.close()


@router_usuarios.post("/me/vehiculos")
def agregar_vehiculo(datos: DatosVehiculo, usuario=Depends(solo_cliente)):
    placa = _placa_valida(datos.placa, datos.tipo_vehiculo)
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT id_usuario FROM public.vehiculos WHERE placa = %s FOR UPDATE", (placa,))
        fila = cursor.fetchone()
        if fila:
            if fila[0] == usuario["id_usuario"]:
                raise HTTPException(status_code=409, detail="Ya tienes registrada esa placa")
            raise HTTPException(status_code=409, detail="Esa placa ya esta registrada en otra cuenta")
        cursor.execute(
            "INSERT INTO public.vehiculos (placa, id_usuario, tipo_vehiculo) VALUES (%s, %s, %s)",
            (placa, usuario["id_usuario"], datos.tipo_vehiculo),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except pg_errors.UniqueViolation:
        conexion.rollback()
        raise HTTPException(status_code=409, detail="Esa placa ya esta registrada")
    except Exception as error:
        conexion.rollback()
        print("Error al agregar vehiculo:", error)
        raise HTTPException(status_code=500, detail="No se pudo guardar el vehiculo")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": f"Vehiculo {placa} agregado", "placa": placa, "tipo_vehiculo": datos.tipo_vehiculo}


@router_usuarios.delete("/me/vehiculos/{placa}")
def eliminar_vehiculo(placa: str, usuario=Depends(solo_cliente)):
    placa = (placa or "").strip().upper()
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            "SELECT 1 FROM public.vehiculos WHERE placa = %s AND id_usuario = %s FOR UPDATE",
            (placa, usuario["id_usuario"]),
        )
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Esa placa no esta en tu cuenta")
        cursor.execute(
            "SELECT 1 FROM public.reservas WHERE placa = %s AND estado IN %s LIMIT 1",
            (placa, ESTADOS_PLACA_OCUPADA),
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Esa placa tiene una reserva activa. Cancelala primero")
        cursor.execute(
            "SELECT 1 FROM public.entradas_salidas WHERE placa = %s AND fecha_hora_salida IS NULL", (placa,)
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Ese vehiculo esta dentro de un parqueadero")
        cursor.execute("SAVEPOINT borrar_vehiculo")
        try:
            cursor.execute("DELETE FROM public.vehiculos WHERE placa = %s AND id_usuario = %s",
                        (placa, usuario["id_usuario"]))
        except pg_errors.ForeignKeyViolation:
            cursor.execute("ROLLBACK TO SAVEPOINT borrar_vehiculo")
            raise HTTPException(
                status_code=409,
                detail="Esa placa tiene historial de reservas y no se puede borrar. Puedes seguir usando las demas",
            )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al eliminar vehiculo:", error)
        raise HTTPException(status_code=500, detail="No se pudo eliminar el vehiculo")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": f"Vehiculo {placa} eliminado"}