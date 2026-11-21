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

- **Frontend:** React + Vite + Tailwind CSS + Leaflet / OpenStreetMap (Alojado en **AWS Amplify** con despliegue continuo desde GitHub y HTTPS automático).
- **Backend:** Python con **FastAPI** (Alojado en una instancia **AWS EC2** ejecutando Uvicorn y distribuido mediante **AWS CloudFront** para habilitar conexión segura HTTPS y dominio CDN).
- **Base de Datos Relacional:** PostgreSQL alojado en **Supabase** (Modelo E-R completo con gestión de usuarios, parqueaderos, reservas y transacciones).
- **Autenticación Multifactor (2FA):** Implementación nativa en Python con `pyotp` y `qrcode` (Estándar TOTP RFC 6238, integrado con **Microsoft Authenticator**).
- **Pasarela de Pagos:** Integración con **Mercado Pago (Checkout Pro)** mediante generación de preferencias (`init_point`) y confirmación automática por Webhooks hacia CloudFront/EC2.
- **Inteligencia Artificial (Diferenciador):** Motor de recomendación en Python basado en hábitos de frecuencia, horarios y tiempos de permanencia del conductor.
- **Control de Versiones & Trabajo Colaborativo:** Git & GitHub (Repositorio privado `parqueadero-TRIA`, +35 commits, flujo con ramas `dev` $\rightarrow$ `testing` $\rightarrow$ `main` integrado mediante **Pull Requests**).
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

## 4. Estado Actual del Proyecto por Fases

- **Estado del Arte (90%):** Diagnóstico frente a parqueaderos tradicionales y apps cerradas (Apparka/Parking), definiendo una plataforma web abierta sin hardware propietario y con recomendación inteligente basada en hábitos de usuario.
- **Diseño (95%):** Arquitectura desacoplada SPA + API REST, modelo relacional en Supabase y topología productiva 24/7 en AWS (Amplify + CloudFront + EC2).
- **Implementación (70%):**
  - *Operativo en producción (Flujo Cliente):* Registro, login con **Microsoft Authenticator (2FA)**, mapa interactivo con **Leaflet/OpenStreetMap**, creación de reservas, integración con **Mercado Pago (Checkout Pro)** y envío de notificaciones por correo.
  - *En desarrollo:* Vistas y endpoints para roles *Operador*, *Administrador* y *Superadmin*, regla de recargo de **$2.000 COP** desde la segunda reserva, panel operativo de ingreso/salida y motor de recomendación IA.
- **Pruebas QA (65%):** Validación funcional y de seguridad 2FA en rama `testing` y pagos Sandbox de Mercado Pago (ver detalles en `docs/casos_de_prueba.md`).

---

## 5. Catálogo de Casos de Uso del Sistema (20 CU)

El alcance funcional completo de TRIA comprende **20 Casos de Uso** distribuidos en 5 módulos:

### Módulo 1: Autenticación, Seguridad 2FA y Perfiles
- **CU-01:** Registrar cuenta de usuario en la plataforma *(Implementado)*.
- **CU-02:** Vincular doble factor de autenticación (2FA) con código QR en Microsoft Authenticator *(Implementado)*.
- **CU-03:** Iniciar sesión con validación de token dinámico TOTP (6 dígitos) y enrutamiento por rol *(Implementado para Cliente; pendiente otros roles)*.
- **CU-04:** Gestionar perfil de usuario y vehículos asociados (placa y tipo: carro/moto) *(Pendiente)*.

### Módulo 2: Mapa Interactivo y Reservas del Cliente
- **CU-05:** Explorar parqueaderos georreferenciados en mapa interactivo Leaflet/OpenStreetMap *(Implementado)*.
- **CU-06:** Consultar detalle, tarifas y disponibilidad de cupos en tiempo real *(Implementado)*.
- **CU-07:** Crear reserva anticipada con liquidación dinámica (1.ª reserva sin recargo; +$2.000 COP de servicio desde la 2.ª) *(Parcial: flujo base listo, pendiente regla +$2.000)*.
- **CU-08:** Consultar y filtrar historial en *"Mis Reservas"* (Próxima, Completada, Cancelada) *(En ajuste UI)*.
- **CU-09:** Cancelar reserva activa antes de la hora programada y liberar cupo *(Pendiente)*.

### Módulo 3: Pasarela de Pagos (Mercado Pago) y Notificaciones
- **CU-10:** Generar preferencia de pago y redirigir a Checkout Pro (`init_point`) *(Implementado)*.
- **CU-11:** Procesar confirmación automática de pago vía Webhook y actualizar estado en Supabase *(Implementado)*.
- **CU-12:** Enviar comprobante y notificación de confirmación por correo electrónico *(Implementado)*.

