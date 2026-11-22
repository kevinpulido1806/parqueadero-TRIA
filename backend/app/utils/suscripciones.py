"""Mora de las suscripciones de administradores.

No hay tarea programada: la mora se aplica al iniciar sesion, al usar el panel del
administrador y al abrir la lista del superadmin. Si la suscripcion vencio, el admin
queda desactivado (desactivado_por_mora) y sus parqueaderos dejan de mostrarse.
Al registrar el pago se reactiva todo.
"""
from datetime import datetime, timedelta

from app.utils.config import DIAS_SUSCRIPCION


def ahora_utc():
    return datetime.utcnow().replace(microsecond=0)


def aplicar_mora(cursor):
    """Desactiva a los administradores vencidos. No hace commit."""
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
    ids = [f[0] for f in cursor.fetchall()]
    if ids:
        cursor.execute(
            "UPDATE public.parqueaderos SET activo = FALSE WHERE id_usuario = ANY(%s)", (ids,)
        )
    return ids


def registrar_pago_suscripcion(cursor, id_usuario, valor, metodo="manual", id_mp=None):
    """Guarda el pago, corre el vencimiento un periodo y reactiva la cuenta si estaba en mora."""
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
    base = max(fila[0], ahora) if fila and fila[0] else ahora
    nuevo_vence = base + timedelta(days=DIAS_SUSCRIPCION)
    cursor.execute(
        """
        INSERT INTO public.suscripciones (id_usuario, valor_mensual, fecha_pago, vence)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (id_usuario) DO UPDATE SET fecha_pago = EXCLUDED.fecha_pago, vence = EXCLUDED.vence
        """,
        (id_usuario, valor, ahora, nuevo_vence),
    )
    cursor.execute(
        """
        UPDATE public.usuarios SET activo = TRUE, desactivado_por_mora = FALSE
        WHERE id_usuario = %s AND desactivado_por_mora = TRUE
        """,
        (id_usuario,),
    )
    if cursor.rowcount:
        cursor.execute(
            "UPDATE public.parqueaderos SET activo = TRUE WHERE id_usuario = %s", (id_usuario,)
        )
    return nuevo_vence