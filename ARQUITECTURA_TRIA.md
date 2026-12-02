# Arquitectura de TRIA

## Alcance y criterio de evidencia

Esta descripción organiza la arquitectura observable en el código fuente del repositorio. Usa las vistas de contexto, lógica, dinámica e información para comunicar partes interesadas, responsabilidades, interfaces y datos, en línea con el enfoque de ciclo de vida de ISO/IEC/IEEE 15288 y con los conceptos de descripción, puntos de vista y preocupaciones de ISO/IEC/IEEE 42010. **No constituye una certificación de conformidad** con esas normas.

Se distingue entre:

- **Implementado/configurado en el repositorio:** comportamiento de código y ajustes presentes en archivos como `amplify.yml`.
- **Declarado en documentación:** topología descrita en `docs/README.md`, sin configuración de infraestructura que la verifique.
- **No evidenciado:** capacidades que no aparecen en código/configuración del repositorio. No se suponen por el proveedor de alojamiento o la base de datos.

Los archivos `.env` no se reproducen ni se incluyen sus valores. Los diagramas no contienen tokens, contraseñas ni credenciales.

## 1. Arquitectura integral: contenedores, despliegue e integraciones

**Punto de vista:** solución y contexto de ejecución. **Preocupaciones:** responsabilidades por rol, límites entre SPA/API/datos, despliegue, integraciones y protocolos. Las rutas listadas son las registradas en `backend/app`; los detalles de infraestructura marcados como documentales no se pueden verificar con manifiestos de despliegue.

