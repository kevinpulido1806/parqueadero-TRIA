# Evidencia técnica del proyecto TRIA para ISO/IEC/IEEE 15288:2023

## Alcance, método y límites de esta evidencia

Este documento describe evidencia observable en el repositorio para apoyar actividades de planificación, evaluación y control, gestión de configuración, medición, arquitectura/diseño, integración, verificación y seguridad del ciclo de vida. No es una certificación ni una declaración de conformidad con ISO/IEC/IEEE 15288:2023. No se infieren procesos organizacionales, aceptación operacional, despliegues activos ni controles que no estén representados en el repositorio.

Fuentes revisadas: historial Git accesible en las referencias locales; `backend/app/`, archivos `.env.example`, `backend/requirements.txt`, `frontend/src/`, `frontend/package.json` y archivos de configuración en la raíz y frontend. Los valores de archivos `.env` reales no se consultan ni se reproducen. Los nombres de variables secretas aparecen únicamente como nombres, no como valores.

**Límite de Git:** el inventario de commits corresponde a `git --all` en el checkout examinado, no a una consulta remota del servidor. Se encontraron tres ramas locales y sus referencias remotas descritas abajo. El árbol de trabajo contenía `ARQUITECTURA_TRIA.md` sin seguimiento (`??`); no forma parte de las métricas de código rastreado. Las medidas de código se calcularon sobre archivos rastreados `backend/app/*.py` y `frontend/src/*.{js,jsx,css}`, contando líneas físicas (incluye comentarios y líneas vacías); son aproximadas y no equivalen a SLOC.

## 1. Historial y métricas Git

### 1.1 Estado y trazabilidad

| Métrica | Evidencia |
|---|---|
| Commits alcanzables desde las referencias (`git rev-list --all --count`) | 86 |
| Primer commit visible | 2026-10-29 — `Estructura inicial` (hash abreviado `54ecfbc`) |
| Último commit visible | 2026-12-01 — `Agent host session … - baseline checkpoint` (hash abreviado `c334d2d`) |
| Ramas locales | `dev`, `main`, `testing` |
| Referencias remotas | `origin/dev`, `origin/main`, `origin/testing`; `origin/HEAD -> origin/main` |
| Commits por autor (`git shortlog -sne --all`) | Sebs-v: 44; kevinpulido1806: 28; Steveeen12: 7; juansebastianadarmeisaza: 7 |
| Estado de trabajo observado | `ARQUITECTURA_TRIA.md` sin seguimiento; no se modificó ni se contabilizó como fuente rastreada |

El recuento por autor utiliza identidades del autor Git y suma 86. El historial reciente incluye commits de automatización cuyo asunto empieza por `Agent host session`; esos commits cuentan en las métricas, pero no se interpretan como hitos funcionales.

### 1.2 Hitos cronológicos inferidos únicamente de mensajes de commit

| Fase temporal | Evidencia en mensajes de commit |
|---|---|
| 2026-10-29 — inicialización y requisitos | `Estructura inicial`, `Documento SRS de Requerimientos Inicial`, `Creación de componentes y páginas vacías para el equipo`. |
| 2026-11-02 — primer flujo de autenticación | `Version 1.0: Se desarrollo el login con su frontend y backend funcionando con microsoft authenticator`. |
| 2026-11-08 a 2026-11-09 — interfaz de acceso, correo y 2FA | `Frontend: home, login, registro y verificación 2FA`, `Backend: CORS para Vercel y .env.example`, seguidos de asuntos de corrección de correo, Microsoft Authenticator y seguridad. |
| 2026-11-09 a 2026-11-11 — reservas y mapa | `Arreglo seguridad`, y luego `Cambios para hacer reservas`, `Mapa interactivo en zona de inicio y Formulario para las reservas.` |
| 2026-11-09 a 2026-11-27 — preparación QA/documentación | Commits `PRUEBAS PARQUEADERO - TRIA`, actualizaciones de casos de uso/prueba y README, con estados de casos CP-15, CP-16 y CP-20 actualizados el 2026-11-30. Son evidencia de documentación/estado declarado, no una ejecución reproducible de pruebas en este análisis. |
| 2026-11-16 a 2026-11-17 — despliegue y limpieza | Asuntos `Desplegar AWS`, `Intento cambios desplegar aws`, `chore: agregar amplify.yml`, `chore: limpiar todos los archivos temporales y .env rastreados`, y documentación de despliegue AWS. Los mensajes por sí solos no prueban un despliegue activo. |
| 2026-11-18 a 2026-11-24 — roles, cobros y backend | `Roles`, `Modificacion base de datos para implementar roles`, correcciones de roles y pagos, y comentarios del backend. |
| 2026-11-27 a 2026-12-01 — cierre funcional/documental y mantenimiento | Actualización de casos de uso/prueba, corrección de pagos/facturas/salidas, cambios finales, `quitar venv del repo` e `Intentar desplegar`. Los numerosos commits `Agent host session …` se mantienen separados de hitos funcionales por su asunto. |

### 1.3 Tamaño aproximado del código

| Capa / regla de conteo | Archivos | Líneas físicas |
|---|---:|---:|
| Backend (`backend/app/`, archivos rastreados `.py`) | 20 | 4.978 |
| Frontend (`frontend/src/`, archivos rastreados `.js`, `.jsx`, `.css`) | 44 | 4.288 |
| Total de esas dos capas | 64 | 9.266 |

