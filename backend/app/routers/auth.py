from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Optional
import pyotp
import qrcode
import bcrypt
import io
import base64

from app.database import obtener_conexion

router = APIRouter(prefix="/auth", tags=["Authenticacion"])

#Datos del registro, nombre, correro, clave y rol
class DatosRegistro(BaseModel):
    nombre:str
    correo: EmailStr
    clave: str
    rol: Optional[str] = "cliente"

#Datos del inicio de sesion, correo, clave y codigo
class DatosInicioSesion(BaseModel):
    correo: EmailStr
    clave:str
    codigo:str

#Datos para confirmar el autenticador, correo, clave y codigo
class DatosConfirmacion(BaseModel):
    correo: EmailStr
    clave: str
    codigo: str

#generar el codigo QR
def generar_qr(secreto, correo):
    #pyotp: biblioteca par autenticar
    #TOTP: codigo autenticacion cada 30 segundos
    autenticador = pyotp.TOTP(secreto)

    #mandamos al correo la clave creada por TRIA
    uri = autenticador.provisioning_uri(

        name=correo,issuer_name="TRIA"

    )

    #convertimos el uri anterior en una imagen PNG temporal
    imagen =qrcode.make(uri)

    archivo = io.BytesIO()
    imagen.save(archivo,format="PNG")

    #convertimos la imagen en texto
    imagen_base64 = base64.b64encode(
        archivo.getvalue()
    ).decode("utf-8")

    return imagen_base64