```mermaid
flowchart LR
  subgraph ROLES["Roles de aplicación (RBAC)"]
    CLI["Cliente: mapa, búsqueda y recomendaciones; reserva, pago, perfil, vehículos e historial"]
    OPE["Operador: reservas; ingreso y No-Show; ingreso ocasional; liquidación, salida y recibo"]
    ADM["Admin: parqueaderos/espacios, operadores, métricas e informes, suscripción"]
    SUP["Superadmin: usuarios y administradores, clientes, pagos, suscripciones, métricas e informes"]
  end

  subgraph HOST["Entrega del frontend"]
    AMP["AWS Amplify: amplify.yml configura Node 20, npm ci, npm run build y artefactos frontend/dist"]
    VERCEL["frontend/vercel.json: rewrite SPA a index.html; no demuestra despliegue activo"]
    CDN["CloudFront: proxy/CDN descrito en docs/README.md; no hay configuración de CloudFront en el repositorio"]
  end

  subgraph FRONT["Contenedor frontend: SPA"]
    SPA["React 18 + Vite; Tailwind CSS; React Router"]
    VISTAS["Rutas por rol: Cliente /app/mapa, /app/historial, /app/perfil, /pago/resultado; Operador /operador; Admin /admin; Superadmin /superadmin"]
    CLIENT["Cliente: mapa Leaflet/react-leaflet, tiles OSM, formularios de reserva, paneles y flujos de pago"]
    CHARTS["Recharts para gráficas de interfaz"]
    FSERV["Servicios JS: api, http, parqueaderos, operador, admin, superadmin y facturas; VITE_API_URL"]
  end

  subgraph BACKDEP["Despliegue del backend (declarado, no aprovisionado aquí)"]
    EC2["AWS EC2 + Uvicorn: descritos en docs/README.md; no hay manifiesto/servicio de EC2 en el repositorio"]
    CF["CloudFront hacia API HTTPS: descrito en docs/README.md; no hay distribución/configuración desplegable aquí"]
  end

  subgraph API["Contenedor backend: FastAPI"]
    MAIN["app/main.py: aplicación, CORS e inclusión de routers"]
    AUTH["/auth: POST /registrar, /verificar-correo, /confirmar-2fa, /confirmar-autenticador, /login, /revincular-2fa/solicitar, /revincular-2fa/verificar-codigo, /revincular-2fa/finalizar, /logout"]
    PARK["GET /parqueaderos; POST /reservas; GET /reservas; POST /reservas/{id_reserva}/cancelar"]
    PAY["/pagos: POST /reservas/{id_reserva}/crear, /webhook, /reservas/{id_reserva}/verificar"]
    OPS["/operador: GET /reservas, POST /reservas/{id_reserva}/ingreso, /reservas/{id_reserva}/no-llego, /ingresos-ocasionales, GET /vehiculos-dentro, GET /vehiculos-dentro/{id_registro}/liquidacion, POST /vehiculos-dentro/{id_registro}/salida, GET /salidas/{id_registro}/recibo"]
    ADMIN["/admin: GET /parqueaderos, POST /parqueaderos, PUT /parqueaderos/{id_parqueadero}, GET /operadores, POST /operadores, PATCH /operadores/{id_operador}, GET /metricas, GET /reporte-pdf, GET /suscripcion, POST /suscripcion/pagar, POST /suscripcion/verificar"]
    SUPER["/superadmin: GET /usuarios, POST /usuarios, PATCH /usuarios/{id_usuario}, DELETE /usuarios/{id_usuario}, GET /administradores, PATCH /administradores/{id_admin}/suscripcion, POST /administradores/{id_admin}/registrar-pago, GET /clientes, GET /pagos, GET /metricas, GET /reporte-pdf"]
    USER["/usuarios: GET /me, PUT /me, GET /me/vehiculos, POST /me/vehiculos, DELETE /me/vehiculos/{placa}"]
    REC["GET /recomendaciones"]
    INV["/reservas: GET /{id_reserva}/factura, POST /{id_reserva}/factura/enviar"]
    HEALTH["GET / y GET /estado"]
    CORE["Servicios internos: JWT/RBAC; correo SMTP; TOTP/QR; tarifas e IVA; suscripciones; recomendador; PDF e informes"]
  end

  subgraph DATA["Persistencia"]
    PG["PostgreSQL accesible mediante DATABASE_URL y psycopg2; documentación identifica Supabase como proveedor"]
  end

  subgraph EXTERNAL["Servicios externos observados"]
    MP["Mercado Pago: Checkout Pro, consulta de pagos y notificaciones"]
    OSM["OpenStreetMap: tiles raster HTTPS"]
    SMTP["Correo saliente: SMTP Brevo STARTTLS o Gmail SMTP_SSL"]
    TOTP["Microsoft Authenticator u otra app TOTP: escaneo de QR y códigos; no hay API de Microsoft"]
  end

  CLI --> SPA
  OPE --> SPA
  ADM --> SPA
  SUP --> SPA
  AMP --> SPA
  VERCEL -.-> SPA
  SPA --> VISTAS
  VISTAS --> CLIENT
  VISTAS --> FSERV
  CLIENT --> OSM
  CLIENT --> CHARTS
  SPA --> GOOGLE
  FSERV -.->|"Ruta proxy/CDN descrita en README, no configurada aquí"| CF
  CF -.->|"Proxy documentado, no configurado aquí"| EC2
  FSERV -->|"HTTP(S) REST/JSON; VITE_API_URL"| MAIN
  MAIN --> AUTH
  MAIN --> PARK
  MAIN --> PAY
  MAIN --> OPS
  MAIN --> ADMIN
  MAIN --> SUPER
  MAIN --> USER
  MAIN --> REC
  MAIN --> INV
  MAIN --> HEALTH
  AUTH --> CORE
  PARK --> CORE
  PAY --> CORE
  OPS --> CORE
  ADMIN --> CORE
  SUPER --> CORE
  REC --> CORE
  INV --> CORE
  CORE -->|"SQL sobre conexión PostgreSQL"| PG
  AUTH -->|"HTTPS POST siteverify"| GOOGLE
  PAY -->|"API REST mediante SDK; crear preferencia y consultar pago"| MP
  MP -->|"Webhook/IPN HTTP POST a /pagos/webhook"| PAY
  SPA -->|"abre init_point en pestaña nueva"| MP
  CORE -->|"SMTP con TLS"| SMTP
  AUTH -->|"QR provisioning URI; TOTP validado localmente"| TOTP
```

### Explicación técnica

