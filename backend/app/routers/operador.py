import threading
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from psycopg2 import errors as pg_errors
from pydantic import BaseModel

from app.routers.parqueaderos import (
    ZONA, DESFASE, PLACAS, AYUDA_PLACA, ANTES, _a_local, _ahora_utc, _conectar, _hhmm,
    expirar_sin_pago,
)
from app.utils.config import (
    ABONAR_RESERVA, IVA_PORCENTAJE, MINUTOS_ANTES_INGRESO, PUNTOS_NO_SHOW, PUNTOS_POR_RESERVA,
)
from app.routers.facturas import buscar_recibo_salida, construir_recibo_salida
from app.utils import esquema
from app.utils.correo import enviar_recibo_salida
from app.utils.seguridad import requiere_rol
from app.utils.tarifas import COLUMNAS_TARIFA, liquidar, minutos_cobrados, tarifa_de

router_operador = APIRouter(prefix="/operador", tags=["Operador"])

COLUMNAS = """
    r.id_reserva, r.placa, e.tipo_vehiculo, e.numero_espacio,
    r.fecha_entrada, r.costo_estimado, u.nombre,
    es.fecha_hora_entrada, es.fecha_hora_salida, r.estado
"""
UNIONES = """
    FROM public.reservas r
    JOIN public.espacio e ON e.id_espacio = r.id_espacio
    JOIN public.usuarios u ON u.id_usuario = r.id_usuario
    LEFT JOIN public.entradas_salidas es ON es.id_reserva = r.id_reserva
"""
# Reservas que ya se pagaron (las unicas que el operador ve)
ESTADOS_VISIBLES = ("confirmada", "en_parqueadero", "finalizada", "no_llego")


class DatosOcasional(BaseModel):
    placa: str
    tipo_vehiculo: str


def _parqueadero_del_operador(operador):
    if not operador["id_parqueadero"]:
        raise HTTPException(
            status_code=403,
            detail="Aun no tienes un parqueadero asignado. Habla con tu administrador"
        )
    return operador["id_parqueadero"]


def _estado_operativo(estado, ingreso, salida):
    if estado == "no_llego":
        return "no_llego"
    if salida:
        return "finalizada"
    if ingreso:
        return "dentro"
    return "pendiente"


def _fila_json(f):
    entrada = _a_local(f[4])
    return {
        "id": f[0],
        "placa": f[1],
        "tipo_vehiculo": f[2],
        "espacio": f[3],
        "fecha": entrada.date().isoformat(),
        "hora_inicio": _hhmm(entrada),
        "costo": f[5] or 0,
        "cliente": f[6],
        "ingreso_real": _hhmm(_a_local(f[7])) if f[7] else None,
        "salida_real": _hhmm(_a_local(f[8])) if f[8] else None,
        "estado_operativo": _estado_operativo(f[9], f[7], f[8]),
    }


def _espacio_libre_ahora(cursor, id_parqueadero, tipo, ahora, excluir_reserva=None):
    """Espacio del tipo que esta libre ahora: sin vehiculo adentro y sin reserva cuya ventana
    protegida [llegada - 15 min, llegada + 20 min) este corriendo. Asi un carro ocasional nunca
    ocupa el cupo de una reserva que esta por llegar. Lo bloquea para que nadie lo tome a la vez."""
    cursor.execute(
        """
        SELECT e.id_espacio, e.numero_espacio
        FROM public.espacio e
        WHERE e.id_parqueadero = %s AND e.tipo_vehiculo = %s AND e.estado <> 'mantenimiento'
          AND NOT EXISTS (
            SELECT 1 FROM public.entradas_salidas s
            WHERE s.id_espacio = e.id_espacio AND s.fecha_hora_salida IS NULL
          )
          AND NOT EXISTS (
            SELECT 1 FROM public.reservas r
            WHERE r.id_espacio = e.id_espacio
                AND r.estado IN ('sin_confirmar', 'confirmada')
                AND r.fecha_entrada <= %s AND r.fecha_salida > %s
                AND r.id_reserva <> COALESCE(%s, -1)
        )
        ORDER BY e.id_espacio
        LIMIT 1
        FOR UPDATE OF e
        """,
        (id_parqueadero, tipo, ahora + ANTES, ahora, excluir_reserva),
    )
    return cursor.fetchone()


