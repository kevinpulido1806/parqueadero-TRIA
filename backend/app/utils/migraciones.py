#migraciones.py: Cambios de base de datos que necesita esta version.
# Se ejecutan solos al arrancar el backend (main.py). Son seguros de repetir: IF NOT EXISTS.
# Si el usuario de la base no tiene permiso, correlos a mano: docs/migracion_iva_ia.sql
from app.database import obtener_conexion
from app.utils import esquema

SENTENCIAS = [
    # Subtotal e IVA de cada pago (reserva, cobro de salida)
    "ALTER TABLE public.pagos ADD COLUMN IF NOT EXISTS subtotal numeric",
    "ALTER TABLE public.pagos ADD COLUMN IF NOT EXISTS iva numeric",
    # Subtotal e IVA de cada pago de suscripcion del administrador
    "ALTER TABLE public.pagos_suscripcion ADD COLUMN IF NOT EXISTS subtotal numeric",
    "ALTER TABLE public.pagos_suscripcion ADD COLUMN IF NOT EXISTS iva numeric",
    # Ultima preferencia de Mercado Pago creada por el admin (para verificar el pago sin webhook)
    "ALTER TABLE public.suscripciones ADD COLUMN IF NOT EXISTS ultima_referencia text",
    # Version del token: al cerrar sesion se incrementa y los JWT anteriores dejan de servir (CU-04)
    "ALTER TABLE public.usuarios ADD COLUMN IF NOT EXISTS token_version integer NOT NULL DEFAULT 0",
]


def aplicar_migraciones():
    conexion = obtener_conexion()
    if conexion is None:
        print("Migraciones: sin conexion a la base de datos, no se aplicaron")
        return False
    cursor = conexion.cursor()
    aplicadas = False
    try:
        # Si otra conexion tiene la tabla bloqueada no nos quedamos esperando para siempre
        cursor.execute("SET lock_timeout = '5s'")
        for sentencia in SENTENCIAS:
            cursor.execute(sentencia)
        conexion.commit()
        aplicadas = True
        print("Migraciones aplicadas")
    except Exception as error:
        conexion.rollback()
        print("Migraciones: NO se pudieron aplicar (correlas a mano con docs/migracion_iva_ia.sql):", repr(error))

    # Siempre se revisa que quedo en la base: si faltan columnas el backend se adapta y no falla
    try:
        esquema.revisar(cursor)
        if not esquema.COLUMNAS["token_version"]:
            print("ATENCION: sin usuarios.token_version el logout NO revoca tokens (POST /auth/logout responde 500)")
    except Exception as error:
        conexion.rollback()
        print("Migraciones: no se pudo revisar el esquema:", repr(error))
    finally:
        cursor.close()
        conexion.close()
    return aplicadas