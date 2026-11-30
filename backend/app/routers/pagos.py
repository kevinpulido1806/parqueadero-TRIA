#pagos.py: Mercado Pago Checkout Pro (reserva de $2.000 + IVA y suscripcion de administradores) y webhook
import os
import threading
import time
from datetime import datetime, timedelta
from typing import Optional

import mercadopago
from mercadopago.webhook import WebhookSignatureValidator, InvalidWebhookSignatureError
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from psycopg2 import errors as pg_errors

from app.database import obtener_conexion
from app.routers.facturas import buscar_factura, construir_pdf, desglose_de_fila
from app.routers.parqueaderos import ZONA, expirar_sin_pago
from app.utils import esquema
from app.utils.config import (
    ESTADOS_TERMINADAS_SIN_PAGO, IVA_PORCENTAJE, MINUTOS_PAGO, subtotal_desde_total,
)
from app.utils.correo import enviar_factura_pdf
from app.utils.seguridad import solo_cliente
from app.utils.suscripciones import ahora_utc, registrar_pago_suscripcion, ya_registrado

router_pagos = APIRouter(prefix="/pagos", tags=["Pagos"])

# Las suscripciones de administradores usan external_reference = "SUSC-{id_admin}-{total}-{marca}"
PREFIJO_SUSCRIPCION = "SUSC-"


def _sdk():
    token = os.getenv("MP_ACCESS_TOKEN", "").strip()
    if not token:
        print("Falta MP_ACCESS_TOKEN")
        raise HTTPException(status_code=500, detail="El pago no esta configurado")
    return mercadopago.SDK(token)


def _es_suscripcion(pago):
    return str(pago.get("external_reference") or "").startswith(PREFIJO_SUSCRIPCION)


# ------------------------------------------------------------------ suscripciones

def referencia_suscripcion(id_admin, total):
    return f"{PREFIJO_SUSCRIPCION}{id_admin}-{int(total)}-{int(time.time())}"


def _leer_referencia_suscripcion(referencia):
    """'SUSC-7-59500-1700000000' -> (7, 59500) o None"""
    try:
        _, id_admin, total, _ = str(referencia).split("-")
        return int(id_admin), int(total)
    except (TypeError, ValueError):
        return None


def registrar_suscripcion_aprobada(cursor, pago):
    """Pago APROBADO de la mensualidad de un administrador (base + IVA). Idempotente. No hace commit."""
    id_mp = str(pago.get("id"))
    datos = _leer_referencia_suscripcion(pago.get("external_reference"))
    if not datos:
        return False, "El pago no trae una referencia de suscripcion valida", False
    id_admin, total_esperado = datos
    monto = pago.get("transaction_amount")
    if monto is None or abs(float(monto) - float(total_esperado)) > 0.01:
        print(f"Pago {id_mp} de suscripcion con monto {monto} distinto al esperado {total_esperado}")
        return False, "El monto pagado no coincide con la mensualidad", False

    cursor.execute(
        "SELECT 1 FROM public.usuarios WHERE id_usuario = %s AND lower(rol) = 'administrador' FOR UPDATE",
        (id_admin,),
    )
    if not cursor.fetchone():
        return False, "El administrador de este pago no existe", False
    if ya_registrado(cursor, id_mp):
        return True, None, False

    subtotal, _, _ = subtotal_desde_total(total_esperado)
    registrar_pago_suscripcion(cursor, id_admin, subtotal, pago.get("payment_method_id") or "mercadopago", id_mp)
    return True, None, True


# ------------------------------------------------------------------ reservas

