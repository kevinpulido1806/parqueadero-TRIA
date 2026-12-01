# TRIA: Sistema Inteligente de Gestión de Parqueaderos
> **Especificación de Requisitos del Sistema (SRS) y Arquitectura en Producción**     

---

## 1. Equipo de Trabajo y Roles
- **Gestión de Requerimientos & Gobernanza Git:** Sebastian Alberto Vargas Rico
- **Desarrollo Backend:** Kevin Peña Pulido
- **Desarrollo Frontend:** Juan Sebastian Adarme Isaza 
- **Pruebas y Aseguramiento de Calidad (QA):** Joseph Steven Hernandez Bernal

---

## 2. Stack Tecnológico y Despliegue en Producción (AWS & Cloud)

- **Frontend:** React + Vite + Tailwind CSS + Leaflet / OpenStreetMap (Alojado en **AWS Amplify** con despliegue continuo desde GitHub y HTTPS automático).
- **Backend:** Python con **FastAPI** (Alojado en una instancia **AWS EC2** ejecutando Uvicorn y distribuido mediante **AWS CloudFront** para habilitar conexión segura HTTPS y dominio CDN).
- **Base de Datos Relacional:** PostgreSQL alojado en **Supabase** (Modelo E-R completo con gestión de usuarios, parqueaderos, reservas, suscripciones, puntos de fidelidad y transacciones).
- **Seguridad, Anti-Bots y 2FA:** Validación **CAPTCHA** en formularios públicos (registro y login) + autenticación multifactor nativa en Python con `pyotp` y `qrcode` (Estándar TOTP RFC 6238, integrado con **Microsoft Authenticator**, con flujo de revinculación segura).
- **Pasarela de Pagos e Impuestos:** Integración con **Mercado Pago (Checkout Pro)** en pestaña independiente (`_blank`) mediante generación de preferencias (`init_point`), liquidación tributaria con **IVA (19%)** y confirmación automática por Webhooks hacia CloudFront/EC2.
- **Reportes y Facturación PDF:** Generación automatizada de comprobantes electrónicos con desglose de IVA y reportes ejecutivos con gráficos en PDF (`reportlab` / `matplotlib`) enviados por correo electrónico.
- **Inteligencia Artificial (Diferenciador):** Motor de recomendación y predicción en Python basado en hábitos históricos (frecuencia, franjas horarias, zonas y tiempos de permanencia del conductor).
- **Control de Versiones & Trabajo Colaborativo:** Git & GitHub (Repositorio privado `parqueadero-TRIA`, flujo con ramas `dev` $\rightarrow$ `testing` $\rightarrow$ `main` integrado mediante **Pull Requests**).

---

## 3. Estructura Modular del Proyecto