No se incluyen archivos de dependencias, documentación, archivos generados, configuración fuera de esas carpetas, ni fuentes no rastreadas. Los conteos de archivo rastreado en las carpetas completas `backend/` y `frontend/` suman 72; la diferencia son archivos que no entran en la regla de código anterior.

## 2. Inventario HTTP y contratos observables

Prefijos efectivos: se concatenan los prefijos de cada `APIRouter` con sus decoradores; los endpoints raíz `/` y `/estado` se declaran en `backend/app/main.py`. Los cuerpos se validan mediante los modelos Pydantic indicados en el código cuando corresponde. “Respuesta” resume el objeto, colección o archivo PDF del camino normal; las excepciones HTTP pueden producir respuestas de error adicionales.

Roles: **Público** significa sin dependencia de autenticación en el handler; **Autenticado** significa cualquier usuario con JWT válido y `token_version` vigente; **Cliente**, **Operador**, **Administrador**, **Superadmin** corresponden a dependencias RBAC del backend. Las restricciones de propiedad (reserva/parqueadero/usuario) aplican además del rol. El webhook está expuesto para notificaciones externas y no usa dependencia JWT.

### API raíz y autenticación (`backend/app/main.py`, `backend/app/routers/auth.py`)

| Método | Ruta completa | Router / origen | Rol(es) autorizados | Entrada principal | Respuesta normal |
|---|---|---|---|---|---|
| GET | `/` | Aplicación, `main.py` | Público | Ninguno | Objeto de bienvenida y estado del backend. |
| GET | `/estado` | Aplicación, `main.py` | Público | Ninguno | Objeto con backend activo y nombre de proyecto. |
| POST | `/auth/registrar` | `auth.py` | Público | JSON `nombre`, `correo`, `clave`, opcional `rol` (ignorado) | Mensaje de envío de código de correo; no crea aún al usuario. |
| POST | `/auth/verificar-correo` | `auth.py` | Público | JSON `correo`, `clave`, `codigo` de correo | `requiere_qr`, imagen QR base64 y mensaje para vincular autenticador. |
| POST | `/auth/confirmar-2fa` | `auth.py` (alias del mismo handler) | Público | Igual a `/auth/verificar-correo` | Igual a `/auth/verificar-correo`. |
| POST | `/auth/confirmar-autenticador` | `auth.py` | Público | JSON `correo`, `clave`, código TOTP | Mensaje de cuenta creada; persiste el usuario con rol `cliente`. |
| POST | `/auth/login` | `auth.py` | Público | JSON `correo`, `clave`; paso TOTP usa `codigo` y `desafio` | Primer paso: `requiere_codigo`, desafío y, para autenticador aún no vinculado, QR. Segundo paso: JWT y datos de usuario/rol. |
| POST | `/auth/revincular-2fa/solicitar` | `auth.py` | Público; valida correo y contraseña | JSON `correo`, `clave` | Mensaje de envío de código por correo. |
| POST | `/auth/revincular-2fa/verificar-codigo` | `auth.py` | Público; valida correo, contraseña y código de correo | JSON `correo`, `clave`, `codigo` | QR base64 para el nuevo autenticador. |
| POST | `/auth/revincular-2fa/finalizar` | `auth.py` | Público; valida correo, contraseña y TOTP nuevo | JSON `correo`, `clave`, `codigo` | Mensaje de autenticador revinculado. |
| POST | `/auth/logout` | `auth.py` | Autenticado (cualquier rol con JWT y `token_version` válidos) | Cabecera `Authorization: Bearer …` | Mensaje de sesión cerrada; incrementa `token_version`. |

### Parqueaderos, reservas, pagos y facturación

| Método | Ruta completa | Router / origen | Rol(es) autorizados | Entrada principal | Respuesta normal |
|---|---|---|---|---|---|
| GET | `/parqueaderos` | `parqueaderos.py`, router `router_parqueaderos` | Público | Ninguno | Lista de parqueaderos activos geolocalizados, tarifas, cargo de reserva y cupos disponibles. |
| POST | `/reservas` | `parqueaderos.py`, router `router_reservas` | Cliente | JSON `id_parqueadero`, `tipo_vehiculo`, `placa`, `fecha`, `hora_inicio`; `id_usuario` opcional y debe coincidir con el token | Reserva `sin_confirmar`, espacio, costo estimado y vencimiento de pago. |
| GET | `/reservas` | `parqueaderos.py`, router `router_reservas` | Cliente | Query opcional `id_usuario`, solo admite el usuario autenticado | Lista de reservas propias serializadas con estado, pago y vencimiento. |
| POST | `/reservas/{id_reserva}/cancelar` | `parqueaderos.py`, router `router_reservas` | Cliente propietario | Path `id_reserva`; sin body | Mensaje de cancelación; informa que un pago previo no se devuelve si la reserva ya estaba confirmada. |
| POST | `/pagos/reservas/{id_reserva}/crear` | `pagos.py` | Cliente propietario | Path `id_reserva`; sin body | `init_point`, `subtotal`, `iva`, `total` de la preferencia Checkout Pro. |
| POST | `/pagos/reservas/{id_reserva}/verificar` | `pagos.py` | Cliente propietario | Path `id_reserva`; query opcional `payment_id` | Estado de pago (`pagada`, estado de Mercado Pago y motivo); puede confirmar el pago consultando a Mercado Pago. |
| POST | `/pagos/webhook` | `pagos.py` | Emisor webhook externo; sin JWT | Query y/o JSON con tipo de evento y `id` de pago; cabeceras `x-signature`, `x-request-id` | `{"ok": true}` para evento irrelevante, sin ID o después de atender el aviso. La firma puede ser exigida mediante configuración. |
| GET | `/reservas/{id_reserva}/factura` | `facturas.py` | Cliente propietario de la reserva pagada | Path `id_reserva`; Bearer | Archivo PDF de factura (`application/pdf`). |
| POST | `/reservas/{id_reserva}/factura/enviar` | `facturas.py` | Cliente propietario de la reserva pagada | Path `id_reserva`; sin body | Mensaje de envío al correo del cliente; error 502 si el correo no se pudo enviar. |