def registrar_pago_aprobado(cursor, pago):
    """Deja la reserva pagada a partir de un pago APROBADO de Mercado Pago.
    Es idempotente. No hace commit.
    Devuelve (True, None, es_nuevo) si el pago quedo registrado (es_nuevo = primera vez, para mandar
    la factura una sola vez) o (False, motivo, False) si no."""
    if _es_suscripcion(pago):
        return registrar_suscripcion_aprobada(cursor, pago)
    try:
        id_reserva = int(pago.get("external_reference"))
    except (TypeError, ValueError):
        print(f"Pago {pago.get('id')} aprobado sin external_reference valido: {pago.get('external_reference')!r}")
        return False, "El pago no trae el codigo de la reserva", False
    id_mp = str(pago.get("id"))
    monto = pago.get("transaction_amount")

    cursor.execute(
        "SELECT estado, costo_estimado FROM public.reservas WHERE id_reserva = %s FOR UPDATE",
        (id_reserva,),
    )
    fila = cursor.fetchone()
    if not fila:
        print(f"Pago {id_mp} aprobado pero la reserva {id_reserva} no existe")
        return False, "La reserva de este pago no existe", False
    estado, costo = fila
    if costo is None or monto is None or abs(float(costo) - float(monto)) > 0.01:
        print(f"Pago {id_mp} aprobado pero el monto ({monto}) no coincide con la reserva {id_reserva} ({costo})")
        return False, "El monto pagado no coincide con el valor de la reserva", False

    if estado == "sin_confirmar":
        cursor.execute(
            "UPDATE public.reservas SET estado = 'confirmada' WHERE id_reserva = %s",
            (id_reserva,),
        )
    elif estado in ESTADOS_TERMINADAS_SIN_PAGO:
        # Pago tardio (reserva vencida): se intenta reactivar; si el cupo ya lo tomaron, el pago igual queda registrado
        cursor.execute("SAVEPOINT reactivar")
        try:
            cursor.execute(
                "UPDATE public.reservas SET estado = 'confirmada' WHERE id_reserva = %s AND estado IN %s",
                (id_reserva, ESTADOS_TERMINADAS_SIN_PAGO),
            )
            cursor.execute("RELEASE SAVEPOINT reactivar")
        except pg_errors.ExclusionViolation:
            cursor.execute("ROLLBACK TO SAVEPOINT reactivar")
            print(f"ATENCION: el pago {id_mp} llego tarde y el cupo de la reserva {id_reserva} ya fue ocupado. "
                "Hay que devolverle el dinero al cliente desde Mercado Pago")

    # La fecha de pago se manda SIEMPRE (UTC, como el resto del sistema).
    # Se guarda el desglose: subtotal ($2.000) + IVA 19% ($380) = valor ($2.380)
    subtotal, iva, total = subtotal_desde_total(monto)
    metodo = pago.get("payment_method_id") or "mercadopago"
    if esquema.COLUMNAS["pagos_iva"]:
        cursor.execute(
            """
            INSERT INTO public.pagos
            (id_usuario, id_reserva, valor, subtotal, iva, metodo_pago, estado_pago, id_mp, origen,
            id_parqueadero, fecha_pago)
            SELECT r.id_usuario, r.id_reserva, %s, %s, %s, %s, 'aprobado', %s, 'reserva', e.id_parqueadero, %s
            FROM public.reservas r
            JOIN public.espacio e ON e.id_espacio = r.id_espacio
            WHERE r.id_reserva = %s
            AND NOT EXISTS (SELECT 1 FROM public.pagos WHERE id_mp = %s)
            RETURNING id_pago
            """,
            (total, subtotal, iva, metodo, id_mp, ahora_utc(), id_reserva, id_mp),
        )
    else:
        # La base aun no tiene subtotal/iva (falta correr docs/migracion_iva_ia.sql)
        cursor.execute(
            """
            INSERT INTO public.pagos
            (id_usuario, id_reserva, valor, metodo_pago, estado_pago, id_mp, origen, id_parqueadero, fecha_pago)
            SELECT r.id_usuario, r.id_reserva, %s, %s, 'aprobado', %s, 'reserva', e.id_parqueadero, %s
            FROM public.reservas r
            JOIN public.espacio e ON e.id_espacio = r.id_espacio
            WHERE r.id_reserva = %s
            AND NOT EXISTS (SELECT 1 FROM public.pagos WHERE id_mp = %s)
            RETURNING id_pago
            """,
            (total, metodo, id_mp, ahora_utc(), id_reserva, id_mp),
        )
    # Solo hay fila nueva la primera vez que se registra el pago: asi el correo se manda una sola vez
    return True, None, bool(cursor.fetchone())


def _procesar_pago(pago):
    """Registra el pago en su propia transaccion. Devuelve (registrado, motivo)."""
    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="Sin conexion a la base de datos")
    cursor = conexion.cursor()
    id_reserva_nueva = None
    try:
        registrado, motivo, es_nuevo = registrar_pago_aprobado(cursor, pago)
        conexion.commit()
        if es_nuevo and not _es_suscripcion(pago):
            id_reserva_nueva = int(pago.get("external_reference"))
        return registrado, motivo
    except Exception as error:
        conexion.rollback()
        # El detalle real queda en el log del servidor (journalctl / CloudWatch)
        print(f"Error al confirmar el pago {pago.get('id')} (ref {pago.get('external_reference')}):", repr(error))
        if "subtotal" in str(error) or "iva" in str(error):
            print("-> Falta correr docs/migracion_iva_ia.sql en Supabase")
        raise HTTPException(status_code=500, detail="Error al registrar el pago")
    finally:
        cursor.close()
        conexion.close()
        if id_reserva_nueva:
            # Despues del commit y en un hilo aparte: el SMTP no hace esperar a Mercado Pago ni al cliente
            threading.Thread(target=enviar_facturas_reserva, args=(id_reserva_nueva,), daemon=True).start()