# =================================================== PESTAÑA 1: reservas del dia

@router_operador.get("/reservas")
def listar_reservas(q: Optional[str] = None, operador=Depends(requiere_rol("operador"))):
    """Reservas PAGADAS de su parqueadero. Sin `q`: las de hoy. Con `q`: busca por placa o codigo."""
    id_parqueadero = _parqueadero_del_operador(operador)

    consulta = f"""
        SELECT {COLUMNAS} {UNIONES}
        WHERE e.id_parqueadero = %s AND r.estado IN %s
    """
    params = [id_parqueadero, ESTADOS_VISIBLES]

    texto = (q or "").strip().upper().lstrip("#")
    if texto.startswith("R-"):
        texto = texto[2:]

    if texto:
        codigo = int(texto) if texto.isdigit() else -1
        consulta += " AND (r.placa ILIKE %s OR r.id_reserva = %s)"
        params += [f"%{texto}%", codigo]
    else:
        # Ya no hay hora_fin: se filtra por la fecha de llegada (dia local de Colombia)
        hoy = datetime.now(ZONA)
        inicio = datetime(hoy.year, hoy.month, hoy.day) + DESFASE
        consulta += " AND r.fecha_entrada >= %s AND r.fecha_entrada < %s"
        params += [inicio, inicio + timedelta(days=1)]

    consulta += " ORDER BY r.fecha_entrada, r.id_reserva LIMIT 100"

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        # Libera las no pagadas y marca No-Show las que pasaron la tolerancia
        expirar_sin_pago(cursor)
        conexion.commit()
        cursor.execute(consulta, params)
        filas = cursor.fetchall()
    except Exception as error:
        conexion.rollback()
        print("Error al listar reservas del operador:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar las reservas")
    finally:
        cursor.close()
        conexion.close()

    return [_fila_json(f) for f in filas]


def _reserva_para_registrar(cursor, id_reserva, id_parqueadero):
    cursor.execute(
        """
        SELECT r.id_usuario, r.placa, r.id_espacio, r.estado,
            r.fecha_entrada, r.fecha_salida, e.id_parqueadero, e.tipo_vehiculo
        FROM public.reservas r
        JOIN public.espacio e ON e.id_espacio = r.id_espacio
        WHERE r.id_reserva = %s
        FOR UPDATE OF r
        """,
        (id_reserva,),
    )
    reserva = cursor.fetchone()
    if not reserva or reserva[6] != id_parqueadero:
        raise HTTPException(status_code=404, detail="La reserva no existe en tu parqueadero")
    return reserva


