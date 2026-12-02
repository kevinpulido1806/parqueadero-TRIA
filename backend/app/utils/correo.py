#Correo.py: Enviar los correos automaticos
import base64
import os
import smtplib #SMTP esviar correos
from datetime import datetime
from email.message import EmailMessage #Mensajes correo electronico
from email.utils import formataddr, formatdate, make_msgid #EmailMessage: contruir mensaje de correo electronico,formataddr:fecha envio
from html import escape
from string import Template

from dotenv import load_dotenv

load_dotenv()

NOMBRE_REMITENTE = "TRIA Parqueaderos"

# Marco comun de los correos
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

#Mandar codigo al correo electronico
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

#QR para vincular Microsoft Authenticator (solo se usa al iniciar sesion)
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

#Codigo para revincular el 2FA (el cliente perdio su Authenticator)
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

#Factura de la reserva pagada (va al cliente y al administrador del parqueadero)
CONTENIDO_FACTURA = Template("""
<h1 style="margin:0 0 12px 0;font-size:22px;color:#166534;">$titulo</h1>
<p>Hola, $nombre. $intro</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:16px 0;border:1px solid #e2e8f0;border-radius:8px;font-size:14px;">
<tr><td style="padding:8px 12px;color:#64748b;">Factura</td><td align="right" style="padding:8px 12px;"><strong>$numero</strong></td></tr>
<tr><td style="padding:8px 12px;color:#64748b;">Parqueadero</td><td align="right" style="padding:8px 12px;">$parqueadero</td></tr>
<tr><td style="padding:8px 12px;color:#64748b;">Placa</td><td align="right" style="padding:8px 12px;">$placa</td></tr>
<tr><td style="padding:8px 12px;color:#64748b;">Titular</td><td align="right" style="padding:8px 12px;">$titular</td></tr>
<tr><td style="padding:8px 12px;color:#64748b;border-top:1px solid #e2e8f0;">Subtotal</td><td align="right" style="padding:8px 12px;border-top:1px solid #e2e8f0;">$subtotal</td></tr>
<tr><td style="padding:8px 12px;color:#64748b;">IVA ($iva_pct%)</td><td align="right" style="padding:8px 12px;">$iva</td></tr>
<tr><td style="padding:10px 12px;background:#eff6ff;"><strong>Total pagado</strong></td><td align="right" style="padding:10px 12px;background:#eff6ff;"><strong>$total</strong></td></tr>
</table>
<p>Adjuntamos la factura en PDF.</p>
""")

#Credenciales para enviar los correos
def _config():
    remitente = os.getenv("CORREO_REMITENTE", "").strip()
    clave = os.getenv("CORREO_CLAVE_APP", "").replace(" ", "").strip()
    return remitente, clave

#Construir el correo electronico
def _armar(destino, asunto, texto, contenido, previa, **valores):
    remitente, _ = _config()
    #Construir el html
    html = MARCO.substitute(
        previa=previa,
        anio=datetime.now().year,
        contenido=contenido.substitute(**valores),
    )
    msg = EmailMessage()
    msg["Subject"] = asunto #Asunto correo
    msg["From"] = formataddr((NOMBRE_REMITENTE, remitente))  #Quien envia el correo
    msg["To"] = destino #Quien recibe el correo
    msg["Reply-To"] = remitente #Direccion de las respuestas
    msg["Date"] = formatdate(localtime=True) #Fecha envio
    msg["Message-ID"] = make_msgid(domain=remitente.split("@")[-1]) #Identificador del mensaje
    msg.set_content(texto)                     # version texto plano
    msg.add_alternative(html, subtype="html")  # version HTML
    return msg

#Enviar el correo si no hay brevo hacerlo por gmail
def _enviar(msg):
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
        #Enviar por gmail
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

#Enviar codigo a la hora de registrarse en TRIA
def enviar_codigo_verificacion(destino, nombre, codigo):
    texto = (
        f"Hola {nombre},\n\n"
        f"Tu codigo de verificacion de TRIA es: {codigo}\n"
        "Vence en 10 minutos. No lo compartas con nadie.\n\n"
        "Si no fuiste tu, ignora este mensaje.\n"
    )
    #Se arma el correo
    msg = _armar(destino, f"{codigo} es tu codigo de verificacion de TRIA", texto,
    CONTENIDO_CODIGO, f"Tu codigo de verificacion es {codigo}",
    nombre=escape(nombre), codigo=codigo)
    return _enviar(msg)

