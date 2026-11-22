import os
from datetime import datetime, timedelta
from typing import Optional

import mercadopago
from mercadopago.webhook import WebhookSignatureValidator, InvalidWebhookSignatureError
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from psycopg2 import errors as pg_errors

from app.database import obtener_conexion
from app.routers.parqueaderos import ZONA, expirar_sin_pago
from app.utils.config import MINUTOS_PAGO
from app.utils.seguridad import usuario_actual

router_pagos = APIRouter(prefix="/pagos", tags=["Pagos"])


def _sdk():
    token = os.getenv("MP_ACCESS_TOKEN")
    if not token:
        print("Falta MP_ACCESS_TOKEN")
        raise HTTPException(status_code=500, detail="El pago no esta configurado")
    return mercadopago.SDK(token)


def registrar_pago_aprobado(cursor, pago):
    """Deja la reserva pagada a partir de un pago APROBADO de Mercado Pago.
    Es idempotente. No hace commit. Devuelve True si el pago quedo registrado."""
    try:
        id_reserva = int(pago.get("external_reference"))
    except (TypeError, ValueError):
        return False
    id_mp = str(pago.get("id"))
    monto = pago.get("transaction_amount")

    cursor.execute(
        "SELECT estado, costo_estimado FROM public.reservas WHERE id_reserva = %s FOR UPDATE",
        (id_reserva,),
    )
    fila = cursor.fetchone()
    if not fila:
        print(f"Pago {id_mp} aprobado pero la reserva {id_reserva} no existe")
        return False
    estado, costo = fila
    if costo is None or monto is None or abs(float(costo) - float(monto)) > 0.01:
        print(f"Pago {id_mp} aprobado pero el monto ({monto}) no coincide con la reserva {id_reserva} ({costo})")
        return False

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

    cursor.execute(
        """
        INSERT INTO public.pagos
        (id_usuario, id_reserva, valor, metodo_pago, estado_pago, id_mp, origen, id_parqueadero)
        SELECT r.id_usuario, r.id_reserva, %s, %s, 'aprobado', %s, 'reserva', e.id_parqueadero
        FROM public.reservas r
        JOIN public.espacio e ON e.id_espacio = r.id_espacio
        WHERE r.id_reserva = %s
        AND NOT EXISTS (SELECT 1 FROM public.pagos WHERE id_mp = %s)
        """,
        (monto, pago.get("payment_method_id") or "mercadopago", id_mp, id_reserva, id_mp),
    )
    return True


def _procesar_pago(pago):
    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="Sin conexion a la base de datos")
    cursor = conexion.cursor()
    try:
        registrado = registrar_pago_aprobado(cursor, pago)
        conexion.commit()
        return registrado
    except Exception as error:
        conexion.rollback()
        print("Error al confirmar el pago:", error)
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

    frontend = os.getenv("FRONTEND_URL", "").rstrip("/")
    backend = os.getenv("BACKEND_URL", "").rstrip("/")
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

    resp = _sdk().preference().create(preferencia)
    if resp.get("status") not in (200, 201):
        print("Error Mercado Pago al crear preferencia:", resp)
        raise HTTPException(status_code=502, detail="No se pudo iniciar el pago")

    return {"init_point": resp["response"]["init_point"]}


@router_pagos.post("/webhook")
def webhook(request: Request):
    params = request.query_params
    # Mercado Pago avisa de dos formas: webhook (type=payment&data.id=...) e IPN (topic=payment&id=...)
    if (params.get("type") or params.get("topic")) != "payment":
        return {"ok": True}
    id_pago = params.get("data.id") or params.get("id")
    if not id_pago:
        return {"ok": True}

    # El pago nunca se toma del aviso: siempre se consulta a Mercado Pago con nuestro token
    firma = request.headers.get("x-signature")
    secreto = os.getenv("MP_WEBHOOK_SECRET")
    if firma and secreto:
        try:
            WebhookSignatureValidator.validate(
                firma, request.headers.get("x-request-id"), id_pago, secreto,
            )
        except InvalidWebhookSignatureError as error:
            print("Webhook con firma invalida:", error.reason.value,
                  "(revisa que MP_WEBHOOK_SECRET sea la clave secreta del mismo modo, prueba o produccion)")
            raise HTTPException(status_code=401, detail="Firma invalida")
    elif firma and not secreto:
        print("Falta MP_WEBHOOK_SECRET: se acepta el aviso pero no se valida la firma")

    resp = _sdk().payment().get(id_pago)
    if resp.get("status") != 200:
        return {"ok": True}
    pago = resp["response"]
    if pago.get("status") != "approved":
        return {"ok": True}

    _procesar_pago(pago)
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
        print("Error al consultar Mercado Pago:", error)
        raise HTTPException(status_code=502, detail="No se pudo consultar Mercado Pago, intenta de nuevo")

    candidatos = [p for p in candidatos if str(p.get("external_reference")) == str(id_reserva)]
    for pago in candidatos:
        if pago.get("status") == "approved":
            return {"pagada": _procesar_pago(pago), "estado_mp": "approved"}
    return {"pagada": False, "estado_mp": candidatos[0].get("status") if candidatos else None}