- **Frontend:** el build de Amplify sí está definido en `amplify.yml` (Node 20, instalación reproducible con `npm ci`, build Vite y artefactos `dist`). Las dependencias reales de la SPA están en `frontend/package.json`: React/React DOM, React Router, Leaflet/react-leaflet, Recharts, Vite, Tailwind y el plugin React de Vite. El mapa solicita tiles de `tile.openstreetmap.org`; no se observa una API de geocodificación de OSM.
- **Roles y autorización:** `frontend/src/App.jsx` limita vistas por rol, y `backend/app/utils/seguridad.py` valida JWT y vuelve a comprobar rol/estado contra `public.usuarios`. La verificación de frontend no sustituye la autorización del backend. Los cuatro roles efectivos son `cliente`, `operador`, `administrador` (etiquetado Admin en la interfaz) y `superadmin`.
- **Backend:** FastAPI registra todos los routers indicados y CORS admite localhost:5173 y los orígenes de `ORIGENES_EXTRA`/`FRONTEND_URL`. Uvicorn y la plataforma EC2 aparecen en dependencias/documentación, pero no hay definición de servicio, imagen, infraestructura ni comando de despliegue de EC2 en el repositorio.
- **Límite de base de datos:** el backend abre PostgreSQL directamente con `psycopg2.connect(DATABASE_URL)` y emite SQL contra `public.*`. La documentación identifica Supabase como alojamiento. No se encontró uso de Supabase Auth, SDK Supabase ni políticas RLS en el código; su existencia o estado en el proyecto remoto no se puede determinar desde este repositorio.
- **Integraciones:** Mercado Pago recibe preferencias, devuelve `init_point` y notifica el endpoint webhook; el webhook consulta el pago directamente antes de persistirlo. Microsoft Authenticator no se integra por API: TRIA genera un secreto TOTP/QR y verifica los códigos con `pyotp`. El correo se envía por SMTP mediante Brevo o Gmail.
- **Límites funcionales:** las recomendaciones son un cálculo en Python a demanda a partir de historial, disponibilidad, proximidad, coste y popularidad; no hay librería de ML ni entrenamiento persistente. Las métricas se consultan y los informes PDF se generan bajo petición; no se observa una tarea automática que los regenere tras cada operación.

### Endpoints HTTP registrados

Las rutas agrupadas en el diagrama incluyen todos los decoradores de los routers. Adicionalmente, `app/main.py` registra `GET /` y `GET /estado`. `POST /auth/verificar-correo` y `POST /auth/confirmar-2fa` son alias al mismo manejador. Las facturas comparten el prefijo `/reservas`.

## 2. Componentes del backend: vista lógica

**Punto de vista:** descomposición lógica. **Preocupaciones:** qué módulo valida, procesa, calcula, persiste o integra cada flujo y qué dependencias cruza.

```mermaid
flowchart TB
  MAIN["app/main.py: FastAPI, middleware de error, CORS y montaje"]
  DB["app/database.py: conexión psycopg2 a DATABASE_URL"]
  DTO["Modelos de entrada Pydantic definidos en routers; no hay ORM/modelos persistentes"]

  subgraph ROUTERS["app/routers"]
    R_AUTH["auth.py: registro, correo, login, TOTP, JWT, logout y revinculación 2FA"]
    R_PARK["parqueaderos.py: mapa/cupos, reservas, expiración y No-Show automático"]
    R_PAY["pagos.py: preferencias Mercado Pago, webhook, verificación y registro de pagos"]
    R_OP["operador.py: ingreso, No-Show, vehículos dentro, liquidación/salida"]
    R_ADMIN["admin.py: parqueaderos, espacios, operadores, suscripción y métricas"]
    R_SUPER["superadmin.py: administración global, pagos, métricas y reporte"]
    R_USER["usuarios.py: perfil, vehículos y puntos de fidelidad"]
    R_REC["recomendaciones.py: preparación de historial/popularidad y consulta del recomendador"]
    R_FACT["facturas.py: factura de reserva y recibo PDF de salida"]
  end

  subgraph UTILS["app/utils"]
    SEC["seguridad.py: JWT HS256, token_version, normalización RBAC y controles"]
    EMAIL["correo.py: correo de verificación, QR, facturas y recibos por SMTP"]
    TARIFF["tarifas.py: tarifas minuto/plena, minutos y liquidación con IVA"]
    CONFIG["config.py: valores operativos, estados y funciones IVA/SQL"]
    SUBS["suscripciones.py: vencimientos, mora, pagos y reactivación"]
    RECOMMENDER["recomendador.py: perfil histórico y puntuación de candidatos"]
    REPORTS["reportes.py: gráficas Matplotlib y PDF FPDF"]
    USERS["usuarios.py: creación de usuario con bcrypt y secreto TOTP"]
  end

  PG["PostgreSQL public.* (proveedor documentado: Supabase)"]
  EXT_MP["Mercado Pago SDK"]
  EXT_MAIL["SMTP Brevo o Gmail"]
  EXT_TOTP["App TOTP del usuario; sin API externa"]

  MAIN --> R_AUTH
  MAIN --> R_PARK
  MAIN --> R_PAY
  MAIN --> R_OP
  MAIN --> R_ADMIN
  MAIN --> R_SUPER
  MAIN --> R_USER
  MAIN --> R_REC
  MAIN --> R_FACT
  DTO -.-> R_AUTH
  DTO -.-> R_PARK
  DTO -.-> R_OP
  DTO -.-> R_ADMIN
  DTO -.-> R_SUPER
  R_AUTH --> DB
  R_PARK --> DB
  R_PAY --> DB
  R_OP --> DB
  R_ADMIN --> DB
  R_SUPER --> DB
  R_USER --> DB
  R_REC --> DB
  R_FACT --> DB
  R_AUTH --> SEC
  R_AUTH --> EMAIL
  R_AUTH --> USERS
  R_AUTH --> EXT_TOTP
  R_PARK --> CONFIG
  R_PARK --> TARIFF
  R_PARK --> SEC
  R_PAY --> EXT_MP
  R_PAY --> R_FACT
  R_PAY --> EMAIL
  R_PAY --> SUBS
  R_OP --> TARIFF
  R_OP --> CONFIG
  R_OP --> R_FACT
  R_OP --> EMAIL
  R_ADMIN --> SUBS
  R_ADMIN --> REPORTS
  R_ADMIN --> TARIFF
  R_SUPER --> SUBS
  R_SUPER --> REPORTS
  R_SUPER --> USERS
  R_REC --> RECOMMENDER
  R_REC --> R_PARK
  R_FACT --> TARIFF
  SEC --> DB
  EMAIL --> EXT_MAIL
  DB --> PG
```