def enviar_facturas_reserva(id_reserva, solo_cliente_destino=False):
    """Manda la factura PDF (Subtotal, IVA 19%, Total) al cliente y al administrador dueno del parqueadero.
    Devuelve (envio_cliente, envio_admin). Nunca lanza: un fallo de correo no debe tumbar el pago."""
    conexion = obtener_conexion()
    if conexion is None:
        print(f"Factura reserva {id_reserva}: sin conexion a la base de datos, no se envio el correo")
        return False, False
    cursor = conexion.cursor()
    try:
        f = buscar_factura(cursor, id_reserva)
    except Exception as error:
        print(f"Factura reserva {id_reserva}: no se pudo leer el pago:", repr(error))
        return False, False
    finally:
        cursor.close()
        conexion.close()
    if not f:
        print(f"Factura reserva {id_reserva}: no hay pago aprobado, no se envia correo")
        return False, False

    try:
        numero, contenido = construir_pdf(f)
        subtotal, iva, total = desglose_de_fila(f)
        titular, parqueadero, placa = f[13], f[11], f[5]
        al_cliente = enviar_factura_pdf(
            f[14], titular, numero, parqueadero, placa, titular,
            subtotal, iva, total, contenido, iva_pct=IVA_PORCENTAJE,
        )
        al_admin = False
        if solo_cliente_destino:
            return al_cliente, al_admin
        if f[18]:
            al_admin = enviar_factura_pdf(
                f[18], f[19] or "Administrador", numero, parqueadero, placa, titular,
                subtotal, iva, total, contenido, iva_pct=IVA_PORCENTAJE, para_admin=True,
            )
        else:
            print(f"Factura {numero}: el parqueadero no tiene un administrador con correo")
        print(f"Factura {numero}: correo al cliente={'ok' if al_cliente else 'FALLO'}, "
            f"al admin={'ok' if al_admin else 'FALLO'}")
        return al_cliente, al_admin
    except Exception as error:
        print(f"Factura reserva {id_reserva}: error al enviar los correos:", repr(error))
        return False, False


# ------------------------------------------------------------------ Checkout Pro

def _urls():
    frontend = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    backend = os.getenv("BACKEND_URL", "").strip().rstrip("/")
    if not frontend or not backend:
        print("Faltan FRONTEND_URL / BACKEND_URL")
        raise HTTPException(status_code=500, detail="El pago no esta configurado")
    return frontend, backend


def crear_preferencia(titulo, monto, referencia, ruta_retorno, id_item):
    """Crea la preferencia de Checkout Pro y devuelve el link (init_point).
    El frontend lo abre en una PESTAÑA NUEVA (_blank) para no sacar al usuario de TRIA."""
    frontend, backend = _urls()
    retorno = f"{frontend}{ruta_retorno}"
    preferencia = {
        "items": [{
            "id": str(id_item),
            "title": titulo,
            "quantity": 1,
            "unit_price": float(monto),   # monto CON IVA (subtotal + 19%)
            "currency_id": "COP",
        }],
        "external_reference": str(referencia),
        "back_urls": {"success": retorno, "failure": retorno, "pending": retorno},
        "auto_return": "approved",
        "notification_url": f"{backend}/pagos/webhook",
        "expires": True,
        "expiration_date_to": (datetime.now(ZONA) + timedelta(minutes=MINUTOS_PAGO))
        .strftime("%Y-%m-%dT%H:%M:%S.000-05:00"),
    }

    try:
        resp = _sdk().preference().create(preferencia)
    except HTTPException:
        raise
    except Exception as error:
        print("No se pudo hablar con Mercado Pago al crear la preferencia:", repr(error))
        raise HTTPException(status_code=502, detail="No se pudo conectar con Mercado Pago, intenta de nuevo")

    if resp.get("status") not in (200, 201):
        print("Error Mercado Pago al crear preferencia:", resp)
        raise HTTPException(status_code=502, detail="No se pudo iniciar el pago")

    datos = resp.get("response") or {}
    # Con credenciales de prueba clasicas (TEST-...) el link de prueba es sandbox_init_point
    es_prueba_clasica = os.getenv("MP_ACCESS_TOKEN", "").strip().startswith("TEST-")
    enlace = (datos.get("sandbox_init_point") if es_prueba_clasica else None) or datos.get("init_point")
    if not enlace:
        print("Mercado Pago no devolvio el link de pago:", resp)
        raise HTTPException(status_code=502, detail="No se pudo iniciar el pago")
    return enlace


