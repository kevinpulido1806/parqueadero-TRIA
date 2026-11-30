#facturas.py: Factura PDF de la reserva y recibo PDF de salida (CU-16), ambos con Subtotal, IVA 19% y Total
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from fpdf import FPDF

from app.routers.parqueaderos import _a_local, _conectar
from app.utils.config import IVA_PORCENTAJE, subtotal_desde_total
from app.utils.tarifas import COLUMNAS_TARIFA, minutos_cobrados, tarifa_de
from app.utils.esquema import COLUMNAS
from app.utils.seguridad import solo_cliente

router_facturas = APIRouter(prefix="/reservas", tags=["Facturas"])


def _t(texto):
    """fpdf2 con la fuente base solo admite latin-1 (acentos y ñ si, otros simbolos no)."""
    return str(texto if texto is not None else "").encode("latin-1", "replace").decode("latin-1")


def _fecha(valor):
    return _a_local(valor).strftime("%d/%m/%Y %H:%M") if valor else "-"


def _cop(valor):
    return "$" + f"{int(valor):,}".replace(",", ".") + " COP"


SQL_FACTURA = """
    SELECT pg.id_pago, pg.fecha_pago, pg.valor, pg.metodo_pago,
        r.id_reserva, r.placa, r.fecha_entrada, r.fecha_salida, r.id_usuario,
        e.numero_espacio, e.tipo_vehiculo,
        p.nombre, p.direccion,
        u.nombre, u.correo,
        es.fecha_hora_entrada, es.fecha_hora_salida, r.monto_liquidado,
        adm.correo, adm.nombre
        {columnas_iva}
    FROM public.pagos pg
    JOIN public.reservas r ON r.id_reserva = pg.id_reserva
    JOIN public.espacio e ON e.id_espacio = r.id_espacio
    JOIN public.parqueaderos p ON p.id_parqueadero = e.id_parqueadero
    JOIN public.usuarios u ON u.id_usuario = r.id_usuario
    LEFT JOIN public.usuarios adm ON adm.id_usuario = p.id_usuario
    LEFT JOIN public.entradas_salidas es ON es.id_reserva = r.id_reserva
    WHERE pg.id_reserva = %s AND pg.estado_pago = 'aprobado'
    AND COALESCE(pg.origen, 'reserva') = 'reserva'
    ORDER BY pg.id_pago DESC LIMIT 1
"""


def buscar_factura(cursor, id_reserva):
    """Datos de la factura de una reserva pagada (o None si no tiene pago aprobado)."""
    columnas = ", pg.subtotal, pg.iva" if COLUMNAS["pagos_iva"] else ""
    cursor.execute(SQL_FACTURA.replace("{columnas_iva}", columnas), (id_reserva,))
    return cursor.fetchone()


def desglose_de_fila(f):
    """(subtotal, iva, total) del pago. Usa las columnas guardadas; si es un pago viejo lo calcula."""
    if len(f) > 21 and f[20] is not None and f[21] is not None:
        return int(round(float(f[20]))), int(round(float(f[21]))), int(round(float(f[2])))
    return subtotal_desde_total(f[2])


# ------------------------------------------------------------- piezas comunes de los PDF

