# TRIA: Sistema Inteligente de Gestión de Parqueaderos
> **Especificación de Requisitos del Sistema (SRS)**     

---

## 1. Equipo de Trabajo y Roles
- **Gestión de Requerimientos:** Sebastian Alberto Vargas Rico
- **Desarrollo Backend:** Kevin Peña Pulido
- **Desarrollo Frontend:** Juan Sebastian Adarme Isaza 
- **Pruebas y Aseguramiento de Calidad (QA):** Joseph Steven Hernandez Bernal

---

## 2. Stack Tecnológico y Despliegue en Producción (AWS & Cloud)

- **Frontend:** React + Vite + Tailwind CSS + Leaflet / OpenStreetMap (Alojado en **AWS Amplify** con despliegue continuo desde GitHub y distribución global con HTTPS automático mediante **AWS CloudFront**).
- **Backend:** Python con **FastAPI** (Alojado en una instancia **AWS EC2** ejecutando el servidor ASGI Uvicorn).
- **Base de Datos Relacional:** PostgreSQL alojado en **Supabase** (Modelo E-R completo con gestión de usuarios, parqueaderos, reservas y transacciones).
- **Autenticación Multifactor (2FA):** Implementación nativa en Python con `pyotp` y `qrcode` (Estándar TOTP RFC 6238, integrado con **Microsoft Authenticator**).
- **Pasarela de Pagos:** Integración con **Mercado Pago (Checkout Pro)** mediante generación de preferencias (`init_point`) y confirmación automática por Webhooks.
- **Control de Versiones & Trabajo Colaborativo:** Git & GitHub (Repositorio privado `parqueadero-TRIA`, flujo con ramas `dev` $\rightarrow$ `testing` $\rightarrow$ `main` integrado mediante **Pull Requests**).

---

## 3. Estructura Modular Actual del Proyecto

La solución mantiene una arquitectura desacoplada entre servidor API y aplicación cliente[cite: 4, 5]:

```text
parqueadero-TRIA/
├── backend/                  <-- API REST en FastAPI (Kevin)
│   ├── app/
│   │   ├── main.py           <-- Punto de entrada principal y configuración CORS
│   │   ├── database.py       <-- Conexión a PostgreSQL en Supabase
│   │   ├── models/           <-- Definición de esquemas y modelos de datos
│   │   ├── routers/          <-- Endpoints modulares
│   │   │   ├── auth.py           <-- Registro, Login y validación 2FA
│   │   │   ├── pagos.py          <-- Creación de preferencias y Webhooks Mercado Pago
│   │   │   ├── parqueaderos.py   <-- Consulta de parqueaderos, tarifas y disponibilidad
│   │   │   └── usuarios.py       <-- Gestión de perfiles y roles (RBAC)
│   │   └── utils/            <-- Utilidades del sistema
│   │       ├── correo.py         <-- Envío de notificaciones y comprobantes por email
│   │       ├── seguridad.py      <-- Hash de contraseñas y tokens JWT
│   │       └── totp.py           <-- Generación de secretos TOTP y QR (Microsoft Authenticator)
│   ├── .env.example          <-- Plantilla de variables de entorno requeridas
│   └── requirements.txt      <-- Dependencias de Python
│
├── frontend/                 <-- Single Page Application en React + Vite (Juan)
│   ├── index.html            <-- Contenedor HTML base
│   ├── package.json          <-- Dependencias y scripts de compilación
│   └── src/
│       ├── main.jsx          <-- Punto de montaje de React
│       ├── App.jsx           <-- Enrutador de vistas y protección por roles
│       ├── components/       <-- Componentes modulares de interfaz
│       │   ├── DetalleParqueadero.jsx  <-- Información y tarifas del parqueadero seleccionado
│       │   ├── FormularioReserva.jsx   <-- Creación de reservas y liquidación de cobro
│       │   ├── HeaderPublico.jsx       <-- Barra de navegación para visitantes
│       │   ├── MapaParqueaderos.jsx    <-- Mapa interactivo con Leaflet / OpenStreetMap
│       │   ├── MisReservas.jsx         <-- Listado e historial de reservas del cliente
│       │   ├── Navbar.jsx              <-- Barra de navegación autenticada
│       │   ├── TarjetaAuth.jsx         <-- Contenedor visual para formularios de acceso
│       │   └── estilos.js              <-- Constantes y utilidades de diseño
│       ├── pages/            <-- Vistas principales según flujo y rol
│       │   ├── Home.jsx                <-- Página de aterrizaje pública
│       │   ├── Registro.jsx            <-- Creación de cuenta de usuario
│       │   ├── Login.jsx               <-- Inicio de sesión con credenciales
│       │   ├── Verificar2FA.jsx        <-- Validación de código dinámico de Microsoft Authenticator
│       │   ├── ClienteDashboard.jsx    <-- Portal del cliente (Mapa, disponibilidad y reservas)
│       │   ├── PagoResultado.jsx       <-- Pantalla de retorno tras pago en Mercado Pago
│       │   └── PanelGestion.jsx        <-- Módulo operativo y administrativo
│       ├── services/         <-- Consumo de API REST
│       │   ├── api.js                  <-- Cliente HTTP configurado hacia AWS EC2
│       │   └── parqueaderos.js         <-- Peticiones de parqueaderos y disponibilidad
│       └── utils/
│           └── reservas.js             <-- Formateo y validaciones de reservas
│
├── docs/                     <-- Gestión del Proyecto (Sebastian y Steven)
│   ├── README.md             <-- Especificación de Requisitos del Sistema (SRS)
│   └── casos_de_prueba.md    <-- Plan de Pruebas e Historial de Cobertura
│
└── amplify.yml               <-- Configuración de build y despliegue continuo en AWS Amplify
```