### Explicación técnica

La aplicación tiene nueve routers de dominio y una capa `utils` funcional; las rutas trabajan con cursores SQL, no con repositorios ni un ORM. Los DTO Pydantic viven en `auth.py`, `parqueaderos.py`, `operador.py`, `usuarios.py`, `admin.py` y `superadmin.py`. Los módulos de tarifas/configuración y seguridad son compartidos por los routers; la generación de PDF de reserva/salida reside en `facturas.py`, mientras `reportes.py` compone los informes de métricas.

No hay directorio de modelos, archivos de migración SQL ni sentencias `CREATE TABLE` en el código del backend observado. `pagos.py` menciona `docs/migracion_iva_ia.sql` en un mensaje de error, pero ese archivo no está presente en el repositorio. Por tanto, las columnas del ERD siguiente son las que el código consulta/modifica, no una especificación DDL completa.

### Inventario de módulos inspeccionados

- `backend/app/`: `main.py`, `database.py`; routers `admin.py`, `auth.py`, `facturas.py`, `operador.py`, `pagos.py`, `parqueaderos.py`, `recomendaciones.py`, `superadmin.py`, `usuarios.py`; utilidades `config.py`, `correo.py`, `recomendador.py`, `reportes.py`, `seguridad.py`, `suscripciones.py`, `tarifas.py`, `usuarios.py`.
- `frontend/`: `index.html` sirve el shell de la SPA. En `src/`: `App.jsx`, `main.jsx`, `index.css`; páginas `ClienteDashboard.jsx`, `HistorialReservas.jsx`, `Home.jsx`, `Login.jsx`, `PagoResultado.jsx`, `PanelAdmin.jsx`, `PanelOperador.jsx`, `PanelSuperadmin.jsx`, `Perfil.jsx`, `Registro.jsx`, `RevincularAuth.jsx`, `Verificar2FA.jsx`; servicios `admin.js`, `api.js`, `facturas.js`, `http.js`, `operador.js`, `parqueaderos.js`, `roles.js`, `superadmin.js`; utilidad `utils/reservas.js`.
- `frontend/src/components/`: `Avisos.jsx`, `DetalleParqueadero.jsx`, `ErrorBoundary.jsx`, `EsperaPago.jsx`, `FormularioReserva.jsx`, `Graficos.jsx`, `HeaderPublico.jsx`, `MapaParqueaderos.jsx`, `MisReservas.jsx`, `Modal.jsx`, `Navbar.jsx`, `Recomendaciones.jsx`, `Tabs.jsx`, `TarjetaAuth.jsx`, `estilos.js`; administración: `TabMetricas.jsx`, `TabOperadores.jsx`, `TabParqueaderos.jsx`, `TabSuscripcion.jsx`.
- Dependencias Python declaradas en `backend/requirements.txt`: FastAPI, Uvicorn, psycopg2-binary, python-dotenv, Pydantic[email], pyotp, qrcode[pil], bcrypt, PyJWT, mercadopago, fpdf2 y matplotlib. Los manifiestos frontend/root declaran React, React DOM, React Router, Leaflet, React-Leaflet, Recharts, Vite, plugin React de Vite, Tailwind CSS, `@tailwindcss/vite` y `@types/leaflet`.
- Configuración presente: `amplify.yml`, `frontend/vercel.json`, `frontend/vite.config.js`, `.env.example` del backend y frontend, `package.json`/`package-lock.json` raíz y `frontend/package.json`. El archivo de configuración de Vercel define un rewrite SPA; no prueba que exista un despliegue activo en Vercel.