def _nuevo_pdf(titulo, subtitulo):
    """Hoja con el encabezado azul de TRIA. La usan la factura y el recibo de salida."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=False)
    pdf.set_fill_color(29, 78, 216)
    pdf.rect(0, 0, 210, 32, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_xy(15, 9)
    pdf.cell(100, 8, "TRIA")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(15, 19)
    pdf.cell(100, 5, "Sistema inteligente de gestion de parqueaderos")
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_xy(120, 10)
    pdf.cell(75, 6, _t(titulo), align="R")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(120, 18)
    pdf.cell(75, 5, _t(subtitulo), align="R")
    pdf.set_text_color(30, 30, 30)
    return pdf


def _bloque(pdf, titulo, filas, y):
    pdf.set_xy(15, y)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(29, 78, 216)
    pdf.cell(0, 7, _t(titulo), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(30, 30, 30)
    for etiqueta, valor in filas:
        pdf.set_x(15)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(48, 6, _t(etiqueta))
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, _t(valor), new_x="LMARGIN", new_y="NEXT")
    return pdf.get_y() + 4


def _pie(pdf):
    pdf.set_xy(15, 270)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(110, 110, 110)
    pdf.multi_cell(
        180, 4,
        "Comprobante generado por TRIA. Documento informativo: no reemplaza la factura electronica "
        "ante la DIAN.",
    )


def construir_pdf(f):
    """Arma el PDF de la factura. Devuelve (numero, bytes). `f` es la fila de SQL_FACTURA."""
    numero = f"TRIA-{f[0]:06d}"
    pdf = _nuevo_pdf(f"Factura {numero}", f"Pagada el {_fecha(f[1])}")

    def bloque(titulo, filas, y):
        return _bloque(pdf, titulo, filas, y)

    # La factura va a nombre del titular de la reserva
    y = bloque("Titular (cliente)", [("Nombre", f[13]), ("Correo", f[14])], 42)
    y = bloque("Parqueadero", [("Nombre", f[11]), ("Direccion", f[12] or "-")], y)
    y = bloque("Reserva", [
        ("Codigo de reserva", f"#{f[4]}"),
        ("Vehiculo", f"{'Carro' if f[10] == 'carro' else 'Moto'} - Placa {f[5]}"),
        ("Espacio", f[9]),
        ("Hora de llegada", _fecha(f[6])),
        ("Ingreso real", _fecha(f[15])),
        ("Salida real", _fecha(f[16])),
    ], y)

    # f[2] es lo que Mercado Pago cobro (subtotal + IVA)
    subtotal, iva, total = desglose_de_fila(f)
    parqueo = int(f[17]) if f[17] is not None else None

    pdf.set_xy(15, y + 4)
    pdf.set_fill_color(240, 244, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(120, 10, "  Concepto", fill=True)
    pdf.cell(60, 10, "Valor  ", align="R", fill=True, new_x="LMARGIN", new_y="NEXT")

    def linea(concepto, valor, negrita=False):
        pdf.set_x(15)
        pdf.set_font("Helvetica", "B" if negrita else "", 10)
        pdf.cell(120, 9, _t("  " + concepto))
        pdf.cell(60, 9, _t(_cop(valor) + "  "), align="R", new_x="LMARGIN", new_y="NEXT")

    linea(f"Subtotal - Cargo de reserva en {f[11]}", subtotal)
    linea(f"IVA ({IVA_PORCENTAJE}%)", iva)
    pdf.set_x(15)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(120, 12, "  TOTAL PAGADO")
    pdf.cell(60, 12, _t(_cop(total) + "  "), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 8, _t(f"Metodo de pago: {f[3] or 'Mercado Pago'}"), new_x="LMARGIN", new_y="NEXT")

    if parqueo is not None:
        detalle = "Parqueo liquidado al salir, IVA incluido (se paga en el parqueadero)"
        if f[15] and f[16]:
            detalle += f" - {minutos_cobrados(f[15], f[16])} min"
        pdf.set_x(15)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(120, 8, _t(detalle))
        pdf.cell(60, 8, _t(_cop(parqueo) + "  "), align="R", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.set_x(15)
        pdf.set_font("Helvetica", "I", 9)
        pdf.cell(0, 6, "El parqueo se cobra al salir: min(minutos x tarifa, tarifa plena) + IVA 19%.",
                 new_x="LMARGIN", new_y="NEXT")

    _pie(pdf)
    return numero, bytes(pdf.output())


# ------------------------------------------------------------- recibo de salida (CU-16)

SQL_RECIBO_SALIDA = f"""
    SELECT es.id_registro, es.placa, es.fecha_hora_entrada, es.fecha_hora_salida, es.monto_cobrado,
        e.tipo_vehiculo, e.numero_espacio, p.nombre, p.direccion, p.id_parqueadero,
        u.nombre, u.correo, es.id_reserva,
        {{columnas_iva}},
        {COLUMNAS_TARIFA}
    FROM public.entradas_salidas es
    JOIN public.espacio e ON e.id_espacio = es.id_espacio
    JOIN public.parqueaderos p ON p.id_parqueadero = e.id_parqueadero
    LEFT JOIN public.usuarios u ON u.id_usuario = es.id_usuario
    LEFT JOIN LATERAL (
        SELECT * FROM public.pagos pg
        WHERE pg.id_registro = es.id_registro AND pg.origen = 'salida' AND pg.estado_pago = 'aprobado'
        ORDER BY pg.id_pago DESC LIMIT 1
    ) pg ON TRUE
    WHERE es.id_registro = %s
