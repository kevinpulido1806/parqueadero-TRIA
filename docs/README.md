# TRIA: Sistema Inteligente de Gestión de Parqueaderos
> **Especificación de Requisitos del Sistema (SRS)**     

---

## 1. Equipo de Trabajo y Roles
* **Gestión de Requerimientos:** Sebastian Alberto Vargas Rico
* **Desarrollo Backend:** Kevin Peña Pulido
* **Desarrollo Frontend:** Juan Sebastian Adarme Isaza 
* **Pruebas y Aseguramiento de Calidad (QA):** Joseph Steven Hernandez Bernal

---

## 2. Stack Tecnológico y Despliegue (Infraestructura 100% Gratuita en Producción)

* **Frontend:** React + Tailwind CSS (Alojado en **Vercel** con despliegue continuo desde GitHub y HTTPS automático).
* **Backend:** Python con **FastAPI** (Alojado en **Render** operando en puerto seguro 443 con certificado TLS/SSL mediante Let's Encrypt).
* **Base de Datos Relacional:** PostgreSQL alojado en **Supabase** (Modelo E-R completo implementado desde la fase inicial).
* **Autenticación Multifactor (2FA):** Implementación nativa en Python con `pyotp` y `qrcode` (Estándar TOTP RFC 6238, compatible con la app móvil **Microsoft Authenticator**).
* **Control de Versiones & Trabajo Colaborativo:** Git & GitHub (Repositorio privado `parqueadero-TRIA`, flujo con ramas `main` para código probado y `dev` para desarrollo activo, integrado con revisiones obligatorias por Pull Requests).

---

## 3. Estructura Modular del Proyecto y Organización de Archivos

Para garantizar el orden y evitar conflictos de código (*merge conflicts*) en Git, la solución se organiza en archivos independientes(Estructura Inicial):

```text
parqueadero-TRIA/
├── backend/                  <-- API REST en FastAPI (Kevin)
│   ├── app/
│   │   ├── main.py           <-- Punto de entrada principal
│   │   ├── database.py       <-- Conexión a PostgreSQL en Supabase
│   │   ├── models/           <-- Definición de modelos/tablas (usuarios, vehiculos, reservas)
│   │   ├── routers/          <-- Rutas separadas (auth.py, vehiculos.py, reservas.py, reportes.py)
│   │   └── utils/            <-- Lógica 2FA (TOTP/QR), generación de PDF e integración de emails
│   └── requirements.txt      <-- Librerías requeridas
│
├── frontend/                 <-- Single Page Application en React + Tailwind (Juan)
│   ├── index.html            <-- Archivo contenedor base
│   ├── package.json          <-- Configuración de dependencias
│   └── src/
│       ├── main.jsx          <-- Renderizado principal de React
│       ├── App.jsx           <-- Enrutador de vistas principales
│       ├── components/       <-- Componentes reutilizables (Navbar, Botones, Modales, Cards)
│       ├── services/         <-- Servicios de consumo de API REST (api.js)
│       └── pages/            <-- Vistas dinámicas según el rol autenticado
│           ├── Login.jsx             <-- Acceso unificado + Código QR de Microsoft Authenticator
│           ├── ClienteDashboard.jsx  <-- Portal del cliente (Mapa, Reserva de cupos y Vehículos)
│           └── PanelGestion.jsx      <-- Módulo para Operador y Admin (Control de entradas/salidas, espacios, cobros, métricas y clave de autorización)
│
└── docs/                     <-- Gestión del Proyecto (Sebastian y Steven)
    ├── README.md             <-- Especificación de Requisitos del Sistema (SRS)
    └── casos_de_prueba.md    <-- Plan de Pruebas e Historial de Cobertura
```

## 4. Requerimientos Funcionales (RF)

### Módulo 1: Autenticación Multifactor y Control de Acceso (Entrega Prioritaria - Martes)
* **RF1.1 - Registro de Usuarios:** Permite la creación de cuentas especificando nombre, correo electrónico, rol y contraseña con encriptación segura.
* **RF1.2 - Vinculación de Microsoft Authenticator (2FA):** El backend en Python genera una clave secreta única y un código QR dinámico para que el usuario vincule la cuenta en su aplicación móvil Microsoft Authenticator.
* **RF1.3 - Validación de Token Dinámico:** Al iniciar sesión, el sistema valida la combinación de usuario/contraseña junto con el token dinámico de 6 dígitos activo en la app (expiración de 30 segundos).
* **RF1.4 - Control de Acceso Basado en Roles (RBAC):** La plataforma restringe vistas y acciones según tres perfiles:
  1. *Cliente:* Gestiona sus vehículos, consulta mapas de disponibilidad y crea reservas.
  2. *Operador:* Registra la entrada/salida de vehículos y cobra tarifas en sitio.
  3. *Administrador:* Configura tarifas, gestiona usuarios y analiza gráficos de gestión.

### Módulo 2: Gestión de Vehículos y Espacios de Parqueadero
* **RF2.1 - Registro e Histórico de Vehículos:** Permite a los clientes inscribir y asociar sus vehículos indicando tipo (carro, moto) y número de placa.
* **RF2.2 - Monitoreo de Disponibilidad en Tiempo Real:** Interfaz para consultar el estado actual de los cupos (disponible, ocupado, reservado, en mantenimiento).

### Módulo 3: Sistema de Reservas e Inteligencia de Hábitos
* **RF3.1 - Gestión de Reservas:** Módulo interactivo que permite seleccionar fecha, hora de llegada/salida y reservar un espacio disponible.
* **RF3.2 - Recomendación Basada en Hábitos:** Algoritmo en Python que analiza la frecuencia y tiempos promedios de permanencia para ofrecer recomendaciones personalizadas y beneficios/descuentos a usuarios frecuentes.

### Módulo 4: Facturación, Notificaciones y Reportes Estadísticos
* **RF4.1 - Liquidación Automática de Tarifas:** Cálculo exacto del valor a pagar según el tipo de vehículo, tiempo de permanencia y tarifas vigentes.
* **RF4.2 - Emisión de Facturas en PDF:** El backend procesa el pago y genera automáticamente un comprobante de pago/factura en formato PDF.
* **RF4.3 - Notificación Automática vía Email:** Despacho del comprobante PDF en tiempo real hacia la cuenta de correo electrónico registrada del usuario.
* **RF4.4 - Dashboard Estadístico:** Panel administrativo con gráficos interactivos (Chart.js / ApexCharts) que proyectan ocupación por hora, volumen de tráfico e historial de ingresos.

---

## 5. Requerimientos No Funcionales (RNF)

* **RNF1 - Seguridad de Comunicaciones:** Todo el intercambio de información cliente-servidor se realiza obligatoriamente mediante HTTPS sobre el puerto seguro 443.
* **RNF2 - Prohibición de Localhost:** Toda demostración y prueba debe ejecutarse en servidores en la nube en producción (Vercel, Render y Supabase).
* **RNF3 - Arquitectura sin Costo ($0):** Operación estricta bajo los planes gratuitos (*Free Tier*) de las herramientas seleccionadas.
* **RNF4 - Mantenibilidad y Modularidad:** Código separado en capas de abstracción (routers, componentes, modelos) para facilitar mantenibilidad y colaboración en Git.