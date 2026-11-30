#esquema.py: Que columnas nuevas existen de verdad en la base de datos.
# migraciones.py lo revisa al arrancar. Si falta alguna (no se corrio docs/migracion_iva_ia.sql),
# el backend sigue funcionando: guarda los pagos sin subtotal/iva y el IVA se calcula desde el total.
COLUMNAS = {
    "pagos_iva": True,             # public.pagos.subtotal / public.pagos.iva
    "suscripcion_iva": True,       # public.pagos_suscripcion.subtotal / iva
    "ultima_referencia": True,     # public.suscripciones.ultima_referencia
    "token_version": True,         # public.usuarios.token_version (logout real, CU-04)
}

SQL_REVISION = """
    SELECT
        (SELECT COUNT(*) FROM information_schema.columns
         WHERE table_schema = 'public' AND table_name = 'pagos' AND column_name IN ('subtotal', 'iva')) = 2,
        (SELECT COUNT(*) FROM information_schema.columns
         WHERE table_schema = 'public' AND table_name = 'pagos_suscripcion' AND column_name IN ('subtotal', 'iva')) = 2,
        EXISTS (SELECT 1 FROM information_schema.columns
         WHERE table_schema = 'public' AND table_name = 'suscripciones' AND column_name = 'ultima_referencia'),
        EXISTS (SELECT 1 FROM information_schema.columns
         WHERE table_schema = 'public' AND table_name = 'usuarios' AND column_name = 'token_version')
"""


def revisar(cursor):
    cursor.execute(SQL_REVISION)
    pagos, suscripcion, referencia, version = cursor.fetchone()
    COLUMNAS.update({"pagos_iva": bool(pagos), "suscripcion_iva": bool(suscripcion),
                     "ultima_referencia": bool(referencia), "token_version": bool(version)})
    faltan = [k for k, v in COLUMNAS.items() if not v]
    if faltan:
        print("ATENCION: faltan columnas en la base de datos", faltan,
              "-> corre docs/migracion_iva_ia.sql en el SQL Editor de Supabase")
    return COLUMNAS