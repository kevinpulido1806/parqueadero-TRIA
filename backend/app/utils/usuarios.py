#Usuarios.py: permite crear perfil de administrador y operador
import bcrypt #Cifrar contraseñas mediante hash
import pyotp #Permitir autenticacion 2FA
from fastapi import HTTPException

#Funcion añadir usuarios
def crear_usuario(cursor, nombre, correo, clave, rol, id_parqueadero=None):
    correo = correo.strip().lower()
    if len(clave) < 8:
        raise HTTPException(status_code=400, detail="La clave temporal debe tener minimo 8 caracteres")

    cursor.execute("SELECT 1 FROM public.usuarios WHERE lower(correo) = %s", (correo,))
    if cursor.fetchone():
        raise HTTPException(status_code=400, detail="El correo ya esta registrado")
    
    #convertir clave a hash
    clave_hash = bcrypt.hashpw(clave.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    cursor.execute(
        """
        INSERT INTO public.usuarios
        (nombre, correo, contrasena, rol, puntos_fidelidad, contador_cancelaciones,
        secreto_2fa, "2fa_activo", activo, id_parqueadero)
        VALUES (%s, %s, %s, %s, 0, 0, %s, FALSE, TRUE, %s)
        RETURNING id_usuario
        """,
        (nombre.strip(), correo, clave_hash, rol, pyotp.random_base32(), id_parqueadero),
    )
    #obtener id del usuario creado
    return cursor.fetchone()[0]