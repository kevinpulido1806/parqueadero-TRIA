import os
from datetime import datetime, timedelta
from typing import Optional

import mercadopago
from mercadopago.webhook import WebhookSignatureValidator, InvalidWebhookSignatureError
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from psycopg2 import errors as pg_errors

from app.database import obtener_conexion
from app.routers.parqueaderos import ZONA, expirar_sin_pago
from app.utils.config import MINUTOS_PAGO
from app.utils.seguridad import usuario_actual
from app.utils.suscripciones import ahora_utc

router_pagos = APIRouter(prefix="/pagos", tags=["Pagos"])


def _sdk():
    token = os.getenv("MP_ACCESS_TOKEN", "").strip()
    if not token:
        print("Falta MP_ACCESS_TOKEN")
        raise HTTPException(status_code=500, detail="El pago no esta configurado")
    return mercadopago.SDK(token)


def registrar_pago_aprobado(cursor, pago):
    """Deja la reserva pagada a partir de un pago APROBADO de Mercado Pago.
    Es idempotente. No hace commit.
    Devuelve (True, None) si el pago quedo registrado o (False, motivo) si no."""
    try:
        id_reserva = int(pago.get("external_reference"))
    except (TypeError, ValueError):
        print(f"Pago {pago.get('id')} aprobado sin external_reference valido: {pago.get('external_reference')!r}")
        return False, "El pago no trae el codigo de la reserva"
    id_mp = str(pago.get("id"))
    monto = pago.get("transaction_amount")

    cursor.execute(
        "SELECT estado, costo_estimado FROM public.reservas WHERE id_reserva = %s FOR UPDATE",
        (id_reserva,),
    )
    fila = cursor.fetchone()
    if not fila:
        print(f"Pago {id_mp} aprobado pero la reserva {id_reserva} no existe")
        return False, "La reserva de este pago no existe"
    estado, costo = fila
    if costo is None or monto is None or abs(float(costo) - float(monto)) > 0.01:
        print(f"Pago {id_mp} aprobado pero el monto ({monto}) no coincide con la reserva {id_reserva} ({costo})")
        return False, "El monto pagado no coincide con el valor de la reserva"

    if estado == "sin_confirmar":
        cursor.execute(
            "UPDATE public.reservas SET estado = 'confirmada' WHERE id_reserva = %s",
            (id_reserva,),
        )
    elif estado == "cancelada":
        # Pago tardio: se intenta reactivar; si el cupo ya lo tomaron, el pago igual queda registrado
        cursor.execute("SAVEPOINT reactivar")
        try:
            cursor.execute(
                "UPDATE public.reservas SET estado = 'confirmada' WHERE id_reserva = %s AND estado = 'cancelada'",
                (id_reserva,),
            )
            cursor.execute("RELEASE SAVEPOINT reactivar")
        except pg_errors.ExclusionViolation:
            cursor.execute("ROLLBACK TO SAVEPOINT reactivar")
            print(f"ATENCION: el pago {id_mp} llego tarde y el cupo de la reserva {id_reserva} ya fue ocupado. "
                  "Hay que devolverle el dinero al cliente desde Mercado Pago")

    # La fecha de pago se manda SIEMPRE (UTC, como el resto del sistema): asi no depende de que
    # la columna tenga un valor por defecto, y los reportes/facturas la muestran bien.
    cursor.execute(
        """
        INSERT INTO public.pagos
        (id_usuario, id_reserva, valor, metodo_pago, estado_pago, id_mp, origen, id_parqueadero, fecha_pago)
        SELECT r.id_usuario, r.id_reserva, %s, %s, 'aprobado', %s, 'reserva', e.id_parqueadero, %s
        FROM public.reservas r
        JOIN public.espacio e ON e.id_espacio = r.id_espacio
        WHERE r.id_reserva = %s
        AND NOT EXISTS (SELECT 1 FROM public.pagos WHERE id_mp = %s)
        """,
        (monto, pago.get("payment_method_id") or "mercadopago", id_mp, ahora_utc(), id_reserva, id_mp),
    )
    return True, None


