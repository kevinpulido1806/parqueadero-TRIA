"""Envio de correos de TRIA por Gmail. El HTML va dentro de este archivo.

Variables de entorno (.env en local, Environment en Render):
    CORREO_REMITENTE   -> cuenta de Gmail que envia
    CORREO_CLAVE_APP   -> contrasena de aplicacion de 16 caracteres
"""
import base64
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from html import escape
from string import Template

from dotenv import load_dotenv

load_dotenv()

NOMBRE_REMITENTE = "TRIA Parqueaderos"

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

# Correo 1: codigo para verificar que el correo existe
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

# Correo 2: QR para vincular Microsoft Authenticator (solo se usa al iniciar sesion)
CONTENIDO_QR = Template("""
<h1 style="margin:0 0 12px 0;font-size:22px;color:#166534;">Correo verificado, $nombre</h1>
<p>Tu cuenta de <strong>TRIA</strong> ya esta creada. Para iniciar sesion usaras
<strong>Microsoft Authenticator</strong>. Vinculalo ahora:</p>
<p style="margin:0 0 6px 0;"><strong>1.</strong> Abre Microsoft Authenticator (o Google Authenticator).</p>
<p style="margin:0 0 6px 0;"><strong>2.</strong> Elige <em>Agregar cuenta</em> y escanea este QR.</p>
<p style="margin:0 0 16px 0;"><strong>3.</strong> Al iniciar sesion en TRIA, escribe el codigo de 6 digitos que muestre la app.</p>
<div style="text-align:center;margin:20px 0;">
<div style="display:inline-block;border:2px solid #e2e8f0;border-radius:12px;padding:12px;">
<img src="cid:qr_tria" width="220" height="220" alt="Codigo QR de TRIA" style="display:block;border:0;"></div></div>
<div style="background:#fef3c7;border-radius:8px;padding:14px 16px;font-size:13px;color:#78350f;">
<strong>Importante:</strong> guarda este correo hasta vincular la app. Este QR es personal: no lo compartas ni lo reenvies.</div>
""")

# Correo 3: codigo para revincular el 2FA (el cliente perdio su Authenticator)
CONTENIDO_CODIGO_REVINCULAR = Template("""
<h1 style="margin:0 0 12px 0;font-size:22px;color:#1e3a8a;">Hola, $nombre</h1>
<p>Recibimos una solicitud para <strong>revincular el autenticador</strong> de tu cuenta de TRIA.
Escribe este codigo en la pagina para continuar:</p>
<div style="text-align:center;margin:24px 0;">
<div style="display:inline-block;background:#eff6ff;border:2px solid #bfdbfe;border-radius:12px;padding:16px 32px;
font-size:36px;font-weight:bold;letter-spacing:10px;color:#1e3a8a;">$codigo</div></div>
<p style="text-align:center;margin:0 0 16px 0;">El codigo vence en <strong>10 minutos</strong>.</p>
<div style="background:#fef3c7;border-radius:8px;padding:14px 16px;font-size:13px;color:#78350f;">
<strong>Seguridad:</strong> si no fuiste tu, ignora este mensaje y cambia tu contrasena. Tu autenticador actual
sigue funcionando hasta que termines la revinculacion.</div>
""")

# Correo 4: aviso de que el 2FA se revinculo
CONTENIDO_AVISO_REVINCULACION = Template("""
<h1 style="margin:0 0 12px 0;font-size:22px;color:#166534;">Autenticador revinculado</h1>
<p>Hola, $nombre. Te avisamos que <strong>se revinculo el 2FA de tu cuenta de TRIA</strong>
con una aplicacion nueva de autenticacion.</p>
<p>Desde ahora solo funcionan los codigos del autenticador nuevo.</p>
<div style="background:#fee2e2;border-radius:8px;padding:14px 16px;font-size:13px;color:#7f1d1d;">
<strong>Si no fuiste tu</strong>, cambia tu contrasena de inmediato y escribe al administrador de TRIA.</div>
""")


def _config():
    remitente = os.getenv("CORREO_REMITENTE", "").strip()
    clave = os.getenv("CORREO_CLAVE_APP", "").replace(" ", "").strip()
    return remitente, clave


