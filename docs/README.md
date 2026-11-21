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
- **Base de Datos Relacional:** PostgreSQL alojado en **Supabase** (Modelo E-R completo con gestión de usuarios, parqueaderos, reservas, suscripciones y transacciones).
- **Autenticación Multifactor (2FA):** Implementación nativa en Python con `pyotp` y `qrcode` (Estándar TOTP RFC 6238, integrado con **Microsoft Authenticator**, con flujo de revinculación segura).
- **Pasarela de Pagos:** Integración con **Mercado Pago (Checkout Pro)** en pestaña independiente (`_blank`) mediante generación de preferencias (`init_point`) y confirmación automática por Webhooks hacia CloudFront/EC2.
- **Reportes y Facturación PDF:** Generación automatizada de comprobantes de pago y reportes ejecutivos con gráficos en PDF (`reportlab` / `matplotlib`) enviados por correo electrónico.
- **Inteligencia Artificial (Diferenciador):** Motor de recomendación en Python basado en hábitos de frecuencia, horarios y tiempos de permanencia del conductor.
- **Control de Versiones & Trabajo Colaborativo:** Git & GitHub (Repositorio privado `parqueadero-TRIA`, flujo con ramas `dev` $\rightarrow$ `testing` $\rightarrow$ `main` integrado mediante **Pull Requests**).

---

## 3. Estructura Modular del Proyecto

```text
parqueadero-TRIA/
├── backend/                  <-- API REST en FastAPI (Kevin)
│   ├── app/
│   │   ├── main.py           <-- Punto de entrada principal, CORS y montaje de routers
│   │   ├── database.py       <-- Conexión a PostgreSQL en Supabase
│   │   ├── models/           <-- Definición de esquemas y modelos de datos
│   │   ├── routers/          <-- Endpoints modulares por dominio y rol
│   │   │   ├── auth.py           <-- Registro, Login, validación y revinculación 2FA
│   │   │   ├── pagos.py          <-- Preferencias Mercado Pago ($2.000 / suscripciones) y Webhooks
│   │   │   ├── parqueaderos.py   <-- Consulta de parqueaderos, tarifas (minuto/plena) y cupos
│   │   │   ├── reservas.py       <-- Creación de reservas (hora llegada) e historial
│   │   │   ├── operador.py       <-- Ingreso/salida (con y sin reserva), liquidación y No-Show
│   │   │   ├── admin.py          <-- Gestión de espacios, operadores, tarifas y métricas PDF
│   │   │   ├── superadmin.py     <-- Suscripciones mensuales, borrado definitivo y métricas globales
│   │   │   ├── facturas.py       <-- Generación de facturas y reportes PDF con gráficos
│   │   │   └── usuarios.py       <-- Gestión de perfiles y puntos de fidelidad
│   │   └── utils/            <-- Utilidades del sistema
│   │       ├── correo.py         <-- Envío de notificaciones y facturas PDF adjuntas
│   │       ├── seguridad.py      <-- Hash de contraseñas, tokens JWT y control RBAC
│   │       └── totp.py           <-- Generación de secretos TOTP y QR (Microsoft Authenticator)
│   ├── .env.example          <-- Plantilla de variables de entorno requeridas
│   └── requirements.txt      <-- Dependencias de Python
│
├── frontend/                 <-- Single Page Application en React + Vite (Juan)
│   └── src/
│       ├── App.jsx           <-- Enrutador de vistas y protección por los 4 roles
│       ├── components/       <-- MapaParqueaderos, FormularioReserva, MisReservas, etc.
│       ├── pages/            <-- ClienteDashboard, PanelOperador, PanelAdmin, PanelSuperadmin, PagoResultado
│       └── services/         <-- Consumo de API REST hacia AWS CloudFront / EC2
│
├── docs/                     <-- Gestión del Proyecto (Sebastian y Steven)
│   ├── README.md             <-- Especificación de Requisitos del Sistema (SRS) y Casos de Uso
│   └── casos_de_prueba.md    <-- Plan de Pruebas QA y Criterios de Aceptación (Go / No-Go)
│
└── amplify.yml               <-- Configuración de build y despliegue continuo en AWS Amplify
```

## 4. Estado Actual del Proyecto por Fases

- **Estado del Arte (90%):** Diagnóstico frente a parqueaderos tradicionales y apps cerradas (Apparka/Parking), definiendo una plataforma web abierta sin hardware propietario y con recomendación inteligente basada en hábitos de usuario.
- **Diseño (95%):** Arquitectura desacoplada SPA + API REST, modelo relacional en Supabase y topología productiva 24/7 en AWS (Amplify + CloudFront + EC2).
- **Implementación (70%):**
  - *Operativo en producción (Flujo Cliente):* Registro, login con **Microsoft Authenticator (2FA)**, mapa interactivo con **Leaflet/OpenStreetMap**, creación de reservas, integración con **Mercado Pago (Checkout Pro)** y envío de notificaciones por correo.
  - *En desarrollo:* Vistas y endpoints para roles *Operador*, *Administrador* y *Superadmin*, regla de recargo de **$2.000 COP** desde la segunda reserva, panel operativo de ingreso/salida y motor de recomendación IA.
