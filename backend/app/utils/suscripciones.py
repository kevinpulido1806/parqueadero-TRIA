#suscripciones.py: Controlar pagos y vencimientos de suscripciones, si administrador no paga su cuenta se descativa
from datetime import datetime, timedelta, timezone #Trabajar con fehca y hora y sumar o restar tiempo

from app.utils.config import DIAS_SUSCRIPCION, desglose_iva #cuantos dias dura una suscripcion
from app.utils.esquema import COLUMNAS

#Obtener fecha y hora UTC (sin zona, como se guarda en la base), borrar microsegundos
def ahora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)

#Busca administradores con suscripciones vencidas y los desactiva
def aplicar_mora(cursor):
    cursor.execute(
        """
        UPDATE public.usuarios u
        SET activo = FALSE, desactivado_por_mora = TRUE
        FROM public.suscripciones s
        WHERE s.id_usuario = u.id_usuario
        AND lower(u.rol) = 'administrador'
        AND u.activo = TRUE
        AND s.vence IS NOT NULL AND s.vence < %s
        RETURNING u.id_usuario
        """,
        (ahora_utc(),),
    )
    #Todos los administradores que no han pagado
    ids = [f[0] for f in cursor.fetchall()]
    if ids:
        #si hay administradores desactivados, desactivamos sus parqueaderos
        cursor.execute(
            "UPDATE public.parqueaderos SET activo = FALSE WHERE id_usuario = ANY(%s)", (ids,)
        )
    return ids


def valor_mensual(cursor, id_usuario, defecto):
    cursor.execute("SELECT valor_mensual FROM public.suscripciones WHERE id_usuario = %s", (id_usuario,))
    fila = cursor.fetchone()
    return int(fila[0]) if fila and fila[0] is not None else int(defecto)


def ya_registrado(cursor, id_mp):
    if not id_mp:
        return False
    cursor.execute("SELECT 1 FROM public.pagos_suscripcion WHERE id_mp = %s", (str(id_mp),))
    return cursor.fetchone() is not None

#Registrar el pago (base + IVA), correr el vencimiento y reactivar el administrador si estaba en mora
def registrar_pago_suscripcion(cursor, id_usuario, subtotal, metodo="manual", id_mp=None):
    base, iva, total = desglose_iva(subtotal)
    ahora = ahora_utc()
    if COLUMNAS["suscripcion_iva"]:
        cursor.execute(
            """
            INSERT INTO public.pagos_suscripcion
            (id_usuario, valor, subtotal, iva, metodo_pago, id_mp, fecha_pago)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (id_usuario, total, base, iva, metodo, id_mp, ahora),
        )
    else:
        # La base aun no tiene subtotal/iva (falta correr docs/migracion_iva_ia.sql)
        cursor.execute(
            """
            INSERT INTO public.pagos_suscripcion (id_usuario, valor, metodo_pago, id_mp, fecha_pago)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (id_usuario, total, metodo, id_mp, ahora),
        )
    cursor.execute(
        "SELECT vence FROM public.suscripciones WHERE id_usuario = %s FOR UPDATE", (id_usuario,)
    )
    fila = cursor.fetchone()
    #Calcular proximo vencimiento: si esta al dia se suma al vencimiento actual
    vence_actual = fila[0] if fila and fila[0] else None
    inicio = max(vence_actual, ahora) if vence_actual else ahora
    #Nuevo vencimiento
    nuevo_vence = inicio + timedelta(days=DIAS_SUSCRIPCION)
    #Actualizar suscripcion
    cursor.execute(
        """
        INSERT INTO public.suscripciones (id_usuario, valor_mensual, fecha_pago, vence)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (id_usuario) DO UPDATE SET fecha_pago = EXCLUDED.fecha_pago, vence = EXCLUDED.vence
        """,
        (id_usuario, base, ahora, nuevo_vence),
    )
    #Reactivar el administrador
    cursor.execute(
        """
        UPDATE public.usuarios SET activo = TRUE, desactivado_por_mora = FALSE
        WHERE id_usuario = %s AND desactivado_por_mora = TRUE
        """,
        (id_usuario,),
    )
    #Reactivar parqueadero
    if cursor.rowcount:
        cursor.execute(
            "UPDATE public.parqueaderos SET activo = TRUE WHERE id_usuario = %s", (id_usuario,)
        )
    return nuevo_vence, total