```text
parqueadero-TRIA/
├── backend/                  <-- API REST en FastAPI (Kevin)
│   ├── app/
│   │   ├── main.py           <-- Punto de entrada, CORS y montaje de routers
│   │   ├── database.py       <-- Conexión a PostgreSQL en Supabase
│   │   ├── routers/          <-- Endpoints modulares por dominio y rol
│   │   │   ├── admin.py          <-- Parqueaderos, operadores, métricas y suscripciones
│   │   │   ├── auth.py           <-- Registro, login, 2FA, revinculación y logout
│   │   │   ├── facturas.py       <-- Facturas de reservas y recibos PDF de salida
│   │   │   ├── operador.py       <-- Ingresos, salidas, liquidación y No-Show
│   │   │   ├── pagos.py          <-- Checkout Pro, confirmación y webhook de pagos
│   │   │   ├── parqueaderos.py   <-- Consulta de parqueaderos y gestión de reservas
│   │   │   ├── recomendaciones.py <-- Endpoint del motor de recomendaciones
│   │   │   ├── superadmin.py     <-- Usuarios, suscripciones y métricas globales
│   │   │   └── usuarios.py      <-- Perfil, vehículos y puntos de fidelidad
│   │   └── utils/            <-- Seguridad, cálculos, correo e informes
│   │       ├── captcha.py        <-- Verificación de reCAPTCHA en servidor
│   │       ├── config.py         <-- Configuración, IVA, estados y valores del sistema
│   │       ├── correo.py         <-- Correos, facturas y recibos PDF
│   │       ├── recomendador.py   <-- Puntuación de recomendaciones según hábitos
│   │       ├── reportes.py       <-- Generación de PDF y gráficos
│   │       ├── seguridad.py      <-- JWT, revocación por versión y permisos RBAC
│   │       ├── suscripciones.py  <-- Pagos y mora de suscripciones
│   │       ├── tarifas.py        <-- Tarifas, liquidación e IVA
│   │       └── usuarios.py       <-- Creación de usuarios y credenciales
│   ├── .env.example          <-- Plantilla de variables de entorno requeridas
│   └── requirements.txt      <-- Dependencias de Python
│
├── frontend/                 <-- Single Page Application en React + Vite (Juan)
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── vercel.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx           <-- Rutas y protección de vistas según rol
│       ├── main.jsx          <-- Entrada de React
│       ├── components/       <-- Componentes compartidos de interfaz
│       │   ├── admin/
│       │   │   ├── TabMetricas.jsx
│       │   │   ├── TabOperadores.jsx
│       │   │   ├── TabParqueaderos.jsx
│       │   │   └── TabSuscripcion.jsx
│       │   ├── Avisos.jsx
│       │   ├── Captcha.jsx
│       │   ├── DetalleParqueadero.jsx
│       │   ├── ErrorBoundary.jsx
│       │   ├── EsperaPago.jsx
│       │   ├── FormularioReserva.jsx
│       │   ├── Graficos.jsx
│       │   ├── HeaderPublico.jsx
│       │   ├── MapaParqueaderos.jsx
│       │   ├── MisReservas.jsx
│       │   ├── Modal.jsx
│       │   ├── Navbar.jsx
│       │   ├── Recomendaciones.jsx
│       │   ├── Tabs.jsx
│       │   ├── TarjetaAuth.jsx
│       │   └── estilos.js
│       ├── pages/            <-- Inicio, autenticación y paneles por rol
│       │   ├── ClienteDashboard.jsx
│       │   ├── HistorialReservas.jsx
│       │   ├── Home.jsx
│       │   ├── Login.jsx
│       │   ├── PagoResultado.jsx
│       │   ├── PanelAdmin.jsx
│       │   ├── PanelOperador.jsx
│       │   ├── PanelSuperadmin.jsx
│       │   ├── Perfil.jsx
│       │   ├── Registro.jsx
│       │   ├── RevincularAuth.jsx
│       │   └── Verificar2FA.jsx
│       ├── services/         <-- Cliente HTTP y servicios de dominio
│       │   ├── admin.js
│       │   ├── api.js
│       │   ├── facturas.js
│       │   ├── http.js
│       │   ├── operador.js
│       │   ├── parqueaderos.js
│       │   ├── roles.js
│       │   └── superadmin.js
│       └── utils/
│           └── reservas.js
│
├── docs/                     <-- Gestión del Proyecto (Sebastian y Steven)
│   ├── README.md             <-- Especificación de Requisitos del Sistema (SRS) y Casos de Uso
│   ├── casos_de_prueba.md    <-- Plan de Pruebas QA y criterios Go / No-Go
│   └── PRUEBAS PARQUEADERO - TRIA.md
│
├── amplify.yml               <-- Configuración de build y despliegue en AWS Amplify
├── package.json
└── package-lock.json
```
## 4. Estado Actual del Proyecto por Fases

- **Estado del Arte (100%):** Diagnóstico frente a parqueaderos tradicionales y apps cerradas (Apparka/Parking), definiendo una plataforma web abierta y con recomendación inteligente basada en hábitos de usuario.
- **Diseño (100%):** Arquitectura desacoplada SPA + API REST, modelo relacional en Supabase y topología productiva 24/7 en AWS (Amplify + CloudFront + EC2).
- **Implementación (95%):**
  - *Implementado en código (`dev` $\rightarrow$ `testing`):* Los 24 Casos de Uso operativos: registro y login con validación **CAPTCHA**, doble factor con **Microsoft Authenticator (2FA)** y revinculación segura, revocación real de sesión (`token_version`), control RBAC estricto de 4 roles, mapa interactivo **Leaflet/OpenStreetMap**, motor de recomendación **IA**, reservas con ventana protegida (`-15 min` a `+20 min`), cobro previo de **$2.000 COP + IVA (19%)**, liquidación automática por tope en salida con recibo PDF, paneles de *Operador*, *Administrador* y *Superadmin*, suscripciones mensuales SaaS y reportes PDF con gráficos.