### Perfil y vehículos (`backend/app/routers/usuarios.py`)

| Método | Ruta completa | Router / origen | Rol(es) autorizados | Entrada principal | Respuesta normal |
|---|---|---|---|---|---|
| GET | `/usuarios/me` | `usuarios.py` | Autenticado | Bearer | Datos de perfil, vehículos del cliente (vacío para otros roles) y resumen/puntos de fidelidad. |
| PUT | `/usuarios/me` | `usuarios.py` | Autenticado | JSON `nombre` (2–100 caracteres) | Mensaje y nombre actualizado. |
| GET | `/usuarios/me/vehiculos` | `usuarios.py` | Cliente | Bearer | Lista de placas, tipo y número de reservas asociado. |
| POST | `/usuarios/me/vehiculos` | `usuarios.py` | Cliente | JSON `placa`, `tipo_vehiculo` (`carro` o `moto`) | Mensaje y vehículo agregado; conflicto si placa ya está en uso. |
| DELETE | `/usuarios/me/vehiculos/{placa}` | `usuarios.py` | Cliente propietario | Path `placa` | Mensaje de eliminación; no permite borrar si tiene reserva activa, está dentro o el historial impide borrado. |

### Recomendaciones (`backend/app/routers/recomendaciones.py`)

| Método | Ruta completa | Router / origen | Rol(es) autorizados | Entrada principal | Respuesta normal |
|---|---|---|---|---|---|
| GET | `/recomendaciones` | `recomendaciones.py` | Cliente | Query opcionales `hora` (`HH:MM`), `fecha` (`AAAA-MM-DD`), `tipo_vehiculo`, `lat` [-90,90], `lng` [-180,180], `limite` [1,10], predeterminado 3 | Resultado del recomendador para parqueaderos, con motivos/puntuaciones/costos según la estructura del recomendador. |

### Operación (`backend/app/routers/operador.py`)

| Método | Ruta completa | Router / origen | Rol(es) autorizados | Entrada principal | Respuesta normal |
|---|---|---|---|---|---|
| GET | `/operador/reservas` | `operador.py` | Operador asignado a parqueadero | Query opcional `q` (placa o código); sin `q` lista el día local | Hasta 100 reservas pagadas de su parqueadero, con estado operativo. |
| POST | `/operador/reservas/{id_reserva}/ingreso` | `operador.py` | Operador del parqueadero de la reserva | Path `id_reserva`; sin body | Mensaje de ingreso registrado; verifica pago, ventana de entrada y espacio. |
| POST | `/operador/reservas/{id_reserva}/no-llego` | `operador.py` | Operador del parqueadero de la reserva | Path `id_reserva`; sin body | Mensaje indicando inasistencia y puntos descontados. |
| POST | `/operador/ingresos-ocasionales` | `operador.py` | Operador asignado | JSON `placa`, `tipo_vehiculo` | Mensaje e `id_registro` del vehículo sin reserva que ingresó. |
| GET | `/operador/vehiculos-dentro` | `operador.py` | Operador asignado | Bearer | Lista de vehículos dentro con registro, reserva/ocasional, minutos y tarifa. |
| GET | `/operador/vehiculos-dentro/{id_registro}/liquidacion` | `operador.py` | Operador del parqueadero del registro | Path `id_registro`; sin body | Vista previa: minutos, tarifa, tope, abono, subtotal, IVA y total; no persiste el cobro. |
| POST | `/operador/vehiculos-dentro/{id_registro}/salida` | `operador.py` | Operador del parqueadero del registro | Path `id_registro`; sin body | Registra salida/cobro; responde subtotal, IVA, total, minutos, registro y si se intentará enviar recibo por correo. |
| GET | `/operador/salidas/{id_registro}/recibo` | `operador.py` | Operador del parqueadero del registro y con salida completada | Path `id_registro`; Bearer | Archivo PDF de recibo de salida (`application/pdf`). |

### Administración de parqueaderos (`backend/app/routers/admin.py`)

