#captcha.py: Validar el CAPTCHA (Google reCAPTCHA v2) en el BACKEND.
# El frontend solo muestra la casilla "No soy un robot"; quien decide si pasa es este archivo.
#
# Variables de entorno:
#   RECAPTCHA_SECRET      -> clave secreta de reCAPTCHA (console de Google)
#   CAPTCHA_DESACTIVADO   -> true SOLO en local si no tienes llaves (en testing/main debe estar en false)
#
# Llaves de prueba oficiales de Google (siempre pasan, sirven para desarrollo):
#   site key:   6LeIxAcTAAAAAJcZVRqyHh71UOIEGNQ_MXjiZKhI
#   secret key: 6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe
import json
import os
import urllib.parse
import urllib.request

from fastapi import HTTPException

URL_VERIFICACION = "https://www.google.com/recaptcha/api/siteverify"


def _desactivado():
    return os.getenv("CAPTCHA_DESACTIVADO", "false").strip().lower() in ("1", "true", "si")


def _consultar_google(secreto, token, ip=None):
    """Devuelve la respuesta JSON de Google. Se separa para poder probarla."""
    datos = {"secret": secreto, "response": token}
    if ip:
        datos["remoteip"] = ip
    cuerpo = urllib.parse.urlencode(datos).encode("utf-8")
    peticion = urllib.request.Request(URL_VERIFICACION, data=cuerpo, method="POST")
    with urllib.request.urlopen(peticion, timeout=8) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def verificar_captcha(token, ip=None):
    """Lanza HTTP 400 si el CAPTCHA esta vacio o no es valido. No devuelve nada si pasa."""
    if _desactivado():
        return

    if not token or not str(token).strip():
        raise HTTPException(status_code=400, detail="Resuelve el CAPTCHA para continuar")

    secreto = os.getenv("RECAPTCHA_SECRET", "").strip()
    if not secreto:
        print("Falta RECAPTCHA_SECRET en las variables de entorno")
        raise HTTPException(status_code=500, detail="El CAPTCHA no esta configurado en el servidor")

    try:
        resultado = _consultar_google(secreto, str(token).strip(), ip)
    except Exception as error:
        print("No se pudo verificar el CAPTCHA con Google:", repr(error))
        raise HTTPException(status_code=502, detail="No se pudo verificar el CAPTCHA, intenta de nuevo")

    if not resultado.get("success"):
        print("CAPTCHA rechazado:", resultado.get("error-codes"))
        raise HTTPException(status_code=400, detail="El CAPTCHA no es valido o vencio. Resuelvelo de nuevo")