- **Pruebas QA (85%):** Ejecución de la matriz de 23 Casos de Prueba (`CP-01` a `CP-23`) y colección Postman sobre rama `testing` previo a despliegue final en `main`.

---

## 5. Modelo de Negocio, Tarifas, Impuestos (IVA) y Flujo Operativo

1. **Reserva Anticipada sin Hora de Salida ni Selección de Modalidad:**
   - El cliente elige únicamente parqueadero, fecha, vehículo y **hora estimada de llegada** (no se pide hora de salida ni elegir entre minuto o plena).
   - Para asegurar el cupo, paga previamente un cargo fijo de reserva (**$2.000 COP + IVA 19% = $2.380 COP**) vía Mercado Pago (abierto en una nueva pestaña `_blank` para no interrumpir la sesión).
2. **Control Operativo en Sitio y Liquidación Automática por Tope + IVA:**
   - **Vehículos con Reserva y Ocasionales (Día a Día):** El operador registra la **hora real de entrada** (validando placa/código si tiene reserva, o digitando placa directamente si es carro ocasional sin reserva).
   - **Salida y Cobro Automático:** Al sacar el vehículo (*Registrar Salida*), el sistema calcula los minutos reales de estadía aplicando automáticamente el menor valor entre minuto y plena, más el **IVA del 19%**:
     $$\text{Subtotal} = \min(\text{minutos} \times \text{tarifa\_minuto},\ \text{tarifa\_plena})$$
     $$\text{IVA (19\%)} = \text{Subtotal} \times 0.19 \quad \Longrightarrow \quad \text{Total a Pagar} = \text{Subtotal} + \text{IVA}$$
   - **Inasistencia (*No-Show*):** Si el cliente no llega, el operador marca *"No llegó"*; el sistema descuenta **puntos de fidelidad** al usuario y la plataforma retiene el cargo de reserva pagado.
3. **Modelo de Ingresos Dual (SaaS + Reservas) e Inteligencia Artificial:**
   - Los **Administradores de Parqueadero** pagan una **suscripción mensual** (valor base editable por el Superadmin + **IVA 19%**); si presentan mora, la cuenta y sus parqueaderos se desactivan automáticamente.
   - El **Motor de IA** analiza el historial de visitas, horarios frecuentes y tiempo promedio de estadía de cada conductor para sugerir parqueaderos óptimos y alertar disponibilidad.
4. **Mecanismo de Aseguramiento de Cupos Reservados (Ventana Protegida Sin Hardware):**
   - **Bloqueo Preventivo (15 min antes) y Tolerancia (20 min después):** Para evitar que un vehículo ocasional ocupe el puesto minutos antes de la cita, el sistema bloquea automáticamente el cupo **15 minutos antes** de la `hora_llegada` y lo mantiene protegido hasta **20 minutos después** (`[hora_llegada - 15 min, hora_llegada + 20 min]`).
   - **Cálculo de Disponibilidad Real:** `Disponibles = Capacidad_Total - Vehículos_Adentro - Reservas_en_Ventana`. Si los únicos cupos libres entran en ventana de reserva, el sistema bloquea el ingreso de carros ocasionales en portería y evita la sobreventa online en esa franja horaria.

---

## 6. Catálogo de Casos de Uso del Sistema (24 CU)

### Módulo 1: Autenticación, Seguridad (CAPTCHA + 2FA) y Gobernanza de Usuarios
- **CU-01:** Registrar cuenta pública de **Cliente** con validación **CAPTCHA** anti-bots *(Implementado)*.
- **CU-02:** Vincular y revincular doble factor de autenticación (2FA) con código QR en **Microsoft Authenticator** sin bloqueo permanente *(Implementado)*.
- **CU-03:** Iniciar sesión validando **CAPTCHA**, credenciales y token TOTP de 6 dígitos con enrutamiento estricto por rol (`Cliente`, `Operador`, `Admin`, `Superadmin`) *(Implementado)*.
- **CU-04:** Cerrar sesión de forma segura invalidando el token JWT activo en servidor (`token_version`) y en el navegador *(Implementado)*.
- **CU-05:** Gestionar perfil de usuario, vehículos asociados (placas) y consultar **puntos de fidelidad** *(Implementado)*.