| Método | Ruta completa | Router / origen | Rol(es) autorizados | Entrada principal | Respuesta normal |
|---|---|---|---|---|---|
| GET | `/admin/parqueaderos` | `admin.py` | Administrador propietario | Bearer | Lista de parqueaderos propios con horarios, tarifas, cupos y ocupación actual. |
| POST | `/admin/parqueaderos` | `admin.py` | Administrador | JSON `DatosParqueadero`: nombre, dirección/sector, latitud/longitud, apertura/cierre, tarifas de carro/moto y cupos | ID y mensaje de parqueadero creado. |
| PUT | `/admin/parqueaderos/{id_parqueadero}` | `admin.py` | Administrador propietario | Path `id_parqueadero` y el mismo `DatosParqueadero` | Mensaje de actualización. |
| GET | `/admin/operadores` | `admin.py` | Administrador | Bearer | Lista de operadores propios, estado y parqueadero asignado. |
| POST | `/admin/operadores` | `admin.py` | Administrador | JSON `nombre`, `correo`, `clave`, `id_parqueadero` propio | ID y mensaje de operador creado. |
| PATCH | `/admin/operadores/{id_operador}` | `admin.py` | Administrador del operador | Path `id_operador`; JSON parcial `activo` y/o `id_parqueadero` propio | Mensaje de operador actualizado. |
| GET | `/admin/metricas` | `admin.py` | Administrador | Query `dias` predeterminado 30, rango 7–90; `id_parqueadero` opcional y propio | JSON de ocupación, ingresos/IVA por día, reservas, vehículos, horas pico y totales. |
| GET | `/admin/reporte-pdf` | `admin.py` | Administrador | Mismas queries que `/admin/metricas` | PDF de reporte del parqueadero propio o de todos los propios. |
| GET | `/admin/suscripcion` | `admin.py` | Administrador, incluso en mora | Bearer | Estado, deuda/mora, valores base/IVA/total, vencimiento, días restantes e historial reciente. |
| POST | `/admin/suscripcion/pagar` | `admin.py` | Administrador, incluso en mora | Bearer; sin body | `init_point`, subtotal, IVA y total de Checkout Pro. |
| POST | `/admin/suscripcion/verificar` | `admin.py` | Administrador, incluso en mora | Query opcional `payment_id`; sin body | Estado del pago y objeto actualizado de suscripción. |

### Superadministración (`backend/app/routers/superadmin.py`)

| Método | Ruta completa | Router / origen | Rol(es) autorizados | Entrada principal | Respuesta normal |
|---|---|---|---|---|---|
| GET | `/superadmin/usuarios` | `superadmin.py` | Superadmin | Query opcional `rol` | Hasta 500 usuarios, incluyendo rol, estado y parqueadero. |
| POST | `/superadmin/usuarios` | `superadmin.py` | Superadmin | JSON `nombre`, `correo`, `clave`, `rol` (`administrador` o `superadmin`, predeterminado administrador) | ID y mensaje de cuenta creada; crea suscripción inicial si el rol es administrador. |
| PATCH | `/superadmin/usuarios/{id_usuario}` | `superadmin.py` | Superadmin | Path `id_usuario`; JSON `activo: bool` | Mensaje de cuenta activada/desactivada. No permite gestionar superadmin ni a sí mismo. |
| DELETE | `/superadmin/usuarios/{id_usuario}` | `superadmin.py` | Superadmin | Path `id_usuario`; sin body | Mensaje de eliminación definitiva y transaccional; bloquea cuentas superadmin/propia. |
| GET | `/superadmin/administradores` | `superadmin.py` | Superadmin | Bearer | Administradores con estado, parqueaderos y datos de suscripción. |
| PATCH | `/superadmin/administradores/{id_admin}/suscripcion` | `superadmin.py` | Superadmin | Path `id_admin`; JSON `valor_mensual` (entero >0 y ≤100.000.000) | Mensaje de actualización de valor mensual. |
| POST | `/superadmin/administradores/{id_admin}/registrar-pago` | `superadmin.py` | Superadmin | Path `id_admin`; sin body | Mensaje, fecha de vencimiento y total del pago manual (IVA incluido). |
| GET | `/superadmin/clientes` | `superadmin.py` | Superadmin | Bearer | Hasta 500 clientes con registro, reservas, compras y total pagado. |
| GET | `/superadmin/pagos` | `superadmin.py` | Superadmin | Query `limite` predeterminado 200, rango 1–1000 | Lista de pagos con fecha, cliente, parqueadero, reserva, valor, método y estado. |
| GET | `/superadmin/metricas` | `superadmin.py` | Superadmin | Query `dias` predeterminado 30, rango 7–90 | Métricas globales de ingresos/clientes/suscripciones, IVA, registros, rankings, roles y estados. |
| GET | `/superadmin/reporte-pdf` | `superadmin.py` | Superadmin | Query `dias` predeterminado 30, rango 7–90 | PDF de reporte global. |

**Conteo:** 56 rutas HTTP registradas, incluyendo las dos rutas de correo `/auth/verificar-correo` y `/auth/confirmar-2fa`, que comparten un handler. La suma incluye `/` y `/estado`.

## 3. Configuración y reglas de negocio

### 3.1 Variables declaradas en archivos `.env.example`

Los valores de ejemplo (incluidos marcadores) no se reproducen aquí. El propósito se deriva de las lecturas `os.getenv` y sus usos en el código.

