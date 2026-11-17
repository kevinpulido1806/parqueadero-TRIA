import os
import time

import jwt
from fastapi import Header, HTTPException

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