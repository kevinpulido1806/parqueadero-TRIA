import os

import mercadopago
from mercadopago.webhook import WebhookSignatureValidator, InvalidWebhookSignatureError
from fastapi import APIRouter, Depends, HTTPException, Request

from app.database import obtener_conexion
from app.utils.seguridad import usuario_actual

router_pagos = APIRouter(prefix="/pagos", tags=["Pagos"])


def _sdk():
    token = os.getenv("MP_ACCESS_TOKEN")
    if not token:
        print("Falta MP_ACCESS_TOKEN")
        raise HTTPException(status_code=500, detail="El pago no esta configurado")
    return mercadopago.SDK(token)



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
        raise HTTPException(status_code=400, detail="Esta reserva no esta pendiente de pago")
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
    }

    resp = _sdk().preference().create(preferencia)
    if resp.get("status") not in (200, 201):
        print("Error Mercado Pago al crear preferencia:", resp)
        raise HTTPException(status_code=502, detail="No se pudo iniciar el pago")

    return {"init_point": resp["response"]["init_point"]}



@router_pagos.post("/webhook")
def webhook(request: Request):
    params = request.query_params
    if params.get("type") != "payment":
        return {"ok": True}

    id_pago = params.get("data.id")
    secreto = os.getenv("MP_WEBHOOK_SECRET")
    if not secreto:
        print("Falta MP_WEBHOOK_SECRET")
        raise HTTPException(status_code=500, detail="Webhook no configurado")

    try:
        WebhookSignatureValidator.validate(
            request.headers.get("x-signature"),
            request.headers.get("x-request-id"),
            id_pago,
            secreto,
        )
    except InvalidWebhookSignatureError:
        raise HTTPException(status_code=401, detail="Firma invalida")


    resp = _sdk().payment().get(id_pago)
    if resp.get("status") != 200:
        return {"ok": True}
    pago = resp["response"]
    if pago.get("status") != "approved":
        return {"ok": True}

    try:
        id_reserva = int(pago.get("external_reference"))
    except (TypeError, ValueError):
        return {"ok": True}

    conexion = obtener_conexion()
    if conexion is None:
        raise HTTPException(status_code=500, detail="Sin conexion a la base de datos")
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            UPDATE public.reservas SET estado = 'confirmada'
            WHERE id_reserva = %s AND estado = 'sin_confirmar'
            AND costo_estimado = %s
            """,
            (id_reserva, pago["transaction_amount"]),
        )
        if cursor.rowcount == 0:
            print(f"Pago {id_pago} aprobado pero la reserva {id_reserva} no se actualizo "
            "(ya estaba confirmada o el monto no coincide)")
        # Registro del pago (alimenta historial, facturas y metricas). Idempotente por id_mp.
        cursor.execute(
            """
            INSERT INTO public.pagos
            (id_usuario, id_reserva, valor, metodo_pago, estado_pago, id_mp)
            SELECT r.id_usuario, r.id_reserva, %s, %s, 'aprobado', %s
            FROM public.reservas r
            WHERE r.id_reserva = %s AND r.estado = 'confirmada' AND r.costo_estimado = %s
            ON CONFLICT (id_mp) DO NOTHING
            """,
            (pago["transaction_amount"], pago.get("payment_method_id") or "mercadopago",
             str(id_pago), id_reserva, pago["transaction_amount"]),
        )
        conexion.commit()
    except Exception as error:
        conexion.rollback()
        print("Error al confirmar el pago:", error)
        raise HTTPException(status_code=500, detail="Error al registrar el pago")
    finally:
        cursor.close()
        conexion.close()

    return {"ok": True}