## 4. Estado Actual y Funcionalidades Implementadas

- **Autenticación y Seguridad 2FA (Operativo):** Registro e inicio de sesión funcional con vinculación de código QR y validación de token dinámico de 6 dígitos mediante **Microsoft Authenticator**.
- **Mapa Interactivo de Parqueaderos (Operativo):** Visualización geográfica con **Leaflet / OpenStreetMap**, selección de parqueaderos, consulta de tarifas y estado de cupos en tiempo real.
- **Gestión de Reservas (Operativo):** Creación de reservas desde el portal del cliente con cálculo automático de tarifa (primera reserva sin recargo de plataforma; reservas posteriores con tarifa de servicio de $2.000 COP).
- **Pasarela de Pagos con Mercado Pago (Operativo):** Redirección a Checkout Pro (`init_point`), procesamiento de pagos y captura de retorno (`PagoResultado.jsx`) con confirmación mediante Webhook en FastAPI.
- **Notificaciones por Correo (Operativo):** Envío automático de confirmaciones y notificaciones al correo del usuario registrado.

---

## 5. Requerimientos Funcionales (RF)

### Módulo 1: Autenticación Multifactor y Control de Acceso
- **RF1.1 - Registro de Usuarios:** Creación de cuentas con nombre, correo electrónico, rol y contraseña encriptada.
- **RF1.2 - Vinculación de Microsoft Authenticator (2FA):** Generación de clave secreta única y código QR dinámico en Python para vincular la cuenta en la app móvil.
- **RF1.3 - Validación de Token Dinámico:** Verificación del código TOTP de 6 dígitos (ventana de 30 segundos) tras validar usuario y contraseña.
- **RF1.4 - Control de Acceso Basado en Roles (RBAC):** Redirección y restricción de vistas según perfil (*Cliente*, *Operador*, *Administrador* y *Superadmin*).

## 2. Stack Tecnológico y Despliegue en Producción (AWS & Cloud)

- **Frontend:** React + Vite + Tailwind CSS + Leaflet / OpenStreetMap (Alojado en **AWS Amplify** con despliegue continuo desde GitHub y HTTPS automático).
- **Backend:** Python con **FastAPI** (Alojado en una instancia **AWS EC2** ejecutando Uvicorn y distribuido mediante **AWS CloudFront** para habilitar conexión segura HTTPS).
- **Base de Datos Relacional:** PostgreSQL alojado en **Supabase** (Modelo E-R completo con gestión de usuarios, parqueaderos, reservas y transacciones).
- **Autenticación Multifactor (2FA):** Implementación nativa en Python con `pyotp` y `qrcode` (Estándar TOTP RFC 6238, integrado con **Microsoft Authenticator**).
- **Pasarela de Pagos:** Integración con **Mercado Pago (Checkout Pro)** mediante generación de preferencias (`init_point`) y confirmación automática por Webhooks hacia la URL segura de CloudFront.
- **Control de Versiones & Trabajo Colaborativo:** Git & GitHub (Repositorio privado `parqueadero-TRIA`, flujo con ramas `dev` $\rightarrow$ `testing` $\rightarrow$ `main` integrado mediante **Pull Requests**).

### Módulo 3: Sistema de Reservas y Pagos Digitales
- **RF3.1 - Creación y Gestión de Reservas:** Selección de parqueadero, horario y confirmación de reserva desde el panel del cliente.
- **RF3.2 - Liquidación Dinámica y Cobro Online:** Cálculo del monto total (tarifa base en primera reserva; tarifa base + $2.000 COP de servicio desde la segunda reserva) y pago integrado con **Mercado Pago**.

### Módulo 4: Operación, Notificaciones y Reportes
- **RF4.1 - Control Operativo de Ingresos y Salidas:** Validación de reservas activas y registro de movimiento vehicular desde el panel de gestión.
- **RF4.2 - Notificación Automática vía Email:** Despacho de confirmaciones de reserva y pago al correo electrónico del cliente.
- **RF4.3 - Dashboard Administrativo:** Visualización de métricas de ocupación, flujo vehicular e ingresos consolidados.

---

## 6. Requerimientos No Funcionales (RNF)

- **RNF1 - Despliegue en Nube (AWS):** Aplicación ejecutándose en entornos productivos sobre **AWS Amplify** (Frontend), **AWS EC2 + AWS CloudFront** (Backend API) y **Supabase** (Base de datos).
- **RNF2 - Seguridad de Comunicaciones y Credenciales:** Tráfico extremo a extremo cifrado mediante HTTPS (Amplify en frontend y CloudFront en backend) y gestión estricta de llaves privadas mediante variables de entorno (`.env`) excluidas del control de versiones.
- **RNF3 - Mantenibilidad y Flujo Git:** Arquitectura modular por capas y control de cambios estructurado mediante ramas (`dev` $\rightarrow$ `testing` $\rightarrow$ `main`) con revisión por Pull Requests.