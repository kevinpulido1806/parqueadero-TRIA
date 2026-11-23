import os
import time

import jwt
from fastapi import Depends, Header, HTTPException

from app.database import obtener_conexion
from app.utils.suscripciones import aplicar_mora

VIGENCIA_TOKEN = 12 * 3600  # 12 horas


def _secreto():
    secreto = os.getenv("JWT_SECRET")
    if not secreto or len(secreto) < 16:
        print("Falta JWT_SECRET (minimo 16 caracteres) en las variables de entorno")
        raise HTTPException(
            status_code=500,
            detail="El servidor no tiene configurada la seguridad de sesiones"
        )
    return secreto


def crear_token(id_usuario, rol):
    ahora = int(time.time())
    return jwt.encode(
        {
            "sub": str(id_usuario),
            "rol": rol,
            "iat": ahora,
            "exp": ahora + VIGENCIA_TOKEN,
        },
        _secreto(),
        algorithm="HS256",
    )


def usuario_actual(authorization: str = Header(default=None)):
    """Dependencia de FastAPI: saca al usuario del token (Authorization: Bearer ...)."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Debes iniciar sesion")

    token = authorization[7:].strip()

    try:
        datos = jwt.decode(token, _secreto(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Tu sesion vencio, inicia sesion de nuevo"
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Sesion no valida, inicia sesion de nuevo"
        )

    return {"id_usuario": datos["sub"], "rol": datos.get("rol")}


def normalizar_rol(rol):
    """Unifica los nombres de rol (igual que normalizarRol() del frontend):
    admin -> administrador; super_admin / super-admin / super administrador -> superadmin."""
    r = str(rol or "").strip().lower().replace("-", "_").replace(" ", "_")
    if r == "admin":
        return "administrador"
    if r in ("super_admin", "super_administrador", "superadministrador"):
        return "superadmin"
    return r


def requiere_rol(*roles_permitidos):
    """Dependencia: solo deja pasar a los roles indicados.

    El rol y el estado de la cuenta se leen de la base de datos en cada peticion
    (no solo del token), asi que desactivar o cambiar de rol a alguien surte efecto
    de inmediato.
    """
    permitidos = {normalizar_rol(r) for r in roles_permitidos}

    def dependencia(usuario=Depends(usuario_actual)):
        try:
            id_usuario = int(usuario["id_usuario"])
        except (TypeError, ValueError):
            raise HTTPException(status_code=401, detail="Sesion no valida, inicia sesion de nuevo")

        conexion = obtener_conexion()
        if conexion is None:
            raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
        cursor = conexion.cursor()
        consulta = "SELECT rol, activo, id_parqueadero FROM public.usuarios WHERE id_usuario = %s"
        try:
            cursor.execute(consulta, (id_usuario,))
            fila = cursor.fetchone()
            # Suscripcion vencida: el administrador queda desactivado (mora)
            if fila and fila[1] and normalizar_rol(fila[0]) == "administrador":
                aplicar_mora(cursor)
                conexion.commit()
                cursor.execute(consulta, (id_usuario,))
                fila = cursor.fetchone()
        finally:
            cursor.close()
            conexion.close()

        if not fila or fila[1] is False:
            raise HTTPException(status_code=403, detail="Tu cuenta esta desactivada")
        rol = normalizar_rol(fila[0])
        if rol not in permitidos:
            raise HTTPException(status_code=403, detail="No tienes permiso para esta accion")
        return {"id_usuario": id_usuario, "rol": rol, "id_parqueadero": fila[2]}

    return dependencia