"""


def buscar_recibo_salida(cursor, id_registro):
    """Datos del recibo de un vehiculo que ya salio (o None si no existe)."""
    columnas = "pg.subtotal, pg.iva" if COLUMNAS["pagos_iva"] else "NULL, NULL"
    cursor.execute(SQL_RECIBO_SALIDA.replace("{columnas_iva}", columnas), (id_registro,))
    f = cursor.fetchone()
    if not f:
        return None
    total = int(round(float(f[4] or 0)))
    if f[13] is not None and f[14] is not None:
        subtotal, iva = int(round(float(f[13]))), int(round(float(f[14])))
    else:
        subtotal, iva, total = subtotal_desde_total(total)
    tarifa_minuto, tarifa_plena = tarifa_de(f[15:19], f[5])
    minutos = minutos_cobrados(f[2], f[3]) if f[2] and f[3] else 0
    return {
        "id_registro": f[0], "placa": f[1], "entrada": f[2], "salida": f[3],
        "tipo_vehiculo": f[5], "espacio": f[6], "parqueadero": f[7], "direccion": f[8],
        "id_parqueadero": f[9], "cliente": f[10], "correo": f[11], "id_reserva": f[12],
        "minutos": minutos, "tarifa_minuto": int(tarifa_minuto or 0), "tarifa_plena": int(tarifa_plena or 0),
        "subtotal": subtotal, "iva": iva, "total": total,
    }


def numero_recibo(id_registro):
    return f"SAL-{int(id_registro):06d}"


def construir_recibo_salida(r):
    """PDF del comprobante de salida: placa, minutos, Subtotal + IVA 19% + Total. Devuelve (numero, bytes)."""
    numero = numero_recibo(r["id_registro"])
    pdf = _nuevo_pdf(f"Recibo de salida {numero}", f"Salida el {_fecha(r['salida'])}")

    y = _bloque(pdf, "Vehiculo", [
        ("Placa", r["placa"]),
        ("Tipo", "Carro" if r["tipo_vehiculo"] == "carro" else "Moto"),
        ("Espacio", r["espacio"] or "-"),
        ("Tipo de ingreso", f"Con reserva #{r['id_reserva']}" if r["id_reserva"] else "Ocasional (sin reserva)"),
    ], 42)
    if r["cliente"]:
        y = _bloque(pdf, "Cliente", [("Nombre", r["cliente"]), ("Correo", r["correo"] or "-")], y)
    y = _bloque(pdf, "Parqueadero", [("Nombre", r["parqueadero"]), ("Direccion", r["direccion"] or "-")], y)
    y = _bloque(pdf, "Tiempo", [
        ("Ingreso", _fecha(r["entrada"])),
        ("Salida", _fecha(r["salida"])),
        ("Minutos cobrados", f"{r['minutos']} min"),
    ], y)

    pdf.set_xy(15, y + 4)
    pdf.set_fill_color(240, 244, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(120, 10, "  Concepto", fill=True)
    pdf.cell(60, 10, "Valor  ", align="R", fill=True, new_x="LMARGIN", new_y="NEXT")

    def linea(concepto, valor):
        pdf.set_x(15)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(120, 9, _t("  " + concepto))
        pdf.cell(60, 9, _t(_cop(valor) + "  "), align="R", new_x="LMARGIN", new_y="NEXT")

    por_minutos = r["minutos"] * r["tarifa_minuto"]
    tope = r["tarifa_plena"] > 0 and por_minutos > r["tarifa_plena"]
    if tope:
        linea(f"Subtotal - tarifa plena (tope; por minutos seria {_cop(por_minutos)})", r["subtotal"])
    else:
        linea(f"Subtotal - {r['minutos']} min x {_cop(r['tarifa_minuto'])}", r["subtotal"])
    linea(f"IVA ({IVA_PORCENTAJE}%)", r["iva"])
    pdf.set_x(15)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(120, 12, "  TOTAL COBRADO")
    pdf.cell(60, 12, _t(_cop(r["total"]) + "  "), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.set_font("Helvetica", "I", 9)
    pdf.cell(0, 6, _t(f"Formula: min(minutos x tarifa, tarifa plena) + IVA {IVA_PORCENTAJE}%. Pago en el parqueadero."),
             new_x="LMARGIN", new_y="NEXT")

    _pie(pdf)
    return numero, bytes(pdf.output())


def _factura_propia(id_reserva, id_usuario):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        f = buscar_factura(cursor, id_reserva)
    except Exception as error:
        print("Error al buscar la factura:", error)
        raise HTTPException(status_code=500, detail="No se pudo generar la factura")
    finally:
        cursor.close()
        conexion.close()

    if not f:
        raise HTTPException(status_code=404, detail="Esta reserva no tiene un pago aprobado")
    if f[8] != id_usuario:
        raise HTTPException(status_code=403, detail="Esta reserva no es tuya")
    return f


@router_facturas.get("/{id_reserva}/factura")
def descargar_factura(id_reserva: int, usuario=Depends(solo_cliente)):
    f = _factura_propia(id_reserva, usuario["id_usuario"])

    try:
        numero, contenido = construir_pdf(f)
    except Exception as error:
        print("Error al construir el PDF de la factura:", repr(error))
        raise HTTPException(status_code=500, detail="No se pudo generar la factura")

    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="factura-{numero}.pdf"'},
    )


@router_facturas.post("/{id_reserva}/factura/enviar")
async def enviar_factura_correo(id_reserva: int, usuario=Depends(solo_cliente)):
    """El cliente se reenvia la factura a su propio correo."""
    # Se importa aqui para evitar el import circular (pagos importa facturas)
    from app.routers.pagos import enviar_facturas_reserva

    f = await run_in_threadpool(_factura_propia, id_reserva, usuario["id_usuario"])
    enviado, _ = await run_in_threadpool(enviar_facturas_reserva, id_reserva, True)
    if not enviado:
        raise HTTPException(status_code=502, detail="No se pudo enviar el correo. Intenta de nuevo en un momento")
    return {"mensaje": f"Te enviamos la factura a {f[14]}"}