| Archivo | Variable | Propósito técnico observado |
|---|---|---|
| `backend/.env.example` | `DATABASE_URL` | DSN PostgreSQL utilizado por `psycopg2` para abrir conexiones. |
| `backend/.env.example` | `JWT_SECRET` | Clave de firma/verificación JWT; `seguridad.py` exige que exista y tenga al menos 16 caracteres. |
| `backend/.env.example` | `CORREO_REMITENTE` | Identidad remitente de mensajes/correos del sistema. |
| `backend/.env.example` | `CORREO_CLAVE_APP` | Credencial de aplicación utilizada por el módulo de correo. |
| `backend/.env.example` | `ORIGENES_EXTRA` | Lista separada por comas de orígenes adicionales permitidos por CORS. |
| `backend/.env.example` | `FRONTEND_URL` | Origen de frontend para CORS y URL de retorno de Checkout Pro. |
| `backend/.env.example` | `BACKEND_URL` | URL base usada para notificación de pagos `/pagos/webhook`. |
| `backend/.env.example` | `MP_ACCESS_TOKEN` | Credencial del SDK para crear preferencias y consultar pagos en Mercado Pago. |
| `backend/.env.example` | `MP_WEBHOOK_SECRET` | Secreto con el que el SDK valida la firma del webhook. |
| `backend/.env.example` | `CARGO_RESERVA` | Subtotal del cargo inicial por reserva; valor predeterminado de código: 2.000 COP. |
| `backend/.env.example` | `MINUTOS_RETENCION` | Minutos posteriores a la llegada retenidos para la reserva; el ejemplo declara 60, el valor predeterminado en `config.py` es 20. |
| `backend/.env.example` | `MINUTOS_ANTES_INGRESO` | Minutos antes de la hora de llegada desde los que se admite ingreso; valor predeterminado: 15. |
| `backend/.env.example` | `PUNTOS_NO_SHOW` | Puntos que se descuentan por inasistencia; valor predeterminado: 20. |
| `backend/.env.example` | `MINUTOS_PAGO` | Plazo para pagar una reserva antes de vencer; valor predeterminado: 15. |
| `backend/.env.example` | `ABONAR_RESERVA` | Booleano que controla si pagos de reserva se descuentan como abono del cobro de salida; valor predeterminado: `false`. |
| `backend/.env.example` | `VALOR_SUSCRIPCION` | Subtotal mensual predeterminado de suscripción de administrador: 50.000 COP. |
| `backend/.env.example` | `DIAS_SUSCRIPCION` | Duración agregada a cada pago de suscripción; valor predeterminado: 30 días. |
| `backend/.env.example` | `PUNTOS_POR_RESERVA` | Puntos acreditados por una reserva completada con ingreso y salida; valor predeterminado: 10. |
| `backend/.env.example` | `MP_EXIGIR_FIRMA` | Booleano para exigir firma válida en notificaciones de Mercado Pago; predeterminado de código: `false`. |
| `frontend/.env.example` | `VITE_API_URL` | URL base de la API usada por los servicios HTTP frontend; fallback del código: `http://localhost:8000`. |

### 3.1.1 Configuración de compilación y repositorio

- `amplify.yml` configura `frontend` como raíz de la aplicación de Amplify; usa Node 20, ejecuta `npm ci` y `npm run build`, y publica `dist/` (con cache de `node_modules`). Es evidencia de configuración de pipeline, no de un despliegue existente.
- `frontend/vercel.json` reescribe cualquier ruta a `/index.html`, compatible con el enrutamiento SPA. No demuestra que exista un despliegue activo en Vercel.
- `frontend/vite.config.js` activa los plugins React y Tailwind CSS; no define proxy de API ni otros ajustes específicos. El paquete raíz solo declara dependencias Leaflet/react-leaflet, mientras que los scripts y dependencias de aplicación están en `frontend/package.json`.
- `.gitignore` excluye `.env`, entornos virtuales, `node_modules`, compilados y archivos `.pem`, y permite explícitamente rastrear `.env.example`. Esta regla no prueba por sí sola el estado histórico de secretos.

**Diferencias respecto de los defaults:** `config.py` define además `IVA_PORCENTAJE` (predeterminado 19), `VENTANA_OCUPACION_MIN` (240) y `NO_SHOW_AUTOMATICO` (`true`), no listados en `backend/.env.example`. La configuración de código establece `MINUTOS_RETENCION=20` por defecto mientras el archivo de ejemplo asigna 60. El comportamiento efectivo depende del entorno de ejecución y no se puede deducir del archivo de ejemplo aislado.

El backend también lee `MP_EXIGIR_FIRMA` (predeterminado `false`), `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET`, `FRONTEND_URL`, `BACKEND_URL`, `ORIGENES_EXTRA`, `JWT_SECRET`, `DATABASE_URL` y las variables de correo. `load_dotenv()` se ejecuta en `config.py` y `database.py`; no se infiere precedencia adicional más allá del comportamiento de `python-dotenv`.

### 3.2 Tarifas, IVA y reserva