## 3. Flujo operacional end-to-end: vista dinámica

**Punto de vista:** interacción temporal. **Preocupaciones:** controles de autenticación, reserva, conciliación de pago, operación física, cálculo, comprobantes y actualización de las lecturas analíticas.

```mermaid
sequenceDiagram
  autonumber
  actor Cliente
  participant SPA as React SPA
  participant API as FastAPI
  participant SMTP as SMTP
  participant TOTP as Authenticator TOTP
  participant DB as PostgreSQL
  participant MP as Mercado Pago
  actor Operador
  participant Panel as Panel Operador

  Cliente->>SPA: Completa registro con datos
  SPA->>API: POST /auth/registrar con datos
  API->>SMTP: Envia codigo de verificacion por correo
  Cliente->>SPA: Escribe codigo de correo
  SPA->>API: POST /auth/confirmar-2fa
  API-->>SPA: QR TOTP, registro sigue pendiente en memoria
  Cliente->>TOTP: Escanea QR y genera codigo de 6 digitos
  SPA->>API: POST /auth/confirmar-autenticador
  API->>DB: Inserta usuario con rol cliente y secreto TOTP

  Cliente->>SPA: Inicia sesion con correo y clave
  SPA->>API: POST /auth/login paso 1
  API-->>SPA: Desafio temporal para paso TOTP
  Cliente->>TOTP: Obtiene codigo TOTP
  SPA->>API: POST /auth/login paso 2 con desafio y codigo
  API->>DB: Comprueba usuario, rol, estado y token_version
  API-->>SPA: JWT y usuario, SPA conserva sesion en localStorage

  SPA->>API: GET /parqueaderos y GET /recomendaciones
  API->>DB: Lee cupos, tarifas e historial de reservas
  API-->>SPA: Parqueaderos y recomendaciones calculadas
  SPA-->>Cliente: Presenta mapa Leaflet/OSM y opciones
  Cliente->>SPA: Elige parqueadero, placa, vehiculo, fecha y llegada
  SPA->>API: POST /reservas
  API->>DB: Valida y aparta espacio, estado sin_confirmar, total base $2.000 + IVA $380
  API-->>SPA: Reserva y plazo de pago (15 minutos por defecto)
  SPA->>API: POST /pagos/reservas/{id_reserva}/crear
  API->>MP: Crea preferencia Checkout Pro por $2.380 COP
  MP-->>API: init_point
  API-->>SPA: Devuelve init_point
  SPA->>MP: Abre checkout alojado en pestaña nueva
  MP->>API: POST /pagos/webhook con identificador de pago
  API->>MP: Consulta el pago y valida estado/monto
  API->>DB: Registra pago aprobado y cambia reserva a confirmada
  API->>SMTP: Envia factura PDF al cliente y, si hay correo, al admin
  SPA->>API: POST /pagos/reservas/{id_reserva}/verificar como respaldo/consulta
  API->>MP: Busca estado del pago por referencia
  SPA-->>Cliente: Refresca reserva y estado de pago

  Operador->>Panel: Busca reserva del parqueadero asignado
  Panel->>API: GET /operador/reservas
  API->>DB: Lee reservas pagadas del parqueadero del operador
  API-->>Panel: Reservas para validar
  Panel->>API: POST /operador/reservas/{id_reserva}/ingreso
  API->>DB: Registra entrada y estado en_parqueadero
  opt Cliente no llega dentro de la tolerancia
    Operador->>Panel: Marca No-Show
    Panel->>API: POST /operador/reservas/{id_reserva}/no-llego
    API->>DB: Marca no_llego, descuenta puntos y libera el espacio
  end
  Operador->>Panel: Consulta liquidacion y registra salida
  Panel->>API: GET /operador/vehiculos-dentro/{id_registro}/liquidacion
  API-->>Panel: Minutos, tarifas, subtotal, IVA y total calculados
  Panel->>API: POST /operador/vehiculos-dentro/{id_registro}/salida
  API->>DB: Calcula min(minutos x tarifa minuto, tarifa plena) + IVA 19%, registra pago de salida en efectivo
  API->>DB: Marca reserva finalizada y suma puntos si el ingreso fue con reserva
  API->>SMTP: Envia recibo PDF en segundo plano si el cliente tiene correo
  Panel->>API: GET /operador/salidas/{id_registro}/recibo
  API->>DB: Lee salida y pago aprobado
  API-->>Panel: PDF del recibo

  SPA->>API: GET /recomendaciones o GET /admin/metricas /superadmin/metricas
  API->>DB: Lee historial, reservas, pagos y disponibilidad actual
  API-->>SPA: Perfil/puntuaciones calculados o series de métricas
  SPA-->>Cliente: Recomendaciones en interfaz, paneles grafican métricas
  SPA->>API: GET /admin/reporte-pdf o GET /superadmin/reporte-pdf
  API->>DB: Consulta datos agregados
  API-->>SPA: PDF generado bajo demanda con Matplotlib/FPDF
```

