from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Optional
import pyotp
import qrcode
import bcrypt
import io
import base64
import hashlib
import hmac
import secrets
import time

from app.database import obtener_conexion
from app.utils.correo import enviar_codigo_verificacion

router = APIRouter(prefix="/auth", tags=["Authenticacion"])

#Datos del registro, nombre, correro, clave y rol
class DatosRegistro(BaseModel):
    nombre:str
    correo: EmailStr
    clave: str
    rol: Optional[str] = "cliente"

#Datos del inicio de sesion, correo, clave y codigo
# El codigo es opcional: sin codigo solo se validan correo y clave
class DatosInicioSesion(BaseModel):
    correo: EmailStr
    clave:str
    codigo: Optional[str] = None

#Datos para verificar el correo: correo, clave y codigo que llego al correo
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

# Registros pendientes de verificar el correo.
# Viven en memoria: NO se guardan en la base de datos hasta que el codigo sea correcto.
# Si el servidor se reinicia, el usuario simplemente se registra de nuevo.
PENDIENTES = {}
VIGENCIA_CODIGO = 600     # 10 minutos
MAX_INTENTOS = 5          # intentos de codigo antes de invalidarlo
ESPERA_REENVIO = 60       # segundos entre un envio y otro

# Ultimo periodo de 30 s usado por cada usuario (evita reutilizar un mismo codigo)
ULTIMO_CODIGO_USADO = {}


def _hash_codigo(codigo):
    return hashlib.sha256(codigo.encode("utf-8")).hexdigest()