def _armar(destino, asunto, texto, contenido, previa, **valores):
    remitente, _ = _config()
    html = MARCO.substitute(
        previa=previa,
        anio=datetime.now().year,
        contenido=contenido.substitute(**valores),
    )
    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = formataddr((NOMBRE_REMITENTE, remitente))  # misma cuenta que inicia sesion
    msg["To"] = destino
    msg["Reply-To"] = remitente
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=remitente.split("@")[-1])
    msg.set_content(texto)                     # version texto plano
    msg.add_alternative(html, subtype="html")  # version HTML
    return msg


def _enviar(msg):
    """Si hay BREVO_SMTP_LOGIN y BREVO_SMTP_CLAVE se envia por Brevo; si no, por Gmail."""
    remitente, clave = _config()
    brevo_login = os.getenv("BREVO_SMTP_LOGIN", "").strip()
    brevo_clave = os.getenv("BREVO_SMTP_CLAVE", "").strip()
    try:
        if brevo_login and brevo_clave:
            with smtplib.SMTP("smtp-relay.brevo.com", 587, timeout=20) as servidor:
                servidor.starttls()
                servidor.login(brevo_login, brevo_clave)
                servidor.send_message(msg)
            return True
        if not remitente or not clave:
            print("Correo no configurado: faltan CORREO_REMITENTE / CORREO_CLAVE_APP")
            return False
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as servidor:
            servidor.login(remitente, clave)
            servidor.send_message(msg)
        return True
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
    msg = _armar(destino, f"{codigo} es tu codigo de verificacion de TRIA", texto,
    CONTENIDO_CODIGO, f"Tu codigo de verificacion es {codigo}",
    nombre=escape(nombre), codigo=codigo)
    return _enviar(msg)


def enviar_qr_autenticador(destino, nombre, qr_base64):
    """Correo con el QR de Microsoft Authenticator (ya no se usa en el flujo actual)."""
    texto = (
        f"Hola {nombre},\n\n"
        "Tu cuenta de TRIA ya esta creada. Para iniciar sesion usaras Microsoft Authenticator: "
        "abre la app, agrega una cuenta y escanea el QR adjunto.\n\n"
        "No compartas este QR con nadie.\n"
    )
    msg = _armar(destino, "Vincula Microsoft Authenticator a tu cuenta TRIA", texto,
    CONTENIDO_QR, "Escanea el QR para poder iniciar sesion.",
    nombre=escape(nombre))
    # QR incrustado (cid): Gmail bloquea imagenes base64 dentro del HTML
    msg.get_payload()[1].add_related(
        base64.b64decode(qr_base64),
        maintype="image", subtype="png", cid="<qr_tria>", filename="qr_tria.png",
    )
    return _enviar(msg)


def enviar_codigo_revinculacion(destino, nombre, codigo):
    """Correo con el codigo de 6 digitos para revincular el 2FA. Devuelve True si salio bien."""
    texto = (
        f"Hola {nombre},\n\n"
        f"Tu codigo para revincular el autenticador de TRIA es: {codigo}\n"
        "Vence en 10 minutos. No lo compartas con nadie.\n\n"
        "Si no fuiste tu, ignora este mensaje.\n"
    )
    msg = _armar(destino, f"{codigo} es tu codigo para revincular el 2FA de TRIA", texto,
    CONTENIDO_CODIGO_REVINCULAR, f"Tu codigo es {codigo}",
    nombre=escape(nombre), codigo=codigo)
    return _enviar(msg)


def enviar_aviso_revinculacion(destino, nombre):
    """Aviso de seguridad: el 2FA de la cuenta se revinculo."""
    texto = (
        f"Hola {nombre},\n\n"
        "Se revinculo el 2FA de tu cuenta de TRIA con una aplicacion nueva.\n"
        "Si no fuiste tu, cambia tu contrasena de inmediato.\n"
    )
    msg = _armar(destino, "Se revinculo el 2FA de tu cuenta TRIA", texto,
    CONTENIDO_AVISO_REVINCULACION, "Se revinculo el autenticador de tu cuenta",
    nombre=escape(nombre))
    return _enviar(msg)