### Explicación técnica

El registro público crea clientes y solo persiste al confirmar el TOTP; el código de correo y los pendientes se mantienen en memoria del proceso. El inicio de sesión usa un primer paso de correo/clave y un segundo con desafío de un solo uso y TOTP. Los tokens son JWT de 12 horas según `seguridad.py`; el servidor revalida el rol y `token_version` contra PostgreSQL.

El valor predeterminado del cargo de reserva es COP $2.000 antes de IVA (19% = COP $380; total COP $2.380). Una reserva comienza `sin_confirmar`, se vence si no se paga dentro del plazo configurado (15 minutos por defecto), y el pago solo se registra como aprobado tras consultar Mercado Pago y verificar la referencia/monto. El webhook está implementado; la exigencia de firma depende de configuración (`MP_EXIGIR_FIRMA`).

La ventana de ingreso empieza 15 minutos antes de la llegada y se extiende por `MINUTOS_RETENCION`: el valor por defecto de `config.py` es 20 minutos, pero `backend/.env.example` muestra una configuración de 60 minutos. El valor efectivo depende del entorno y no se puede afirmar sin consultar su configuración privada. El No-Show manual o automático (activado por defecto) descuenta hasta 20 puntos sin bajar de cero. A la salida se cobran minutos redondeados hacia arriba, con tope de tarifa plena y 19% IVA. Aunque el cargo de reserva está registrado, por defecto no se abona al cobro de salida (`ABONAR_RESERVA=false`).

La reserva completa aumenta puntos al salir; la entrada ocasional no contiene reserva asociada. El pago de salida se registra con método `efectivo`. El recibo PDF se genera al solicitarlo; el envío por correo se intenta tras la operación. Las recomendaciones se vuelven a calcular desde datos almacenados cuando se solicita el endpoint: **no hay actualización ni entrenamiento de un modelo persistente**. Los reportes/gráficas tampoco se ejecutan automáticamente después del pago.

## 4. Modelo de datos: vista de información

**Punto de vista:** información persistida e identificadores de relación. **Preocupaciones:** datos centrales del dominio y cómo los relaciona el SQL de la aplicación.

