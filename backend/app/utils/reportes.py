#Reportes.py: Generar los reportes PDF con estadisticas y graficas
import io
from datetime import datetime, timedelta, timezone

import matplotlib

matplotlib.use("Agg")  #Generar graficas sin abrir ventanas
import matplotlib.pyplot as plt  #Graficas estadisticas
from fpdf import FPDF  #Construir PDF

AZUL = "#1d4ed8"
VERDE = "#16a34a"
ANCHO_FIG, ALTO_FIG = 8.0, 3.2     #Ancho y alto de las graficas
ANCHO_PDF = 180                    #Ancho de las graficas en el pdf

#Configurar FPDF para escribir bien las letras
def _t(texto):
    return str(texto if texto is not None else "").encode("latin-1", "replace").decode("latin-1")

#Convertir valores a COP
def cop(valor):
    return "$" + f"{int(round(valor or 0)):,}".replace(",", ".") + " COP"


def _a_png(fig):
    fig.tight_layout() #Evita que titulos y etiquetas se monten
    buf = io.BytesIO() #Archivo en memoria para las imagenes
    fig.savefig(buf, format="png", dpi=120)  #Convierte la grafica en PNG
    plt.close(fig)
    buf.seek(0) #Leer imagen desde el principio
    return buf

#Definir estilos de las graficas
def _estilo(ax, titulo, moneda):
    ax.set_title(titulo, fontsize=11, fontweight="bold", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    if moneda:
        ax.yaxis.set_major_formatter(lambda v, _: f"${v:,.0f}".replace(",", "."))

#Mensaje si no existen estadisticas para generar las graficas
def _sin_datos(ax):
    ax.text(0.5, 0.5, "Sin datos en este periodo", ha="center", va="center",
            transform=ax.transAxes, color="#94a3b8")
    ax.set_xticks([])
    ax.set_yticks([])

#Cambio de una cantidad a traves del tiempo
def grafica_linea(titulo, etiquetas, valores, moneda=False, color=AZUL):
    fig, ax = plt.subplots(figsize=(ANCHO_FIG, ALTO_FIG))
    _estilo(ax, titulo, moneda)
    if not valores or not any(valores):
        _sin_datos(ax)
    else:
        #Dibuja la linea
        ax.plot(range(len(valores)), valores, color=color, linewidth=2)
        ax.fill_between(range(len(valores)), valores, alpha=0.12, color=color)
        paso = max(1, len(etiquetas) // 8)
        #Controla las fechas que aparecen en eje horizontal
        ax.set_xticks(range(0, len(etiquetas), paso))
        ax.set_xticklabels([etiquetas[i][5:] for i in range(0, len(etiquetas), paso)], fontsize=8)
    return _a_png(fig)

#Generar grafica de barras
def grafica_barras(titulo, etiquetas, valores, moneda=False, horizontal=False, color=AZUL):
    fig, ax = plt.subplots(figsize=(ANCHO_FIG, ALTO_FIG))
    _estilo(ax, titulo, moneda and not horizontal)
    if not valores or not any(valores):
        _sin_datos(ax)
    elif horizontal:
        ax.grid(axis="x", alpha=0.25)
        ax.grid(axis="y", visible=False)
        ax.barh(range(len(valores)), valores, color=color)
        ax.set_yticks(range(len(valores)))
        ax.set_yticklabels([str(e)[:28] for e in etiquetas], fontsize=8)
        ax.invert_yaxis()
        if moneda:
            ax.xaxis.set_major_formatter(lambda v, _: f"${v:,.0f}".replace(",", "."))
    else:
        ax.bar(range(len(valores)), valores, color=color)
        ax.set_xticks(range(len(etiquetas)))
        ax.set_xticklabels([str(e) for e in etiquetas], fontsize=8, rotation=0 if len(etiquetas) <= 12 else 90)
    return _a_png(fig)

#Recibimos la informacion de tria espacios totales, ocupados y libres
def grafica_ocupacion(titulo, parqueaderos):
    fig, ax = plt.subplots(figsize=(ANCHO_FIG, ALTO_FIG))
    _estilo(ax, titulo, False)
    if not parqueaderos:
        _sin_datos(ax)
    else:
        nombres = [p["parqueadero"][:22] for p in parqueaderos]
        libres = [max(0, p["total"] - p["ocupados"]) for p in parqueaderos]
        ocupados = [p["ocupados"] for p in parqueaderos]
        ax.bar(range(len(nombres)), ocupados, color="#dc2626", label="Ocupados")
        ax.bar(range(len(nombres)), libres, bottom=ocupados, color=VERDE, label="Libres")
        ax.set_xticks(range(len(nombres)))
        ax.set_xticklabels(nombres, fontsize=8)
        ax.legend(fontsize=8, frameon=False)
    return _a_png(fig)

#Generamos los pdf con todas las clases anteriores
def generar_pdf(titulo, subtitulo, totales, graficas):
    pdf = FPDF() #Crea el documento
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()#Agregar pagina

    #Crear el encabezado
    pdf.set_fill_color(29, 78, 216)
    pdf.rect(0, 0, 210, 30, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_xy(15, 8)
    #Titulo y subtitulo
    pdf.cell(100, 8, "TRIA")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(15, 18)
    pdf.cell(100, 5, _t(titulo))
    #la fecha y hora actual de colombia
    ahora = datetime.now(timezone(timedelta(hours=-5))).strftime("%d/%m/%Y %H:%M")
    pdf.set_xy(110, 12)
    pdf.cell(85, 5, _t(subtitulo), align="R")
    pdf.set_xy(110, 18)
    pdf.cell(85, 5, _t(f"Generado el {ahora}"), align="R")

    # Tarjetas de estadisticas
    pdf.set_text_color(30, 30, 30)
    y = 38
    for i, (etiqueta, valor) in enumerate(totales):
        x = 15 + (i % 2) * 92
        if i and i % 2 == 0:
            y += 20
        pdf.set_fill_color(240, 244, 255)
        pdf.rect(x, y, 88, 17, "F")
        pdf.set_xy(x + 3, y + 2)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(90, 90, 90)
        pdf.cell(82, 4, _t(etiqueta))
        pdf.set_xy(x + 3, y + 8)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(29, 78, 216)
        pdf.cell(82, 6, _t(valor))
    y += 26

    alto = ANCHO_PDF * ALTO_FIG / ANCHO_FIG
    #Recorre las graficas comprueba si hay espacio suficiente si no cabe la grafica crea una pagina nueva
    for png in graficas:
        if y + alto > 282:
            pdf.add_page()
            y = 15
        pdf.image(png, x=15, y=y, w=ANCHO_PDF, h=alto)
        y += alto + 6

    pdf.set_xy(15, 287)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(110, 110, 110)
    pdf.cell(180, 4, "Reporte generado por TRIA. Documento informativo.")

    return bytes(pdf.output())