- **IVA:** `IVA_PORCENTAJE` es un entero configurable, predeterminado 19. `calcular_iva(subtotal) = int(round(int(subtotal) × IVA_PORCENTAJE / 100))`; con el valor predeterminado, el cargo de reserva de 2.000 COP genera IVA de 380 COP y total 2.380 COP. El redondeo es el de `round` de Python.
- **Desglose desde subtotal:** `desglose_iva(subtotal=None)` selecciona `CARGO_RESERVA` si el argumento es `None`; devuelve `(base, iva, base + iva)`.
- **Recuperación desde total:** `subtotal_desde_total(total)` convierte a entero redondeado, calcula `base = int(round(total / (1 + IVA_PORCENTAJE / 100)))` y deriva `iva = total - base`.
- **Tarifa por permanencia:** minutos cobrados son `max(1, ceil((salida − entrada).total_seconds() / 60))`. `por_minutos = minutos × tarifa_minuto`; si `tarifa_plena > 0`, `base = min(por_minutos, tarifa_plena)`, si no, `base = por_minutos`. `subtotal = max(0, base − abono)`; `iva = calcular_iva(subtotal)`; `total = subtotal + iva`. `aplica_tope` es verdadero solo si `tarifa_plena > 0` y `por_minutos > tarifa_plena`.
- **Abono de reserva:** se considera en salida únicamente si `ABONAR_RESERVA` es verdadero y existe `id_reserva`; en tal caso se suma `valor` de pagos aprobados de origen reserva. El default es falso. La factura/cargo inicial de reserva no se descuenta por defecto de la tarifa final.
- **Creación de reserva:** el cargo es `desglose_iva()[2]`, con valor predeterminado 2.380 COP. La llegada debe ser futura, en formato `AAAA-MM-DD` + `HH:MM`, dentro del horario del parqueadero y con vehículo/placa compatibles.
- **Ventana del espacio:** la reserva bloquea su espacio desde `fecha_entrada − MINUTOS_ANTES_INGRESO` hasta `fecha_salida`; `fecha_salida` se define como llegada + `MINUTOS_RETENCION`. Con defaults de código: 15 minutos antes y 20 después, intervalo protegido `[llegada − 15 min, llegada + 20 min)`. El archivo de ejemplo sobreescribe solo el retardo posterior con 60.
- **Vehículos ya dentro:** `VENTANA_OCUPACION_MIN` (240 por defecto) controla hasta qué horizonte de llegadas futuras un vehículo actualmente dentro se considera ocupante al asignar reservas.
- **Pago de reserva:** `MINUTOS_PAGO` (15) limita la preferencia y la reserva sin confirmar; su vencimiento cambia estado a `vencida` (o `cancelada` si la base rechaza el estado) y libera el espacio.
- **No-Show:** si `NO_SHOW_AUTOMATICO` es verdadero, una reserva confirmada sin registro de entrada pasa a `no_llego` cuando `fecha_salida` (hora de llegada + retención) ya venció. El sistema retiene el cargo pagado y descuenta `PUNTOS_NO_SHOW` (20 por defecto), con mínimo de saldo cero. El operador puede marcar la inasistencia tras el fin de esa tolerancia. El cliente gana `PUNTOS_POR_RESERVA` (10 por defecto) al completar una reserva y registrar salida.

### 3.3 Suscripciones y mora

- Subtotal mensual predeterminado: `VALOR_SUSCRIPCION = 50.000` COP; duración: `DIAS_SUSCRIPCION = 30`; IVA usa el mismo `IVA_PORCENTAJE` (19 por defecto). Con defaults, IVA es 9.500 y total 59.500 COP.
- `registrar_pago_suscripcion` inserta total, subtotal, IVA, método, ID externo y fecha. Nuevo vencimiento: `inicio = max(vence_actual, ahora_utc)` si existe vencimiento, o `ahora_utc`; `nuevo_vence = inicio + DIAS_SUSCRIPCION`.
- `aplicar_mora` desactiva a administradores activos cuya fecha `vence` sea anterior a la hora UTC actual, marca `desactivado_por_mora = true` y desactiva sus parqueaderos.
- Para administrador desactivado solo por mora, el login permite entrar con indicador `en_mora`, pero las rutas administrativas requieren pago, salvo consulta y pago de suscripción, que usan `permitir_mora=True`. El pago exitoso reactiva al administrador y sus parqueaderos. No se observa una tasa o cargo adicional de mora: la regla implementada es desactivación por vencimiento.
- Crear una cuenta de administrador desde superadmin inserta una suscripción con vencimiento inicial `ahora + DIAS_SUSCRIPCION`; actualizar su valor mensual mediante `/superadmin/administradores/{id_admin}/suscripcion` también escribe `vence = ahora + DIAS_SUSCRIPCION`. Esos handlers no registran un pago en esa operación.

## 4. Catálogo de rutas y pantallas frontend

La tabla refleja rutas declaradas en `frontend/src/App.jsx`. Protección de ruta es cliente-side; autorización real de los datos/API la aplica el backend mediante dependencias RBAC. Las rutas `/cliente` y `/gestion` son redirecciones de compatibilidad; `*` redirige a `/`.