```mermaid
erDiagram
  USUARIOS {
    int id_usuario
    string id_microsoft
    string nombre
    string correo
    string contrasena
    string rol
    int puntos_fidelidad
    int contador_cancelaciones
    string secreto_2fa
    boolean dos_fa_activo
    boolean activo
    boolean desactivado_por_mora
    int token_version
    int id_parqueadero
    datetime fecha_registro
  }

  PARQUEADEROS {
    int id_parqueadero
    int id_usuario
    string nombre
    string sector
    string direccion
    float latitud
    float longitud
    time apertura
    time cierre
    boolean activo
    int tarifa_minuto_carro
    int tarifa_plena_carro
    int tarifa_minuto_moto
    int tarifa_plena_moto
  }

  ESPACIO {
    int id_espacio
    int id_parqueadero
    string numero_espacio
    string tipo_vehiculo
    string estado
  }

  VEHICULOS {
    string placa
    int id_usuario
    string tipo_vehiculo
  }

  RESERVAS {
    int id_reserva
    int id_usuario
    int id_espacio
    string placa
    datetime fecha_entrada
    datetime fecha_salida
    datetime fecha_creacion
    string estado
    int costo_estimado
    int monto_liquidado
  }

  ENTRADAS_SALIDAS {
    int id_registro
    string placa
    int id_espacio
    int id_usuario
    int id_reserva
    datetime fecha_hora_entrada
    datetime fecha_hora_salida
    int monto_cobrado
  }

  PAGOS {
    int id_pago
    int id_usuario
    int id_reserva
    int id_registro
    int id_parqueadero
    int valor
    int subtotal
    int iva
    string metodo_pago
    string estado_pago
    string id_mp
    string origen
    datetime fecha_pago
  }

  SUSCRIPCIONES {
    int id_usuario
    int valor_mensual
    datetime fecha_pago
    datetime vence
    string ultima_referencia
  }

  PAGOS_SUSCRIPCION {
    int id_usuario
    int valor
    int subtotal
    int iva
    string metodo_pago
    string id_mp
    datetime fecha_pago
  }

  USUARIOS ||--o{ PARQUEADEROS : administra
  PARQUEADEROS ||--o{ USUARIOS : asigna_operadores_por_id_parqueadero
  PARQUEADEROS ||--o{ ESPACIO : contiene
  USUARIOS ||--o{ VEHICULOS : registra
  USUARIOS ||--o{ RESERVAS : solicita
  ESPACIO ||--o{ RESERVAS : asignado_a
  USUARIOS ||--o{ ENTRADAS_SALIDAS : conduce
  RESERVAS ||--o| ENTRADAS_SALIDAS : puede_generar
  ESPACIO ||--o{ ENTRADAS_SALIDAS : ocupa
  USUARIOS ||--o{ PAGOS : realiza
  RESERVAS ||--o{ PAGOS : cobra_reserva
  ENTRADAS_SALIDAS ||--o{ PAGOS : cobra_salida
  PARQUEADEROS ||--o{ PAGOS : recibe
  USUARIOS ||--o| SUSCRIPCIONES : tiene
  USUARIOS ||--o{ PAGOS_SUSCRIPCION : paga
```

### Explicación técnica y límites del ERD

Las entidades y atributos anteriores proceden de `SELECT`, `INSERT` y `UPDATE` contra `public.*`; los enlaces corresponden a joins/condiciones de referencia del código (por ejemplo, `reservas.id_espacio = espacio.id_espacio`, `espacio.id_parqueadero = parqueaderos.id_parqueadero` y `pagos.id_reserva = reservas.id_reserva`). Las relaciones expresan el modelo lógico que usa la aplicación, **no certifican cardinalidades, restricciones, nulabilidad ni claves foráneas del esquema remoto**.

En la entidad `USUARIOS`, el nombre legible `dos_fa_activo` representa la columna SQL `"2fa_activo"` (el nombre real comienza con dígito y va entre comillas en las consultas).

`id_usuario` en `entradas_salidas` y `pagos` puede quedar sin valor para operaciones ocasionales, y `id_reserva` también puede ser nulo en dichos registros. Las tarifas se leen y escriben como columnas de `parqueaderos`; el código no demuestra una tabla de tarifas normalizada. `superadmin.py` contiene una limpieza condicional de `public.tarifas`, lo que no basta para afirmar que esa tabla sea parte del esquema activo.

No se declara un cliente Supabase ni se usa Supabase Auth/RLS: la app accede directamente al endpoint PostgreSQL configurado por `DATABASE_URL`. El DDL, políticas RLS, claves foráneas y migraciones del proyecto alojado deben verificarse en el proveedor de base de datos; no se deducen de este diagrama.

## 5. Diagrama de sistemas y subsistemas

**Punto de vista:** descomposición jerárquica del sistema de interés. Los subsistemas agrupan responsabilidades implementadas en los módulos existentes; no implican servicios o procesos desplegados por separado. Los proveedores externos se muestran fuera del límite de TRIA.