def buscar_pagos_mp(referencia, payment_id=None):
    """Pagos de Mercado Pago con esa external_reference (y el payment_id si viene)."""
    try:
        sdk = _sdk()
        candidatos = []
        if payment_id:
            resp = sdk.payment().get(payment_id)
            if resp.get("status") == 200:
                candidatos.append(resp["response"])
        resp = sdk.payment().search(filters={
            "external_reference": str(referencia),
            "sort": "date_created",
            "criteria": "desc",
            "limit": 10,
        })
        if resp.get("status") == 200:
            candidatos.extend(resp["response"].get("results", []))
    except HTTPException:
        raise
    except Exception as error:
        print("Error al consultar Mercado Pago:", repr(error))
        raise HTTPException(status_code=502, detail="No se pudo consultar Mercado Pago, intenta de nuevo")
    return [p for p in candidatos if str(p.get("external_reference")) == str(referencia)]


def resultado_busqueda(candidatos):
    """Registra el primer pago aprobado. Devuelve el dict de respuesta para el frontend."""
    for pago in candidatos:
        if pago.get("status") == "approved":
            registrado, motivo = _procesar_pago(pago)
            return {"pagada": registrado, "estado_mp": "approved", "motivo": motivo}
    estado_mp = candidatos[0].get("status") if candidatos else None
    motivo = None
    if estado_mp is None:
        motivo = "Mercado Pago todavia no muestra ningun pago"
    elif estado_mp in ("rejected", "cancelled"):
        motivo = "Mercado Pago rechazo o cancelo el pago"
    return {"pagada": False, "estado_mp": estado_mp, "motivo": motivo}


@router_pagos.post("/reservas/{id_reserva}/crear")
def crear_pago(id_reserva: int, usuario=Depends(solo_cliente)):
    id_usuario = usuario["id_usuario"]

    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
    cursor = conexion.cursor()
    try:
        expirar_sin_pago(cursor)
        conexion.commit()
        cursor.execute(
            """
            SELECT r.id_usuario, r.estado, r.costo_estimado, p.nombre
            FROM public.reservas r
            JOIN public.espacio e ON e.id_espacio = r.id_espacio
            JOIN public.parqueaderos p ON p.id_parqueadero = e.id_parqueadero
            WHERE r.id_reserva = %s
            """,
            (id_reserva,),
        )
        fila = cursor.fetchone()
    finally:
        cursor.close()
        conexion.close()

    if not fila:
        raise HTTPException(status_code=404, detail="La reserva no existe")
    if fila[0] != id_usuario:
        raise HTTPException(status_code=403, detail="Esta reserva no es tuya")
    if fila[1] in ESTADOS_TERMINADAS_SIN_PAGO:
        raise HTTPException(
            status_code=400,
            detail=f"Tu reserva se venció porque no se pagó a tiempo ({MINUTOS_PAGO} minutos). "
                "Haz una reserva nueva",
        )
    if fila[1] != "sin_confirmar":
        raise HTTPException(status_code=400, detail="Esta reserva ya está pagada")
    if not fila[2] or fila[2] <= 0:
        raise HTTPException(status_code=400, detail="La reserva no tiene un valor a pagar")

    # costo_estimado ya es el total con IVA ($2.380)
    subtotal, iva, total = subtotal_desde_total(fila[2])
    enlace = crear_preferencia(
        f"Reserva en {fila[3]} (incluye IVA {IVA_PORCENTAJE}%)", total, id_reserva, "/pago/resultado", id_reserva,
    )
    return {"init_point": enlace, "subtotal": subtotal, "iva": iva, "total": total}


# ------------------------------------------------------------------ webhook

