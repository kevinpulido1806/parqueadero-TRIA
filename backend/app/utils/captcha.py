#captcha.py: cerificar que el usuario no sea un bot
import json
import os
import urllib.parse
import urllib.request

from fastapi import HTTPException

#direccion google verificar captcha
URL_VERIFICACION = "https://www.google.com/recaptcha/api/siteverify"

#verificar captcha funcione
def _desactivado():
    return os.getenv("CAPTCHA_DESACTIVADO", "false").strip().lower() in ("1", "true", "si")

#secreto: clave de google, token: token generado cuando se resueve captcha
def _consultar_google(secreto, token, ip=None):
    datos = {"secret": secreto, "response": token}
    if ip:
        datos["remoteip"] = ip
    cuerpo = urllib.parse.urlencode(datos).encode("utf-8")
    #Solicitud enviada a gogle, si pasa los 8 segundos error
    peticion = urllib.request.Request(URL_VERIFICACION, data=cuerpo, method="POST")
    with urllib.request.urlopen(peticion, timeout=8) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))

#Comprobar valides del captcha
def verificar_captcha(token, ip=None):
    if _desactivado():
        return

    #Confirmar solucion del captcha con el token
    if not token or not str(token).strip():
        raise HTTPException(status_code=400, detail="Resuelve el CAPTCHA para continuar")

    #Veirificar si falta configurar el captcha
    secreto = os.getenv("RECAPTCHA_SECRET", "").strip()
    if not secreto:
        print("Falta RECAPTCHA_SECRET en las variables de entorno")
        raise HTTPException(status_code=500, detail="El CAPTCHA no esta configurado en el servidor")

    #Capturar errores captcha
    try:
        resultado = _consultar_google(secreto, str(token).strip(), ip)
    except Exception as error:
        print("No se pudo verificar el CAPTCHA con Google:", repr(error))
        raise HTTPException(status_code=502, detail="No se pudo verificar el CAPTCHA, intenta de nuevo")

    if not resultado.get("success"):
        print("CAPTCHA rechazado:", resultado.get("error-codes"))
        raise HTTPException(status_code=400, detail="El CAPTCHA no es valido o vencio. Resuelvelo de nuevo")