| Ruta frontend | Acceso configurado | Página renderizada / destino | Componentes y servicios JS principales |
|---|---|---|---|
| `/` | Público | `Home` | `HeaderPublico`; sin servicio API directo observado. |
| `/login` | Público | `Login` | `TarjetaAuth`; `services/api.js`: `pedirAcceso`. |
| `/registro` | Público | `Registro` | `TarjetaAuth`; `services/api.js`: `registrar`. |
| `/verificar` | Público | `Verificar2FA modo="login"` | `TarjetaAuth`; `services/api.js`: `iniciarSesion`, `guardarSesion`, `rutaPorRol`. |
| `/verificar-registro` | Público | `Verificar2FA modo="registro"` | `TarjetaAuth`; `services/api.js`: `confirmar2fa`, `confirmarAutenticador`. |
| `/revincular-2fa` | Público | `RevincularAuth` | `TarjetaAuth`; `services/api.js`: solicitar, verificar código y finalizar revinculación. |
| `/app/mapa` | Cliente (`RutaProtegida`) | `ClienteDashboard` | `Navbar`, `MapaParqueaderos`, `DetalleParqueadero`, `FormularioReserva`, `MisReservas`, `Recomendaciones`, `EsperaPago`; servicios de parqueaderos, reservas, pagos y perfil de `services/parqueaderos.js`. |
| `/app/historial` | Cliente | `HistorialReservas` | `Navbar`, `Avisos`, `MisReservas`; `services/parqueaderos.js`: reservas/perfil; `services/api.js`: sesión. |
| `/app/perfil` | Cliente | `Perfil` | `Navbar`, `Avisos`; `services/parqueaderos.js`: perfil y vehículos; `services/api.js`: sesión. |
| `/pago/resultado` | Cliente | `PagoResultado` | `Navbar`; `services/parqueaderos.js`: verificación/aviso entre pestañas; `services/facturas.js`: descargar/enviar factura. |
| `/operador` | Operador | `PanelOperador` | `Navbar`, `Tabs`, `Avisos`, `Modal`; `services/operador.js`: reservas, ingresos, vehículos dentro, liquidación, salida y recibo. |
| `/admin` | Administrador | `PanelAdmin` | `Navbar`, `Tabs`, `Avisos`, `TabParqueaderos`, `TabOperadores`, `TabMetricas`, `TabSuscripcion`; servicios `admin.js`, `api.js`; subcomponentes usan `EsperaPago` y `parqueaderos.js` para checkout/verificación. |
| `/superadmin` | Superadmin | `PanelSuperadmin` | `Navbar`, `Tabs`, `Avisos`, `Modal`, `Graficos`; `services/superadmin.js`: usuarios, administradores/suscripciones, clientes, pagos, métricas y PDF. |
| `/cliente` | Cualquier estado; redirección | Redirige a `/app/mapa` | No renderiza página. |
| `/gestion` | Cualquier estado; redirección | Redirige a `/login` | No renderiza página. |
| `*` | Cualquier estado; redirección | Redirige a `/` | No renderiza página. |

Componentes transversales observados en el árbol de páginas: `ErrorBoundary` envuelve las rutas y reinicia al cambiar `pathname`; `Navbar` emplea `services/api.js` y logout de `services/http.js`; llamadas HTTP protegidas comparten `services/http.js`. Las páginas protegidas redirigen al login si no hay sesión y a la ruta del rol normalizado si el usuario tiene otro rol.

## 5. Seguridad, manejo de errores y calidad observable

### 5.1 JWT, roles, contraseñas y sesiones

- `backend/app/utils/seguridad.py` firma tokens con algoritmo **HS256**. Claims observados: `sub` (ID usuario como texto), `rol`, `tv` (`token_version`), `iat` y `exp`. Duración: `VIGENCIA_TOKEN = 12 × 3600` segundos. La clave procede de `JWT_SECRET`; ausencia o menos de 16 caracteres produce error HTTP 500 explícito.
- El decodificador limita algoritmos permitidos a `["HS256"]`; maneja token vencido y token inválido como HTTP 401, y exige cabecera Bearer.
- `usuario_actual` consulta `token_version` en base de datos y compara con claim `tv`. Logout incrementa `token_version`, invalidando tokens anteriores aunque no hayan alcanzado su `exp`.
- Las dependencias de rol vuelven a leer en la base el usuario, rol, estado, parqueadero, mora y versión. Comparan el rol del token con el rol actual de DB; la autorización no se basa únicamente en el rol del JWT. Se normalizan alias como `admin` → `administrador` y variantes de superadministrador.
- El hash de contraseña se genera/verifica con **bcrypt** (`bcrypt.hashpw` con `gensalt` y `bcrypt.checkpw`) en registro y creación de usuarios. El endpoint de registro exige longitud mínima de 8 caracteres; el modelo no aplica aquí una política de complejidad adicional.
- Login comprueba correo/clave en el primer paso, aplica bloqueo temporal después de cinco fallos durante 10 minutos y exige un desafío aleatorio de un solo uso con vigencia de 5 minutos en el paso TOTP. Los contadores, desafíos, códigos pendientes y marcadores de código usado son diccionarios en memoria del proceso.

### 5.2 Autenticación de dos factores

- `pyotp` genera secretos base32 y TOTP; `qrcode` genera el QR de provisioning URI con emisor `TRIA`. `valid_window=0` significa que se acepta únicamente el intervalo TOTP actual (30 s). `ULTIMO_CODIGO_USADO` evita reutilizar el código durante su período. Se bloquean cinco intentos de código para registro/revinculación y login mantiene límite de fallos separado.
- Los códigos de email pendientes se guardan como SHA-256 y comparan con `hmac.compare_digest`; valen 600 s, tienen máximo cinco intentos y reenvío espaciado 60 s. Registro no persiste al usuario hasta que el correo y el autenticador se verifican. La revinculación también requiere correo/contraseña y termina verificando TOTP nuevo.
- Las estructuras de desafío, registro temporal, intentos y códigos usados son locales a memoria del proceso (no se ve persistencia compartida en DB); se borran al reiniciar el proceso y no se evidencia sincronización entre réplicas.