def _procesar_pago(pago):
    """Registra el pago en su propia transaccion. Devuelve (registrado, motivo)."""
    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="Sin conexion a la base de datos")
    cursor = conexion.cursor()
    try:
        resultado = registrar_pago_aprobado(cursor, pago)
        conexion.commit()
        return resultado
    except Exception as error:
        conexion.rollback()
        # El detalle real queda en el log del servidor (journalctl / CloudWatch)
        print(f"Error al confirmar el pago {pago.get('id')} (reserva {pago.get('external_reference')}):", repr(error))
        raise HTTPException(status_code=500, detail="Error al registrar el pago")
    finally:
        cursor.close()
        conexion.close()


@router_pagos.post("/reservas/{id_reserva}/crear")
def crear_pago(id_reserva: int, usuario=Depends(usuario_actual)):
    try:
        id_usuario = int(usuario["id_usuario"])
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Sesion no valida, inicia sesion de nuevo")

    frontend = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    backend = os.getenv("BACKEND_URL", "").strip().rstrip("/")
    if not frontend or not backend:
        print("Faltan FRONTEND_URL / BACKEND_URL")
        raise HTTPException(status_code=500, detail="El pago no esta configurado")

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
    if fila[1] != "sin_confirmar":
        raise HTTPException(
            status_code=400,
            detail="Esta reserva ya no esta pendiente de pago (si tardaste mas de "
                f"{MINUTOS_PAGO} minutos, haz una reserva nueva)",
        )
    if not fila[2] or fila[2] <= 0:
        raise HTTPException(status_code=400, detail="La reserva no tiene un valor a pagar")

    preferencia = {
        "items": [{
            "id": str(id_reserva),
            "title": f"Reserva en {fila[3]}",
            "quantity": 1,
            "unit_price": float(fila[2]),
            "currency_id": "COP",
        }],
        "external_reference": str(id_reserva),
        "back_urls": {
            "success": f"{frontend}/pago/resultado",
            "failure": f"{frontend}/pago/resultado",
            "pending": f"{frontend}/pago/resultado",
        },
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

    return {"init_point": enlace}


def _atender_aviso(id_pago, firma, id_peticion):
    """Confirma un pago a partir de un aviso (webhook/IPN). Corre en un hilo aparte."""
    secreto = os.getenv("MP_WEBHOOK_SECRET", "").strip()
    exigir = os.getenv("MP_EXIGIR_FIRMA", "false").strip().lower() in ("1", "true", "si")

    # El pago NUNCA se toma del aviso: siempre se consulta a Mercado Pago con nuestro token y solo
    # se acepta si esta aprobado y el monto coincide con la reserva. Por eso una firma que no
    # coincide (secreto de otro modo, prueba o produccion) se registra en el log pero no impide
    # confirmar el pago. Si quieres rechazar esos avisos, pon MP_EXIGIR_FIRMA=true.
    if firma and secreto:
        try:
            WebhookSignatureValidator.validate(firma, id_peticion, id_pago, secreto)
        except InvalidWebhookSignatureError as error:
            print("Webhook con firma invalida:", error.reason.value,
                "(revisa que MP_WEBHOOK_SECRET sea la clave secreta del mismo modo, prueba o produccion)")
            if exigir:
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
        print(f"Webhook: pago {id_pago} confirmado (reserva {pago.get('external_reference')})")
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
                usuario=Depends(usuario_actual)):
    """Confirma el pago consultando directo a Mercado Pago. Respaldo del webhook."""
    try:
        id_usuario = int(usuario["id_usuario"])
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Sesion no valida, inicia sesion de nuevo")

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

    try:
        sdk = _sdk()
        candidatos = []
        if payment_id:
            resp = sdk.payment().get(payment_id)
            if resp.get("status") == 200:
                candidatos.append(resp["response"])
        resp = sdk.payment().search(filters={
            "external_reference": str(id_reserva),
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

    candidatos = [p for p in candidatos if str(p.get("external_reference")) == str(id_reserva)]
    for pago in candidatos:
        if pago.get("status") == "approved":
            registrado, motivo = _procesar_pago(pago)
            return {"pagada": registrado, "estado_mp": "approved", "motivo": motivo}
    estado_mp = candidatos[0].get("status") if candidatos else None
    motivo = None
    if estado_mp is None:
        motivo = "Mercado Pago todavia no muestra ningun pago para esta reserva"
    elif estado_mp in ("rejected", "cancelled"):
        motivo = "Mercado Pago rechazo o cancelo el pago"
    return {"pagada": False, "estado_mp": estado_mp, "motivo": motivo}