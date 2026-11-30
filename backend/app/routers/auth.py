from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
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
from app.utils.correo import (
    enviar_codigo_verificacion, enviar_codigo_revinculacion, enviar_aviso_revinculacion,
)
from app.utils.captcha import verificar_captcha
from app.utils import esquema
from app.utils.seguridad import crear_token, normalizar_rol, usuario_actual, version_token
from app.utils.suscripciones import aplicar_mora

router = APIRouter(prefix="/auth", tags=["Authenticacion"])

#Datos del registro, nombre, correro, clave, rol y token del CAPTCHA
class DatosRegistro(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    correo: EmailStr
    clave: str
    rol: Optional[str] = "cliente"   # se ignora: el registro publico SIEMPRE crea clientes
    captcha: Optional[str] = None

#Datos del inicio de sesion en 2 pasos:
# Paso 1: correo + clave + captcha  -> devuelve requiere_codigo y un "desafio"
# Paso 2: correo + clave + desafio + codigo TOTP -> devuelve el JWT
class DatosInicioSesion(BaseModel):
    correo: EmailStr
    clave:str
    codigo: Optional[str] = None
    captcha: Optional[str] = None
    desafio: Optional[str] = None

#Datos para verificar el correo / confirmar el autenticador: correo, clave y codigo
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

# Registros pendientes. Viven en memoria: NO se guardan en la base de datos
# hasta que el usuario escanee el QR y el codigo de Microsoft Authenticator sea correcto.
# Si el servidor se reinicia, el usuario simplemente se registra de nuevo.
PENDIENTES = {}
VIGENCIA_CODIGO = 600     # 10 minutos
MAX_INTENTOS = 5          # intentos de codigo antes de invalidarlo
ESPERA_REENVIO = 60       # segundos entre un envio y otro

# Ultimo periodo de 30 s usado por cada usuario (evita reutilizar un mismo codigo)
ULTIMO_CODIGO_USADO = {}

# Intentos fallidos de inicio de sesion por correo (contrasena o codigo del autenticador).
# Sin esto, quien conozca la contrasena podia probar codigos de 6 digitos sin limite.
INTENTOS_LOGIN = {}
MAX_FALLOS_LOGIN = 5
BLOQUEO_LOGIN = 600       # 10 minutos

# Desafios del login: el paso 1 (CAPTCHA + clave) entrega un desafio de un solo uso que el paso 2
# (codigo TOTP) debe presentar. Asi nadie se salta el CAPTCHA llamando directo al paso 2.
DESAFIOS_LOGIN = {}
VIGENCIA_DESAFIO = 300    # 5 minutos para escribir el codigo


def _crear_desafio(id_usuario):
    ahora = time.time()
    if len(DESAFIOS_LOGIN) > 5000:
        for k in [k for k, v in DESAFIOS_LOGIN.items() if v["expira"] < ahora]:
            DESAFIOS_LOGIN.pop(k, None)
    desafio = secrets.token_urlsafe(32)
    DESAFIOS_LOGIN[desafio] = {"id_usuario": id_usuario, "expira": ahora + VIGENCIA_DESAFIO}
    return desafio


def _desafio_valido(desafio, id_usuario):
    registro = DESAFIOS_LOGIN.get(desafio or "")
    if not registro:
        return False
    if registro["expira"] < time.time():
        DESAFIOS_LOGIN.pop(desafio, None)
        return False
    return registro["id_usuario"] == id_usuario


def _login_bloqueado(llave):
    registro = INTENTOS_LOGIN.get(llave)
    if not registro:
        return False
    if time.time() - registro["desde"] > BLOQUEO_LOGIN:
        INTENTOS_LOGIN.pop(llave, None)
        return False
    return registro["fallos"] >= MAX_FALLOS_LOGIN


def _login_fallo(llave):
    ahora = time.time()
    if len(INTENTOS_LOGIN) > 5000:  # limpieza para que el diccionario no crezca sin fin
        for k in [k for k, v in INTENTOS_LOGIN.items() if ahora - v["desde"] > BLOQUEO_LOGIN]:
            INTENTOS_LOGIN.pop(k, None)
    registro = INTENTOS_LOGIN.get(llave)
    if not registro or ahora - registro["desde"] > BLOQUEO_LOGIN:
        registro = {"fallos": 0, "desde": ahora}
        INTENTOS_LOGIN[llave] = registro
    registro["fallos"] += 1


def _fallar_login(llave, status, detalle):
    _login_fallo(llave)
    raise HTTPException(status_code=status, detail=detalle)


def _hash_codigo(codigo):
    return hashlib.sha256(codigo.encode("utf-8")).hexdigest()


# REGISTRAR USUARIO (paso 1: enviar codigo al correo, todavia no se guarda nada)
@router.post("/registrar")
def registrar(datos: DatosRegistro):

    # 1) CAPTCHA validado en el backend (HTTP 400 si falla o viene vacio)
    verificar_captcha(datos.captcha)

    if len(datos.clave) < 8:
        raise HTTPException(status_code=400, detail="La contraseña debe tener minimo 8 caracteres")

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
            'SELECT id_usuario, "2fa_activo" FROM public.usuarios WHERE lower(correo) = lower(%s)',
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

    # Todo usuario guardado en la base ya completo el registro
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
        "nombre": datos.nombre.strip(),
        "clave_hash": bcrypt.hashpw(
            datos.clave.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8"),
        "secreto": pyotp.random_base32(),
        "codigo_hash": _hash_codigo(codigo),
        "creado": ahora,
        "expira": ahora + VIGENCIA_CODIGO,
        "intentos": 0,
        "correo_verificado": False,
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


# VERIFICAR CORREO (paso 2: con el codigo correcto se entrega el QR, todavia no se guarda nada)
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

    # Correo verificado: NO se guarda nada en la base de datos todavia.
    # Se entrega el QR y se espera el codigo de Microsoft Authenticator.
    pendiente["correo_verificado"] = True
    pendiente["intentos"] = 0
    # Se da tiempo nuevo para escanear el QR
    pendiente["expira"] = time.time() + VIGENCIA_CODIGO

    return {
        "requiere_qr": True,
        "qr": generar_qr(pendiente["secreto"], datos.correo),
        "mensaje": "Escanea el QR con Microsoft Authenticator y escribe el codigo"
    }


# CONFIRMAR AUTENTICADOR (paso 3: con el codigo de Microsoft Authenticator se crea el usuario)
@router.post("/confirmar-autenticador")
def confirmar_autenticador(datos: DatosConfirmacion):

    llave = datos.correo.lower()
    pendiente = PENDIENTES.get(llave)

    if (
        not pendiente
        or not pendiente["correo_verificado"]
        or time.time() > pendiente["expira"]
    ):
        PENDIENTES.pop(llave, None)
        raise HTTPException(
            status_code=400,
            detail="El registro vencio o no esta verificado. Registrate de nuevo"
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

    # Comprobar codigo de Microsoft Authenticator
    autenticador = pyotp.TOTP(pendiente["secreto"])

    if not autenticador.verify(datos.codigo.strip(), valid_window=0):
        pendiente["intentos"] += 1
        if pendiente["intentos"] >= MAX_INTENTOS:
            PENDIENTES.pop(llave, None)
            raise HTTPException(
                status_code=400,
                detail="Demasiados intentos. Registrate de nuevo"
            )
        raise HTTPException(
            status_code=401,
            detail="Codigo de autenticacion incorrecto"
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
            'SELECT id_usuario FROM public.usuarios WHERE lower(correo) = lower(%s)',
            (datos.correo,)
        )

        if cursor.fetchone():
            raise HTTPException(
                status_code=400,
                detail="El correo ya esta registrado"
            )

        # El registro publico siempre crea clientes.
        # Los roles de operador y administrador se asignan de forma segura.
        cursor.execute(
            """
            INSERT INTO public.usuarios
            (nombre, correo, contrasena, rol,
            puntos_fidelidad, contador_cancelaciones,
            secreto_2fa, "2fa_activo", activo)
            VALUES (%s, %s, %s, %s, 0, 0, %s, TRUE, TRUE)
            RETURNING id_usuario
            """,
            (
                pendiente["nombre"],
                datos.correo.strip().lower(),
                pendiente["clave_hash"],
                "cliente",
                pendiente["secreto"]
            )
        )

        id_nuevo = cursor.fetchone()[0]

        conexion.commit()

    except HTTPException:
        conexion.rollback()
        raise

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

    # Se marca este codigo como usado para que no sirva en el login inmediato
    ULTIMO_CODIGO_USADO[id_nuevo] = int(time.time() // 30)

    # Listo: se borra el pendiente
    PENDIENTES.pop(llave, None)

    return {
        "mensaje": "Cuenta creada. Ya puedes iniciar sesion"
    }


# INICIAR SESION (2 pasos)
@router.post("/login")
def iniciar_sesion(datos: DatosInicioSesion):

    llave_login = datos.correo.lower()
    if _login_bloqueado(llave_login):
        raise HTTPException(
            status_code=429,
            detail="Demasiados intentos fallidos. Espera 10 minutos e intenta de nuevo"
        )

    codigo = (datos.codigo or "").strip()

    # Paso 1: el CAPTCHA se valida ANTES de mirar la contraseña
    if not codigo:
        verificar_captcha(datos.captcha)

    conexion = obtener_conexion()

    if conexion is None:
        raise HTTPException(
            status_code=500,
            detail="No se pudo conectar con la base de datos"
        )

    cursor = conexion.cursor()

    try:
        aplicar_mora(cursor)
        conexion.commit()
        cursor.execute(
            """
            SELECT id_usuario, id_microsoft, nombre, correo,
            rol, puntos_fidelidad, contador_cancelaciones,
            contrasena, secreto_2fa, "2fa_activo", activo,
            COALESCE(desactivado_por_mora, FALSE)
            FROM public.usuarios
            WHERE lower(correo) = lower(%s)
            """,
            (datos.correo,)
        )

        usuario = cursor.fetchone()

        if not usuario:
            _fallar_login(llave_login, 401, "Correo o contraseña incorrectos")

        # Comprobar contraseña
        clave_correcta = bcrypt.checkpw(
            datos.clave.encode("utf-8"),
            usuario[7].encode("utf-8")
        )

        if not clave_correcta:
            _fallar_login(llave_login, 401, "Correo o contraseña incorrectos")

        rol = normalizar_rol(usuario[4])
        # El administrador desactivado SOLO por mora puede entrar, pero unicamente para pagar
        en_mora = usuario[10] is False and bool(usuario[11]) and rol == "administrador"
        if usuario[10] is False and not en_mora:
            raise HTTPException(
                status_code=403,
                detail="Tu cuenta esta desactivada. Habla con el administrador"
            )

        # Paso 1 (sin codigo): CAPTCHA y clave correctos -> se pide el codigo TOTP
        if not codigo:
            desafio = _crear_desafio(usuario[0])
            # Cuentas antiguas con el autenticador sin vincular: se entrega el QR.
            if not usuario[9]:
                return {
                    "requiere_qr": True,
                    "requiere_codigo": True,
                    "desafio": desafio,
                    "qr": generar_qr(usuario[8], usuario[3]),
                    "mensaje": "Escanea el QR con Microsoft Authenticator y escribe el codigo"
                }
            # Ya vinculado: nunca se vuelve a mostrar el QR.
            return {
                "requiere_codigo": True,
                "desafio": desafio,
                "mensaje": "Escribe el codigo de Microsoft Authenticator"
            }

        # Paso 2 (con codigo): debe traer el desafio del paso 1 (asi el CAPTCHA no se puede saltar)
        if not _desafio_valido(datos.desafio, usuario[0]):
            raise HTTPException(
                status_code=401,
                detail="Tu verificacion vencio. Vuelve a iniciar sesion y resuelve el CAPTCHA"
            )

        if not codigo.isdigit() or len(codigo) != 6:
            _fallar_login(llave_login, 401, "El codigo debe tener 6 digitos")

        # Comprobar codigo de Microsoft Authenticator
        autenticador = pyotp.TOTP(usuario[8])

        # valid_window=0: solo vale el codigo del periodo actual (30 s); uno expirado se rechaza
        if not autenticador.verify(codigo, valid_window=0):
            _fallar_login(llave_login, 401, "Codigo de autenticacion incorrecto")

        # Se crea el token antes de gastar el codigo, por si falta configurar JWT_SECRET
        token = crear_token(usuario[0], rol, version_token(cursor, usuario[0]))
        # Un mismo codigo no se puede usar dos veces dentro de su periodo
        periodo = int(time.time() // 30)

        if ULTIMO_CODIGO_USADO.get(usuario[0], -1) >= periodo:
            raise HTTPException(
                status_code=401,
                detail="Ese codigo ya fue usado. Espera al siguiente"
            )

        ULTIMO_CODIGO_USADO[usuario[0]] = periodo
        INTENTOS_LOGIN.pop(llave_login, None)   # inicio de sesion correcto: se borran los fallos
        DESAFIOS_LOGIN.pop(datos.desafio, None)  # el desafio es de un solo uso

        # Cuentas antiguas: primer inicio de sesion correcto, se marca como vinculado
        if not usuario[9]:
            cursor.execute(
                'UPDATE public.usuarios SET "2fa_activo" = TRUE WHERE id_usuario = %s',
                (usuario[0],)
            )
            conexion.commit()

        return {
            "mensaje": "Inicio de sesion exitoso", "token": token,
            "usuario": {
                "id_usuario": str(usuario[0]),
                "id_microsoft": usuario[1],
                "nombre": usuario[2],
                "correo": usuario[3],
                "rol": rol,
                "puntos_fidelidad": usuario[5],
                "contador_cancelaciones": usuario[6],
                "en_mora": en_mora,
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

REVINCULACIONES = {}
MSJ_CREDENCIALES = "Correo o contraseña incorrectos"


class DatosSolicitudRevinculacion(BaseModel):
    correo: EmailStr
    clave: str


def _usuario_para_revincular(correo):
    """(id, nombre, correo, hash_clave, activo) o None."""
    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT id_usuario, nombre, correo, contrasena, activo
            FROM public.usuarios WHERE lower(correo) = lower(%s)
            """,
            (correo,),
        )
        return cursor.fetchone()
    except Exception as error:
        print("Error al buscar usuario para revincular:", error)
        raise HTTPException(status_code=500, detail="No se pudo procesar la solicitud")
    finally:
        cursor.close()
        conexion.close()


def _clave_valida(usuario, clave):
    return bool(usuario) and bcrypt.checkpw(
        clave.encode("utf-8"), usuario[3].encode("utf-8")
    )


def _contar_intento(llave, pendiente, mensaje_final):
    """Suma un intento fallido; al llegar al limite se borra la solicitud."""
    pendiente["intentos"] += 1
    if pendiente["intentos"] >= MAX_INTENTOS:
        REVINCULACIONES.pop(llave, None)
        raise HTTPException(status_code=400, detail=mensaje_final)


def _pendiente_vigente(llave, exigir_verificado=False):
    pendiente = REVINCULACIONES.get(llave)
    if (
        not pendiente
        or time.time() > pendiente["expira"]
        or (exigir_verificado and not pendiente["verificado"])
    ):
        REVINCULACIONES.pop(llave, None)
        raise HTTPException(
            status_code=400,
            detail="La solicitud vencio o no existe. Empieza de nuevo la revinculacion",
        )
    return pendiente


@router.post("/revincular-2fa/solicitar")
def revincular_solicitar(datos: DatosSolicitudRevinculacion):
    llave = datos.correo.lower()
    usuario = _usuario_para_revincular(datos.correo)

    if not _clave_valida(usuario, datos.clave):
        raise HTTPException(status_code=401, detail=MSJ_CREDENCIALES)
    if usuario[4] is False:
        raise HTTPException(
            status_code=403,
            detail="Tu cuenta esta desactivada. Habla con el administrador",
        )

    ahora = time.time()
    previo = REVINCULACIONES.get(llave)
    if previo and ahora - previo["creado"] < ESPERA_REENVIO:
        raise HTTPException(status_code=429, detail="Espera un minuto antes de pedir otro codigo")

    codigo = f"{secrets.randbelow(1000000):06d}"
    REVINCULACIONES[llave] = {
        "id_usuario": usuario[0],
        "codigo_hash": _hash_codigo(codigo),
        "creado": ahora,
        "expira": ahora + VIGENCIA_CODIGO,
        "intentos": 0,
        "verificado": False,
        "secreto_nuevo": None,
    }

    if not enviar_codigo_revinculacion(usuario[2], usuario[1], codigo):
        REVINCULACIONES.pop(llave, None)
        raise HTTPException(
            status_code=502,
            detail="No se pudo enviar el correo. Intenta de nuevo en un momento",
        )

    return {"mensaje": "Te enviamos un codigo de 6 digitos a tu correo"}


@router.post("/revincular-2fa/verificar-codigo")
def revincular_verificar(datos: DatosConfirmacion):
    llave = datos.correo.lower()
    pendiente = _pendiente_vigente(llave)
    usuario = _usuario_para_revincular(datos.correo)

    if not _clave_valida(usuario, datos.clave) or usuario[0] != pendiente["id_usuario"]:
        _contar_intento(llave, pendiente, "Demasiados intentos. Empieza de nuevo la revinculacion")
        raise HTTPException(status_code=401, detail=MSJ_CREDENCIALES)

    if not hmac.compare_digest(_hash_codigo(datos.codigo.strip()), pendiente["codigo_hash"]):
        _contar_intento(llave, pendiente, "Demasiados intentos. Empieza de nuevo la revinculacion")
        raise HTTPException(status_code=401, detail="Codigo incorrecto")

    if not pendiente["secreto_nuevo"]:
        pendiente["secreto_nuevo"] = pyotp.random_base32()
    pendiente["verificado"] = True
    pendiente["intentos"] = 0
    pendiente["expira"] = time.time() + VIGENCIA_CODIGO  # tiempo nuevo para escanear

    return {"qr": generar_qr(pendiente["secreto_nuevo"], usuario[2])}


@router.post("/revincular-2fa/finalizar")
def revincular_finalizar(datos: DatosConfirmacion):
    llave = datos.correo.lower()
    pendiente = _pendiente_vigente(llave, exigir_verificado=True)
    usuario = _usuario_para_revincular(datos.correo)

    if not _clave_valida(usuario, datos.clave) or usuario[0] != pendiente["id_usuario"]:
        _contar_intento(llave, pendiente, "Demasiados intentos. Empieza de nuevo la revinculacion")
        raise HTTPException(status_code=401, detail=MSJ_CREDENCIALES)

    if not pyotp.TOTP(pendiente["secreto_nuevo"]).verify(datos.codigo.strip(), valid_window=0):
        _contar_intento(llave, pendiente, "Demasiados intentos. Empieza de nuevo la revinculacion")
        raise HTTPException(status_code=401, detail="Codigo de autenticacion incorrecto")

    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
    cursor = conexion.cursor()
    try:
        cursor.execute(
            'UPDATE public.usuarios SET secreto_2fa = %s, "2fa_activo" = TRUE WHERE id_usuario = %s',
            (pendiente["secreto_nuevo"], usuario[0]),
        )
        conexion.commit()
    except Exception as error:
        conexion.rollback()
        print("Error al revincular el 2FA:", error)
        raise HTTPException(status_code=500, detail="No se pudo revincular el autenticador")
    finally:
        cursor.close()
        conexion.close()


    ULTIMO_CODIGO_USADO[usuario[0]] = int(time.time() // 30)
    REVINCULACIONES.pop(llave, None)

    # Aviso de seguridad (si el correo falla, la revinculacion igual queda hecha)
    enviar_aviso_revinculacion(usuario[2], usuario[1])

    return {"mensaje": "Autenticador revinculado. Ya puedes iniciar sesion con el nuevo codigo"}

# CERRAR SESION (CU-04): invalida en el servidor los JWT activos de este usuario
@router.post("/logout")
def cerrar_sesion(usuario=Depends(usuario_actual)):
    if not esquema.COLUMNAS["token_version"]:
        raise HTTPException(
            status_code=500,
            detail="Falta actualizar la base de datos (token_version). Corre docs/migracion_iva_ia.sql",
        )
    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
    cursor = conexion.cursor()
    try:
        cursor.execute(
            "UPDATE public.usuarios SET token_version = COALESCE(token_version, 0) + 1 WHERE id_usuario = %s",
            (int(usuario["id_usuario"]),),
        )
        conexion.commit()
    except Exception as error:
        conexion.rollback()
        print("Error al cerrar sesion:", repr(error))
        raise HTTPException(status_code=500, detail="No se pudo cerrar la sesion")
    finally:
        cursor.close()
        conexion.close()
    return {"mensaje": "Sesion cerrada"}