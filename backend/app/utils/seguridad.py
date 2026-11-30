#seguridad.py: controlar seguridad y permisos de usuarios que utilizan el backend
import os
import time

import jwt #Crear y verificar tokens JWT
from fastapi import Depends, Header, HTTPException

from app.database import obtener_conexion
from app.utils.suscripciones import aplicar_mora

VIGENCIA_TOKEN = 12 * 3600  #Token duracion 12 horas

#Obtenemos el JWT del .env, para firmar y verificar los tokens
def _secreto():
    secreto = os.getenv("JWT_SECRET")
    if not secreto or len(secreto) < 16:
        print("Falta JWT_SECRET (minimo 16 caracteres) en las variables de entorno")
        raise HTTPException(
            status_code=500,
            detail="El servidor no tiene configurada la seguridad de sesiones"
        )
    return secreto

#Crea token para un usuario que acaba de iniciar sesion
def crear_token(id_usuario, rol):
    ahora = int(time.time())
    #Creamos el token segun informacion de usuario
    return jwt.encode(
        {
            "sub": str(id_usuario),
            "rol": normalizar_rol(rol),
            "iat": ahora,
            "exp": ahora + VIGENCIA_TOKEN,
        },
        #Clave secreta y firma
        _secreto(),
        algorithm="HS256",
    )

#Identificar el usuario que hace la peticion con su token
def usuario_actual(authorization: str = Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Debes iniciar sesion")

    #Agarramos el token y lo verificamos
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

    #Informacion extraida del token
    return {"id_usuario": datos["sub"], "rol": datos.get("rol")}

#Unificamos los nombres de los roles
def normalizar_rol(rol):
    r = str(rol or "").strip().lower().replace("-", "_").replace(" ", "_")
    if r == "admin":
        return "administrador"
    if r in ("super_admin", "super_administrador", "superadministrador"):
        return "superadmin"
    return r


def _leer_usuario(id_usuario):
    """(rol, activo, id_parqueadero, desactivado_por_mora) leidos de la BASE, no del token."""
    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
    cursor = conexion.cursor()
    consulta = """
        SELECT rol, activo, id_parqueadero, COALESCE(desactivado_por_mora, FALSE)
        FROM public.usuarios WHERE id_usuario = %s
    """
    try:
        cursor.execute(consulta, (id_usuario,))
        fila = cursor.fetchone()
        # Comprueba si es administrador y si su cuenta esta vencida
        if fila and fila[1] and normalizar_rol(fila[0]) == "administrador":
            aplicar_mora(cursor)
            conexion.commit()
            cursor.execute(consulta, (id_usuario,))
            fila = cursor.fetchone()
        return fila
    finally:
        cursor.close()
        conexion.close()


#Recibir los roles, acceso a uno o varios roles (RBAC).
# permitir_mora=True: deja pasar al administrador desactivado SOLO por mora (para que pueda pagar).
def requiere_rol(*roles_permitidos, permitir_mora=False):
    permitidos = {normalizar_rol(r) for r in roles_permitidos}

    #Primero se verifica el token y luego los permisos
    def dependencia(usuario=Depends(usuario_actual)):
        try:
            id_usuario = int(usuario["id_usuario"])
        except (TypeError, ValueError):
            raise HTTPException(status_code=401, detail="Sesion no valida, inicia sesion de nuevo")

        fila = _leer_usuario(id_usuario)
        if not fila:
            raise HTTPException(status_code=401, detail="Sesion no valida, inicia sesion de nuevo")

        rol = normalizar_rol(fila[0])
        activo, en_mora = fila[1] is not False, bool(fila[3])

        # El rol se compara con el de la BASE. Si el token dice otro rol (le cambiaron el rol), se rechaza.
        if rol not in permitidos or normalizar_rol(usuario.get("rol")) not in ("", rol):
            raise HTTPException(status_code=403, detail="No tienes permiso para esta accion")

        if not activo:
            if en_mora and rol == "administrador":
                if not permitir_mora:
                    raise HTTPException(
                        status_code=403,
                        detail="Tu suscripcion esta vencida. Paga la mensualidad para reactivar tu cuenta",
                    )
            else:
                raise HTTPException(status_code=403, detail="Tu cuenta esta desactivada")

        return {"id_usuario": id_usuario, "rol": rol, "id_parqueadero": fila[2], "en_mora": en_mora and not activo}

    return dependencia


# Atajos para los endpoints
solo_cliente = requiere_rol("cliente")