### 5.3 Excepciones, middleware y CORS

- `backend/app/main.py` registra middleware HTTP global `capturar_errores`: deja pasar la respuesta normal; para una excepción no controlada imprime método/ruta y traceback en stdout y responde HTTP 500 `{"detail":"Error interno del servidor"}`. No se observa un handler global personalizado para `HTTPException` ni para errores de validación Pydantic; se mantiene el tratamiento estándar de FastAPI.
- Los handlers de routers usan `HTTPException` para casos de validación, autorización, conflictos, no encontrado y errores de integración. Muchos bloques DB capturan excepción, ejecutan rollback cuando corresponde, escriben detalles con `print` y devuelven un mensaje HTTP genérico. El fallo de conexión en `database.py` se imprime y devuelve `None`; las rutas suelen responder HTTP 500 cuando no hay conexión.
- CORS permite explícitamente localhost en puertos 5173 y suma `ORIGENES_EXTRA` y `FRONTEND_URL` separados por coma; acepta credenciales, todos los métodos y todos los headers. El conjunto efectivo en despliegue depende de esas variables de entorno.
- El cliente HTTP frontend muestra mensajes de error del backend, convierte errores de red en mensaje de conexión y, ante HTTP 401 con sesión almacenada, borra la sesión y redirige a `/login`; un 403 no borra sesión. `ErrorBoundary` muestra una pantalla de error para fallos de render.

### 5.4 Pagos y validación de webhook

- `pagos.py` no confía en el payload de notificación para aceptar un cobro. Extrae el identificador de pago, consulta Mercado Pago con el SDK autenticado por `MP_ACCESS_TOKEN` y solo procesa respuesta HTTP 200 cuyo pago tenga estado `approved`.
- Si existen cabecera `x-signature` y `MP_WEBHOOK_SECRET`, valida firma mediante `WebhookSignatureValidator.validate(firma, x-request-id, id_pago, secreto)`. `MP_EXIGIR_FIRMA=true` (también `1`/`si`) rechaza firma inválida, ausente o secreto faltante con HTTP 401. Con el default `false`, el aviso puede aceptarse sin firma válida/configurada, pero el backend todavía consulta el pago directamente a Mercado Pago.
- Para reserva, valida referencia externa como `id_reserva`, existencia, estado/costo y que `transaction_amount` coincida con el valor esperado con tolerancia máxima de 0,01. Para suscripción, valida formato `SUSC-…`, rol de administrador y monto esperado con la misma tolerancia. El registro usa transacción DB, bloqueo de fila y evita duplicados mediante el ID externo de Mercado Pago.
- Un evento que no sea `payment` o no contenga ID recibe `{"ok": true}` sin procesar. Error al consultar Mercado Pago produce HTTP 500 para permitir reintento; pago no aprobado no cambia el estado. El endpoint de verificación del cliente/admin sirve de respaldo al webhook.

### 5.5 Evidencia de calidad y límites de verificación

- Validación de entrada observable: modelos Pydantic para perfiles, usuarios, datos de parqueadero, operadores y suscripciones; validaciones explícitas para placas, fecha/hora, latitud/longitud, tipos de vehículo y rangos de queries. Las restricciones RBAC y de propiedad están en el backend.
- La ejecución usa PostgreSQL mediante `psycopg2`; bibliotecas declaradas incluyen FastAPI, Pydantic, `python-dotenv`, `pyotp`, `qrcode`, bcrypt, PyJWT, SDK de Mercado Pago, `fpdf2` y Matplotlib. Frontend declara React 18, React Router 6, Vite 5, Leaflet/react-leaflet y Recharts.
- `frontend/package.json` define `dev`, `build` y `preview`, pero no declara script de test. Las dependencias frontend usan rangos semver; `backend/requirements.txt` no fija versiones exactas (la dependencia de Mercado Pago declara `>=3.6.0`). No se infiere reproducibilidad de instalación/compilación a partir de esos manifiestos.
- Los documentos de casos de prueba existentes son evidencia documental. No se ejecutó una suite ni se concluye cobertura, conformidad, certificación, robustez bajo concurrencia o disponibilidad operacional a partir de esta inspección.

## Trazabilidad de las principales fuentes

- Backend y registro de rutas: `backend/app/main.py`, `backend/app/routers/*.py`.
- Configuración y reglas: `backend/app/utils/config.py`, `tarifas.py`, `suscripciones.py`, `seguridad.py`, `backend/.env.example`, `frontend/.env.example`.
- Enrutamiento y consumo de API frontend: `frontend/src/App.jsx`, `frontend/src/pages/`, `frontend/src/components/`, `frontend/src/services/`.
- Dependencias y comandos frontend: `backend/requirements.txt`, `frontend/package.json`.
- Historial: `git log --all`, `git shortlog -sne --all`, `git branch -a`, `git rev-list --all --count`.