@router_operador.post("/reservas/{id_reserva}/ingreso")
def registrar_ingreso(id_reserva: int, operador=Depends(requiere_rol("operador"))):
    id_parqueadero = _parqueadero_del_operador(operador)
    ahora = _ahora_utc()

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        reserva = _reserva_para_registrar(cursor, id_reserva, id_parqueadero)
        id_usuario, placa, id_espacio, estado, entrada, fin_retencion, _, tipo = reserva

        if estado in ("en_parqueadero", "finalizada"):
            raise HTTPException(status_code=409, detail="Esta reserva ya registro su ingreso")
        if estado == "no_llego":
            raise HTTPException(status_code=400, detail="Esta reserva se marco como no llego")
        if estado != "confirmada":
            raise HTTPException(status_code=400, detail="La reserva no esta pagada")

        if ahora < entrada - timedelta(minutes=MINUTOS_ANTES_INGRESO):
            raise HTTPException(
                status_code=400,
                detail=f"Todavia es muy temprano: el ingreso se habilita {MINUTOS_ANTES_INGRESO} "
                    "minutos antes de la hora de llegada"
            )
        if ahora >= fin_retencion:
            raise HTTPException(
                status_code=400,
                detail="Ya paso la tolerancia de esta reserva (20 min despues de la llegada). Marca que no llego"
            )

        cursor.execute(
            "SELECT 1 FROM public.entradas_salidas WHERE id_reserva = %s", (id_reserva,)
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Esta reserva ya registro su ingreso")

        # Si otro vehiculo se quedo en su espacio, se le asigna otro libre del mismo tipo
        cursor.execute(
            "SELECT 1 FROM public.entradas_salidas WHERE id_espacio = %s AND fecha_hora_salida IS NULL",
            (id_espacio,),
        )
        if cursor.fetchone():
            libre = _espacio_libre_ahora(cursor, id_parqueadero, tipo, ahora, excluir_reserva=id_reserva)
            if not libre:
                raise HTTPException(
                    status_code=409,
                    detail="Su espacio sigue ocupado y no hay otro libre del mismo tipo"
                )
            id_espacio = libre[0]
            cursor.execute(
                "UPDATE public.reservas SET id_espacio = %s WHERE id_reserva = %s",
                (id_espacio, id_reserva),
            )

        cursor.execute(
            """
            INSERT INTO public.entradas_salidas
            (placa, id_espacio, id_usuario, id_reserva, fecha_hora_entrada)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (placa, id_espacio, id_usuario, id_reserva, ahora),
        )
        cursor.execute(
            "UPDATE public.reservas SET estado = 'en_parqueadero' WHERE id_reserva = %s",
            (id_reserva,),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except pg_errors.UniqueViolation:
        conexion.rollback()
        raise HTTPException(status_code=409, detail="Esa placa o ese espacio ya tienen un ingreso abierto")
    except Exception as error:
        conexion.rollback()
        print("Error al registrar ingreso:", error)
        raise HTTPException(status_code=500, detail="No se pudo registrar el ingreso")
    finally:
        cursor.close()
        conexion.close()

    return {"mensaje": f"Ingreso registrado: {placa}"}


@router_operador.post("/reservas/{id_reserva}/no-llego")
def marcar_no_llego(id_reserva: int, operador=Depends(requiere_rol("operador"))):
    """No-show: el cliente no llego. Pierde los $2.000, se le bajan puntos y se libera el cupo."""
    id_parqueadero = _parqueadero_del_operador(operador)
    ahora = _ahora_utc()

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        reserva = _reserva_para_registrar(cursor, id_reserva, id_parqueadero)
        id_usuario, placa, _, estado, entrada, fin_retencion, _, _ = reserva

        if estado == "no_llego":
            raise HTTPException(status_code=409, detail="Esta reserva ya estaba marcada como no llego")
        if estado != "confirmada":
            raise HTTPException(
                status_code=400,
                detail="Solo se puede marcar como no llego una reserva pagada que no haya ingresado"
            )

        cursor.execute(
            "SELECT 1 FROM public.entradas_salidas WHERE id_reserva = %s", (id_reserva,)
        )
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Este vehiculo ya ingreso")

        if ahora < fin_retencion:
            hasta = _hhmm(_a_local(fin_retencion))
            raise HTTPException(
                status_code=400,
                detail=f"Todavia esta dentro del tiempo de espera: podras marcarla desde las {hasta}"
            )

        cursor.execute(
            "UPDATE public.reservas SET estado = 'no_llego' WHERE id_reserva = %s", (id_reserva,)
        )

        cursor.execute(
            "SELECT nombre, COALESCE(puntos_fidelidad, 0) FROM public.usuarios "
            "WHERE id_usuario = %s FOR UPDATE",
            (id_usuario,),
        )
        cliente = cursor.fetchone()
        nombre, puntos = (cliente or ("el cliente", 0))
        descontados = min(PUNTOS_NO_SHOW, puntos)  # nunca baja de 0
        cursor.execute(
            "UPDATE public.usuarios SET puntos_fidelidad = COALESCE(puntos_fidelidad, 0) - %s WHERE id_usuario = %s",
            (descontados, id_usuario),
        )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al marcar no llego:", error)
        raise HTTPException(status_code=500, detail="No se pudo marcar la inasistencia")
    finally:
        cursor.close()
        conexion.close()

    return {"mensaje": f"Se marcó que {placa} no llegó. Se descontaron {descontados} puntos a {nombre}."}


# =================================================== PESTAÑA 2: ingreso ocasional

@router_operador.post("/ingresos-ocasionales")
def ingreso_ocasional(datos: DatosOcasional, operador=Depends(requiere_rol("operador"))):
    id_parqueadero = _parqueadero_del_operador(operador)
    ahora = _ahora_utc()

    tipo = datos.tipo_vehiculo
    if tipo not in PLACAS:
        raise HTTPException(status_code=400, detail="El tipo de vehiculo debe ser carro o moto")
    placa = datos.placa.strip().upper()
    if not PLACAS[tipo].match(placa):
        raise HTTPException(status_code=400, detail=AYUDA_PLACA[tipo])

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            "SELECT 1 FROM public.entradas_salidas WHERE placa = %s AND fecha_hora_salida IS NULL",
            (placa,),
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail=f"El vehiculo {placa} ya esta dentro")

        cursor.execute(
            "SELECT 1 FROM public.reservas WHERE placa = %s AND estado IN ('sin_confirmar', 'confirmada')",
            (placa,),
        )
        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail=f"{placa} tiene una reserva activa: registra su ingreso desde la pestana de reservas",
            )

        espacio = _espacio_libre_ahora(cursor, id_parqueadero, tipo, ahora)
        if not espacio:
            raise HTTPException(status_code=400, detail=f"No hay espacios libres para {tipo}")

        cursor.execute(
            """
            INSERT INTO public.entradas_salidas
            (placa, id_espacio, id_usuario, id_reserva, fecha_hora_entrada)
            VALUES (%s, %s, NULL, NULL, %s)
            RETURNING id_registro
            """,
            (placa, espacio[0], ahora),
        )
        id_registro = cursor.fetchone()[0]
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except pg_errors.UniqueViolation:
        conexion.rollback()
        raise HTTPException(status_code=409, detail=f"El vehiculo {placa} ya esta dentro")
    except Exception as error:
        conexion.rollback()
        print("Error al registrar ingreso ocasional:", error)
        raise HTTPException(status_code=500, detail="No se pudo registrar el ingreso")
    finally:
        cursor.close()
        conexion.close()

    return {"mensaje": f"Ingreso registrado: {placa}", "id_registro": id_registro}


# =================================================== PESTAÑA 3: vehiculos dentro y salida

@router_operador.get("/vehiculos-dentro")
def vehiculos_dentro(operador=Depends(requiere_rol("operador"))):
    id_parqueadero = _parqueadero_del_operador(operador)
    ahora = _ahora_utc()

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            f"SELECT {COLUMNAS_TARIFA} FROM public.parqueaderos WHERE id_parqueadero = %s",
            (id_parqueadero,),
        )
        tarifas = cursor.fetchone()
        cursor.execute(
            """
            SELECT es.id_registro, es.placa, e.tipo_vehiculo, es.id_reserva, es.fecha_hora_entrada
            FROM public.entradas_salidas es
            JOIN public.espacio e ON e.id_espacio = es.id_espacio
            WHERE e.id_parqueadero = %s AND es.fecha_hora_salida IS NULL
            ORDER BY es.fecha_hora_entrada
            """,
            (id_parqueadero,),
        )
        filas = cursor.fetchall()
    except Exception as error:
        print("Error al listar vehiculos dentro:", error)
        raise HTTPException(status_code=500, detail="No se pudieron cargar los vehiculos")
    finally:
        cursor.close()
        conexion.close()

    resultado = []
    for f in filas:
        t_min, t_plena = tarifa_de(tarifas, f[2])
        resultado.append({
            "id": f[0],
            "placa": f[1],
            "tipo_vehiculo": f[2],
            "origen": "reserva" if f[3] else "ocasional",
            "id_reserva": f[3],
            "hora_ingreso": _hhmm(_a_local(f[4])),
            "minutos": minutos_cobrados(f[4], ahora),
            "tarifa_minuto": t_min,
            "tarifa_plena": t_plena,
            "iva_porcentaje": IVA_PORCENTAJE,
        })
    return resultado


def _registro_abierto(cursor, id_registro, id_parqueadero, bloquear=False):
    cursor.execute(
        f"""
        SELECT es.id_registro, es.placa, es.id_reserva, es.id_usuario, es.fecha_hora_entrada,
            es.fecha_hora_salida, e.tipo_vehiculo, e.id_parqueadero
        FROM public.entradas_salidas es
        JOIN public.espacio e ON e.id_espacio = es.id_espacio
        WHERE es.id_registro = %s
        {"FOR UPDATE OF es" if bloquear else ""}
        """,
        (id_registro,),
    )
    registro = cursor.fetchone()
    if not registro or registro[7] != id_parqueadero:
        raise HTTPException(status_code=404, detail="Ese vehiculo no esta en tu parqueadero")
    if registro[5]:
        raise HTTPException(status_code=409, detail="Este vehiculo ya registro su salida")
    return registro


def calcular_liquidacion(cursor, registro, ahora):
    """UNICA funcion de calculo: la usan la vista previa (liquidacion) y el cobro (salida)."""
    id_registro, placa, id_reserva, _, entrada, _, tipo, id_parqueadero = registro

    cursor.execute(
        f"SELECT {COLUMNAS_TARIFA} FROM public.parqueaderos WHERE id_parqueadero = %s",
        (id_parqueadero,),
    )
    t_min, t_plena = tarifa_de(cursor.fetchone(), tipo)

    abono = 0
    if ABONAR_RESERVA and id_reserva:
        cursor.execute(
            """
            SELECT COALESCE(SUM(valor), 0) FROM public.pagos
            WHERE id_reserva = %s AND estado_pago = 'aprobado' AND COALESCE(origen, 'reserva') = 'reserva'
            """,
            (id_reserva,),
        )
        abono = int(cursor.fetchone()[0])

    liquidacion = liquidar(minutos_cobrados(entrada, ahora), t_min, t_plena, abono)
    liquidacion["placa"] = placa
    return liquidacion


@router_operador.get("/vehiculos-dentro/{id_registro}/liquidacion")
def liquidacion(id_registro: int, operador=Depends(requiere_rol("operador"))):
    """Solo calcula, no guarda nada."""
    id_parqueadero = _parqueadero_del_operador(operador)
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        registro = _registro_abierto(cursor, id_registro, id_parqueadero)
        resultado = calcular_liquidacion(cursor, registro, _ahora_utc())
    except HTTPException:
        raise
    except Exception as error:
        print("Error al calcular la liquidacion:", error)
        raise HTTPException(status_code=500, detail="No se pudo calcular el cobro")
    finally:
        cursor.close()
        conexion.close()

    return {k: resultado[k] for k in (
        "placa", "minutos", "tarifa_minuto", "tarifa_plena", "valor_por_minutos",
        "aplica_tope", "abono_reserva", "subtotal", "iva_porcentaje", "iva", "total",
    )}


@router_operador.post("/vehiculos-dentro/{id_registro}/salida")
def registrar_salida(id_registro: int, operador=Depends(requiere_rol("operador"))):
    id_parqueadero = _parqueadero_del_operador(operador)
    ahora = _ahora_utc()

    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        registro = _registro_abierto(cursor, id_registro, id_parqueadero, bloquear=True)
        resultado = calcular_liquidacion(cursor, registro, ahora)
        total, minutos = resultado["total"], resultado["minutos"]
        subtotal, iva = resultado["subtotal"], resultado["iva"]
        id_reserva, id_usuario, placa = registro[2], registro[3], registro[1]

        cursor.execute(
            """
            UPDATE public.entradas_salidas
            SET fecha_hora_salida = %s, monto_cobrado = %s
            WHERE id_registro = %s
            """,
            (ahora, total, id_registro),
        )

        puntos_ganados = 0
        if id_reserva:
            cursor.execute(
                """
                UPDATE public.reservas SET estado = 'finalizada', monto_liquidado = %s
                WHERE id_reserva = %s
                """,
                (total, id_reserva),
            )
            # El cliente cumplio su reserva: gana puntos de fidelidad
            if id_usuario and PUNTOS_POR_RESERVA > 0:
                cursor.execute(
                    """
                    UPDATE public.usuarios
                    SET puntos_fidelidad = COALESCE(puntos_fidelidad, 0) + %s
                    WHERE id_usuario = %s
                    """,
                    (PUNTOS_POR_RESERVA, id_usuario),
                )
                puntos_ganados = PUNTOS_POR_RESERVA

        if total > 0 and esquema.COLUMNAS["pagos_iva"]:
            cursor.execute(
                """
                INSERT INTO public.pagos
                (id_usuario, id_reserva, valor, subtotal, iva, metodo_pago, estado_pago, origen,
                id_parqueadero, id_registro, fecha_pago)
                VALUES (%s, %s, %s, %s, %s, 'efectivo', 'aprobado', 'salida', %s, %s, %s)
                """,
                (id_usuario, id_reserva, total, subtotal, iva, id_parqueadero, id_registro, ahora),
            )
        elif total > 0:
            # La base aun no tiene subtotal/iva (falta correr docs/migracion_iva_ia.sql)
            cursor.execute(
                """
                INSERT INTO public.pagos
                (id_usuario, id_reserva, valor, metodo_pago, estado_pago, origen,
                id_parqueadero, id_registro, fecha_pago)
                VALUES (%s, %s, %s, 'efectivo', 'aprobado', 'salida', %s, %s, %s)
                """,
                (id_usuario, id_reserva, total, id_parqueadero, id_registro, ahora),
            )
        conexion.commit()
    except HTTPException:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        print("Error al registrar salida:", repr(error))
        raise HTTPException(status_code=500, detail="No se pudo registrar la salida")
    finally:
        cursor.close()
        conexion.close()

    # Si el vehiculo es de un cliente registrado, el recibo PDF le llega al correo (en otro hilo)
    if id_usuario:
        threading.Thread(target=_enviar_recibo_cliente, args=(id_registro,), daemon=True).start()

    cobro = f"{total:,}".replace(",", ".")
    extra = f" El cliente gano {puntos_ganados} puntos." if puntos_ganados else ""
    return {
        "mensaje": f"Salida registrada: {placa}. Cobrado ${cobro} (IVA incluido).{extra}",
        "id_registro": id_registro,
        "placa": placa,
        "subtotal": subtotal,
        "iva": iva,
        "total": total,
        "minutos": minutos,
        # El correo sale en segundo plano: esto indica que se intentara enviar, no que ya llego
        "recibo_correo_en_envio": bool(id_usuario),
    }


# ------------------------------------------------------------- recibo PDF de salida (CU-16)

def _leer_recibo(id_registro):
    conexion = _conectar()
    cursor = conexion.cursor()
    try:
        return buscar_recibo_salida(cursor, id_registro)
    finally:
        cursor.close()
        conexion.close()


def _enviar_recibo_cliente(id_registro):
    """Nunca lanza: un fallo de correo no afecta la salida."""
    try:
        r = _leer_recibo(id_registro)
        if not r or not r["correo"]:
            return
        numero, contenido = construir_recibo_salida(r)
        enviado = enviar_recibo_salida(
            r["correo"], r["cliente"] or "cliente", numero, r["parqueadero"], r["placa"], r["minutos"],
            r["subtotal"], r["iva"], r["total"], contenido, iva_pct=IVA_PORCENTAJE,
        )
        print(f"Recibo {numero}: correo al cliente={'ok' if enviado else 'FALLO'}")
    except Exception as error:
        print(f"Recibo de salida {id_registro}: no se pudo enviar el correo:", repr(error))


@router_operador.get("/salidas/{id_registro}/recibo")
def recibo_salida(id_registro: int, operador=Depends(requiere_rol("operador"))):
    """Descarga el comprobante PDF de una salida ya registrada en el parqueadero del operador."""
    id_parqueadero = _parqueadero_del_operador(operador)
    try:
        r = _leer_recibo(id_registro)
    except Exception as error:
        print("Error al buscar el recibo de salida:", repr(error))
        raise HTTPException(status_code=500, detail="No se pudo generar el recibo")
    if not r or r["id_parqueadero"] != id_parqueadero:
        raise HTTPException(status_code=404, detail="Ese registro no existe en tu parqueadero")
    if not r["salida"]:
        raise HTTPException(status_code=400, detail="Ese vehiculo todavia no ha salido")
    try:
        numero, contenido = construir_recibo_salida(r)
    except Exception as error:
        print("Error al construir el recibo de salida:", repr(error))
        raise HTTPException(status_code=500, detail="No se pudo generar el recibo")
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="recibo-{numero}.pdf"'},
    )