### Módulo 2: Mapa Interactivo, Inteligencia Artificial y Reservas del Cliente
- **CU-06:** Explorar parqueaderos georreferenciados en mapa interactivo Leaflet/OpenStreetMap y visualizar tarjeta de reservas recientes *(Implementado)*.
- **CU-07:** Consultar detalle, tarifas base (por minuto y tarifa plena), proyección de **IVA (19%)** y cupos disponibles en tiempo real *(Implementado)*.
- **CU-08:** Recibir recomendaciones inteligentes de parqueaderos generadas por el **Motor de IA** según hábitos de frecuencia, horarios habituales y disponibilidad *(Implementado)*.
- **CU-09:** Crear reserva seleccionando únicamente fecha, placa y **hora de llegada**, pagando previamente **$2.000 COP + IVA (19%)** y bloqueando el cupo desde **15 minutos antes** hasta **20 minutos después** *(Implementado)*.
- **CU-10:** Consultar historial de reservas y pagos con filtro por fecha y descarga de factura PDF *(Implementado)*.
- **CU-11:** Cancelar reserva activa antes de la hora programada y liberar cupo *(Implementado)*.

### Módulo 3: Pasarela de Pagos (Mercado Pago), IVA y Facturación PDF
- **CU-12:** Abrir pasarela de pago Checkout Pro en pestaña independiente (`_blank`) para cargo de reserva (`$2.000 + IVA`) o suscripción mensual con liquidación de **IVA (19%)** *(Implementado)*.
- **CU-13:** Procesar confirmación automática de pago vía Webhook y actualizar estado (`activa` $\rightarrow$ `pagada`) en Supabase *(Implementado)*.
- **CU-14:** Generar factura/comprobante PDF a nombre del titular de la cuenta (desglosando **Subtotal, IVA 19% y Total**) y enviarlo por correo tanto al **cliente** como al **administrador dueño del parqueadero** *(Implementado)*.

### Módulo 4: Operación en Sitio (Rol Operador)
- **CU-15:** Registrar ingreso de vehículo con reserva (validando placa/código y convirtiendo cupo *Reservado* $\rightarrow$ *Ocupado*) o vehículo ocasional sin reserva (bloqueando si los cupos restantes están en ventana protegida) *(Implementado)*.
- **CU-16:** Registrar salida del vehículo (*Sacar carro*), liquidar automáticamente $\min(\text{minutos} \times \text{tarifa\_minuto}, \text{tarifa\_plena}) + \text{IVA (19\%)}$, emitir comprobante PDF y liberar cupo *(Implementado)*.
- **CU-17:** Marcar inasistencia de reserva (*No llegó*) tras vencer los 20 minutos de tolerancia, descontar **puntos de fidelidad** al cliente y retener el cargo de reserva *(Implementado)*.

### Módulo 5: Administración, Analítica y Gobernanza SaaS (Roles Admin y Superadmin)
- **CU-18:** Crear parqueaderos, definir capacidad de espacios y configurar **tarifa por minuto** y **tarifa plena** (base antes de IVA) *(Implementado - Admin)*.
- **CU-19:** Crear cuentas de **Operador** asignadas a sus parqueaderos *(Implementado - Admin)*.
- **CU-20:** Pagar suscripción mensual de administración (`valor base + IVA 19%`) vía Mercado Pago para mantener activa la operación de sus parqueaderos *(Implementado - Admin)*.
- **CU-21:** Visualizar dashboard operativo y exportar **reporte PDF con gráficos y métricas** (ingresos netos e IVA recaudado) *(Implementado - Admin)*.
- **CU-22:** Gestionar suscripción mensual de administradores (editar valor base, verificar pago y desactivar cuentas en mora automáticamente) *(Implementado - Superadmin)*.
- **CU-23:** Eliminar cuentas de usuario y todos sus registros asociados de forma definitiva en cascada *(Implementado - Superadmin)*.
- **CU-24:** Visualizar métricas globales comparativas (**Ingresos por Clientes** vs. **Ingresos por Administradores**, discriminando IVA) y exportar **PDF global** *(Implementado - Superadmin)*.
---