#Envia el correo con el QR de microsoft authenticator
def enviar_qr_autenticador(destino, nombre, qr_base64):
    texto = (
        f"Hola {nombre},\n\n"
        "Tu cuenta de TRIA ya esta creada. Para iniciar sesion usaras Microsoft Authenticator: "
        "abre la app, agrega una cuenta y escanea el QR adjunto.\n\n"
        "No compartas este QR con nadie.\n"
    )
    #Construir el correo
    msg = _armar(destino, "Vincula Microsoft Authenticator a tu cuenta TRIA", texto,
    CONTENIDO_QR, "Escanea el QR para poder iniciar sesion.",
    nombre=escape(nombre))
    #Adjuntar el QR 
    msg.get_payload()[1].add_related(
        base64.b64decode(qr_base64),
        maintype="image", subtype="png", cid="<qr_tria>", filename="qr_tria.png",
    )
    return _enviar(msg)

#Reevincular 2FA
def enviar_codigo_revinculacion(destino, nombre, codigo):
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

#Aviso se reevinculo la cuenta bien
def enviar_aviso_revinculacion(destino, nombre):
    texto = (
        f"Hola {nombre},\n\n"
        "Se revinculo el 2FA de tu cuenta de TRIA con una aplicacion nueva.\n"
        "Si no fuiste tu, cambia tu contrasena de inmediato.\n"
    )
    msg = _armar(destino, "Se revinculo el 2FA de tu cuenta TRIA", texto,
    CONTENIDO_AVISO_REVINCULACION, "Se revinculo el autenticador de tu cuenta",
    nombre=escape(nombre))
    return _enviar(msg)

#Devuelve en COP
def _cop(valor):
    return "$" + f"{int(valor):,}".replace(",", ".") + " COP"

#Enviar facturas pdf
def enviar_factura_pdf(destino, nombre, numero, parqueadero, placa, titular,
                    subtotal, iva, total, pdf_bytes, iva_pct=19, para_admin=False):
    #Correo para el admin
    if para_admin:
        titulo = "Nueva reserva pagada en tu parqueadero"
        intro = (f"El cliente {titular} pago su reserva en {parqueadero} (placa {placa}). "
                "Aqui tienes la factura.")
        asunto = f"Reserva pagada {numero} - {parqueadero}"
    #Correo cliente
    else:
        titulo = "Pago recibido"
        intro = f"Recibimos tu pago. Tu reserva en {parqueadero} quedo confirmada."
        asunto = f"Tu factura TRIA {numero}"
    #Texto plano
    texto = (
        f"Hola {nombre},\n\n{intro}\n\n"
        f"Factura: {numero}\nParqueadero: {parqueadero}\nPlaca: {placa}\nTitular: {titular}\n"
        f"Subtotal: {_cop(subtotal)}\nIVA ({iva_pct}%): {_cop(iva)}\nTotal pagado: {_cop(total)}\n\n"
        "La factura va adjunta en PDF.\n"
    )
    #Construir correo HTML
    msg = _armar(destino, asunto, texto, CONTENIDO_FACTURA, f"Factura {numero} por {_cop(total)}",
                titulo=escape(titulo), nombre=escape(nombre), intro=escape(intro),
                numero=escape(numero), parqueadero=escape(parqueadero), placa=escape(placa),
                titular=escape(titular), subtotal=_cop(subtotal), iva=_cop(iva),
                total=_cop(total), iva_pct=iva_pct)
    
    #Adjuntar PDF al correo
    msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=f"factura-{numero}.pdf")
    return _enviar(msg)

#Cundo un vehiculo sale del parqueadero, tiempo estacionado y valor a pagar
def enviar_recibo_salida(destino, nombre, numero, parqueadero, placa, minutos,
                        subtotal, iva, total, pdf_bytes, iva_pct=19):
    titulo = "Gracias por usar TRIA"
    #Mensaje personalizado
    intro = f"Tu vehiculo {placa} salio de {parqueadero} despues de {minutos} min. Aqui tienes tu recibo."
    asunto = f"Recibo de salida {numero} - {parqueadero}"
    texto = (
        f"Hola {nombre},\n\n{intro}\n\n"
        f"Recibo: {numero}\nParqueadero: {parqueadero}\nPlaca: {placa}\nMinutos: {minutos}\n"
        f"Subtotal: {_cop(subtotal)}\nIVA ({iva_pct}%): {_cop(iva)}\nTotal: {_cop(total)}\n\n"
        "El recibo va adjunto en PDF.\n"
    )
    #Construir el HTML
    msg = _armar(destino, asunto, texto, CONTENIDO_FACTURA, f"Recibo {numero} por {_cop(total)}",
                titulo=escape(titulo), nombre=escape(nombre), intro=escape(intro),
                numero=escape(numero), parqueadero=escape(parqueadero), placa=escape(placa),
                titular=escape(nombre), subtotal=_cop(subtotal), iva=_cop(iva),
                total=_cop(total), iva_pct=iva_pct)
    msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=f"recibo-{numero}.pdf")
    return _enviar(msg)