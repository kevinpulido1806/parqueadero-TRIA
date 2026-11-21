# Plan de Pruebas y Criterios de Aceptación (QA) — TRIA
> **Responsable QA:** Joseph Steven Hernandez Bernal  
> **Entornos:** AWS Amplify (Frontend) + AWS CloudFront/EC2 (Backend) + Supabase + Mercado Pago Sandbox

---

## 1. Matriz de Casos de Prueba por Caso de Uso (20 CU)

### Módulo 1: Autenticación, Seguridad 2FA y Gobernanza
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-01** | CU-01 | Registro público de cliente nuevo vs. correo duplicado. | Crea usuario exclusivamente con rol `cliente` y clave encriptada; rechaza duplicados. | Asigna otro rol desde registro público o guarda clave plana. | **Aprobado** |
| **CP-02** | CU-02 | Vinculación y revinculación de QR en Microsoft Authenticator. | El QR escanea y genera TOTP cada 30 s; si se desvincula, permite restablecer 2FA de forma segura. | El QR no sincroniza o el usuario queda bloqueado de por vida sin opción de revincular. | *En ajuste* |
| **CP-03** | CU-03 | Login en 2 pasos (`/auth/login` + token TOTP de 6 dígitos). | Sin código devuelve `requiere_codigo: true`; con código erróneo retorna `HTTP 401`; con válido entrega JWT. | Entrega JWT sin validar 2FA o deja entrar con código expirado. | **Aprobado** |
| **CP-04** | CU-03 / 19 | Control RBAC en Backend y Frontend (`Cliente`, `Operador`, `Admin`, `Superadmin`). | Middleware valida rol real en JWT (`HTTP 403` si cruza permisos) y `App.jsx` enruta a los 4 paneles. | Endpoints solo validan `id_usuario` sin revisar rol, o `superadmin` no existe en `App.jsx`. | *Pendiente fix* |
| **CP-05** | CU-04 / 19 | Puntos de fidelidad y borrado definitivo de cuenta en Superadmin. | Consulta puntos de fidelidad del cliente; Superadmin elimina cuenta y todos sus registros en cascada. | Quedan datos huérfanos en BD al eliminar cuenta o falla restricción de llave foránea. | *Pendiente dev* |

### Módulo 2: Mapa Interactivo y Reservas del Cliente
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-06** | CU-05 | Carga de marcadores en mapa Leaflet / OpenStreetMap y reservas recientes. | Muestra parqueaderos activos de Supabase y tarjeta con las reservas más recientes del cliente. | Mapa en blanco, error de tiles o marcadores desfasados. | **Aprobado** |
| **CP-07** | CU-06 | Consulta de tarifas (por minuto y tarifa plena) y cupos disponibles. | Refleja exactamente cupos libres, `tarifa_minuto` y `tarifa_plena` desde Supabase. | Muestra cupos disponibles cuando el parqueadero está lleno. | *Pendiente dev* |
| **CP-08** | CU-07 | Reserva con **hora de llegada**, pago previo de **$2.000 COP** y placa duplicada. | Exige pago previo de $2.000 COP sin pedir hora de salida ni modalidad; si la placa ya tiene reserva activa en ese horario, backend retorna `HTTP 409` y frontend muestra alerta clara en español. | Permite reservar sin pagar $2.000 COP, pide hora de salida/modalidad o permite placa duplicada. | *Pendiente dev* |
| **CP-09** | CU-08 | Historial de reservas y pagos con filtro por fecha y descarga PDF. | Filtra correctamente por fecha/estado y permite descargar el recibo PDF de cada transacción. | Mezcla reservas de otros usuarios o no filtra por rango de fecha. | *Pendiente dev* |
| **CP-10** | CU-09 | Cancelación de reserva activa antes de la hora de llegada. | Cambia estado a `cancelada` y libera inmediatamente el cupo en Supabase. | Deja el cupo bloqueado tras cancelar. | *Pendiente dev* |

