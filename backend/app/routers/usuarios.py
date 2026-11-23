from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.routers.parqueaderos import _conectar, _id_usuario_valido
from app.utils.seguridad import usuario_actual

router_usuarios = APIRouter(prefix="/usuarios", tags=["Usuarios"])


class Usuario(BaseModel):
    id_usuario: Optional[str] = None
    id_microsoft: Optional[str] = None
    nombre: str
    correo: str
    rol: str = "cliente"
    punto_fidelidad: int = 0
    contador_cancelaciones: int = 0


@router_usuarios.get("/me")
def mi_perfil(usuario=Depends(usuario_actual)):
    """Datos de quien tiene la sesion abierta. El front lo usa para mostrar los puntos."""
    id_usuario = _id_usuario_valido(usuario["id_usuario"])

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT id_usuario, nombre, correo, COALESCE(puntos_fidelidad, 0)
            FROM public.usuarios
            WHERE id_usuario = %s AND COALESCE(activo, TRUE) = TRUE
            """,
            (id_usuario,),
        )
        fila = cursor.fetchone()
    except Exception as error:
        print("Error al cargar el perfil:", error)
        raise HTTPException(status_code=500, detail="No se pudo cargar tu perfil")
    finally:
        cursor.close()
        conexion.close()

    if not fila:
        raise HTTPException(status_code=403, detail="Tu cuenta esta desactivada")

    return {
        "id_usuario": fila[0],
        "nombre": fila[1],
        "correo": fila[2],
        "puntos_fidelidad": fila[3],
    }