# REGISTRAR USUARIO
@router.post("/registrar")
def registrar(datos: DatosRegistro):

    conexion = obtener_conexion()

    if conexion is None:
        raise HTTPException(
            status_code=500,
            detail="No se pudo conectar con la base de datos"
        )

    cursor = conexion.cursor()

    try:
        # Comprobar si el correo ya existe
        cursor.execute(
            'SELECT id_usuario, "2fa_activo" FROM public.usuarios WHERE correo = %s',
            (datos.correo,)
        )

        existente = cursor.fetchone()

        # Si ya existe y confirmo su autenticador, el correo esta ocupado.
        # Si existe pero nunca confirmo el autenticador, se permite
        # registrarse de nuevo y se genera un QR nuevo.
        if existente and existente[1]:
            raise HTTPException(
                status_code=400,
                detail="El correo ya esta registrado"
            )

        # Proteger la contraseña
        clave_hash = bcrypt.hashpw(
            datos.clave.encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        # Crear secreto para Microsoft Authenticator
        secreto = pyotp.random_base32()

        # Generar QR
        qr = generar_qr(secreto, datos.correo)

        # El registro público siempre crea clientes.
        # Los roles de operador y administrador se asignan de forma segura.
        # El 2FA queda inactivo hasta que se confirme con un codigo.
        if existente:
            cursor.execute(
                """
                UPDATE public.usuarios
                SET nombre = %s, contrasena = %s, secreto_2fa = %s
                WHERE id_usuario = %s
                RETURNING id_usuario
                """,
                (
                    datos.nombre,
                    clave_hash,
                    secreto,
                    existente[0]
                )
            )
        else:
            cursor.execute(
                """
                INSERT INTO public.usuarios
                (nombre, correo, contrasena, rol,
                puntos_fidelidad, contador_cancelaciones,
                secreto_2fa, "2fa_activo")
                VALUES (%s, %s, %s, %s, 0, 0, %s, FALSE)
                RETURNING id_usuario
                """,
                (
                    datos.nombre,
                    datos.correo,
                    clave_hash,
                    "cliente",
                    secreto
                )
            )

        resultado = cursor.fetchone()

        conexion.commit()

        return {
            "mensaje": "Usuario registrado correctamente",
            "qr": qr,
            "id_usuario": str(resultado[0])
        }

    except HTTPException:
        conexion.rollback()
        raise

    except Exception as error:
        conexion.rollback()
        print("Error al registrar:", error)

        raise HTTPException(
            status_code=500,
            detail="Error al registrar el usuario"
        )

    finally:
        cursor.close()
        conexion.close()


# CONFIRMAR MICROSOFT AUTHENTICATOR
@router.post("/confirmar-2fa")
def confirmar_2fa(datos: DatosConfirmacion):

    conexion = obtener_conexion()

    if conexion is None:
        raise HTTPException(
            status_code=500,
            detail="No se pudo conectar con la base de datos"
        )

    cursor = conexion.cursor()

    try:
        cursor.execute(
            """
            SELECT id_usuario, contrasena, secreto_2fa, "2fa_activo"
            FROM public.usuarios
            WHERE correo = %s
            """,
            (datos.correo,)
        )

        usuario = cursor.fetchone()

        if not usuario:
            raise HTTPException(
                status_code=401,
                detail="Correo o contraseña incorrectos"
            )

        # Comprobar contraseña
        clave_correcta = bcrypt.checkpw(
            datos.clave.encode("utf-8"),
            usuario[1].encode("utf-8")
        )

        if not clave_correcta:
            raise HTTPException(
                status_code=401,
                detail="Correo o contraseña incorrectos"
            )

        if usuario[3]:
            raise HTTPException(
                status_code=400,
                detail="El autenticador ya fue confirmado"
            )

        # Comprobar el codigo de Microsoft Authenticator
        autenticador = pyotp.TOTP(usuario[2])

        if not autenticador.verify(datos.codigo, valid_window=1):
            raise HTTPException(
                status_code=401,
                detail="Codigo de autenticacion incorrecto"
            )

        # Activar el 2FA
        cursor.execute(
            'UPDATE public.usuarios SET "2fa_activo" = TRUE WHERE id_usuario = %s',
            (usuario[0],)
        )

        conexion.commit()

        return {"mensaje": "Autenticador confirmado correctamente"}

    except HTTPException:
        conexion.rollback()
        raise

    except Exception as error:
        conexion.rollback()
        print("Error al confirmar 2FA:", error)

        raise HTTPException(
            status_code=500,
            detail="Error al confirmar el autenticador"
        )

    finally:
        cursor.close()
        conexion.close()


# INICIAR SESION
@router.post("/login")
def iniciar_sesion(datos: DatosInicioSesion):

    conexion = obtener_conexion()

    if conexion is None:
        raise HTTPException(
            status_code=500,
            detail="No se pudo conectar con la base de datos"
        )

    cursor = conexion.cursor()

    try:
        cursor.execute(
            """
            SELECT id_usuario, id_microsoft, nombre, correo,
            rol, puntos_fidelidad, contador_cancelaciones,
            contrasena, secreto_2fa, "2fa_activo"
            FROM public.usuarios
            WHERE correo = %s
            """,
            (datos.correo,)
        )

        usuario = cursor.fetchone()

        if not usuario:
            raise HTTPException(
                status_code=401,
                detail="Correo o contraseña incorrectos"
            )

        # Comprobar contraseña
        clave_correcta = bcrypt.checkpw(
            datos.clave.encode("utf-8"),
            usuario[7].encode("utf-8")
        )

        if not clave_correcta:
            raise HTTPException(
                status_code=401,
                detail="Correo o contraseña incorrectos"
            )

        # Si nunca confirmo el autenticador no puede iniciar sesion
        if not usuario[9]:
            raise HTTPException(
                status_code=403,
                detail="Debes confirmar tu autenticador. Registrate de nuevo para obtener un QR nuevo"
            )

        # Comprobar codigo de Microsoft Authenticator
        autenticador = pyotp.TOTP(usuario[8])

        if not autenticador.verify(datos.codigo, valid_window=1):
            raise HTTPException(
                status_code=401,
                detail="Codigo de autenticacion incorrecto"
            )

        return {
            "mensaje": "Inicio de sesion exitoso",
            "usuario": {
                "id_usuario": str(usuario[0]),
                "id_microsoft": usuario[1],
                "nombre": usuario[2],
                "correo": usuario[3],
                "rol": usuario[4],
                "puntos_fidelidad": usuario[5],
                "contador_cancelaciones": usuario[6]
            }
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Error al iniciar sesion:", error)

        raise HTTPException(
            status_code=500,
            detail="Error al iniciar sesion"
        )

    finally:
        cursor.close()
        conexion.close()