### Módulo 3: Pasarela de Pagos (Mercado Pago) y Facturación PDF
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-11** | CU-10 | Apertura de Checkout Pro en **pestaña nueva** y pago en Sandbox. | Abre Mercado Pago en `_blank` sin sacar al usuario de TRIA y permite completar pago Sandbox. | Redirige en la misma pestaña sacando al usuario o falla la creación de preferencia Sandbox. | *Pendiente fix* |
| **CP-12** | CU-11 | Confirmación vía Webhook y actualización de estado en Supabase. | Webhook valida firma, cambia estado de reserva de `activa` a `pagada` y registra ingreso en métricas. | El pago se aprueba en MP pero la reserva sigue sin confirmarse en Supabase. | *En validación* |
| **CP-13** | CU-11 | Pago rechazado o cancelado en Checkout Pro. | Mantiene la reserva sin confirmar y no descuenta cupo definitivo. | Marca la reserva como pagada tras cancelar el pago en Mercado Pago. | **Aprobado** |
| **CP-14** | CU-12 | Generación de Factura PDF a nombre del titular y envío doble por email. | `correo.py` ejecuta `enviar_factura_pdf` adjuntando el PDF al **cliente** y al **admin dueño del parqueadero**. | `enviar_factura_pdf` no está conectado en `correo.py` o no llega al dueño del parqueadero. | *Pendiente fix* |

### Módulo 4: Operación en Sitio (Rol Operador)
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-15** | CU-13 | Ingreso de vehículo con reserva vs. vehículo ocasional (sin reserva). | Registra `hora_entrada` directamente tanto para reservas pagadas como para carros ocasionales del día a día. | Solo acepta códigos de reserva o exige seleccionar modalidad manual al entrar. | *Pendiente dev* |
| **CP-16** | CU-14 | Salida de vehículo (*Sacar carro*) y cálculo automático (`min(minutos × tarifa_minuto, tarifa_plena)`). | Si `minutos × tarifa_minuto < tarifa_plena` cobra por minuto; si lo supera, aplica automáticamente `tarifa_plena` y libera `+1` cupo. | Cobra más que la tarifa plena, exige selección manual o no libera el cupo al dar salida. | *Pendiente dev* |
| **CP-17** | CU-15 | Marcación de inasistencia (*No llegó* / No-Show) por el operador. | Descuenta puntos de fidelidad al cliente, libera el cupo y retiene los $2.000 COP de reserva. | Reembolsa los $2.000 COP o no descuenta puntos al cliente ausente. | *Pendiente dev* |

### Módulo 5: Administración, IA y Gobernanza SaaS (Admin y Superadmin)
| ID Prueba | CU Asociado | Escenario a Probar | Criterio para Dejar Pasar (`PASS`) | Criterio de Rechazo (`FAIL`) | Estado Actual |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **CP-18** | CU-16 / 17 | Configuración de tarifas (minuto/plena), creación de operadores y PDF Admin. | Admin edita tarifas/espacios, crea operadores y descarga reporte PDF con gráficos de sus parqueaderos. | Permite tarifas negativas o el botón de exportar PDF no genera gráficos/métricas. | *Pendiente dev* |
| **CP-19** | CU-19 | Suscripción mensual de Admin (edición de valor y desactivación por mora). | Superadmin edita cuota mensual; si el admin no paga al vencimiento, la cuenta se desactiva automáticamente. | Un administrador con suscripción vencida sigue operando sin restricción. | *Pendiente dev* |
| **CP-20** | CU-18 / 20 | Métricas globales comparativas (Clientes vs. Admins), PDF Global e IA. | Superadmin visualiza ingresos separados (Reservas vs. Suscripciones), exporta PDF global e IA sugiere parqueaderos. | Mezcla ingresos sin discriminar fuente o falla generación del PDF global. | *Pendiente dev* |