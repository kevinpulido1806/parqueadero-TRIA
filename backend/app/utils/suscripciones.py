#suscripciones.py: Controlar pagos y vencimientos de suscripciones, si administrador no paga su cuenta se descativa
from datetime import datetime, timedelta #Trabajar con fehca y hora y sumar o restar tiempo

from app.utils.config import DIAS_SUSCRIPCION #cuantos dias dura una suscripcion

#Obtener fecha y hora, borrar microsegundos
def ahora_utc():
    return datetime.utcnow().replace(microsecond=0)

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

#Reactivar el administrador si ya pago
def registrar_pago_suscripcion(cursor, id_usuario, valor, metodo="manual", id_mp=None):
    ahora = ahora_utc()
    cursor.execute(
        """
        INSERT INTO public.pagos_suscripcion (id_usuario, valor, metodo_pago, id_mp, fecha_pago)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (id_usuario, valor, metodo, id_mp, ahora),
    )
    cursor.execute(
        "SELECT vence FROM public.suscripciones WHERE id_usuario = %s FOR UPDATE", (id_usuario,)
    )
    fila = cursor.fetchone()
    #Calcular proximo vencimiento
    base = max(fila[0], ahora) if fila and fila[0] else ahora
    #Nuevo vencimiento
    nuevo_vence = base + timedelta(days=DIAS_SUSCRIPCION)
    #Actualizar suscripcion
    cursor.execute(
        """
        INSERT INTO public.suscripciones (id_usuario, valor_mensual, fecha_pago, vence)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (id_usuario) DO UPDATE SET fecha_pago = EXCLUDED.fecha_pago, vence = EXCLUDED.vence
        """,
        (id_usuario, valor, ahora, nuevo_vence),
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
    return nuevo_vence