## 7. Requerimientos Funcionales (RF)

- **RF1.1 - Protección Anti-Bots (CAPTCHA) y Registro Jerárquico:** Validación obligatoria de **CAPTCHA** en registro y login público. El registro público crea rol `Cliente`; `Admin` crea cuentas de `Operador` para sus parqueaderos; `Superadmin` crea cuentas de `Admin` y dispone de eliminación definitiva en cascada de cualquier cuenta y sus registros asociados.
- **RF1.2 - Autenticación 2FA y Revinculación Segura:** Validación TOTP (Microsoft Authenticator) en el inicio de sesión y mecanismo de recuperación/revinculación 2FA para evitar pérdida definitiva de acceso.
- **RF1.3 - Control de Acceso Basado en Roles (RBAC):** Validación estricta de rol en middleware/dependencias de FastAPI y protección de rutas en React (`Cliente`, `Operador`, `Admin`, `Superadmin`).
- **RF2.1 - Mapa Interactivo e Inventario de Cupos Protegidos:** Visualización geográfica en Leaflet/OpenStreetMap calculando disponibilidad real (`Total - Ocupados - Reservas_en_Ventana`), aplicando bloqueo preventivo 15 minutos antes de la hora de llegada y tolerancia de 20 minutos posteriores.
- **RF2.2 - Motor de Recomendación Inteligente (IA):** Módulo en Python que analiza patrones históricos del conductor (frecuencia de visita, franja horaria, parqueaderos preferidos y tiempo de permanencia) para recomendar las mejores opciones disponibles antes de reservar.
- **RF3.1 - Reservas con Hora de Llegada y Pago Previo ($2.000 COP + IVA):** Reserva vinculada únicamente a fecha, placa y hora de llegada, condicionada al pago previo del cargo de reserva + IVA (19%) vía Mercado Pago en pestaña nueva.
- **RF3.2 - Liquidación Tributaria (IVA 19%) y Facturación PDF:** Cálculo automático del 19% de IVA en todas las transacciones (reservas, estadías y suscripciones), generación de factura PDF con desglose fiscal a nombre del titular y envío doble por email (cliente y administrador propietario del parqueadero).
- **RF4.1 - Operación Integral de Entradas, Salidas y No-Show:** Registro de ingresos/salidas para reservas y clientes ocasionales (día a día), cálculo automático al sacar el vehículo ($\min(\text{minutos} \times \text{tarifa\_minuto}, \text{tarifa\_plena}) + \text{IVA 19\%}$), y penalización de puntos de fidelidad ante inasistencia.
- **RF4.2 - Suscripción Mensual SaaS y Reportes PDF con Gráficos:** Control de pago mensual de administradores con desactivación automática por falta de pago, analítica comparativa de ingresos (Clientes vs. Administradores) y exportación de reportes PDF con gráficos en Admin y Superadmin.

---

## 8. Requerimientos No Funcionales (RNF)

- **RNF1 - Despliegue Continuo en Nube (AWS):** Aplicación ejecutándose 24/7 en **AWS Amplify** (Frontend), **AWS CloudFront + AWS EC2** (Backend FastAPI HTTPS) y **Supabase** (Base de datos).
- **RNF2 - Seguridad de Comunicaciones, Anti-Bots y Credenciales:** Tráfico cifrado extremo a extremo mediante HTTPS, verificación de tokens **CAPTCHA** en servidor y gestión estricta de llaves privadas mediante variables de entorno (`.env`) excluidas de Git.
- **RNF3 - Rendimiento y Capacidad:** Soporte estable de **15 a 40 TPS** en operaciones transaccionales y **80–100 req/s** en lectura geográfica, con tiempos de respuesta API inferiores a 300 ms.
- **RNF4 - Mantenibilidad y Flujo Git:** Control de cambios estructurado mediante ramas (`dev` $\rightarrow$ `testing` $\rightarrow$ `main`) con revisión obligatoria por Pull Requests y criterios *Go/No-Go* de QA.