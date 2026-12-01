# Plan de Pruebas y Criterios de Aceptación (QA) — TRIA
> **Responsable QA:** Joseph Steven Hernandez Bernal  
> **Rama de Ejecución:** `testing` (previo a Pull Request hacia `main`)  
> **Entornos:** AWS Amplify (Frontend) + AWS CloudFront/EC2 (Backend) + Supabase + Mercado Pago Sandbox

---

## 1. Regla de Aprobación de Pull Requests (Criterio Go / No-Go)

Steven **NO debe aprobar el Pull Request de `testing` $\rightarrow$ `main`** si falla cualquiera de estos 5 bloqueadores críticos:
1. **Seguridad y Secretos:** Existe algún archivo `.env`, llave de Supabase, token de Mercado Pago o carpeta `venv/` / `__pycache__/` rastreada en el PR.
2. **CAPTCHA, 2FA y RBAC:** El sistema permite registrarse o iniciar sesión sin resolver el **CAPTCHA**, deja entrar sin código TOTP de 6 dígitos o permite que un rol acceda a endpoints/vistas de otro rol.
3. **Exactitud Tributaria (IVA 19%) y Cobros:** El sistema omite o calcula mal el **IVA (19%)**, permite confirmar reserva sin pago previo ($2.000 COP + IVA), permite placa duplicada en el mismo horario sin alertar, o liquida mal el tope (`min(minutos × tarifa_minuto, tarifa_plena) + IVA`).
4. **Motor IA y Facturación PDF:** El endpoint de recomendación IA falla o devuelve error `500`, o la factura PDF no desglosa Subtotal/IVA/Total ni llega por correo al cliente y al dueño del parqueadero.
5. **Caída en Producción:** Al desplegar en `testing`, algún endpoint devuelve error `500 Internal Server Error` o bloqueo `CORS` entre AWS Amplify y CloudFront.

---

## 2. Matriz de Casos de Prueba por Caso de Uso (24 CU)

### Módulo 1: Autenticación, Seguridad (CAPTCHA + 2FA) y Gobernanza
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-01** | CU-01 | Registro público de cliente con **CAPTCHA** válido vs. inválido/vacío. | Bloquea envío si el CAPTCHA falla (`HTTP 400`); si es válido, crea usuario exclusivamente con rol `cliente` y clave encriptada. | Permite registrar cuentas sin validar CAPTCHA en backend o asigna otro rol. | **Implementado** |
| **CP-02** | CU-02 | Vinculación y revinculación de QR en Microsoft Authenticator. | El QR escanea y genera TOTP cada 30 s; si se desvincula, permite restablecer 2FA de forma segura. | El QR no sincroniza o el usuario queda bloqueado de por vida sin opción de revincular. | **Implementado** |
| **CP-03** | CU-03 | Login en 2 pasos con **CAPTCHA** + credenciales + token TOTP de 6 dígitos. | Valida CAPTCHA y clave (`requiere_codigo: true`); con código TOTP erróneo retorna `HTTP 401`; con válido entrega JWT. | Permite login sin CAPTCHA, entrega JWT sin validar 2FA o deja entrar con código expirado. | **Implementado** |
| **CP-04** | CU-03 | Control RBAC en Backend y Frontend (`Cliente`, `Operador`, `Admin`, `Superadmin`). | Middleware valida rol real en JWT (`HTTP 403` si cruza permisos) y `App.jsx` enruta a los 4 paneles. | Endpoints solo validan `id_usuario` sin revisar rol, o `superadmin` no existe en `App.jsx`. | **Implementado** |
| **CP-05** | CU-04 | Cierre de sesión seguro (`Logout`) e invalidación de token. | Elimina el JWT del almacenamiento local y redirige a `/login`; intentar volver atrás con el navegador bloquea el acceso a rutas privadas. | Permite volver a entrar a paneles privados tras cerrar sesión presionando "Atrás". | **Implementado** |
| **CP-06** | CU-05 | Gestión de perfil, placas de vehículos y consulta de **puntos de fidelidad**. | Actualiza datos/placas del cliente y muestra su saldo real de puntos de fidelidad desde Supabase. | Permite placas inválidas o no actualiza puntos de fidelidad. | **Implementado** |

### Módulo 2: Mapa Interactivo, Inteligencia Artificial y Reservas del Cliente
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-07** | CU-06 | Carga de marcadores en mapa Leaflet / OpenStreetMap y reservas recientes. | Muestra parqueaderos activos de Supabase y tarjeta con las reservas más recientes del cliente. | Mapa en blanco, error de tiles o marcadores desfasados. | **Implementado** |
| **CP-08** | CU-07 | Consulta de tarifas base (minuto/plena), proyección de **IVA (19%)** y cupos. | Refleja exactamente cupos libres, `tarifa_minuto`, `tarifa_plena` y el valor con IVA (19%) desde Supabase. | Muestra cupos disponibles cuando el parqueadero está lleno u omite el IVA. | **Implementado** |
| **CP-09** | CU-08 | Recomendaciones personalizadas del **Motor de IA** por hábitos del conductor. | Analiza historial de frecuencia/horarios del usuario y sugiere parqueaderos ordenados por afinidad y disponibilidad (y fallback si es usuario nuevo). | Error `500` cuando el usuario no tiene historial previo o recomienda parqueaderos sin cupos. | **Implementado** |
| **CP-10** | CU-09 | Reserva con **hora de llegada**, pago previo (**$2.000 + IVA = $2.380**) y placa duplicada. | Exige pago previo de $2.380 COP (IVA incluido) sin pedir hora de salida; si la placa ya tiene reserva activa en ese horario, backend retorna `HTTP 409` y frontend muestra alerta clara. | Permite reservar sin pagar, pide hora de salida/modalidad o permite placa duplicada. | **Implementado** |
| **CP-11** | CU-10 / 11 | Historial con filtro por fecha, descarga de factura PDF y cancelación de reserva. | Filtra por fecha, descarga recibo PDF con IVA y al cancelar cambia estado a `cancelada` liberando `+1` cupo. | Mezcla reservas de otros usuarios o deja el cupo bloqueado tras cancelar. | **Implementado** |