- **Pruebas QA (65%):** Validación funcional y de seguridad 2FA en rama `testing` y pagos Sandbox de Mercado Pago (ver detalles en `docs/casos_de_prueba.md`).

---

## 5. Modelo de Negocio, Tarifas y Flujo Operativo

1. **Reserva Anticipada sin Hora de Salida ni Selección de Modalidad:**
   - El cliente elige únicamente parqueadero, fecha y **hora estimada de llegada** (no se pide hora de salida ni elegir entre minuto o plena).
   - Para asegurar el cupo, paga previamente un cargo fijo de **$2.000 COP** vía Mercado Pago (abierto en una nueva pestaña para no interrumpir la sesión).
2. **Control Operativo en Sitio y Liquidación Automática por Tope:**
   - **Vehículos con Reserva y Ocasionales (Día a Día):** El operador registra la **hora real de entrada** (validando placa/código si tiene reserva, o digitando placa directamente si es carro ocasional sin reserva).
   - **Salida y Cobro Automático (`min(minutos × tarifa_minuto, tarifa_plena)`):** Al sacar el vehículo (*Registrar Salida*), el sistema calcula los minutos reales de estadía; si el valor acumulado por minutos no supera la tarifa plena, cobra por minuto; en cuanto lo supera, aplica automáticamente el tope de **tarifa plena**.
   - **Inasistencia (*No-Show*):** Si el cliente no llega, el operador marca *"No llegó"*; el sistema descuenta **puntos de fidelidad** al usuario y la plataforma retiene los **$2.000 COP**.
3. **Modelo de Ingresos Dual (SaaS + Reservas):**
   - Los **Administradores de Parqueadero** pagan una **suscripción mensual** (valor editable por el Superadmin); si presentan mora, la cuenta/parqueadero se desactiva automáticamente.
   - El dashboard de **Superadmin** consolida y compara ambas fuentes de ingresos (**Reservas de Clientes** vs. **Suscripciones de Administradores**).

---

## 6. Catálogo de Casos de Uso del Sistema (20 CU)

### Módulo 1: Autenticación, Seguridad 2FA y Gobernanza de Usuarios
- **CU-01:** Registrar cuenta pública de **Cliente** en la plataforma *(Implementado)*.
- **CU-02:** Vincular y revincular doble factor de autenticación (2FA) con código QR en Microsoft Authenticator sin bloqueo permanente *(En ajuste)*.
- **CU-03:** Iniciar sesión con validación TOTP de 6 dígitos y enrutamiento estricto por rol (`Cliente`, `Operador`, `Admin`, `Superadmin`) *(En ajuste RBAC)*.
- **CU-04:** Gestionar perfil de usuario, vehículos asociados y consultar **puntos de fidelidad** *(En desarrollo)*.

### Módulo 2: Mapa Interactivo y Reservas del Cliente
- **CU-05:** Explorar parqueaderos georreferenciados en mapa interactivo Leaflet/OpenStreetMap y visualizar reservas recientes *(Implementado)*.
- **CU-06:** Consultar detalle, tarifas (por minuto y tarifa plena) y cupos disponibles en tiempo real *(En ajuste)*.
- **CU-07:** Crear reserva seleccionando únicamente fecha y **hora de llegada**, pagando previamente **$2.000 COP** para confirmar *(En desarrollo)*.
- **CU-08:** Consultar historial de reservas y pagos con filtro por fecha y descarga de factura PDF *(En desarrollo)*.
- **CU-09:** Cancelar reserva activa antes de la hora programada y liberar cupo *(En desarrollo)*.

### Módulo 3: Pasarela de Pagos (Mercado Pago) y Facturación PDF
- **CU-10:** Abrir pasarela de pago Checkout Pro en pestaña independiente (`_blank`) para cargo de reserva ($2.000 COP) o suscripción mensual *(En ajuste Sandbox)*.
- **CU-11:** Procesar confirmación automática de pago vía Webhook y actualizar estado (`activa` -> `pagada`) en Supabase *(En ajuste)*.
- **CU-12:** Generar factura/comprobante PDF a nombre del titular de la cuenta y enviarlo por correo tanto al **cliente** como al **administrador dueño del parqueadero** *(En desarrollo)*.

