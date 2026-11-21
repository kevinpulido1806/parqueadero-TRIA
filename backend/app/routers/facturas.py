from fastapi import APIRouter, Depends, HTTPException, Response
from fpdf import FPDF

from app.routers.parqueaderos import _a_local, _conectar, _id_usuario_valido
from app.utils.seguridad import usuario_actual

router_facturas = APIRouter(prefix="/reservas", tags=["Facturas"])


def _t(texto):
    """fpdf2 con la fuente base solo admite latin-1 (acentos y ñ si, otros simbolos no)."""
    return str(texto if texto is not None else "").encode("latin-1", "replace").decode("latin-1")


def _fecha(valor):
    return _a_local(valor).strftime("%d/%m/%Y %H:%M") if valor else "-"


def _cop(valor):
    return "$" + f"{int(valor):,}".replace(",", ".") + " COP"


@router_facturas.get("/{id_reserva}/factura")
def descargar_factura(id_reserva: int, usuario=Depends(usuario_actual)):
    id_usuario = _id_usuario_valido(usuario["id_usuario"])

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT pg.id_pago, pg.fecha_pago, pg.valor, pg.metodo_pago,
                   r.id_reserva, r.placa, r.fecha_entrada, r.fecha_salida, r.id_usuario,
                   e.numero_espacio, e.tipo_vehiculo,
                   p.nombre, p.direccion,
                   u.nombre, u.correo,
                   es.fecha_hora_entrada, es.fecha_hora_salida
            FROM public.pagos pg
            JOIN public.reservas r ON r.id_reserva = pg.id_reserva
            JOIN public.espacio e ON e.id_espacio = r.id_espacio
            JOIN public.parqueaderos p ON p.id_parqueadero = e.id_parqueadero
            JOIN public.usuarios u ON u.id_usuario = r.id_usuario
            LEFT JOIN public.entradas_salidas es ON es.id_reserva = r.id_reserva
            WHERE pg.id_reserva = %s AND pg.estado_pago = 'aprobado'
            ORDER BY pg.id_pago DESC LIMIT 1
            """,
            (id_reserva,),
        )
        f = cursor.fetchone()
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

    numero = f"TRIA-{f[0]:06d}"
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
    pdf.cell(75, 6, _t(f"Factura {numero}"), align="R")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(120, 18)
    pdf.cell(75, 5, _t(f"Pagada el {_fecha(f[1])}"), align="R")

    pdf.set_text_color(30, 30, 30)

    def bloque(titulo, filas, y):
        pdf.set_xy(15, y)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(29, 78, 216)
        pdf.cell(0, 7, _t(titulo), ln=1)
        pdf.set_text_color(30, 30, 30)
        for etiqueta, valor in filas:
            pdf.set_x(15)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(48, 6, _t(etiqueta))
            pdf.set_font("Helvetica", "", 10)
            pdf.cell(0, 6, _t(valor), ln=1)
        return pdf.get_y() + 4

    y = bloque("Cliente", [("Nombre", f[13]), ("Correo", f[14])], 42)
    y = bloque("Parqueadero", [("Nombre", f[11]), ("Direccion", f[12] or "-")], y)
    y = bloque("Reserva", [
        ("Codigo de reserva", f"#{f[4]}"),
        ("Vehiculo", f"{'Carro' if f[10] == 'carro' else 'Moto'} - Placa {f[5]}"),
        ("Espacio", f[9]),
        ("Hora reservada", f"{_fecha(f[6])}  a  {_fecha(f[7])}"),
        ("Ingreso real", _fecha(f[15])),
        ("Salida real", _fecha(f[16])),
    ], y)

    pdf.set_xy(15, y + 4)
    pdf.set_fill_color(240, 244, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(120, 10, "  Concepto", fill=True)
    pdf.cell(60, 10, "Valor  ", align="R", fill=True, ln=1)
    pdf.set_x(15)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(120, 10, _t(f"  Reserva de parqueo - {f[11]}"))
    pdf.cell(60, 10, _t(_cop(f[2]) + "  "), align="R", ln=1)
    pdf.set_x(15)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(120, 12, "  TOTAL PAGADO")
    pdf.cell(60, 12, _t(_cop(f[2]) + "  "), align="R", ln=1)
    pdf.set_x(15)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 8, _t(f"Metodo de pago: {f[3] or 'Mercado Pago'}"), ln=1)

    pdf.set_xy(15, 270)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(110, 110, 110)
    pdf.multi_cell(
        180, 4,
        "Comprobante generado por TRIA. Documento informativo: no reemplaza la factura electronica "
        "ante la DIAN.",
    )

    return Response(
        content=bytes(pdf.output()),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="factura-{numero}.pdf"'},
    )