### Módulo 3: Pasarela de Pagos (Mercado Pago), IVA y Facturación PDF
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-12** | CU-12 | Apertura de Checkout Pro en **pestaña nueva** y pago con **IVA (19%)** en Sandbox. | Abre Mercado Pago en `_blank` sin sacar al usuario de TRIA con el monto exacto (`Subtotal + IVA 19%`) y aprueba en Sandbox. | Redirige en la misma pestaña sacando al usuario o envía el monto sin IVA. | **Implementado** |
| **CP-13** | CU-13 | Confirmación vía Webhook y actualización de estado en Supabase. | Webhook valida firma, cambia estado de reserva de `activa` a `pagada` y registra subtotal e IVA en métricas. | El pago se aprueba en MP pero la reserva sigue sin confirmarse en Supabase. | **Implementado** |
| **CP-14** | CU-14 | Factura PDF a nombre del titular (desglose **IVA 19%**) y envío doble por correo. | `correo.py` ejecuta `enviar_factura_pdf` con Subtotal, IVA (19%) y Total, enviándolo al **cliente** y al **admin dueño del parqueadero**. | El PDF no discrimina el IVA del 19%, `enviar_factura_pdf` falla o no llega al dueño del parqueadero. | **Implementado** |

### Módulo 4: Operación en Sitio (Rol Operador)
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-15** | CU-15 | Ingreso de vehículo con reserva vs. vehículo ocasional y protección de cupo reservado. | Convierte cupo *Reservado* a *Ocupado* al ingresar cliente con cita; bloquea ingreso de carro ocasional si los únicos cupos libres están dentro de los 15 min previos a una reserva. | Permite que un carro ocasional ocupe el último cupo reservado dentro de la ventana protegida. | **Implementado** |
| **CP-16** | CU-16 | Salida de vehículo (*Sacar carro*) y cálculo automático con **IVA (19%)**. | Calcula `Subtotal = min(minutos × tarifa_minuto, tarifa_plena)`, suma `IVA = Subtotal × 0.19`, muestra Total y libera `+1` cupo. | Cobra más que la tarifa plena, omite el 19% de IVA o no libera el cupo al dar salida. | **implementado** |
| **CP-17** | CU-17 | Marcación de inasistencia (*No llegó* / No-Show) por el operador. | Descuenta puntos de fidelidad al cliente, libera el cupo y retiene el cargo de reserva pagado. | Reembolsa el cargo de reserva o no descuenta puntos al cliente ausente. | **Implementado** |

### Módulo 5: Administración, Analítica y Gobernanza SaaS (Admin y Superadmin)
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-18** | CU-18 / 19 | Configuración de tarifas base (minuto/plena), espacios y creación de operadores. | Admin edita tarifas/espacios y crea cuentas de operador vinculadas a su parqueadero. | Permite tarifas negativas o crea operadores sin parqueadero asignado. | **Implementado** |
| **CP-19** | CU-20 / 22 | Pago de suscripción mensual por el Admin (`base + IVA 19%`) y desactivación por mora. | Admin paga su mensualidad vía Checkout Pro (`base + IVA 19%`); Superadmin edita tarifa mensual y el sistema desactiva cuentas vencidas automáticamente. | Un administrador con suscripción vencida sigue operando sin restricción u omite el IVA. | **Implementado** |
| **CP-20** | CU-21 | Exportación de reporte PDF con gráficos y métricas (desglosando IVA) en Admin. | Descarga PDF válido con gráficos de ocupación, ingresos netos e IVA recaudado de sus parqueaderos. | El botón de exportar PDF falla o genera reporte sin gráficos ni desglose de IVA. | **Implementado** |
| **CP-21** | CU-23 | Eliminación definitiva de cuenta en cascada desde Superadmin. | Elimina el usuario y sus registros dependientes sin errores de integridad referencial. | Deja registros huérfanos o falla con error `500` por llaves foráneas en Supabase. | **Implementado** |
| **CP-22** | CU-24 | Métricas globales comparativas (**Clientes** vs. **Admins** + IVA) y PDF Global. | Superadmin visualiza ingresos discriminados por fuente e IVA, y descarga PDF global consolidado. | Mezcla ingresos sin discriminar fuente/IVA o falla generación del PDF global. | **Implementado** |
| **CP-23** | CU-09 / 17 | Control de sobreventa y ventana protegida (`-15 min` a `+20 min`) en reservas. | Descuenta el cupo 15 min antes de `hora_llegada`, lo mantiene bloqueado hasta `hora_llegada + 20 min` y lo libera solo tras confirmar ingreso, cancelación o *No-Show*. | No reserva el cupo con 15 min de anticipación, permite sobreventa en la misma franja o libera el espacio antes de vencer la tolerancia. | **Implementado** |