### Módulo 4: Operación en Sitio (Rol Operador)
- **CU-13:** Registrar ingreso de vehículo con reserva (validando placa/código) o vehículo ocasional sin reserva (día a día) *(En desarrollo)*.
- **CU-14:** Registrar salida del vehículo (*Sacar carro*), liquidar automáticamente el menor valor entre `minutos × tarifa_minuto` y `tarifa_plena`, y liberar cupo *(En desarrollo)*.
- **CU-15:** Marcar inasistencia de reserva (*No llegó*), descontar **puntos de fidelidad** al cliente y retener cargo de $2.000 COP *(En desarrollo)*.

### Módulo 5: Administración, IA y Gobernanza (Roles Admin y Superadmin)
- **CU-16:** Crear parqueaderos, definir capacidad de espacios y configurar **tarifa por minuto** y **tarifa plena** *(En desarrollo - Admin)*.
- **CU-17:** Crear cuentas de **Operador** asignadas a sus parqueaderos y exportar **reporte PDF con gráficos y métricas** *(En desarrollo - Admin)*.
- **CU-18:** Generar recomendaciones personalizadas de parqueo basadas en hábitos de usuario *(En desarrollo - Módulo IA)*.
- **CU-19:** Gestionar suscripción mensual de administradores (editar valor, verificar pago mensual y desactivar cuentas en mora) y eliminar cuentas definitivamente en cascada *(En desarrollo - Superadmin)*.
- **CU-20:** Visualizar métricas globales comparativas (**Ingresos Clientes** vs. **Ingresos Administradores**) y exportar **PDF global** *(En desarrollo - Superadmin)*.

---

## 6. Requerimientos Funcionales (RF)

- **RF1.1 - Registro Jerárquico de Usuarios:** Registro público crea rol `Cliente`; `Admin` crea cuentas de `Operador` para sus parqueaderos; `Superadmin` crea cuentas de `Admin` y dispone de eliminación definitiva en cascada de cualquier cuenta y sus registros asociados.
- **RF1.2 - Autenticación 2FA y Revinculación Segura:** Validación TOTP (Microsoft Authenticator) en el inicio de sesión y mecanismo de recuperación/revinculación 2FA para evitar pérdida definitiva de acceso.
- **RF1.3 - Control de Acceso Basado en Roles (RBAC):** Validación estricta de rol en middleware/dependencias de FastAPI y protección de rutas en React (`Cliente`, `Operador`, `Admin`, `Superadmin`).
- **RF2.1 - Mapa Interactivo y Resumen Reciente:** Visualización geográfica en Leaflet/OpenStreetMap con disponibilidad en tiempo real y tarjeta de reservas recientes.
- **RF3.1 - Reservas con Hora de Llegada y Pago Previo ($2.000 COP):** Reserva vinculada únicamente a fecha y hora de llegada, condicionada al pago previo de $2.000 COP vía Mercado Pago en pestaña nueva.
- **RF3.2 - Facturación PDF Automatizada:** Generación de recibo PDF a nombre del titular autenticado y envío doble por email (cliente y administrador propietario del parqueadero).
- **RF3.3 - Recomendación Inteligente por Hábitos:** Algoritmo en Python que analiza frecuencia y horarios habituales para sugerir parqueaderos óptimos.
- **RF4.1 - Operación Integral de Entradas, Salidas y No-Show:** Registro de ingresos/salidas para reservas y clientes ocasionales (día a día), cálculo automático al sacar el vehículo (`min(minutos × tarifa_minuto, tarifa_plena)`), y penalización de puntos de fidelidad ante inasistencia.
- **RF4.2 - Suscripción Mensual SaaS y Reportes PDF con Gráficos:** Control de pago mensual de administradores con desactivación automática por falta de pago, analítica comparativa de ingresos (Clientes vs. Administradores) y exportación de reportes PDF con gráficos en Admin y Superadmin.

---

## 7. Requerimientos No Funcionales (RNF)

- **RNF1 - Despliegue Continuo en Nube (AWS):** Aplicación ejecutándose 24/7 en **AWS Amplify** (Frontend), **AWS CloudFront + AWS EC2** (Backend FastAPI HTTPS) y **Supabase** (Base de datos).
- **RNF2 - Seguridad de Comunicaciones y Credenciales:** Tráfico cifrado extremo a extremo mediante HTTPS y gestión estricta de llaves privadas mediante variables de entorno (`.env`) excluidas de Git.
- **RNF3 - Rendimiento y Capacidad:** Soporte estable de **15 a 40 TPS** en operaciones transaccionales y **80–100 req/s** en lectura geográfica, con tiempos de respuesta API inferiores a 300 ms.
- **RNF4 - Mantenibilidad y Flujo Git:** Control de cambios estructurado mediante ramas (`dev` -> `testing` -> `main`) con revisión obligatoria por Pull Requests y criterios *Go/No-Go* de QA.