### Módulo 4: Operación en Sitio (Rol Operador)
- **CU-13:** Validar reserva activa mediante placa del vehículo o código de reserva *(Pendiente)*.
- **CU-14:** Registrar ingreso físico del vehículo y descontar cupo disponible *(Pendiente)*.
- **CU-15:** Registrar salida física del vehículo y liberar cupo en tiempo real *(Pendiente)*.

### Módulo 5: Administración, IA y Gobernanza (Roles Admin y Superadmin)
- **CU-16:** Configurar tarifas por hora/fracción y capacidad total del parqueadero *(Pendiente - Admin)*.
- **CU-17:** Visualizar dashboard de ocupación, flujo vehicular e ingresos *(Pendiente - Admin)*.
- **CU-18:** Generar recomendaciones personalizadas de parqueo basadas en hábitos de usuario *(Pendiente - Módulo IA)*.
- **CU-19:** Crear, editar o suspender cuentas de Administradores y Operadores *(Pendiente - Superadmin)*.
- **CU-20:** Asignar parqueaderos específicos a cada Administrador responsable *(Pendiente - Superadmin)*.

---

## 6. Requerimientos Funcionales (RF)

### Módulo 1: Autenticación Multifactor y Control de Acceso
- **RF1.1 - Registro Jerárquico de Usuarios:** Creación de cuentas con contraseña encriptada y asignación controlada de rol según origen:
  - *Registro público:* Crea exclusivamente cuentas con rol **Cliente**.
  - *Desde Panel Administrador:* Un **Admin** crea cuentas con rol **Operador** vinculadas a sus parqueaderos.
  - *Desde Panel Superadmin:* El **Superadmin** crea cuentas de **Administrador** y gestiona (crea, edita o elimina) cualquier rol del sistema.
- **RF1.2 - Vinculación de Microsoft Authenticator (2FA):** Generación de clave secreta única y código QR dinámico en Python para vincular la cuenta en la app móvil.
- **RF1.3 - Validación de Token Dinámico:** Verificación del código TOTP de 6 dígitos (ventana de 30 segundos) tras validar usuario y contraseña.
- **RF1.4 - Control de Acceso Basado en Roles (RBAC):** Redirección y restricción de vistas según perfil (*Cliente*, *Operador*, *Administrador* y *Superadmin*).

### Módulo 2: Mapa Interactivo y Disponibilidad de Parqueaderos
- **RF2.1 - Exploración Geográfica:** Mapa interactivo en Leaflet/OpenStreetMap para ubicar parqueaderos cercanos y consultar sus detalles.
- **RF2.2 - Monitoreo de Disponibilidad en Tiempo Real:** Consulta actualizada de cupos libres, ocupados y reservados por parqueadero.

### Módulo 3: Sistema de Reservas, Pagos Digitales e IA
- **RF3.1 - Creación y Gestión de Reservas:** Selección de parqueadero, horario y confirmación de reserva desde el panel del cliente.
- **RF3.2 - Liquidación Dinámica y Cobro Online:** Cálculo del monto total (tarifa base en primera reserva; tarifa base + $2.000 COP de servicio desde la segunda reserva) y pago integrado con **Mercado Pago**.
- **RF3.3 - Recomendación Inteligente por Hábitos:** Algoritmo en Python que analiza frecuencia, horarios y tiempos de permanencia para sugerir opciones óptimas al conductor.

### Módulo 4: Operación, Notificaciones y Reportes
- **RF4.1 - Control Operativo de Ingresos y Salidas:** Validación de reservas activas por placa/código y registro de movimiento vehicular desde el panel de gestión.
- **RF4.2 - Notificación Automática vía Email:** Despacho de confirmaciones de reserva y pago al correo electrónico del cliente.
- **RF4.3 - Dashboard Administrativo:** Visualización de métricas de ocupación, flujo vehicular e ingresos consolidados.

---

## 7. Requerimientos No Funcionales (RNF)

- **RNF1 - Despliegue Continuo en Nube (AWS):** Aplicación ejecutándose 24/7 en entornos productivos sobre **AWS Amplify** (Frontend), **AWS CloudFront + AWS EC2** (Backend API) y **Supabase** (Base de datos).
- **RNF2 - Seguridad de Comunicaciones y Credenciales:** Tráfico extremo a extremo cifrado mediante HTTPS y gestión estricta de llaves privadas mediante variables de entorno (`.env`) excluidas del control de versiones.
- **RNF3 - Rendimiento y Capacidad:** Soporte estable de **15 a 40 TPS** en operaciones transaccionales (reservas/pagos) y **80–100 req/s** en lectura geográfica, con tiempos de respuesta API inferiores a 300 ms.
- **RNF4 - Mantenibilidad y Flujo Git:** Arquitectura modular por capas y control de cambios estructurado mediante ramas (`dev` -> `testing` -> `main`) con revisión obligatoria por Pull Requests.