def _atender_aviso(id_pago, firma, id_peticion):
    """Confirma un pago a partir de un aviso (webhook/IPN). Corre en un hilo aparte."""
    secreto = os.getenv("MP_WEBHOOK_SECRET", "").strip()
    exigir = os.getenv("MP_EXIGIR_FIRMA", "false").strip().lower() in ("1", "true", "si")

    # El pago NUNCA se toma del aviso: siempre se consulta a Mercado Pago con nuestro token y solo
    # se acepta si esta aprobado y el monto coincide. Con MP_EXIGIR_FIRMA=true se rechazan los avisos
    # con firma invalida (recomendado en main).
    if firma and secreto:
        try:
            WebhookSignatureValidator.validate(firma, id_peticion, id_pago, secreto)
        except InvalidWebhookSignatureError as error:
            print("Webhook con firma invalida:", error.reason.value,
                "(revisa que MP_WEBHOOK_SECRET sea la clave secreta del mismo modo, prueba o produccion)")
            if exigir:
                raise HTTPException(status_code=401, detail="Firma invalida")
    elif exigir:
        print("Webhook rechazado: no trae firma o falta MP_WEBHOOK_SECRET")
        raise HTTPException(status_code=401, detail="Firma invalida")
    elif firma and not secreto:
        print("Falta MP_WEBHOOK_SECRET: se acepta el aviso pero no se valida la firma")

    try:
        resp = _sdk().payment().get(id_pago)
    except HTTPException:
        raise
    except Exception as error:
        print(f"Webhook: no se pudo consultar el pago {id_pago} en Mercado Pago:", repr(error))
        # 500 -> Mercado Pago vuelve a intentar el aviso mas tarde
        raise HTTPException(status_code=500, detail="No se pudo consultar el pago")

    if resp.get("status") != 200:
        print(f"Webhook: Mercado Pago respondio {resp.get('status')} al consultar el pago {id_pago}: {resp.get('response')}")
        return
    pago = resp["response"]
    if pago.get("status") != "approved":
        print(f"Webhook: el pago {id_pago} esta en estado {pago.get('status')}, no se confirma todavia")
        return

    registrado, motivo = _procesar_pago(pago)
    if registrado:
        print(f"Webhook: pago {id_pago} confirmado (ref {pago.get('external_reference')})")
    else:
        print(f"Webhook: el pago {id_pago} NO se pudo registrar: {motivo}")


@router_pagos.post("/webhook")
async def webhook(request: Request):
    params = request.query_params

    # Mercado Pago avisa de dos formas: webhook (type=payment&data.id=...) e IPN (topic=payment&id=...).
    # Si el proxy/CloudFront no reenvia la cadena de consulta, el mismo dato viene en el cuerpo JSON.
    try:
        cuerpo = await request.json()
    except Exception:
        cuerpo = {}
    if not isinstance(cuerpo, dict):
        cuerpo = {}
    datos_cuerpo = cuerpo.get("data") if isinstance(cuerpo.get("data"), dict) else {}

    tipo = params.get("type") or params.get("topic") or cuerpo.get("type") or cuerpo.get("topic")
    if tipo != "payment":
        return {"ok": True}
    id_pago = params.get("data.id") or params.get("id") or datos_cuerpo.get("id") or cuerpo.get("id")
    if not id_pago:
        print("Webhook de pago sin id (revisa que CloudFront reenvie la cadena de consulta):", dict(params))
        return {"ok": True}

    await run_in_threadpool(
        _atender_aviso, str(id_pago), request.headers.get("x-signature"), request.headers.get("x-request-id"),
    )
    return {"ok": True}


@router_pagos.post("/reservas/{id_reserva}/verificar")
def verificar_pago(id_reserva: int, payment_id: Optional[str] = Query(default=None),
                usuario=Depends(solo_cliente)):
    """Confirma el pago consultando directo a Mercado Pago. Respaldo del webhook."""
    id_usuario = usuario["id_usuario"]

    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="No se pudo conectar con la base de datos")
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT r.id_usuario, r.estado,
                EXISTS (
                    SELECT 1 FROM public.pagos pg
                    WHERE pg.id_reserva = r.id_reserva AND pg.estado_pago = 'aprobado'
                    AND COALESCE(pg.origen, 'reserva') = 'reserva'
                )
            FROM public.reservas r WHERE r.id_reserva = %s
            """,
            (id_reserva,),
        )
        fila = cursor.fetchone()
    finally:
        cursor.close()
        conexion.close()

    if not fila:
        raise HTTPException(status_code=404, detail="La reserva no existe")
    if fila[0] != id_usuario:
        raise HTTPException(status_code=403, detail="Esta reserva no es tuya")
    if fila[2]:
        return {"pagada": True, "estado": fila[1]}

    return resultado_busqueda(buscar_pagos_mp(id_reserva, payment_id))