# REGISTRAR USUARIO (paso 1: enviar codigo al correo, todavia no se guarda nada)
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
        # Comprobar si el correo ya existe y esta activo
        cursor.execute(
            'SELECT id_usuario, "2fa_activo" FROM public.usuarios WHERE correo = %s',
            (datos.correo,)
        )
        existente = cursor.fetchone()
    except Exception as error:
        print("Error al registrar:", error)
        raise HTTPException(
            status_code=500,
            detail="Error al registrar el usuario"
        )
    finally:
        cursor.close()
        conexion.close()

    # Todo usuario guardado en la base ya verifico su correo
    if existente:
        raise HTTPException(
            status_code=400,
            detail="El correo ya esta registrado"
        )

    llave = datos.correo.lower()
    ahora = time.time()

    # Evitar que alguien dispare muchos correos seguidos
    previo = PENDIENTES.get(llave)
    if previo and ahora - previo["creado"] < ESPERA_REENVIO:
        raise HTTPException(
            status_code=429,
            detail="Espera un minuto antes de pedir otro codigo"
        )

    codigo = f"{secrets.randbelow(1000000):06d}"

    PENDIENTES[llave] = {
        "nombre": datos.nombre,
        "clave_hash": bcrypt.hashpw(
            datos.clave.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8"),
        "secreto": pyotp.random_base32(),
        "codigo_hash": _hash_codigo(codigo),
        "creado": ahora,
        "expira": ahora + VIGENCIA_CODIGO,
        "intentos": 0,
    }

    # Se envia ahora mismo para poder avisar si el correo no funciona
    if not enviar_codigo_verificacion(datos.correo, datos.nombre, codigo):
        PENDIENTES.pop(llave, None)
        raise HTTPException(
            status_code=502,
            detail="No se pudo enviar el correo. Revisa que la direccion sea correcta"
        )

    return {
        "mensaje": "Te enviamos un codigo de 6 digitos a tu correo",
        "qr": None
    }


# VERIFICAR CORREO (paso 2: con el codigo correcto se crea el usuario en la base de datos)
# Se deja tambien la ruta /confirmar-2fa para que el frontend actual siga funcionando.
@router.post("/verificar-correo")
@router.post("/confirmar-2fa")
def verificar_correo(datos: DatosConfirmacion):

    llave = datos.correo.lower()
    pendiente = PENDIENTES.get(llave)

    if not pendiente or time.time() > pendiente["expira"]:
        PENDIENTES.pop(llave, None)
        raise HTTPException(
            status_code=400,
            detail="El codigo vencio o no hay un registro pendiente. Registrate de nuevo"
        )

    # Comprobar contraseña
    if not bcrypt.checkpw(
        datos.clave.encode("utf-8"),
        pendiente["clave_hash"].encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Correo o contraseña incorrectos"
        )

    # Comprobar el codigo que llego al correo
    if not hmac.compare_digest(
        _hash_codigo(datos.codigo.strip()), pendiente["codigo_hash"]
    ):
        pendiente["intentos"] += 1
        if pendiente["intentos"] >= MAX_INTENTOS:
            PENDIENTES.pop(llave, None)
            raise HTTPException(
                status_code=400,
                detail="Demasiados intentos. Registrate de nuevo para recibir otro codigo"
            )
        raise HTTPException(
            status_code=401,
            detail="Codigo incorrecto"
        )

    # Codigo correcto: recien ahora se guarda el usuario en la base de datos
    conexion = obtener_conexion()

    if conexion is None:
        raise HTTPException(
            status_code=500,
            detail="No se pudo conectar con la base de datos"
        )

    cursor = conexion.cursor()

    try:
        cursor.execute(
            'SELECT id_usuario FROM public.usuarios WHERE correo = %s',
            (datos.correo,)
        )
        existente = cursor.fetchone()

        # El registro publico siempre crea clientes.
        # Los roles de operador y administrador se asignan de forma segura.
        # El autenticador queda sin vincular: el QR solo se muestra al iniciar sesion.
        if existente:
            cursor.execute(
                """
                UPDATE public.usuarios
                SET nombre = %s, contrasena = %s, secreto_2fa = %s,
                "2fa_activo" = FALSE
                WHERE id_usuario = %s
                """,
                (
                    pendiente["nombre"],
                    pendiente["clave_hash"],
                    pendiente["secreto"],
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
                """,
                (
                    pendiente["nombre"],
                    datos.correo,
                    pendiente["clave_hash"],
                    "cliente",
                    pendiente["secreto"]
                )
            )

        conexion.commit()

    except Exception as error:
        conexion.rollback()
        print("Error al crear el usuario:", error)

        raise HTTPException(
            status_code=500,
            detail="Error al registrar el usuario"
        )

    finally:
        cursor.close()
        conexion.close()

    # Listo: se borra el pendiente. Aqui NO se muestra ningun QR.
    PENDIENTES.pop(llave, None)

    return {
        "mensaje": "Correo verificado. Inicia sesion para vincular Microsoft Authenticator",
        "qr": None
    }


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

        codigo = (datos.codigo or "").strip()

        # Paso 1 (sin codigo): solo se validaron correo y clave.
        if not codigo:
            # Primer inicio de sesion: el autenticador aun no esta vinculado,
            # asi que aqui (y solo aqui) se entrega el QR.
            if not usuario[9]:
                return {
                    "requiere_qr": True,
                    "qr": generar_qr(usuario[8], usuario[3]),
                    "mensaje": "Escanea el QR con Microsoft Authenticator y escribe el codigo"
                }
            # Ya vinculado: nunca se vuelve a mostrar el QR.
            return {
                "requiere_codigo": True,
                "mensaje": "Escribe el codigo de Microsoft Authenticator"
            }

        # Paso 2 (con codigo): comprobar codigo de Microsoft Authenticator
        autenticador = pyotp.TOTP(usuario[8])

        # valid_window=0: solo vale el codigo del periodo actual (30 s)
        if not autenticador.verify(codigo, valid_window=0):
            raise HTTPException(
                status_code=401,
                detail="Codigo de autenticacion incorrecto"
            )

        # Un mismo codigo no se puede usar dos veces dentro de su periodo
        periodo = int(time.time() // 30)

        if ULTIMO_CODIGO_USADO.get(usuario[0], -1) >= periodo:
            raise HTTPException(
                status_code=401,
                detail="Ese codigo ya fue usado. Espera al siguiente"
            )

        ULTIMO_CODIGO_USADO[usuario[0]] = periodo

        # Primer inicio de sesion correcto: se marca el autenticador como vinculado
        if not usuario[9]:
            cursor.execute(
                'UPDATE public.usuarios SET "2fa_activo" = TRUE WHERE id_usuario = %s',
                (usuario[0],)
            )
            conexion.commit()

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