```mermaid
flowchart TB
  TRIA["Sistema TRIA: gestión de parqueaderos, reservas y pagos"]

  subgraph INTERNAL["Límite lógico del sistema TRIA"]
    subgraph FRONT["Subsistema frontend"]
      SPA["SPA React: shell, navegación y control de rutas por rol"]
      AUTHUI["Experiencia de autenticación: registro, login y 2FA"]
      CLIENTUI["Experiencia cliente: mapa, parqueaderos, reservas, pagos y perfil"]
      STAFFUI["Experiencia operativa: panel Operador, Admin y Superadmin"]
      FESVC["Servicios frontend: HTTP/JSON, sesión JWT y descargas"]
      SPA --> AUTHUI
      SPA --> CLIENTUI
      SPA --> STAFFUI
      AUTHUI --> FESVC
      CLIENTUI --> FESVC
      STAFFUI --> FESVC
    end

    subgraph BACK["Subsistema backend FastAPI"]
      API["API REST, CORS y validación de solicitudes"]
      IDENTITY["Identidad y acceso: autenticación, JWT, RBAC y token_version"]
      PARKING["Operación de parqueaderos: espacios, disponibilidad y reservas"]
      PAYMENT["Pagos, IVA y suscripciones"]
      CHECKIN["Operación en sitio: ingreso, No-Show, liquidación y salida"]
      ANALYTICS["Recomendaciones, métricas e informes"]
      DOCUMENTS["Facturas y recibos PDF"]
      MESSAGING["Correo transaccional"]
      API --> IDENTITY
      API --> PARKING
      API --> PAYMENT
      API --> CHECKIN
      API --> ANALYTICS
      API --> DOCUMENTS
      IDENTITY --> MESSAGING
      PAYMENT --> DOCUMENTS
      PAYMENT --> MESSAGING
      CHECKIN --> DOCUMENTS
      CHECKIN --> MESSAGING
    end

    DATAACCESS["Subsistema de persistencia en la aplicación: database.py y consultas SQL con psycopg2"]
    TRIA --> SPA
    TRIA --> API
    TRIA --> DATAACCESS
    API --> DATAACCESS
  end

  subgraph PLATFORM["Plataforma de ejecución y alojamiento"]
    AMPLIFY["AWS Amplify: build y artefactos configurados en amplify.yml"]
    EC2["AWS EC2/Uvicorn: descritos en docs/README.md, sin despliegue ejecutable en el repo"]
    CLOUDFRONT["AWS CloudFront: proxy/CDN descrito en docs/README.md, sin configuración en el repo"]
  end

  subgraph PROVIDERS["Sistemas y servicios externos"]
    POSTGRES["PostgreSQL: conexión DATABASE_URL; Supabase es el proveedor indicado en documentación"]
    MERCADOPAGO["Mercado Pago: Checkout Pro, consulta de pagos y webhook/IPN"]
    OSMTILES["OpenStreetMap tiles"]
    EMAIL["SMTP Brevo o Gmail"]
    AUTHAPP["Microsoft Authenticator u otra aplicación compatible con TOTP"]
  end

  AMPLIFY -.-> SPA
  CLOUDFRONT -.-> EC2
  EC2 -.-> API
  DATAACCESS -->|"Protocolo PostgreSQL / SQL"| POSTGRES
  FESVC -->|"REST/JSON sobre VITE_API_URL"| API
  PAYMENT -->|"API REST por SDK"| MERCADOPAGO
  MERCADOPAGO -->|"Webhook/IPN HTTP POST"| API
  CLIENTUI -->|"HTTPS tiles"| OSMTILES
  MESSAGING -->|"SMTP con TLS"| EMAIL
  IDENTITY -->|"QR TOTP, validado localmente; sin API externa"| AUTHAPP
```

### Explicación técnica

El límite de TRIA representa una **descomposición lógica**, no una afirmación de microservicios: el frontend es una SPA y los subsistemas backend son routers/utilidades dentro de la misma aplicación FastAPI. `database.py` y las consultas de dominio forman la capa de acceso, mientras el motor PostgreSQL es una dependencia externa. El frontend se construye para Amplify según `amplify.yml`; el destino EC2 y el proxy CloudFront solo están descritos en `docs/README.md`, no automatizados ni verificables en este repositorio. Los demás enlaces externos corresponden a integraciones encontradas en el código; TOTP se verifica sin comunicación con el proveedor de la aplicación autenticadora.
