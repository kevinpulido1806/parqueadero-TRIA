"""Envio de correos de TRIA por la API de Brevo (HTTPS). El HTML va dentro de este archivo.

Variables de entorno (.env en local, Environment en Render):
    BREVO_API_KEY     -> API key de Brevo (empieza por xkeysib-)
    CORREO_REMITENTE  -> correo remitente verificado en Brevo
"""
import os
from datetime import datetime
from html import escape
from string import Template

import requests
from dotenv import load_dotenv

load_dotenv()

NOMBRE_REMITENTE = "TRIA Parqueaderos"
BREVO_URL = "https://api.brevo.com/v3/smtp/email"

# Marco comun de los correos (encabezado azul y pie)
MARCO = Template("""<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TRIA</title></head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:#f1f5f9;">$previa</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:24px 12px;">
<tr><td align="center">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;background:#ffffff;border-radius:12px;overflow:hidden;">
<tr><td align="center" style="background:#1e3a8a;padding:28px 20px;">
<div style="font-size:32px;font-weight:bold;letter-spacing:4px;color:#ffffff;">TRIA</div>
<div style="font-size:13px;color:#bfdbfe;margin-top:4px;">Sistema de parqueaderos</div></td></tr>
<tr><td style="padding:32px;color:#1e293b;font-size:15px;line-height:1.6;">$contenido</td></tr>
<tr><td align="center" style="background:#f8fafc;padding:20px 32px;border-top:1px solid #e2e8f0;font-size:12px;line-height:1.6;color:#64748b;">
Si no fuiste tu quien hizo esta solicitud, ignora este mensaje.<br>
&copy; $anio TRIA &middot; Sistema de parqueaderos</td></tr>
</table></td></tr></table></body></html>""")

# Correo: codigo para verificar que el correo existe
CONTENIDO_CODIGO = Template("""
<h1 style="margin:0 0 12px 0;font-size:22px;color:#1e3a8a;">Hola, $nombre</h1>
<p>Gracias por registrarte en <strong>TRIA</strong>. Para confirmar que este correo es tuyo,
escribe este codigo en la pagina de registro:</p>
<div style="text-align:center;margin:24px 0;">
<div style="display:inline-block;background:#eff6ff;border:2px solid #bfdbfe;border-radius:12px;padding:16px 32px;
font-size:36px;font-weight:bold;letter-spacing:10px;color:#1e3a8a;">$codigo</div></div>
<p style="text-align:center;margin:0 0 16px 0;">El codigo vence en <strong>10 minutos</strong>.</p>
<div style="background:#fef3c7;border-radius:8px;padding:14px 16px;font-size:13px;color:#78350f;">
<strong>Seguridad:</strong> no compartas este codigo con nadie. TRIA nunca te lo pedira por otro medio.</div>
""")


def _config():
    api_key = os.getenv("BREVO_API_KEY", "").strip()
    remitente = os.getenv("CORREO_REMITENTE", "").strip()  # debe estar verificado en Brevo
    return api_key, remitente


def _armar(destino, asunto, texto, contenido, previa, **valores):
    html = MARCO.substitute(
        previa=previa,
        anio=datetime.now().year,
        contenido=contenido.substitute(**valores),
    )
    return {
        "to": [{"email": destino}],
        "subject": asunto,
        "textContent": texto,   # version texto plano
        "htmlContent": html,    # version HTML
    }


def _enviar(mensaje):
    api_key, remitente = _config()
    if not api_key or not remitente:
        print("Correo no configurado: faltan BREVO_API_KEY / CORREO_REMITENTE")
        return False

    datos = {
        **mensaje,
        "sender": {"name": NOMBRE_REMITENTE, "email": remitente},
        "replyTo": {"email": remitente},
    }
    try:
        r = requests.post(
            BREVO_URL,
            json=datos,
            headers={"api-key": api_key, "accept": "application/json"},
            timeout=20,
        )
        if r.status_code in (200, 201):
            return True
        print("Brevo rechazo el correo:", r.status_code, r.text)
        return False
    except Exception as error:
        print("Error al enviar correo:", error)
        return False


def enviar_codigo_verificacion(destino, nombre, codigo):
    """Correo con el codigo de 6 digitos. Devuelve True si salio bien."""
    texto = (
        f"Hola {nombre},\n\n"
        f"Tu codigo de verificacion de TRIA es: {codigo}\n"
        "Vence en 10 minutos. No lo compartas con nadie.\n\n"
        "Si no fuiste tu, ignora este mensaje.\n"
    )
    msg = _armar(
        destino,
        f"{codigo} es tu codigo de verificacion de TRIA",
        texto,
        CONTENIDO_CODIGO,
        f"Tu codigo de verificacion es {codigo}",
        nombre=escape(nombre),
        codigo=codigo,
    )
    return _enviar(msg)